"""Sepetin fiyatı (cart/pricing.py: price_cart). Saf hesap: veritabanı yok, kayıtsız modeller.

Ayarlar: kargo 49,90 TL; 750 TL ve üstü ücretsiz; Kapıda ödeme farkı 29,90 TL.
"""
from decimal import Decimal

from django.test import SimpleTestCase, override_settings

from cart.pricing import price_cart
from catalog.models import Product, ProductVariant

D = Decimal


def variant(pk, *, price="200.00", stock=5, active=True, product_active=True, title="Elbise"):
    product = Product(title=title, base_price=D(price), is_active=product_active)
    return ProductVariant(id=pk, product=product, stock=stock, is_active=active)


@override_settings(SHIPPING_FLAT_FEE=49.90, FREE_SHIPPING_THRESHOLD=750, COD_FEE=29.90)
class PriceCartTests(SimpleTestCase):
    def test_lines_and_breakdown_below_free_shipping(self):
        v1, v2 = variant(1, price="200.00"), variant(2, price="150.00")
        priced = price_cart({1: 2, 2: 1}, {1: v1, 2: v2})
        self.assertEqual([(line.variant, line.quantity, line.line_total) for line in priced.lines],
                         [(v1, 2, D("400.00")), (v2, 1, D("150.00"))])
        b = priced.breakdown
        self.assertEqual((b.subtotal, b.shipping, b.extra_fee, b.total),
                         (D("550.00"), D("49.90"), D("0.00"), D("599.90")))
        self.assertEqual(priced.free_shipping_remaining, D("200.00"))
        self.assertTrue(priced.orderable)

    def test_free_shipping_at_threshold(self):
        priced = price_cart({1: 3}, {1: variant(1, price="250.00")})
        self.assertEqual((priced.breakdown.shipping, priced.breakdown.total),
                         (D("0.00"), D("750.00")))
        self.assertEqual(priced.free_shipping_remaining, D("0.00"))

    def test_variant_price_overrides_product_price(self):
        v = variant(1, price="200.00")
        v.price = D("180.00")
        self.assertEqual(price_cart({1: 1}, {1: v}).breakdown.subtotal, D("180.00"))

    def test_breakdown_for_a_payment_method_fee(self):
        priced = price_cart({1: 1}, {1: variant(1, price="200.00")})
        b = priced.breakdown_for(D("29.90"))
        self.assertEqual((b.subtotal, b.shipping, b.extra_fee, b.total),
                         (D("200.00"), D("49.90"), D("29.90"), D("279.80")))

    def test_lines_no_longer_on_sale_are_removed_from_the_total(self):
        on_sale = variant(1, price="200.00", title="Bluz")
        priced = price_cart({1: 1, 2: 1, 3: 1, 4: 1}, {
            1: on_sale,
            2: variant(2, active=False, title="Etek"),
            3: variant(3, product_active=False, title="Ceket"),
            # 4: silinmiş
        })
        self.assertEqual([line.variant for line in priced.lines], [on_sale])
        self.assertEqual(priced.removed, (2, 3, 4))
        self.assertEqual(priced.removed_titles, ("Etek", "Ceket"))
        self.assertEqual(priced.breakdown.subtotal, D("200.00"))
        self.assertTrue(priced.orderable)  # kalan sepet sipariş edilebilir

    def test_quantity_above_stock_makes_cart_not_orderable(self):
        priced = price_cart({1: 3, 2: 1}, {1: variant(1, stock=1), 2: variant(2)})
        short, enough = priced.lines
        self.assertTrue(short.short)
        self.assertEqual(short.available, 1)
        self.assertFalse(enough.short)
        self.assertFalse(priced.orderable)

    def test_empty_cart_is_not_orderable(self):
        self.assertFalse(price_cart({}, {}).orderable)
