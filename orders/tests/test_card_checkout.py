"""Kart ile ödeme: iyzico'ya yönlendirme, callback ve sonuç sayfası (#38).

iyzico istemcisinin arayüzü (initialize, retrieve) sahte yanıtlarla değiştirilir.
"""
from decimal import Decimal
from unittest import mock

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core import mail
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from accounts.models import Address
from catalog.models import Product, ProductVariant, Size
from orders import iyzico
from orders.models import Order

from .test_card_payment import declined, paid

User = get_user_model()
PW = "Str0ngPass!23"
PAGE_URL = "https://sandbox-cpp.iyzipay.com?token=tok-1&lang=tr"


@override_settings(SHIPPING_FLAT_FEE=49.90, FREE_SHIPPING_THRESHOLD=750.00, BASIC_AUTH_PASSWORD="")
class CardCheckoutTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="a@b.com", email="a@b.com", password=PW)
        product = Product.objects.create(title="Siyah Tayt", base_price=Decimal("200.00"))
        self.variant = ProductVariant.objects.create(
            product=product, size=Size.objects.create(name="S"), stock=5, price=Decimal("200.00"))
        self.address = Address.objects.create(
            user=self.user, title="Ev", full_name="Ada L", phone="555",
            line1="Cadde 1", district="Kadıköy", city="İstanbul", is_default=True,
        )
        self.client.force_login(self.user)
        self.client.post(reverse("cart:add"), {"variant_id": self.variant.id, "quantity": 2})

    def stock(self):
        self.variant.refresh_from_db()
        return self.variant.stock

    def pay_with_card(self, initialize=None):
        initialize = initialize or mock.Mock(
            return_value=iyzico.CheckoutSession(token="tok-1", payment_page_url=PAGE_URL))
        with mock.patch("orders.iyzico.initialize", initialize):
            resp = self.client.post(reverse("orders:checkout"), {
                "address": self.address.pk, "payment_method": Order.PaymentMethod.KART, "note": "",
            })
        return resp, initialize

    def callback(self, result, client=None):
        client = client or Client(enforce_csrf_checks=True)  # iyzico'dan gelen çapraz-site POST
        with mock.patch("orders.iyzico.retrieve", return_value=result) as retrieve:
            resp = client.post(settings.IYZICO_CALLBACK_PATH, {"token": "tok-1"})
        return resp, retrieve

    def cart_page(self):
        return self.client.get(reverse("cart:detail"))

    # --- ödeme sayfası ---

    def test_checkout_offers_card(self):
        resp = self.client.get(reverse("orders:checkout"))
        self.assertContains(resp, 'value="kart"')
        self.assertContains(resp, "iyzico")

    def test_card_creates_pending_order_and_redirects_to_iyzico(self):
        resp, initialize = self.pay_with_card()
        order = Order.objects.get()
        self.assertRedirects(resp, PAGE_URL, fetch_redirect_response=False)
        self.assertEqual(order.status, Order.Status.PENDING)
        self.assertEqual(order.payment_method, Order.PaymentMethod.KART)
        self.assertEqual(order.iyzico_token, "tok-1")
        self.assertEqual(self.stock(), 3)  # rezerve
        self.assertEqual(initialize.call_args.kwargs["callback_url"],
                         "http://testserver" + settings.IYZICO_CALLBACK_PATH)
        self.assertContains(self.cart_page(), "Siyah Tayt")  # ödeme bitmeden sepet durur
        self.assertEqual(len(mail.outbox), 0)

    def test_iyzico_unreachable_cancels_order_and_keeps_cart(self):
        resp, _ = self.pay_with_card(mock.Mock(side_effect=iyzico.IyzicoError("timeout")))
        self.assertRedirects(resp, reverse("orders:checkout"), fetch_redirect_response=False)
        self.assertEqual(Order.objects.get().status, Order.Status.CANCELLED)
        self.assertEqual(self.stock(), 5)
        resp = self.client.get(reverse("orders:checkout"))
        self.assertContains(resp, "Kart ödemesi şu anda başlatılamadı")
        self.assertContains(self.cart_page(), "Siyah Tayt")

    # --- callback ---

    def test_callback_route_is_the_basic_auth_exempt_path(self):
        self.assertEqual(reverse("orders:iyzico_callback"), settings.IYZICO_CALLBACK_PATH)

    def test_successful_payment_confirms_and_result_page_empties_cart(self):
        self.pay_with_card()
        order = Order.objects.get()
        resp, retrieve = self.callback(paid(order))
        confirmation = reverse("orders:confirmation", args=[order.order_number])
        self.assertEqual(resp.status_code, 303)
        self.assertEqual(resp["Location"], confirmation)
        retrieve.assert_called_once_with(
            "tok-1", conversation_id=order.order_number, timeout=iyzico.TIMEOUT)
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.CONFIRMED)
        self.assertIsNotNone(order.paid_at)
        self.assertEqual(len(mail.outbox), 1)
        resp = self.client.get(confirmation)
        self.assertContains(resp, "Siparişiniz alındı")
        self.assertContains(self.cart_page(), "Sepetiniz boş")

    def test_failed_payment_cancels_returns_stock_and_keeps_cart(self):
        self.pay_with_card()
        order = Order.objects.get()
        resp, _ = self.callback(declined())
        self.assertEqual(resp.status_code, 303)
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.CANCELLED)
        self.assertEqual(self.stock(), 5)
        resp = self.client.get(resp["Location"])
        self.assertContains(resp, "Ödeme tamamlanmadı")
        self.assertContains(self.cart_page(), "Siyah Tayt")

    def test_fraud_review_keeps_order_pending(self):
        self.pay_with_card()
        order = Order.objects.get()
        resp, _ = self.callback(paid(order, fraud_status=0))
        self.assertEqual(resp.status_code, 303)
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.PENDING)
        self.assertEqual(self.stock(), 3)
        resp = self.client.get(resp["Location"])
        self.assertContains(resp, "Ödemeniz kontrol ediliyor")
        self.assertContains(resp, "sepetiniz korunuyor")
        self.assertContains(self.cart_page(), "Siyah Tayt")  # sonuç belli değil: sepet durur

    def test_invalid_signature_does_not_confirm(self):
        self.pay_with_card()
        order = Order.objects.get()
        resp, _ = self.callback(paid(order, signature_valid=False))
        self.assertEqual(resp.status_code, 303)
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.PENDING)
        self.assertIsNone(order.paid_at)
        self.client.get(resp["Location"])
        self.assertContains(self.cart_page(), "Siyah Tayt")

    def test_second_callback_changes_nothing(self):
        self.pay_with_card()
        order = Order.objects.get()
        self.callback(declined())
        resp, retrieve = self.callback(paid(order))
        self.assertEqual(resp.status_code, 303)
        retrieve.assert_not_called()
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.CANCELLED)
        self.assertEqual(self.stock(), 5)

    def test_iyzico_unreachable_in_callback_leaves_order_pending(self):
        self.pay_with_card()
        client = Client(enforce_csrf_checks=True)
        with mock.patch("orders.iyzico.retrieve", side_effect=iyzico.IyzicoError("timeout")):
            resp = client.post(settings.IYZICO_CALLBACK_PATH, {"token": "tok-1"})
        self.assertEqual(resp.status_code, 303)
        self.assertEqual(Order.objects.get().status, Order.Status.PENDING)
        resp = self.client.get(resp["Location"])
        self.assertContains(resp, "Ödemeniz kontrol ediliyor")
        self.assertContains(self.cart_page(), "Siyah Tayt")

    def test_cart_is_cleared_once_pending_card_order_is_later_confirmed(self):
        # Sonuç sayfası önce PENDING gördü (sepet durdu); ödeme sonra onaylanınca
        # sonuç sayfasını yeniden açmak sepeti boşaltır.
        self.pay_with_card()
        order = Order.objects.get()
        self.callback(paid(order, fraud_status=0))
        confirmation = reverse("orders:confirmation", args=[order.order_number])
        self.client.get(confirmation)
        self.assertContains(self.cart_page(), "Siyah Tayt")
        Order.objects.filter(pk=order.pk).update(status=Order.Status.CONFIRMED)
        self.client.get(confirmation)
        self.assertContains(self.cart_page(), "Sepetiniz boş")

    def test_unknown_token_redirects_to_cart(self):
        resp, retrieve = self.callback(declined())
        self.assertEqual(resp.status_code, 303)
        self.assertEqual(resp["Location"], reverse("cart:detail"))
        retrieve.assert_not_called()

    def test_callback_passes_basic_auth_gate(self):
        self.pay_with_card()
        order = Order.objects.get()
        with self.settings(BASIC_AUTH_PASSWORD="gizli"):
            resp, _ = self.callback(paid(order))
        self.assertEqual(resp.status_code, 303)
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.CONFIRMED)
