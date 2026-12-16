"""Para iadesi: status.refund (Kart'ta orders/refunds.py üzerinden iyzico). iyzico sahtedir.

Spec: docs/superpowers/specs/2026-12-16-para-iadesi.md. Siparişler test_status'taki gibi
5 + 3 stoklu iki varyanttan 2 + 1 adet (stok 3, 2); iadeden sonra stok (5, 3).
"""
from datetime import datetime
from datetime import timezone as dt_tz
from decimal import Decimal
from unittest import mock

from django.contrib.auth import get_user_model
from django.db import DatabaseError
from django.test import TestCase, override_settings
from django.urls import reverse

from catalog.models import ProductVariant
from orders import iyzico, status
from orders.models import CardTransaction, Order
from orders.refunds import RefundFailed
from orders.services import settle_card_payment

from .test_admin_status import AdminStatusTests
from .test_card_payment import CardOrderMixin, paid
from .test_status import CANCELLED, CONFIRMED, PENDING, OrderStatusTestCase

User = get_user_model()

PAYMENT_ID = "39334511"


def rejected(code="10223"):
    return iyzico.IyzicoRejected("Gün sonu yapılmalı", code=code)


class RefundTestCase(OrderStatusTestCase):
    def paid_kart(self, *, transactions=True, confirmed=True):
        """Ödenmiş Kart siparişi, toplam 649.90: ürünler 600.00 + kargo 49.90."""
        order = self.kart(payment_id=PAYMENT_ID)
        Order.objects.filter(pk=order.pk).update(total=Decimal("649.90"), iyzico_token="tok-1")
        order.refresh_from_db()
        if transactions:
            CardTransaction.objects.create(order=order, item_id="I1", transaction_id="41000001",
                                           paid_price=Decimal("600.00"))
            CardTransaction.objects.create(order=order, item_id="KARGO", transaction_id="41000002",
                                           paid_price=Decimal("49.90"))
        if confirmed:
            status.confirm_payment(order)
        return order

    def refund(self, order, *, cancel=None, refund=None, retrieve=None):
        """status.refund'u sahte iyzico ile çalıştırır; (sonuç ya da hata, mock'lar) döner."""
        with mock.patch("orders.iyzico.cancel_payment", **(cancel or {"return_value": "c-ref"})) as c, \
                mock.patch("orders.iyzico.refund_transaction",
                           **(refund or {"side_effect": ["r-ref-1", "r-ref-2"]})) as r, \
                mock.patch("orders.iyzico.retrieve", **(retrieve or {})) as q:
            try:
                outcome = status.refund(order)
            except RefundFailed as exc:
                outcome = exc
        return outcome, c, r, q

    def transactions(self, order):
        return list(CardTransaction.objects.filter(order=order).order_by("pk")
                    .values_list("transaction_id", "refund_reference"))


class HavaleRefundTests(RefundTestCase):
    def test_paid_havale_is_cancelled_with_stock_and_refund_recorded(self):
        order = self.havale()
        status.confirm_payment(order)
        outcome, cancel, refund, _ = self.refund(order)
        self.assertIs(outcome, True)
        saved = self.saved(order)
        self.assertEqual(saved.status, CANCELLED)
        self.assertIsNotNone(saved.refunded_at)
        self.assertEqual(order.refunded_at, saved.refunded_at)
        self.assertEqual(self.stocks(), (5, 3))
        cancel.assert_not_called()
        refund.assert_not_called()


