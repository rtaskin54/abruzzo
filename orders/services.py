import logging
from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from catalog.models import ProductVariant

from . import iyzico
from .models import Order, OrderItem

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


def shipping_for(subtotal):
    """Flat fee below the free-shipping threshold, free at or above it."""
    threshold = Decimal(str(settings.FREE_SHIPPING_THRESHOLD))
    if subtotal >= threshold:
        return Decimal("0.00")
    return Decimal(str(settings.SHIPPING_FLAT_FEE))


def cod_fee_for(payment_method):
    """Kapıda ödemede yapılandırılabilir hizmet farkı; diğer yöntemlerde 0."""
    if payment_method == Order.PaymentMethod.KAPIDA:
        return Decimal(str(settings.COD_FEE))
    return Decimal("0.00")


@transaction.atomic
def create_order_from_cart(*, user, cart, address, payment_method, note=""):
    """Turn a session cart into an Order, locking stock rows for the duration.

    Raises OutOfStockError (rolling back) if any line exceeds available stock.
    """
    variant_ids = [int(k) for k in cart.cart.keys()]
    locked = (
        ProductVariant.objects.select_for_update()
        .filter(id__in=variant_ids)
        .select_related("product", "size", "color")
    )
    locked_map = {v.id: v for v in locked}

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

    shipping = shipping_for(subtotal)
    cod_fee = cod_fee_for(payment_method)
    # Havale ve Kart ödeme gelene kadar bekler; Kart'ta stok böylece rezerve edilir.
    status = (
        Order.Status.PENDING
        if payment_method in (Order.PaymentMethod.HAVALE, Order.PaymentMethod.KART)
        else Order.Status.CONFIRMED
    )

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


class PaymentOutcome:
    """settle_card_payment / apply_payment_result sonucu."""

    CONFIRMED = "confirmed"    # ödendi, imza + tutar doğru, fraud 1 -> CONFIRMED
    REVIEW = "review"          # ödendi ama fraud durumu 1 değil -> PENDING kalır (admin)
    CANCELLED = "cancelled"    # ödenmedi -> cancel_order (stok iade)
    UNVERIFIED = "unverified"  # "SUCCESS" ama imza/tutar/sepet tutmuyor -> PENDING kalır
    UNCHANGED = "unchanged"    # sipariş zaten PENDING+KART değil: hiçbir şey yapılmadı


def _is_waiting_card_payment(order):
    return (order.status == Order.Status.PENDING
            and order.payment_method == Order.PaymentMethod.KART)


@transaction.atomic
def apply_payment_result(order, result):
    """iyzico retrieve sonucunu (iyzico.PaymentResult) siparişe uygular.

    Siparişi satır kilidiyle yeniden okur; PENDING+KART değilse hiçbir şey yapmaz
    (idempotent). Sonucu KESİN kabul eder: ödenmemişse siparişi iptal eder. Bu yüzden
    yalnızca Alıcı iyzico'dan döndükten sonra (callback) ya da token süresi dolduktan
    sonra (tembel temizlik) çağrılmalıdır; süre dolmadan gelen FAILURE kesin değildir.
    """
    locked = Order.objects.select_for_update().get(pk=order.pk)
    if not _is_waiting_card_payment(locked):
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
    order.refresh_from_db(fields=["status", "payment_method", "iyzico_token"])
    if not _is_waiting_card_payment(order):
        return PaymentOutcome.UNCHANGED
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

    35 dakikadan eski PENDING+KART siparişlerin en eski CLEANUP_BATCH_SIZE tanesi
    settle_card_payment ile onaylanır ya da iptal edilip stokları iade edilir. Ödeme
    kimliği olanlar (fraud incelemesinde, admin bakar) atlanır. iyzico'ya ulaşılamazsa
    geçiş orada biter (sipariş değişmez, hata yükselmez); kalanlar sonraki tetikleyicide.
    """
    cutoff = timezone.now() - ABANDONED_CARD_PAYMENT_AFTER
    stale = Order.objects.filter(
        status=Order.Status.PENDING,
        payment_method=Order.PaymentMethod.KART,
        created_at__lt=cutoff,
        iyzico_payment_id="",
    ).order_by("created_at")[:CLEANUP_BATCH_SIZE]
    for order in stale:
        try:
            settle_card_payment(order, timeout=CLEANUP_RETRIEVE_TIMEOUT)
        except iyzico.IyzicoError as exc:
            # iyzico yavaş ya da kapalı: sıradakileri de bekletmemek için geçişi bitir.
            logger.warning("iyzico retrieve başarısız (%s): %s", order.order_number, exc)
            break
