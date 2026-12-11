"""Yarım kalan kart ödemelerinin tembel temizliği (#39). iyzico istemcisi sahtedir."""
from datetime import timedelta
from unittest import mock

from django.test import TestCase
from django.utils import timezone

from orders import iyzico
from orders.models import Order
from orders.services import release_abandoned_card_orders

from .test_card_payment import CardOrderMixin, declined, paid


class ReleaseAbandonedCardOrdersTests(CardOrderMixin, TestCase):
    def age(self, minutes):
        Order.objects.filter(pk=self.order.pk).update(
            created_at=timezone.now() - timedelta(minutes=minutes))

    def release(self, retrieve):
        with mock.patch("orders.iyzico.retrieve", retrieve):
            release_abandoned_card_orders()
        self.order.refresh_from_db()

    def test_unpaid_old_card_order_is_cancelled_and_stock_returned(self):
        self.age(36)
        retrieve = mock.Mock(return_value=declined())
        self.release(retrieve)
        retrieve.assert_called_once_with("tok-1", conversation_id=self.order.order_number)
        self.assertEqual(self.order.status, Order.Status.CANCELLED)
        self.assertEqual(self.stock(), 5)

    def test_paid_old_card_order_is_confirmed(self):
        self.age(36)
        self.release(mock.Mock(return_value=paid(self.order)))
        self.assertEqual(self.order.status, Order.Status.CONFIRMED)
        self.assertEqual(self.stock(), 3)

    def test_recent_card_order_is_not_checked(self):
        self.age(34)
        retrieve = mock.Mock(return_value=declined())
        self.release(retrieve)
        retrieve.assert_not_called()
        self.assertEqual(self.order.status, Order.Status.PENDING)

    def test_old_pending_non_card_order_is_not_touched(self):
        Order.objects.filter(pk=self.order.pk).update(
            payment_method=Order.PaymentMethod.HAVALE, iyzico_token="")
        self.age(60 * 24)
        retrieve = mock.Mock(return_value=declined())
        self.release(retrieve)
        retrieve.assert_not_called()
        self.assertEqual(self.order.status, Order.Status.PENDING)
        self.assertEqual(self.stock(), 3)

    def test_order_awaiting_fraud_review_is_not_rechecked(self):
        Order.objects.filter(pk=self.order.pk).update(iyzico_payment_id="39334511")
        self.age(36)
        retrieve = mock.Mock(return_value=declined())
        self.release(retrieve)
        retrieve.assert_not_called()
        self.assertEqual(self.order.status, Order.Status.PENDING)

    def test_iyzico_unreachable_leaves_order_unchanged(self):
        self.age(36)
        self.release(mock.Mock(side_effect=iyzico.IyzicoError("timeout")))
        self.assertEqual(self.order.status, Order.Status.PENDING)
        self.assertEqual(self.stock(), 3)
