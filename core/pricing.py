"""Mağaza ücret kuralları: kargo, ücretsiz kargo eşiği, Kapıda ödeme farkı.

Sepet (cart) ve sipariş (orders) ikisi de buradan okur; böylece birbirlerini
içe aktarmazlar. Tutarlar settings'te float durur, burada bir kez Decimal'e çevrilir.
"""
from decimal import Decimal

from django.conf import settings

ZERO = Decimal("0.00")


def _money(value):
    return Decimal(str(value)).quantize(Decimal("0.01"))


def free_shipping_threshold():
    return _money(settings.FREE_SHIPPING_THRESHOLD)


def shipping_for(subtotal):
    """Eşiğin altında sabit kargo ücreti, eşikte ve üstünde ücretsiz."""
    if subtotal >= free_shipping_threshold():
        return ZERO
    return _money(settings.SHIPPING_FLAT_FEE)


def free_shipping_remaining(subtotal):
    """Ücretsiz kargoya kalan tutar (eşik aşıldıysa 0)."""
    return max(free_shipping_threshold() - subtotal, ZERO)


def cod_fee():
    """Kapıda ödemenin hizmet farkı."""
    return _money(settings.COD_FEE)
