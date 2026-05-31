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

    def test_add_increments_len_and_total(self):
        cart = Cart(self.request)
        cart.add(self.variant, 2)
        self.assertEqual(len(cart), 2)
        self.assertEqual(cart.total, Decimal("200.00"))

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

    def test_iter_yields_line_rows(self):
        cart = Cart(self.request)
        cart.add(self.variant, 2)
        rows = list(cart)
        self.assertEqual(rows[0]["quantity"], 2)
        self.assertEqual(rows[0]["line_total"], Decimal("200.00"))
        self.assertEqual(rows[0]["variant"], self.variant)

    def test_out_of_stock_variant_not_added(self):
        oos = ProductVariant.objects.create(
            product=self.product, size=Size.objects.create(name="L"), stock=0
        )
        cart = Cart(self.request)
        cart.add(oos, 1)
        self.assertEqual(len(cart), 0)
