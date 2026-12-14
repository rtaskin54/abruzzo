import logging
from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal
from enum import StrEnum

from django.db import transaction
from django.db.models import F
from django.utils import timezone

from catalog.models import ProductVariant
from core import pricing

from . import iyzico
from .models import Order, OrderItem
from .payment_methods import policy_for

logger = logging.getLogger(__name__)


@dataclass
class UnavailableLine:
    title: str
    requested: int
    available: int


class OutOfStockError(Exception):
    """Raised when one or more cart lines exceed available stock at submit time."""

    def __init__(self, lines):
        self.lines = lines
        super().__init__("Yetersiz stok")


def lock_variants(variant_ids):
    """Sepetteki varyantları satır kilidiyle (select_for_update) getirir.

    Kilit yalnızca varyant satırlarına konur (of=("self",)): size/color boş
    olabilir ve Postgres LEFT OUTER JOIN'in boş tarafını kilitlemeyi reddeder
    (her sipariş 500 olur). SQLite FOR UPDATE'i yok saydığı için testlerde
    görünmez; bkz. orders/tests/test_stock_lock_postgres.py.
    """
    return (
        ProductVariant.objects.select_for_update(of=("self",))
        .filter(id__in=variant_ids)
        .select_related("product", "size", "color")
    )


@transaction.atomic
def create_order_from_cart(*, user, cart, address, payment_method, note=""):
    """Turn a session cart into an Order, locking stock rows for the duration.

    Raises OutOfStockError (rolling back) if any line exceeds available stock.
    """
    variant_ids = [int(k) for k in cart.cart.keys()]
    locked_map = {v.id: v for v in lock_variants(variant_ids)}

    unavailable = []
    line_specs = []  # (variant, qty, unit_price, line_total)
    subtotal = Decimal("0.00")
    for key, item in cart.cart.items():
        variant = locked_map.get(int(key))
        if variant is None:
            continue  # stale cart entry; skip silently
        qty = item["quantity"]
        if variant.stock < qty:
            unavailable.append(
                UnavailableLine(variant.product.title, qty, variant.stock)
            )
            continue
        unit = variant.effective_price
        line_total = unit * qty
        subtotal += line_total
        line_specs.append((variant, qty, unit, line_total))

    if unavailable:
        raise OutOfStockError(unavailable)

    shipping = pricing.shipping_for(subtotal)
    policy = policy_for(payment_method)
    cod_fee = policy.extra_fee
    # Havale ve Kart ödeme gelene kadar PENDING bekler; Kart'ta stok böylece rezerve edilir.
    status = policy.initial_status

    order = Order.objects.create(
        user=user,
        status=status,
        payment_method=payment_method,
        subtotal=subtotal,
        shipping_cost=shipping,
        cod_fee=cod_fee,
        total=subtotal + shipping + cod_fee,
        full_name=address.full_name,
        phone=address.phone,
        email=user.email,
        line1=address.line1,
        line2=address.line2,
        district=address.district,
        city=address.city,
        postal_code=address.postal_code,
        note=note,
    )
    for variant, qty, unit, line_total in line_specs:
        OrderItem.objects.create(
            order=order,
            variant=variant,
            product_title=variant.product.title,
            size=str(variant.size) if variant.size_id else "",
            color=str(variant.color) if variant.color_id else "",
            unit_price=unit,
            quantity=qty,
            line_total=line_total,
        )
        ProductVariant.objects.filter(pk=variant.pk).update(stock=F("stock") - qty)
    return order


@transaction.atomic
def cancel_order(order):
    """Bekleyen siparişi iptal eder ve her kalemin stoğunu atomik olarak iade eder.

    Satırı kilitleyip durumu veritabanından yeniden okur: sipariş PENDING değilse
    (zaten iptal ya da onaylanmış) hiçbir şey yapmaz, stok iki kez iade edilmez.
    Siparişi iptal ettiyse True döner.
    """
    locked = Order.objects.select_for_update().get(pk=order.pk)
    if locked.status != Order.Status.PENDING:
        return False
    for item in locked.items.all():
        if item.variant_id:
            ProductVariant.objects.filter(pk=item.variant_id).update(
                stock=F("stock") + item.quantity
            )
    locked.status = Order.Status.CANCELLED
    locked.save(update_fields=["status", "updated_at"])
    order.status = locked.status
    return True


class PaymentOutcome(StrEnum):
    """settle_card_payment / apply_payment_result sonucu."""

    CONFIRMED = "confirmed"    # ödendi, imza + tutar doğru, fraud 1 -> CONFIRMED
    REVIEW = "review"          # ödendi ama fraud durumu 1 değil -> PENDING kalır (admin)
    CANCELLED = "cancelled"    # ödenmedi -> cancel_order (stok iade)
    UNVERIFIED = "unverified"  # "SUCCESS" ama imza/tutar/sepet tutmuyor -> PENDING kalır
    UNCHANGED = "unchanged"    # sipariş zaten PENDING+KART değil: hiçbir şey yapılmadı


def awaiting_card_payment():
    """Kart ödemesi sonucu bekleyen siparişler (PENDING + KART). Tek tanım: callback,
    sonuçlandırma ve tembel temizlik hepsi bunu kullanır."""
    return Order.objects.filter(
        status=Order.Status.PENDING, payment_method=Order.PaymentMethod.KART)


