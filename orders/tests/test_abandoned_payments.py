"""Yarım kalan kart ödemelerinin tembel temizliği (#39). iyzico istemcisi sahtedir."""
from datetime import timedelta
from unittest import mock

from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from catalog.models import ProductVariant
from orders import iyzico
from orders.models import Order
from orders.services import (
    CLEANUP_BATCH_SIZE,
    CLEANUP_RETRIEVE_TIMEOUT,
    create_order_from_cart,
    release_abandoned_card_orders,
)

from .test_card_payment import CardOrderMixin, declined, paid
from .test_services import make_cart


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
        retrieve.assert_called_once_with(
            "tok-1", conversation_id=self.order.order_number, timeout=CLEANUP_RETRIEVE_TIMEOUT)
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

    def make_stale_orders(self, count):
        """count adet daha 36+ dakikalık kart siparişi; en eskisi listenin başında."""
        address = self.user.addresses.get()
        ProductVariant.objects.filter(pk=self.variant.pk).update(stock=3 + count)
        orders = []
        for i in range(count):
            order = create_order_from_cart(
                user=self.user, cart=make_cart([(self.variant, 1)]), address=address,
                payment_method=Order.PaymentMethod.KART,
            )
            Order.objects.filter(pk=order.pk).update(
                iyzico_token=f"tok-x{i}",
                created_at=timezone.now() - timedelta(minutes=100 - i))
            orders.append(order)
        return orders

    def test_one_pass_settles_only_the_oldest_few_orders(self):
        # Gunicorn'un 30 sn'lik sınırına takılmamak için bir geçişte en fazla
        # CLEANUP_BATCH_SIZE sipariş sorgulanır; kalanlar sonraki geçişe kalır.
        self.assertEqual(CLEANUP_BATCH_SIZE, 3)
        self.age(36)  # en yenisi
        older = self.make_stale_orders(4)
        retrieve = mock.Mock(return_value=declined())
        self.release(retrieve)
        self.assertEqual(retrieve.call_count, 3)
        statuses = [Order.objects.get(pk=o.pk).status for o in older]
        self.assertEqual(statuses, [Order.Status.CANCELLED] * 3 + [Order.Status.PENDING])
        self.assertEqual(self.order.status, Order.Status.PENDING)

        self.release(mock.Mock(return_value=declined()))  # sonraki geçiş kalanları bitirir
        self.assertEqual(self.order.status, Order.Status.CANCELLED)

    def test_pass_stops_at_first_iyzico_failure(self):
        self.age(36)
        self.make_stale_orders(2)
        retrieve = mock.Mock(side_effect=iyzico.IyzicoError("timeout"))
        self.release(retrieve)
        retrieve.assert_called_once()
        self.assertEqual(
            Order.objects.filter(status=Order.Status.PENDING).count(), 3)

    def test_unverifiable_orders_do_not_keep_newer_ones_from_being_released(self):
        # Doğrulanamayan sonuç siparişi PENDING bırakır (admin bakar). En eski üç sipariş
        # böyleyse bile daha yeni yarım sipariş sonraki geçişte sonuçlanmalı (öykü 48).
        self.age(36)  # en yenisi, ödenmemiş
        stuck = self.make_stale_orders(3)
        by_token = {f"tok-x{i}": paid(o, signature_valid=False) for i, o in enumerate(stuck)}
        by_token["tok-1"] = declined()

        def retrieve(token, **kwargs):
            return by_token[token]

        self.release(retrieve)
        self.release(retrieve)
        self.assertEqual(self.order.status, Order.Status.CANCELLED)
        # stok 6'ya çekildi, takılan üç sipariş 3 adet tutuyor, bu siparişin 2 adedi döndü
        self.assertEqual(self.stock(), 5)

    def test_order_that_always_fails_does_not_block_newer_ones(self):
        # Geçiş ilk IyzicoError'da biter; hep hata veren en eski sipariş her geçişi
        # kendinde bitirirse daha yenisine hiç sıra gelmez.
        self.age(36)  # en yenisi, ödenmemiş
        self.make_stale_orders(1)  # tok-x0, hep hata verir

        def retrieve(token, **kwargs):
            if token == "tok-x0":
                raise iyzico.IyzicoError("imza geçersiz")
            return declined()

        self.release(retrieve)
        self.release(retrieve)
        self.assertEqual(self.order.status, Order.Status.CANCELLED)

    def test_cleanup_uses_a_shorter_timeout_than_the_callback(self):
        self.assertLess(sum(CLEANUP_RETRIEVE_TIMEOUT), sum(iyzico.TIMEOUT))
        self.assertLessEqual(sum(CLEANUP_RETRIEVE_TIMEOUT) * CLEANUP_BATCH_SIZE, 30)

    def test_iyzico_unreachable_leaves_order_unchanged(self):
        self.age(36)
        self.release(mock.Mock(side_effect=iyzico.IyzicoError("timeout")))
        self.assertEqual(self.order.status, Order.Status.PENDING)
        self.assertEqual(self.stock(), 3)


