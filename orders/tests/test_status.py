"""Sipariş durumu geçişleri (orders/status.py). Seam: modülün fiilleri ve available_actions.

İzinli geçişler:
  Ödeme bekleniyor -> Onaylandı (confirm_payment) | İptal (cancel, stok iade)
  Onaylandı (ödenmemiş) -> İptal (cancel, stok iade)
  Parası alınmış Onaylandı / fraud incelemesi -> İptal (refund; test_refund.py)
  Onaylandı -> Kargoda (ship) -> Teslim edildi (deliver)
Teslim edildi ve İptal son durumdur.
"""
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase

from accounts.models import Address
from catalog.models import Product, ProductVariant, Size
from orders import status
from orders.models import Order
from orders.services import create_order_from_cart

from .test_services import make_cart

User = get_user_model()

PENDING = Order.Status.PENDING
CONFIRMED = Order.Status.CONFIRMED
SHIPPED = Order.Status.SHIPPED
DELIVERED = Order.Status.DELIVERED
CANCELLED = Order.Status.CANCELLED


class OrderStatusTestCase(TestCase):
    """Her test 5 + 3 stoklu iki varyanttan 2 + 1 adetlik bir sipariş açar (stok 3, 2)."""

    def setUp(self):
        self.user = User.objects.create_user(username="a@b.com", email="a@b.com", password="x")
        self.address = Address.objects.create(
            user=self.user, title="Ev", full_name="Ada L", phone="555",
            line1="Cadde 1", district="Kadıköy", city="İstanbul",
        )
        product = Product.objects.create(title="Elbise", base_price=Decimal("200.00"))
        self.v1 = ProductVariant.objects.create(
            product=product, size=Size.objects.create(name="S"), stock=5, price=Decimal("200.00"))
        self.v2 = ProductVariant.objects.create(
            product=product, size=Size.objects.create(name="M"), stock=3, price=Decimal("200.00"))

    def place(self, method):
        return create_order_from_cart(
            user=self.user, cart=make_cart([(self.v1, 2), (self.v2, 1)]),
            address=self.address, payment_method=method,
        )

    def havale(self):
        return self.place(Order.PaymentMethod.HAVALE)

    def kapida(self):
        return self.place(Order.PaymentMethod.KAPIDA)

    def kart(self, payment_id=""):
        order = self.place(Order.PaymentMethod.KART)
        Order.objects.filter(pk=order.pk).update(iyzico_payment_id=payment_id)
        order.refresh_from_db()
        return order

    def stocks(self):
        self.v1.refresh_from_db()
        self.v2.refresh_from_db()
        return self.v1.stock, self.v2.stock

    def saved(self, order):
        return Order.objects.get(pk=order.pk)


class CancelTests(OrderStatusTestCase):
    def test_pending_order_is_cancelled_and_stock_returned(self):
        order = self.havale()
        self.assertEqual(self.stocks(), (3, 2))
        self.assertTrue(status.cancel(order))
        self.assertEqual(order.status, CANCELLED)
        self.assertEqual(self.saved(order).status, CANCELLED)
        self.assertEqual(self.stocks(), (5, 3))

    def test_stock_is_returned_at_most_once_even_from_a_stale_copy(self):
        order = self.havale()
        stale = self.saved(order)
        self.assertTrue(status.cancel(order))
        self.assertFalse(status.cancel(order))
        self.assertFalse(status.cancel(stale))
        self.assertEqual(self.stocks(), (5, 3))

    def test_unpaid_confirmed_kapida_order_can_be_cancelled(self):
        order = self.kapida()
        self.assertEqual(order.status, CONFIRMED)
        self.assertTrue(status.cancel(order))
        self.assertEqual(self.saved(order).status, CANCELLED)
        self.assertEqual(self.stocks(), (5, 3))

    def test_paid_order_cannot_be_cancelled(self):
        order = self.havale()
        status.confirm_payment(order)
        self.assertFalse(status.cancel(order))
        self.assertEqual(self.saved(order).status, CONFIRMED)
        self.assertEqual(self.stocks(), (3, 2))

    def test_shipped_order_cannot_be_cancelled(self):
        order = self.kapida()
        status.ship(order)
        self.assertFalse(status.cancel(order))
        self.assertEqual(self.saved(order).status, SHIPPED)
        self.assertEqual(self.stocks(), (3, 2))

    def test_kart_order_whose_money_was_taken_cannot_be_cancelled(self):
        # Fraud incelemesi: ödeme kimliği var, sipariş Ödeme bekleniyor'da duruyor.
        order = self.kart(payment_id="39334511")
        self.assertFalse(status.cancel(order))
        self.assertEqual(self.saved(order).status, PENDING)
        self.assertEqual(self.stocks(), (3, 2))


