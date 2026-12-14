"""Ödeme yöntemlerinin farkları tek yerde: başlangıç durumu, ek ücret, çevrimiçi ödeme.

Yeni yöntem eklemek: Order.PaymentMethod'a değer, buraya bir PaymentPolicy ve
templates/orders/_payment_note_<değer>.html açıklama parçası.
"""
from dataclasses import dataclass
from decimal import Decimal

from core import pricing

from .models import Order


@dataclass(frozen=True)
class PaymentPolicy:
    method: str
    # Sipariş oluşunca durumu: ödeme bekleyenler (Havale, Kart) PENDING başlar.
    initial_status: str
    charges_cod_fee: bool = False
    # Kart: Alıcı iyzico'da öder, sonuç callback'le gelir; sepet ancak onayda boşalır.
    pays_online: bool = False
    # Havale: Alıcı banka hesabına öder; sonuç sayfası ve e-posta banka bilgisini gösterir.
    pays_by_bank_transfer: bool = False

    @property
    def extra_fee(self):
        return pricing.cod_fee() if self.charges_cod_fee else Decimal("0.00")

    @property
    def note_template(self):
        return f"orders/_payment_note_{self.method}.html"


_POLICIES = {
    policy.method: policy
    for policy in (
        PaymentPolicy(Order.PaymentMethod.HAVALE, initial_status=Order.Status.PENDING,
                      pays_by_bank_transfer=True),
        PaymentPolicy(Order.PaymentMethod.KAPIDA, initial_status=Order.Status.CONFIRMED,
                      charges_cod_fee=True),
        PaymentPolicy(Order.PaymentMethod.KART, initial_status=Order.Status.PENDING,
                      pays_online=True),
    )
}


def policy_for(method):
    return _POLICIES[method]
