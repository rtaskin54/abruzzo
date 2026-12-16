from decimal import Decimal

from django.test import TestCase

from cart.cart import Cart
from catalog.models import Product, ProductVariant, Size


class FakeSession(dict):
    modified = False


class FakeRequest:
    def __init__(self):
        self.session = FakeSession()


class CartTests(TestCase):
    def setUp(self):
        self.product = Product.objects.create(title="Bluz", base_price=Decimal("100.00"))
        self.variant = ProductVariant.objects.create(
            product=self.product, size=Size.objects.create(name="M"), stock=5
        )
        self.request = FakeRequest()

    def test_add_increments_len_and_quantities(self):
        cart = Cart(self.request)
        cart.add(self.variant, 2)
        self.assertEqual(len(cart), 2)
        self.assertEqual(cart.quantities(), {self.variant.id: 2})

    def test_add_clamps_to_stock(self):
        cart = Cart(self.request)
        cart.add(self.variant, 99)
        self.assertEqual(len(cart), 5)

    def test_set_quantity_zero_removes(self):
        cart = Cart(self.request)
        cart.add(self.variant, 2)
        cart.set_quantity(self.variant, 0)
        self.assertEqual(len(cart), 0)

    def test_remove(self):
        cart = Cart(self.request)
        cart.add(self.variant, 1)
        cart.remove(self.variant)
        self.assertEqual(len(cart), 0)

    def test_priced_returns_lines_and_breakdown(self):
        cart = Cart(self.request)
        cart.add(self.variant, 2)
        priced = cart.priced()
        self.assertEqual([(line.variant, line.quantity) for line in priced.lines],
                         [(self.variant, 2)])
        self.assertEqual(priced.breakdown.subtotal, Decimal("200.00"))

    def test_priced_drops_lines_no_longer_on_sale_from_the_session(self):
        cart = Cart(self.request)
        cart.add(self.variant, 1)
        other = Product.objects.create(title="Etek", base_price=Decimal("50.00"))
        gone = ProductVariant.objects.create(product=other, size=self.variant.size, stock=5)
        cart.add(gone, 1)
        other.is_active = False
        other.save()
        priced = cart.priced()
        self.assertEqual(priced.removed_titles, ("Etek",))
        self.assertEqual(cart.quantities(), {self.variant.id: 1})
        self.assertTrue(self.request.session.modified)
        self.assertEqual(Cart(self.request).priced().removed, ())  # uyarı bir kez

    def test_out_of_stock_variant_not_added(self):
        oos = ProductVariant.objects.create(
            product=self.product, size=Size.objects.create(name="L"), stock=0
        )
        cart = Cart(self.request)
        cart.add(oos, 1)
        self.assertEqual(len(cart), 0)