class ConfirmPaymentTests(OrderStatusTestCase):
    def test_havale_payment_confirms_and_stamps_paid_at(self):
        order = self.havale()
        self.assertTrue(status.confirm_payment(order))
        saved = self.saved(order)
        self.assertEqual(saved.status, CONFIRMED)
        self.assertIsNotNone(saved.paid_at)
        self.assertEqual(order.paid_at, saved.paid_at)
        self.assertEqual(self.stocks(), (3, 2))

    def test_kart_order_without_payment_id_cannot_be_confirmed(self):
        order = self.kart()
        self.assertFalse(status.confirm_payment(order))
        self.assertEqual(self.saved(order).status, PENDING)
        self.assertIsNone(self.saved(order).paid_at)

    def test_kart_order_with_payment_id_can_be_confirmed(self):
        order = self.kart(payment_id="39334511")
        self.assertTrue(status.confirm_payment(order))
        self.assertEqual(self.saved(order).status, CONFIRMED)

    def test_only_pending_orders_can_be_confirmed(self):
        order = self.kapida()
        self.assertFalse(status.confirm_payment(order))
        self.assertIsNone(self.saved(order).paid_at)


class ShipAndDeliverTests(OrderStatusTestCase):
    def test_confirmed_order_ships_then_is_delivered(self):
        order = self.havale()
        status.confirm_payment(order)
        paid_at = order.paid_at
        self.assertTrue(status.ship(order))
        self.assertEqual(self.saved(order).status, SHIPPED)
        self.assertTrue(status.deliver(order))
        saved = self.saved(order)
        self.assertEqual(saved.status, DELIVERED)
        self.assertEqual(saved.paid_at, paid_at)  # ödeme zamanı değişmez

    def test_kapida_order_counts_as_paid_on_delivery(self):
        order = self.kapida()
        status.ship(order)
        self.assertIsNone(self.saved(order).paid_at)
        status.deliver(order)
        self.assertIsNotNone(self.saved(order).paid_at)

    def test_pending_order_cannot_ship(self):
        order = self.havale()
        self.assertFalse(status.ship(order))
        self.assertEqual(self.saved(order).status, PENDING)

    def test_confirmed_order_cannot_skip_to_delivered(self):
        order = self.kapida()
        self.assertFalse(status.deliver(order))
        self.assertEqual(self.saved(order).status, CONFIRMED)

    def test_final_states_have_no_way_out(self):
        delivered = self.kapida()
        status.ship(delivered)
        status.deliver(delivered)
        cancelled = self.havale()
        status.cancel(cancelled)
        for order in (delivered, cancelled):
            for verb in (status.confirm_payment, status.ship, status.deliver, status.cancel):
                self.assertFalse(verb(order), f"{order.status}: {verb.__name__}")
        self.assertEqual(self.saved(delivered).status, DELIVERED)
        self.assertEqual(self.saved(cancelled).status, CANCELLED)


class AvailableActionsTests(OrderStatusTestCase):
    def names(self, order):
        return [action.name for action in status.available_actions(order)]

    def test_actions_follow_the_status(self):
        havale = self.havale()
        self.assertEqual(self.names(havale), ["confirm_payment", "cancel"])
        status.confirm_payment(havale)
        self.assertEqual(self.names(havale), ["ship", "refund"])
        status.ship(havale)
        self.assertEqual(self.names(havale), ["deliver"])
        status.deliver(havale)
        self.assertEqual(self.names(havale), [])

    def test_unpaid_kart_order_can_only_be_cancelled(self):
        self.assertEqual(self.names(self.kart()), ["cancel"])

    def test_kart_order_in_fraud_review_is_confirmed_or_refunded(self):
        self.assertEqual(
            self.names(self.kart(payment_id="39334511")), ["confirm_payment", "refund"])

    def test_unpaid_kapida_order_ships_or_cancels(self):
        self.assertEqual(self.names(self.kapida()), ["ship", "cancel"])