class KartRefundTests(RefundTestCase):
    def test_same_day_cancel_refunds_whole_payment_in_one_call(self):
        order = self.paid_kart()
        outcome, cancel, refund, _ = self.refund(order)
        self.assertIs(outcome, True)
        cancel.assert_called_once_with(PAYMENT_ID, conversation_id=order.order_number)
        refund.assert_not_called()
        saved = self.saved(order)
        self.assertEqual(saved.status, CANCELLED)
        self.assertIsNotNone(saved.refunded_at)
        self.assertEqual(saved.iyzico_cancel_reference, "c-ref")
        self.assertEqual(self.stocks(), (5, 3))
        self.assertEqual(self.transactions(order), [("41000001", "c-ref"), ("41000002", "c-ref")])

    def test_after_end_of_day_each_item_is_refunded(self):
        order = self.paid_kart()
        outcome, _, refund, _ = self.refund(order, cancel={"side_effect": rejected()})
        self.assertIs(outcome, True)
        self.assertEqual(refund.call_args_list, [
            mock.call("41000001", Decimal("600.00"), conversation_id=order.order_number),
            mock.call("41000002", Decimal("49.90"), conversation_id=order.order_number),
        ])
        self.assertEqual(self.saved(order).status, CANCELLED)
        self.assertEqual(self.saved(order).iyzico_cancel_reference, "")
        self.assertEqual(self.transactions(order), [("41000001", "r-ref-1"), ("41000002", "r-ref-2")])

    def test_failed_item_refund_keeps_order_and_progress_then_resumes(self):
        order = self.paid_kart()
        outcome, _, _, _ = self.refund(order, cancel={"side_effect": rejected()}, refund={
            "side_effect": ["r-ref-1", iyzico.IyzicoRejected("Banka reddetti", code="10237")]})
        self.assertIsInstance(outcome, RefundFailed)
        self.assertIn("10237", str(outcome))
        saved = self.saved(order)
        self.assertEqual(saved.status, CONFIRMED)
        self.assertIsNone(saved.refunded_at)
        self.assertEqual(self.stocks(), (3, 2))
        self.assertEqual(self.transactions(order), [("41000001", "r-ref-1"), ("41000002", "")])

        # Yeniden deneme: iptal denenmez, yalnızca kalan kalem iade edilir.
        outcome, cancel, refund, _ = self.refund(order, refund={"return_value": "r-ref-2"})
        self.assertIs(outcome, True)
        cancel.assert_not_called()
        refund.assert_called_once_with(
            "41000002", Decimal("49.90"), conversation_id=order.order_number)
        self.assertEqual(self.saved(order).status, CANCELLED)
        self.assertEqual(self.stocks(), (5, 3))

    def test_payment_already_cancelled_at_iyzico_completes_the_refund(self):
        # Örn. önceki iptal zaman aşımına uğradı ama iyzico'da gerçekleşti.
        order = self.paid_kart()
        outcome, _, refund, _ = self.refund(
            order, cancel={"side_effect": rejected(code="5088")})
        self.assertIs(outcome, True)
        refund.assert_not_called()
        self.assertEqual(self.saved(order).status, CANCELLED)
        self.assertEqual(self.stocks(), (5, 3))
        self.assertFalse(CardTransaction.objects.filter(order=order, refunded_at=None).exists())
        # iyzico 5088'de referans vermez: kayıtta bunun izi kalır.
        self.assertEqual(self.saved(order).iyzico_cancel_reference, "5088 (önceden iptal edilmiş)")
        self.assertEqual(self.transactions(order), [
            ("41000001", "5088 (önceden iptal edilmiş)"),
            ("41000002", "5088 (önceden iptal edilmiş)"),
        ])

    def test_item_refund_answered_already_cancelled_completes_the_refund(self):
        order = self.paid_kart()
        outcome, _, refund, _ = self.refund(order, cancel={"side_effect": rejected(code="8514")},
                                            refund={"side_effect": rejected(code="5088")})
        self.assertIs(outcome, True)
        self.assertEqual(refund.call_count, 1)
        self.assertEqual(self.saved(order).status, CANCELLED)
        self.assertEqual(self.saved(order).iyzico_cancel_reference, "5088 (önceden iptal edilmiş)")

    def test_unknown_item_refund_outcome_tells_admin_to_check_the_panel(self):
        order = self.paid_kart()
        outcome, _, _, _ = self.refund(order, cancel={"side_effect": rejected()}, refund={
            "side_effect": ["r-ref-1", iyzico.IyzicoError("iyzico'ya ulaşılamadı: ReadTimeout")]})
        self.assertIsInstance(outcome, RefundFailed)
        self.assertEqual(str(outcome), (
            "KARGO kalemi için iyzico'dan iade sonucu alınamadı (iyzico'ya ulaşılamadı: "
            "ReadTimeout). Tekrar denemeden önce iyzico panelinden ödemenin durumuna bakın."))
        self.assertEqual(self.saved(order).status, CONFIRMED)
        self.assertEqual(self.transactions(order), [("41000001", "r-ref-1"), ("41000002", "")])

    def test_unknown_cancel_outcome_changes_nothing_and_does_not_refund(self):
        order = self.paid_kart()
        outcome, _, refund, _ = self.refund(
            order, cancel={"side_effect": iyzico.IyzicoError("timeout")})
        self.assertIsInstance(outcome, RefundFailed)
        refund.assert_not_called()
        self.assertEqual(self.saved(order).status, CONFIRMED)
        self.assertEqual(self.stocks(), (3, 2))
        self.assertEqual(self.transactions(order), [("41000001", ""), ("41000002", "")])

    def test_unexpected_error_keeps_record_of_money_already_returned(self):
        # Beklenmedik hata (RefundFailed değil): iade edilen kalemin kaydı geri alınmaz,
        # yoksa yeniden deneme aynı kalemi ikinci kez iade etmeye çalışır.
        order = self.paid_kart()
        with self.assertRaises(RuntimeError):
            self.refund(order, cancel={"side_effect": rejected()},
                        refund={"side_effect": ["r-ref-1", RuntimeError("beklenmedik")]})
        self.assertEqual(self.saved(order).status, CONFIRMED)
        self.assertEqual(self.stocks(), (3, 2))
        self.assertEqual(self.transactions(order), [("41000001", "r-ref-1"), ("41000002", "")])

    def test_failed_save_after_cancel_keeps_reference_and_retry_completes(self):
        order = self.paid_kart()
        with mock.patch.object(Order, "save", side_effect=DatabaseError("bağlantı koptu")), \
                self.assertRaises(DatabaseError):
            self.refund(order)
        self.assertEqual(self.saved(order).status, CONFIRMED)
        self.assertEqual(self.stocks(), (3, 2))
        self.assertEqual(self.saved(order).iyzico_cancel_reference, "c-ref")

        outcome, cancel, refund, _ = self.refund(order)
        self.assertIs(outcome, True)
        cancel.assert_not_called()
        refund.assert_not_called()
        self.assertEqual(self.saved(order).status, CANCELLED)
        self.assertEqual(self.saved(order).iyzico_cancel_reference, "c-ref")
        self.assertEqual(self.stocks(), (5, 3))

    def test_order_paid_before_transactions_were_stored_fetches_them(self):
        order = self.paid_kart(transactions=False)
        result = paid(order, payment_id=PAYMENT_ID, item_transactions=(
            iyzico.ItemTransaction("I1", "41000001", Decimal("600.00")),
            iyzico.ItemTransaction("KARGO", "41000002", Decimal("49.90")),
        ))
        outcome, _, refund, retrieve = self.refund(
            order, cancel={"side_effect": rejected()}, retrieve={"return_value": result})
        self.assertIs(outcome, True)
        retrieve.assert_called_once_with("tok-1", conversation_id=order.order_number)
        self.assertEqual(refund.call_count, 2)
        self.assertEqual(self.transactions(order), [("41000001", "r-ref-1"), ("41000002", "r-ref-2")])

    def test_transactions_not_matching_the_total_are_not_refunded(self):
        order = self.paid_kart()
        CardTransaction.objects.filter(transaction_id="41000002").delete()
        outcome, _, refund, _ = self.refund(order, cancel={"side_effect": rejected()})
        self.assertIsInstance(outcome, RefundFailed)
        refund.assert_not_called()
        self.assertEqual(self.saved(order).status, CONFIRMED)

    def test_order_in_fraud_review_can_be_refunded(self):
        order = self.paid_kart(confirmed=False)
        self.assertEqual(order.status, PENDING)
        outcome, cancel, _, _ = self.refund(order)
        self.assertIs(outcome, True)
        cancel.assert_called_once()
        self.assertEqual(self.saved(order).status, CANCELLED)
        self.assertEqual(self.stocks(), (5, 3))


