"""Mağaza ücret kuralları: kargo, ücretsiz kargo eşiği, Kapıda ödeme farkı.

Sepet (cart) ve sipariş (orders) ikisi de buradan okur; böylece birbirlerini
içe aktarmazlar. Tutarlar settings'te float durur, burada bir kez Decimal'e çevrilir.
"""
from dataclasses import dataclass
from decimal import Decimal

from django.conf import settings

ZERO = Decimal("0.00")


@dataclass(frozen=True)
class PriceBreakdown:
    """Tutar dökümü: ara toplam, kargo, ödeme yönteminin ek ücreti (Kapıda ödeme farkı),
    toplam. Sepet, ödeme sayfası ve Sipariş aynı tipi gösterir
    (templates/partials/_price_breakdown.html)."""

    subtotal: Decimal
    shipping: Decimal
    extra_fee: Decimal
    total: Decimal


def breakdown(subtotal, extra_fee=ZERO):
    """Ara toplamdan ve yöntemin ek ücretinden Tutar dökümü."""
    shipping = shipping_for(subtotal)
    return PriceBreakdown(subtotal, shipping, extra_fee, subtotal + shipping + extra_fee)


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
