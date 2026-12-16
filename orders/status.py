"""Sipariş durumu geçişleri tek yerde: hangisi izinli, stoğa ve ödemeye ne yapar.

Durum yalnızca ileri gider; Teslim edildi ve İptal son durumdur:

  Ödeme bekleniyor --confirm_payment--> Onaylandı --ship--> Kargoda --deliver--> Teslim edildi
  Ödeme bekleniyor --cancel--> İptal              (stok iade)
  Onaylandı, ödenmemiş (Kapıda) --cancel--> İptal (stok iade)

Her fiil siparişi satır kilidiyle yeniden okur, geçiş izinliyse uygular ve True döner;
izinli değilse hiçbir şey yapmaz ve False döner (hata yükseltmez, iki kez çağrılabilir).
Verilen nesnenin status ve paid_at alanları sonuca göre güncellenir.
Order.status'u bu modülün dışında kimse yazmaz (başlangıç durumu hariç:
payment_methods.PaymentPolicy.initial_status).
"""
from dataclasses import dataclass
from typing import Callable

from django.db import transaction
from django.db.models import F
from django.utils import timezone

from catalog.models import ProductVariant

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
    # Ödenmiş sipariş iptal edilemez: para iadesi yok (Kart iadesi elle, kapsam dışı).
    return order.status in (Status.PENDING, Status.CONFIRMED) and not _money_taken(order)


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


ACTIONS = (
    Action("confirm_payment", "Ödeme alındı", _can_confirm_payment, _confirm_payment),
    Action("ship", "Kargoya verildi", _can_ship, _ship),
    Action("deliver", "Teslim edildi", _can_deliver, _deliver),
    Action("cancel", "İptal et (stok iade edilir)", _can_cancel, _cancel),
)
_BY_NAME = {action.name: action for action in ACTIONS}


def action_named(name):
    """ACTIONS'taki geçiş; bilinmeyen ad için None."""
    return _BY_NAME.get(name)


def available_actions(order):
    """Siparişin şu anki durumunda izinli geçişler (Action listesi, ACTIONS sırasıyla)."""
    return [action for action in ACTIONS if action.allowed(order)]


@transaction.atomic
def perform(name, order):
    """`name` geçişini uygular; uyguladıysa True. Fiillerin ortak gövdesi."""
    action = _BY_NAME[name]
    locked = Order.objects.select_for_update().get(pk=order.pk)
    done = action.allowed(locked)
    if done:
        action.apply(locked)
        locked.save(update_fields=["status", "paid_at", "updated_at"])
    order.status, order.paid_at = locked.status, locked.paid_at
    return done


def confirm_payment(order):
    """Ödeme bekleniyor -> Onaylandı; paid_at yazılır. Kart'ta ödeme kimliği şart."""
    return perform("confirm_payment", order)


def cancel(order):
    """Ödeme bekleniyor ya da ödenmemiş Onaylandı -> İptal; stok en fazla bir kez iade."""
    return perform("cancel", order)


def ship(order):
    """Onaylandı -> Kargoda."""
    return perform("ship", order)


def deliver(order):
    """Kargoda -> Teslim edildi; ödenmemişse (Kapıda) paid_at yazılır."""
    return perform("deliver", order)
