from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.sessions.middleware import SessionMiddleware
from django.test import RequestFactory, TestCase

from accounts.models import Address
from cart.cart import Cart
from catalog.models import Product, ProductVariant, Size
from core.pricing import shipping_for
from orders.models import Order
from orders.services import (
    OutOfStockError,
    cancel_order,
    cod_fee_for,
    create_order_from_cart,
)

User = get_user_model()
PW = "Str0ngPass!23"


def make_cart(items):
    """items: list of (variant, qty) -> a session-backed Cart."""
    request = RequestFactory().get("/")
    SessionMiddleware(lambda r: None).process_request(request)
    request.session.save()
    cart = Cart(request)
    for variant, qty in items:
        cart.add(variant, qty)
    return cart


class ServiceTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="a@b.com", email="a@b.com", password=PW
        )
        self.address = Address.objects.create(
            user=self.user, title="Ev", full_name="Ada L", phone="555",
            line1="Cadde 1", district="Kadıköy", city="İstanbul",
        )
        self.size = Size.objects.create(name="M", order=1)
        self.product = Product.objects.create(title="Elbise", base_price=Decimal("200.00"))
        self.variant = ProductVariant.objects.create(
            product=self.product, size=self.size, stock=5, price=Decimal("200.00")
        )

    def test_shipping_free_over_threshold(self):
        self.assertEqual(shipping_for(Decimal("750.00")), Decimal("0.00"))
        self.assertEqual(shipping_for(Decimal("749.99")), Decimal("49.90"))

    def test_creates_order_with_snapshots_and_decrements_stock(self):
        cart = make_cart([(self.variant, 2)])
        order = create_order_from_cart(
            user=self.user, cart=cart, address=self.address,
            payment_method=Order.PaymentMethod.HAVALE, note="kapıya bırak",
        )
        self.assertEqual(order.subtotal, Decimal("400.00"))
        self.assertEqual(order.shipping_cost, Decimal("49.90"))
        self.assertEqual(order.cod_fee, Decimal("0.00"))
        self.assertEqual(order.total, Decimal("449.90"))
        self.assertEqual(order.status, Order.Status.PENDING)  # havale -> pending
        self.assertEqual(order.full_name, "Ada L")
        self.assertEqual(order.email, "a@b.com")
        item = order.items.get()
        self.assertEqual(item.product_title, "Elbise")
        self.assertEqual(item.size, "M")
        self.assertEqual(item.unit_price, Decimal("200.00"))
        self.assertEqual(item.line_total, Decimal("400.00"))
        self.variant.refresh_from_db()
        self.assertEqual(self.variant.stock, 3)

    def test_kapida_is_confirmed(self):
        cart = make_cart([(self.variant, 1)])
        order = create_order_from_cart(
            user=self.user, cart=cart, address=self.address,
            payment_method=Order.PaymentMethod.KAPIDA,
        )
        self.assertEqual(order.status, Order.Status.CONFIRMED)

    def test_kapida_adds_cod_fee(self):
        cart = make_cart([(self.variant, 1)])
        order = create_order_from_cart(
            user=self.user, cart=cart, address=self.address,
            payment_method=Order.PaymentMethod.KAPIDA,
        )
        self.assertEqual(cod_fee_for(Order.PaymentMethod.KAPIDA), Decimal("29.90"))
        self.assertEqual(order.cod_fee, Decimal("29.90"))
        self.assertEqual(
            order.total, order.subtotal + order.shipping_cost + Decimal("29.90")
        )

    def test_insufficient_stock_raises_and_rolls_back(self):
        cart = make_cart([(self.variant, 5)])
        ProductVariant.objects.filter(pk=self.variant.pk).update(stock=1)
        with self.assertRaises(OutOfStockError) as ctx:
            create_order_from_cart(
                user=self.user, cart=cart, address=self.address,
                payment_method=Order.PaymentMethod.KAPIDA,
            )
        self.assertEqual(ctx.exception.lines[0].title, "Elbise")
        self.assertEqual(Order.objects.count(), 0)
        self.variant.refresh_from_db()
        self.assertEqual(self.variant.stock, 1)  # unchanged

    def test_kart_order_waits_for_payment(self):
        cart = make_cart([(self.variant, 1)])
        order = create_order_from_cart(
            user=self.user, cart=cart, address=self.address,
            payment_method=Order.PaymentMethod.KART,
        )
        self.assertEqual(order.status, Order.Status.PENDING)
        self.assertEqual(order.cod_fee, Decimal("0.00"))


class CancelOrderTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="a@b.com", email="a@b.com", password=PW)
        self.address = Address.objects.create(
            user=self.user, title="Ev", full_name="Ada L", phone="555",
            line1="Cadde 1", district="Kadıköy", city="İstanbul",
        )
        product = Product.objects.create(title="Elbise", base_price=Decimal("200.00"))
        self.v1 = ProductVariant.objects.create(
            product=product, size=Size.objects.create(name="S"), stock=5, price=Decimal("200.00"))
        self.v2 = ProductVariant.objects.create(
            product=product, size=Size.objects.create(name="M"), stock=3, price=Decimal("200.00"))
        self.order = create_order_from_cart(
            user=self.user, cart=make_cart([(self.v1, 2), (self.v2, 1)]),
            address=self.address, payment_method=Order.PaymentMethod.KART,
        )

    def _stocks(self):
        self.v1.refresh_from_db()
        self.v2.refresh_from_db()
        return self.v1.stock, self.v2.stock

    def test_cancels_and_returns_stock(self):
        self.assertEqual(self._stocks(), (3, 2))
        cancel_order(self.order)
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, Order.Status.CANCELLED)
        self.assertEqual(self._stocks(), (5, 3))

    def test_second_call_does_not_return_stock_again(self):
        cancel_order(self.order)
        cancel_order(self.order)
        stale = Order.objects.get(pk=self.order.pk)
        cancel_order(stale)
        self.assertEqual(self._stocks(), (5, 3))

    def test_confirmed_order_is_left_alone(self):
        Order.objects.filter(pk=self.order.pk).update(status=Order.Status.CONFIRMED)
        cancel_order(self.order)
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, Order.Status.CONFIRMED)
        self.assertEqual(self._stocks(), (3, 2))