@transaction.atomic
def apply_payment_result(order, result):
    """iyzico retrieve sonucunu (iyzico.PaymentResult) siparişe uygular.

    Siparişi satır kilidiyle yeniden okur; PENDING+KART değilse hiçbir şey yapmaz
    (idempotent). Sonucu KESİN kabul eder: ödenmemişse siparişi iptal eder. Bu yüzden
    yalnızca Alıcı iyzico'dan döndükten sonra (callback) ya da token süresi dolduktan
    sonra (tembel temizlik) çağrılmalıdır; süre dolmadan gelen FAILURE kesin değildir.
    """
    locked = awaiting_card_payment().select_for_update().filter(pk=order.pk).first()
    if locked is None:
        return PaymentOutcome.UNCHANGED

    if result.succeeded:
        if (result.basket_id != locked.order_number
                or result.conversation_id != locked.order_number
                or result.paid_price != locked.total):
            logger.warning("iyzico sonucu sipariş %s ile tutmuyor: %r", locked.order_number, result)
            return PaymentOutcome.UNVERIFIED
        locked.iyzico_payment_id = result.payment_id
        if result.fraud_status == 1:
            locked.status = Order.Status.CONFIRMED
            locked.paid_at = timezone.now()
            outcome = PaymentOutcome.CONFIRMED
        else:
            outcome = PaymentOutcome.REVIEW
        locked.save(update_fields=["status", "paid_at", "iyzico_payment_id", "updated_at"])
        return outcome

    if result.status == "success" and result.payment_status == "SUCCESS":
        # Başarılı görünüyor ama imza geçersiz: ne onayla ne iptal et, elle bakılsın.
        logger.warning("iyzico imzası geçersiz: sipariş %s", locked.order_number)
        return PaymentOutcome.UNVERIFIED

    cancel_order(locked)
    return PaymentOutcome.CANCELLED


def settle_card_payment(order, *, timeout=iyzico.TIMEOUT):
    """Bekleyen kart siparişinin sonucunu iyzico'dan sorgulayıp siparişe uygular.

    PENDING+KART olmayan siparişte iyzico'ya hiç gidilmez. iyzico'ya ulaşılamazsa
    iyzico.IyzicoError yükselir ve sipariş değişmez. Sorgu kilit dışında yapılır;
    kilit yalnızca apply_payment_result içinde tutulur. `timeout` iyzico sorgusuna gider.
    """
    if not awaiting_card_payment().filter(pk=order.pk).exists():
        return PaymentOutcome.UNCHANGED
    order.refresh_from_db(fields=["status", "payment_method", "iyzico_token"])
    if not order.iyzico_token:
        # Ödeme sayfası hiç açılmamış: ödenmiş olamaz.
        return PaymentOutcome.CANCELLED if cancel_order(order) else PaymentOutcome.UNCHANGED
    result = iyzico.retrieve(
        order.iyzico_token, conversation_id=order.order_number, timeout=timeout)
    return apply_payment_result(order, result)


# iyzico token'ı 30 dakikada dolar; bundan sonra gelen FAILURE kesindir (spike #28).
ABANDONED_CARD_PAYMENT_AFTER = timedelta(minutes=35)
# Temizlik bir isteğin içinde, eşzamanlı çalışır: gunicorn'un 30 sn'lik sınırına
# takılmamak için bir geçişte en fazla bu kadar sipariş, kısa timeout'la sorgulanır.
CLEANUP_BATCH_SIZE = 3
CLEANUP_RETRIEVE_TIMEOUT = (3, 5)  # (bağlanma, okuma) saniye; callback iyzico.TIMEOUT kullanır


def release_abandoned_card_orders():
    """Yarım kalmış kart ödemelerini iyzico'dan sorgulayıp sonuçlandırır (cron'suz).

    35 dakikadan eski PENDING+KART siparişlerden CLEANUP_BATCH_SIZE tanesi
    settle_card_payment ile onaylanır ya da iptal edilip stokları iade edilir. Ödeme
    kimliği olanlar (fraud incelemesinde, admin bakar) atlanır. iyzico'ya ulaşılamazsa
    geçiş orada biter (sipariş değişmez, hata yükselmez); kalanlar sonraki tetikleyicide.

    Sıra: hiç sorgulanmamışlar önce, sonra en uzun süredir sorgulanmayanlar. Sorgulanan
    her sipariş (sonuçlanmasa da, hata verse de) payment_checked_at alır ve sıranın
    sonuna geçer: doğrulanamayan ya da hep hata veren sipariş yenilerin önünü tıkamaz.
    """
    now = timezone.now()
    stale = awaiting_card_payment().filter(
        created_at__lt=now - ABANDONED_CARD_PAYMENT_AFTER,
        iyzico_payment_id="",
    ).order_by(F("payment_checked_at").asc(nulls_first=True), "created_at")[:CLEANUP_BATCH_SIZE]
    for order in stale:
        Order.objects.filter(pk=order.pk).update(payment_checked_at=now)
        try:
            settle_card_payment(order, timeout=CLEANUP_RETRIEVE_TIMEOUT)
        except iyzico.IyzicoError as exc:
            # iyzico yavaş ya da kapalı: sıradakileri de bekletmemek için geçişi bitir.
            logger.warning("iyzico retrieve başarısız (%s): %s", order.order_number, exc)
            break
