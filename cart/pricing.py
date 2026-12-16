"""Sepetin fiyatı tek yerde: hangi satırlar sipariş edilebilir, Tutar dökümü ne.

price_cart saf bir hesaptır (veritabanına gitmez). İki adapter onu çağırır:
- Cart.priced(): session'daki adetler + yüklenen varyantlar (sepet ve ödeme sayfası),
- orders.services.create_order_from_cart: aynı adetler + kilitli varyantlar.
Önizlemedeki tutar ile siparişin tutarı böylece aynı hesaptan gelir.
"""
from dataclasses import dataclass
from decimal import Decimal

from core import pricing


@dataclass(frozen=True)
class PricedLine:
    variant: object
    quantity: int
    unit_price: Decimal
    line_total: Decimal

    @property
    def product(self):
        return self.variant.product

    @property
    def available(self):
        return self.variant.stock

    @property
    def short(self):
        """Adet stoğu aşıyor: sepet bu haliyle sipariş edilemez."""
        return self.quantity > self.variant.stock


@dataclass(frozen=True)
class PricedCart:
    lines: tuple
    # Satıştan kalkan (pasif ya da silinmiş) varyant id'leri ve bilinen adları.
    removed: tuple
    removed_titles: tuple
    subtotal: Decimal

    def breakdown_for(self, extra_fee):
        """Ödeme yönteminin ek ücretiyle (Kapıda ödeme farkı) Tutar dökümü."""
        return pricing.breakdown(self.subtotal, extra_fee)

    @property
    def breakdown(self):
        """Ek ücretsiz Tutar dökümü (sepet sayfası)."""
        return self.breakdown_for(pricing.ZERO)

    @property
    def free_shipping_remaining(self):
        return pricing.free_shipping_remaining(self.subtotal)

    @property
    def orderable(self):
        """Kalan satırlar olduğu gibi sipariş edilebilir: boş değil, stok yetiyor."""
        return bool(self.lines) and not any(line.short for line in self.lines)


def _on_sale(variant):
    return variant is not None and variant.is_active and variant.product.is_active


def price_cart(quantities, variants):
    """quantities: {variant_id: adet}; variants: {variant_id: ProductVariant}.

    Satıştan kalkan satırlar (varyant yok, pasif ya da Ürünü pasif) tutara katılmaz ve
    `removed`'da döner. Sıra quantities'in sırasıdır.
    """
    lines, removed, removed_titles = [], [], []
    subtotal = Decimal("0.00")
    for variant_id, quantity in quantities.items():
        variant = variants.get(variant_id)
        if not _on_sale(variant):
            removed.append(variant_id)
            if variant is not None:
                removed_titles.append(variant.product.title)
            continue
        unit = variant.effective_price
        line = PricedLine(variant, quantity, unit, unit * quantity)
        subtotal += line.line_total
        lines.append(line)
    return PricedCart(tuple(lines), tuple(removed), tuple(removed_titles), subtotal)
