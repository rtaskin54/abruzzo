"""Sipariş durumu geçişleri tek yerde: hangisi izinli, stoğa ve ödemeye ne yapar.

Durum yalnızca ileri gider; Teslim edildi ve İptal son durumdur:

  Ödeme bekleniyor --confirm_payment--> Onaylandı --ship--> Kargoda --deliver--> Teslim edildi
  Ödeme bekleniyor --cancel--> İptal              (stok iade)
  Onaylandı, ödenmemiş (Kapıda) --cancel--> İptal (stok iade)
  Parası alınmış Onaylandı ya da Ödeme bekleniyor (fraud incelemesi) --refund--> İptal
                                                   (stok iade + para iadesi, refunded_at)

Para iadesi tamdır (kargo dahil). Kart'ta orders/refunds.py iyzico'dan geri verir;
Havale'de admin parayı bankadan gönderir, burada yalnızca kaydedilir.

Her fiil siparişi satır kilidiyle yeniden okur, geçiş izinliyse uygular ve True döner;
izinli değilse hiçbir şey yapmaz ve False döner (hata yükseltmez, iki kez çağrılabilir).
Tek istisna `refund`: iade yapılamazsa (refunds.RefundFailed) ya da beklenmedik bir hata
olursa durum ve stok değişmez, iyzico'nun o ana kadar iade ettiği para kayıtlı kalır ve
hata yükselir.
Verilen nesnenin durum, ödeme ve iade alanları sonuca göre güncellenir.
Order.status'u bu modülün dışında kimse yazmaz (başlangıç durumu hariç:
payment_methods.PaymentPolicy.initial_status).
"""
from dataclasses import dataclass
from typing import Callable, Optional

from django.db import transaction
from django.db.models import F
from django.utils import timezone

from catalog.models import ProductVariant

from . import refunds
from .models import Order

Status = Order.Status


def _money_taken(order):
    """Para alındı: ödeme işlendi (paid_at) ya da sağlayıcı çekti (fraud incelemesinde
    sipariş Ödeme bekleniyor'da kalır ama ödeme kimliği vardır)."""
    return order.paid_at is not None or bool(order.iyzico_payment_id)


def _can_confirm_payment(order):
    if order.status != Status.PENDING:
        return False
    # Çevrimiçi ödemede para ancak sağlayıcının ödeme kimliğiyle alınmış sayılır.
    return not order.payment_policy.pays_online or bool(order.iyzico_payment_id)


def _can_cancel(order):
    # Parası alınmış sipariş yalnızca para iadesiyle (refund) iptal edilir.
    return order.status in (Status.PENDING, Status.CONFIRMED) and not _money_taken(order)


def _can_refund(order):
    # Kargodan önce: fraud incelemesindeki Kart (PENDING + ödeme kimliği) ya da ödenmiş
    # Onaylandı. Kapıda'da para teslimatta alınır; kargodan önce iade edilecek para yok.
    return order.status in (Status.PENDING, Status.CONFIRMED) and _money_taken(order)


def _can_ship(order):
    return order.status == Status.CONFIRMED


def _can_deliver(order):
    return order.status == Status.SHIPPED


def _confirm_payment(order):
    order.status = Status.CONFIRMED
    order.paid_at = timezone.now()


def _cancel(order):
    for item in order.items.all():
        if item.variant_id:
            ProductVariant.objects.filter(pk=item.variant_id).update(
                stock=F("stock") + item.quantity)
    order.status = Status.CANCELLED


def _return_money(order):
    if order.payment_policy.pays_online:
        refunds.return_card_payment(order)


def _refund(order):
    _cancel(order)
    order.refunded_at = timezone.now()


def _ship(order):
    order.status = Status.SHIPPED


def _deliver(order):
    order.status = Status.DELIVERED
    if order.paid_at is None:  # Kapıda: para teslimatta alınır
        order.paid_at = timezone.now()


@dataclass(frozen=True)
class Action:
    name: str
    label: str
    allowed: Callable[[Order], bool]
    apply: Callable[[Order], None]
    # Geri alınamayan adım (para iadesi): apply'dan önce çalışır, yaptığının kaydı
    # apply ya da kendisi hata verse de kalır.
    irreversible: Optional[Callable[[Order], None]] = None


ACTIONS = (
    Action("confirm_payment", "Ödeme alındı", _can_confirm_payment, _confirm_payment),
    Action("ship", "Kargoya verildi", _can_ship, _ship),
    Action("deliver", "Teslim edildi", _can_deliver, _deliver),
    Action("cancel", "İptal et (stok iade edilir)", _can_cancel, _cancel),
    Action("refund", "İptal et ve parayı iade et", _can_refund, _refund, _return_money),
)
_BY_NAME = {action.name: action for action in ACTIONS}


def action_named(name):
    """ACTIONS'taki geçiş; bilinmeyen ad için None."""
    return _BY_NAME.get(name)


def available_actions(order):
    """Siparişin şu anki durumunda izinli geçişler (Action listesi, ACTIONS sırasıyla)."""
    return [action for action in ACTIONS if action.allowed(order)]


_SAVED_FIELDS = ("status", "paid_at", "refunded_at")
# Verilen nesneye geri yazılanlar: iptal referansını refunds.py kendisi kaydeder.
_SYNCED_FIELDS = (*_SAVED_FIELDS, "iyzico_cancel_reference")


def perform(name, order):
    """`name` geçişini uygular; uyguladıysa True. Fiillerin ortak gövdesi.

    Durum değişikliği (apply + kayıt) kendi savepoint'inde ya hep ya hiç uygulanır. Geri
    alınamayan adım (iyzico'ya para iadesi) dış işlemde kalır: o ya da apply hata verse de
    iade edilen kalemlerin kaydı silinmez. Hata, kilit bırakıldıktan sonra yükselir.
    """
    action = _BY_NAME[name]
    failure = None
    with transaction.atomic():
        locked = Order.objects.select_for_update().get(pk=order.pk)
        done = action.allowed(locked)
        if done:
            try:
                if action.irreversible:
                    action.irreversible(locked)
                with transaction.atomic():
                    action.apply(locked)
                    locked.save(update_fields=[*_SAVED_FIELDS, "updated_at"])
            except Exception as exc:
                done, failure = False, exc
                locked.refresh_from_db(fields=_SYNCED_FIELDS)
    for field in _SYNCED_FIELDS:
        setattr(order, field, getattr(locked, field))
    if failure is not None:
        raise failure
    return done


def confirm_payment(order):
    """Ödeme bekleniyor -> Onaylandı; paid_at yazılır. Kart'ta ödeme kimliği şart."""
    return perform("confirm_payment", order)


def cancel(order):
    """Ödeme bekleniyor ya da ödenmemiş Onaylandı -> İptal; stok en fazla bir kez iade."""
    return perform("cancel", order)


def refund(order):
    """Parası alınmış sipariş -> İptal; para tamamen iade edilir, stok döner, refunded_at
    yazılır. iyzico iadeyi yapmazsa refunds.RefundFailed (sipariş değişmez)."""
    return perform("refund", order)


def ship(order):
    """Onaylandı -> Kargoda."""
    return perform("ship", order)


def deliver(order):
    """Kargoda -> Teslim edildi; ödenmemişse (Kapıda) paid_at yazılır."""
    return perform("deliver", order)