@override_settings(BASIC_AUTH_PASSWORD="")
class CleanupTriggerTests(CardOrderMixin, TestCase):
    """Sipariş listesi ve sipariş oluşturma temizliği tetikler."""

    def setUp(self):
        super().setUp()
        Order.objects.filter(pk=self.order.pk).update(
            created_at=timezone.now() - timedelta(minutes=36))
        self.client.force_login(self.user)

    def test_order_list_cancels_abandoned_card_order(self):
        with mock.patch("orders.iyzico.retrieve", return_value=declined()):
            resp = self.client.get(reverse("orders:order_list"))
        self.assertContains(resp, "İptal")
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, Order.Status.CANCELLED)
        self.assertEqual(self.stock(), 5)

    def test_order_list_renders_when_iyzico_unreachable(self):
        with mock.patch("orders.iyzico.retrieve", side_effect=iyzico.IyzicoError("timeout")):
            resp = self.client.get(reverse("orders:order_list"))
        self.assertEqual(resp.status_code, 200)
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, Order.Status.PENDING)

    def test_new_order_can_use_stock_released_by_abandoned_order(self):
        # Sepette 3 adet; bu arada stok 1'e iner. Yarım siparişin rezerve ettiği 2 adet
        # önce serbest kalmazsa yeni sipariş stok yetersizliğinden düşer.
        address = self.user.addresses.get()
        self.client.post(reverse("cart:add"), {"variant_id": self.variant.id, "quantity": 3})
        ProductVariant.objects.filter(pk=self.variant.pk).update(stock=1)
        with mock.patch("orders.iyzico.retrieve", return_value=declined()):
            self.client.post(reverse("orders:checkout"), {
                "address": address.pk, "payment_method": Order.PaymentMethod.HAVALE, "note": "",
            })
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, Order.Status.CANCELLED)
        new_order = Order.objects.exclude(pk=self.order.pk).get()
        self.assertEqual(new_order.items.get().quantity, 3)
        self.assertEqual(self.stock(), 0)

    def test_checkout_page_counts_stock_released_by_abandoned_order(self):
        # Ödeme sayfası (GET) sepeti hesaplamadan önce temizliği çalıştırır; yoksa yarım
        # siparişin tuttuğu stok yetmiyor sayılır ve Alıcı sepete geri gönderilir.
        self.client.post(reverse("cart:add"), {"variant_id": self.variant.id, "quantity": 3})
        ProductVariant.objects.filter(pk=self.variant.pk).update(stock=1)
        with mock.patch("orders.iyzico.retrieve", return_value=declined()):
            resp = self.client.get(reverse("orders:checkout"))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(self.stock(), 3)

    def test_cart_page_counts_stock_released_by_abandoned_order(self):
        # Sepet sayfası da temizliği tetikler (cart.signals.before_pricing): yoksa
        # "Ödemeye geç" kapalı kalır ve Alıcı temizliği tetikleyecek sayfaya ulaşamaz.
        self.client.post(reverse("cart:add"), {"variant_id": self.variant.id, "quantity": 3})
        ProductVariant.objects.filter(pk=self.variant.pk).update(stock=1)
        with mock.patch("orders.iyzico.retrieve", return_value=declined()):
            resp = self.client.get(reverse("cart:detail"))
        self.assertNotContains(resp, "Stokta 1 adet kaldı")
        self.assertContains(resp, f'href="{reverse("orders:checkout")}"')
        self.assertEqual(self.stock(), 3)