class RefundNotAllowedTests(RefundTestCase):
    def test_orders_without_money_taken_or_already_shipped_are_not_refunded(self):
        ProductVariant.objects.update(stock=20)  # dört sipariş için
        unpaid_havale = self.havale()
        unpaid_kart = self.kart()
        kapida = self.kapida()
        shipped = self.paid_kart()
        status.ship(shipped)
        for order in (unpaid_havale, unpaid_kart, kapida, shipped):
            outcome, cancel, refund, _ = self.refund(order)
            self.assertIs(outcome, False, order.payment_method)
            cancel.assert_not_called()
            refund.assert_not_called()
            self.assertIsNone(self.saved(order).refunded_at)

    def test_refunded_order_is_not_refunded_twice(self):
        order = self.paid_kart()
        self.refund(order)
        outcome, cancel, _, _ = self.refund(order)
        self.assertIs(outcome, False)
        cancel.assert_not_called()

    def test_paid_order_still_cannot_be_cancelled_without_refund(self):
        order = self.paid_kart()
        self.assertFalse(status.cancel(order))
        self.assertEqual(self.saved(order).status, CONFIRMED)


class PaymentStoresTransactionsTests(CardOrderMixin, TestCase):
    def test_confirmed_card_payment_stores_item_transactions(self):
        result = paid(self.order, item_transactions=(
            iyzico.ItemTransaction("I1", "41000001", Decimal("400.00")),
            iyzico.ItemTransaction("KARGO", "41000002", Decimal("49.90")),
        ))
        with mock.patch("orders.iyzico.retrieve", return_value=result):
            settle_card_payment(self.order)
        self.assertEqual(
            list(self.order.card_transactions.order_by("pk")
                 .values_list("item_id", "transaction_id", "paid_price")),
            [("I1", "41000001", Decimal("400.00")), ("KARGO", "41000002", Decimal("49.90"))])


