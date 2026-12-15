from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from orders.models import Order

User = get_user_model()
PW = "Str0ngPass!23"


class OrderViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="a@b.com", email="a@b.com", password=PW
        )
        self.other = User.objects.create_user(
            username="z@b.com", email="z@b.com", password=PW
        )
        self.order = Order.objects.create(
            user=self.user, payment_method=Order.PaymentMethod.HAVALE,
            subtotal=Decimal("200.00"), shipping_cost=Decimal("49.90"),
            total=Decimal("249.90"), full_name="Ada L", phone="555",
            email="a@b.com", line1="Cadde 1", district="Kadıköy", city="İstanbul",
        )

    def test_confirmation_requires_login(self):
        url = reverse("orders:confirmation", args=[self.order.order_number])
        resp = self.client.get(url)
        self.assertRedirects(resp, f"/hesap/giris/?next={url}")

    def test_confirmation_shows_bank_info_for_havale(self):
        self.client.force_login(self.user)
        resp = self.client.get(reverse("orders:confirmation", args=[self.order.order_number]))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, self.order.order_number)
        self.assertContains(resp, "IBAN")

    def test_confirmation_hides_bank_info_for_kapida(self):
        Order.objects.filter(pk=self.order.pk).update(
            payment_method=Order.PaymentMethod.KAPIDA, status=Order.Status.CONFIRMED)
        self.client.force_login(self.user)
        resp = self.client.get(reverse("orders:confirmation", args=[self.order.order_number]))
        self.assertNotContains(resp, "IBAN")

    def test_confirmation_404_for_other_user(self):
        self.client.force_login(self.other)
        resp = self.client.get(reverse("orders:confirmation", args=[self.order.order_number]))
        self.assertEqual(resp.status_code, 404)

    def test_order_list_shows_only_own_orders(self):
        other_order = Order.objects.create(
            user=self.other, payment_method=Order.PaymentMethod.KAPIDA,
            full_name="Z", phone="1", email="z@b.com",
            line1="x", district="d", city="c",
        )
        self.client.force_login(self.user)
        resp = self.client.get(reverse("orders:order_list"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, self.order.order_number)
        self.assertNotContains(resp, other_order.order_number)

    def test_order_list_requires_login(self):
        resp = self.client.get(reverse("orders:order_list"))
        self.assertRedirects(resp, f"/hesap/giris/?next={reverse('orders:order_list')}")

    def test_order_detail_own(self):
        self.client.force_login(self.user)
        resp = self.client.get(reverse("orders:order_detail", args=[self.order.order_number]))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, self.order.order_number)

    def test_order_detail_shows_delivery_address(self):
        self.client.force_login(self.user)
        resp = self.client.get(reverse("orders:order_detail", args=[self.order.order_number]))
        self.assertContains(resp, "Teslimat adresi")
        self.assertContains(resp, "Cadde 1")
        self.assertContains(resp, "Kadıköy")

    def test_order_detail_404_for_other_user(self):
        self.client.force_login(self.other)
        resp = self.client.get(reverse("orders:order_detail", args=[self.order.order_number]))
        self.assertEqual(resp.status_code, 404)
