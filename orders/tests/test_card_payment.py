"""Kart ödeme sonucunun siparişe uygulanması (#38). iyzico istemcisi sahtedir."""
from decimal import Decimal
from unittest import mock

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from accounts.models import Address
from catalog.models import Product, ProductVariant, Size
from orders import iyzico
from orders.models import Order
from orders.services import PaymentOutcome, create_order_from_cart, settle_card_payment

from .test_services import make_cart

User = get_user_model()


def paid(order, **overrides):
    fields = dict(
        status="success", payment_status="SUCCESS", signature_valid=True,
        payment_id="39334511", paid_price=order.total, basket_id=order.order_number,
        conversation_id=order.order_number, fraud_status=1,
    )
    fields.update(overrides)
    return iyzico.PaymentResult(**fields)


def declined():
    return iyzico.PaymentResult(status="failure", payment_status="FAILURE",
                                signature_valid=False, error_code="10051")


class CardOrderMixin:
    def setUp(self):
        self.user = User.objects.create_user(username="a@b.com", email="a@b.com", password="x")
        address = Address.objects.create(
            user=self.user, title="Ev", full_name="Ada L", phone="555",
            line1="Cadde 1", district="Kadıköy", city="İstanbul",
        )
        product = Product.objects.create(title="Elbise", base_price=Decimal("200.00"))
        self.variant = ProductVariant.objects.create(
            product=product, size=Size.objects.create(name="S"), stock=5, price=Decimal("200.00"))
        self.order = create_order_from_cart(
            user=self.user, cart=make_cart([(self.variant, 2)]), address=address,
            payment_method=Order.PaymentMethod.KART,
        )
        Order.objects.filter(pk=self.order.pk).update(iyzico_token="tok-1")
        self.order.refresh_from_db()

    def stock(self):
        self.variant.refresh_from_db()
        return self.variant.stock


class SettleCardPaymentTests(CardOrderMixin, TestCase):
    def settle(self, result):
        with mock.patch("orders.iyzico.retrieve", return_value=result) as retrieve:
            outcome = settle_card_payment(self.order)
        self.order.refresh_from_db()
        return outcome, retrieve

    def test_successful_payment_confirms_and_records_payment(self):
        outcome, retrieve = self.settle(paid(self.order))
        self.assertEqual(outcome, PaymentOutcome.CONFIRMED)
        retrieve.assert_called_once_with(
            "tok-1", conversation_id=self.order.order_number, timeout=iyzico.TIMEOUT)
        self.assertEqual(self.order.status, Order.Status.CONFIRMED)
        self.assertEqual(self.order.iyzico_payment_id, "39334511")
        self.assertIsNotNone(self.order.paid_at)
        self.assertEqual(self.stock(), 3)

    def test_fraud_review_keeps_order_pending(self):
        outcome, _ = self.settle(paid(self.order, fraud_status=0))
        self.assertEqual(outcome, PaymentOutcome.REVIEW)
        self.assertEqual(self.order.status, Order.Status.PENDING)
        self.assertEqual(self.order.iyzico_payment_id, "39334511")
        self.assertIsNone(self.order.paid_at)
        self.assertEqual(self.stock(), 3)

    def test_failed_payment_cancels_and_returns_stock(self):
        outcome, _ = self.settle(declined())
        self.assertEqual(outcome, PaymentOutcome.CANCELLED)
        self.assertEqual(self.order.status, Order.Status.CANCELLED)
        self.assertEqual(self.stock(), 5)

    def test_invalid_signature_does_not_confirm(self):
        outcome, _ = self.settle(paid(self.order, signature_valid=False))
        self.assertEqual(outcome, PaymentOutcome.UNVERIFIED)
        self.assertEqual(self.order.status, Order.Status.PENDING)
        self.assertIsNone(self.order.paid_at)

    def test_paid_amount_different_from_order_total_does_not_confirm(self):
        outcome, _ = self.settle(paid(self.order, paid_price=Decimal("1.00")))
        self.assertEqual(outcome, PaymentOutcome.UNVERIFIED)
        self.assertEqual(self.order.status, Order.Status.PENDING)

    def test_result_for_another_basket_does_not_confirm(self):
        outcome, _ = self.settle(paid(self.order, basket_id="AB-OTHER"))
        self.assertEqual(outcome, PaymentOutcome.UNVERIFIED)
        self.assertEqual(self.order.status, Order.Status.PENDING)

    def test_order_that_is_no_longer_pending_is_not_touched(self):
        Order.objects.filter(pk=self.order.pk).update(status=Order.Status.CANCELLED)
        outcome, retrieve = self.settle(paid(self.order))
        self.assertEqual(outcome, PaymentOutcome.UNCHANGED)
        retrieve.assert_not_called()
        self.assertEqual(self.order.status, Order.Status.CANCELLED)

    def test_settling_twice_changes_nothing_the_second_time(self):
        self.settle(declined())
        stale = Order.objects.get(pk=self.order.pk)
        stale.status = Order.Status.PENDING  # bayat kopya: servis DB'den yeniden okur
        with mock.patch("orders.iyzico.retrieve", return_value=declined()):
            outcome = settle_card_payment(stale)
        self.assertEqual(outcome, PaymentOutcome.UNCHANGED)
        self.assertEqual(self.stock(), 5)

    def test_unreachable_iyzico_leaves_order_pending(self):
        with mock.patch("orders.iyzico.retrieve", side_effect=iyzico.IyzicoError("timeout")):
            with self.assertRaises(iyzico.IyzicoError):
                settle_card_payment(self.order)
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, Order.Status.PENDING)


class CardOrderAdminTests(CardOrderMixin, TestCase):
    def test_paid_card_order_shows_method_and_payment_time_in_admin(self):
        with mock.patch("orders.iyzico.retrieve", return_value=paid(self.order)):
            settle_card_payment(self.order)
        self.order.refresh_from_db()
        admin = User.objects.create_superuser("admin", "admin@x.com", "x")
        self.client.force_login(admin)
        resp = self.client.get(reverse("admin:orders_order_changelist"))
        self.assertContains(resp, "Ödeme zamanı")
        self.assertContains(resp, "Kart")
        self.assertContains(resp, "Onaylandı")
        resp = self.client.get(reverse("admin:orders_order_change", args=[self.order.pk]))
        self.assertContains(resp, "39334511")
        self.assertContains(resp, "tok-1")