@override_settings(BASIC_AUTH_PASSWORD="")
class AdminRefundTests(CardOrderMixin, TestCase):
    """CardOrderMixin'in siparişi burada ödenmiş (Onaylandı) hale getirilir."""

    press = AdminStatusTests.press

    def setUp(self):
        super().setUp()
        Order.objects.filter(pk=self.order.pk).update(iyzico_payment_id=PAYMENT_ID)
        self.order.refresh_from_db()
        status.confirm_payment(self.order)
        self.client.force_login(User.objects.create_superuser("admin", "admin@x.com", "x"))
        self.change_url = reverse("admin:orders_order_change", args=[self.order.pk])

    def messages(self, resp):
        return [str(m) for m in resp.context["messages"]]

    def test_paid_order_offers_refund_instead_of_cancel(self):
        resp = self.client.get(self.change_url)
        self.assertEqual([a.name for a in resp.context["status_actions"]], ["ship", "refund"])
        self.assertContains(resp, "İptal et ve parayı iade et")

    def test_button_refunds_and_reports(self):
        with mock.patch("orders.iyzico.cancel_payment", return_value="c-ref"):
            resp = self.press("refund")
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, CANCELLED)
        self.assertIn(f"{self.order}: İptal et ve parayı iade et.", self.messages(resp))

    def test_iyzico_failure_is_shown_and_order_kept(self):
        with mock.patch("orders.iyzico.cancel_payment",
                        side_effect=iyzico.IyzicoError("timeout")):
            resp = self.press("refund")
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, CONFIRMED)
        self.assertTrue(any("iyzico'dan iptal sonucu alınamadı" in m for m in self.messages(resp)))

    def test_bulk_action_reports_failures_per_order(self):
        with mock.patch("orders.iyzico.cancel_payment",
                        side_effect=iyzico.IyzicoError("timeout")):
            resp = self.client.post(reverse("admin:orders_order_changelist"), {
                "action": "status_refund", "_selected_action": [self.order.pk],
            }, follow=True)
        self.assertTrue(any(m.startswith(f"{self.order}: iyzico'dan iptal sonucu alınamadı")
                            for m in self.messages(resp)))
        self.assertIn("İptal et ve parayı iade et: 1 sipariş yapılamadı, nedeni yukarıda.",
                      self.messages(resp))


@override_settings(BASIC_AUTH_PASSWORD="")
class ShopperSeesRefundTests(RefundTestCase):
    def test_order_detail_and_list_say_the_money_was_returned(self):
        order = self.havale()
        status.confirm_payment(order)
        Order.objects.filter(pk=order.pk).update(paid_at=datetime(2026, 12, 14, 10, tzinfo=dt_tz.utc))
        order.refresh_from_db()
        with mock.patch("orders.status.timezone.now",
                        return_value=datetime(2026, 12, 15, 10, tzinfo=dt_tz.utc)):
            status.refund(order)
        self.client.force_login(self.user)
        detail = self.client.get(order.get_absolute_url())
        self.assertContains(detail, "İptal edildi · Ücret iade edildi (15 Aralık 2026)")
        listing = self.client.get(reverse("orders:order_list"))
        self.assertContains(listing, "Ücret iade edildi (15 Aralık 2026)")
