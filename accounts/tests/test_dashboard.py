from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

User = get_user_model()
PW = "Str0ngPass!23"


class DashboardTests(TestCase):
    def test_requires_login(self):
        resp = self.client.get(reverse("accounts:dashboard"))
        self.assertEqual(resp.status_code, 302)
        self.assertIn(reverse("accounts:login"), resp.url)

    def test_renders_for_logged_in_user(self):
        User.objects.create_user(
            username="a@b.com", email="a@b.com", password=PW, first_name="Ada"
        )
        self.client.login(username="a@b.com", password=PW)
        resp = self.client.get(reverse("accounts:dashboard"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Ada")
        # logout is a POST form, not a bare link
        self.assertContains(resp, reverse("accounts:logout"))
        self.assertContains(resp, reverse("accounts:password_change"))


class DashboardSummaryTests(TestCase):
    """Hesabım: son siparişler ve varsayılan adres, yalnızca kullanıcının kendisininki."""

    def setUp(self):
        from accounts.models import Address
        from orders.models import Order

        self.user = User.objects.create_user(username="a@b.com", email="a@b.com", password=PW)
        other = User.objects.create_user(username="z@b.com", email="z@b.com", password=PW)
        addr = dict(phone="555", line1="Cadde 1", district="Kadıköy", city="İstanbul")
        self.own = Order.objects.create(
            user=self.user, payment_method=Order.PaymentMethod.HAVALE,
            full_name="Ada L", email="a@b.com", **addr,
        )
        self.foreign = Order.objects.create(
            user=other, payment_method=Order.PaymentMethod.HAVALE,
            full_name="Zed", email="z@b.com", **addr,
        )
        Address.objects.create(user=self.user, title="Evim", full_name="Ada L", **addr)
        Address.objects.create(user=other, title="Ofisi", full_name="Zed", **addr)
        self.client.force_login(self.user)

    def test_shows_own_recent_orders_only(self):
        resp = self.client.get(reverse("accounts:dashboard"))
        self.assertContains(resp, self.own.order_number)
        self.assertContains(resp, reverse("orders:order_detail", args=[self.own.order_number]))
        self.assertNotContains(resp, self.foreign.order_number)

    def test_shows_own_default_address_only(self):
        resp = self.client.get(reverse("accounts:dashboard"))
        self.assertContains(resp, "Evim")
        self.assertNotContains(resp, "Ofisi")

    def test_empty_state_without_orders(self):
        self.own.delete()
        resp = self.client.get(reverse("accounts:dashboard"))
        self.assertContains(resp, "Henüz siparişiniz yok")


class HeaderAuthTests(TestCase):
    def test_anonymous_sees_login_link(self):
        resp = self.client.get(reverse("core:home"))
        self.assertContains(resp, reverse("accounts:login"))

    def test_authenticated_sees_account_link(self):
        User.objects.create_user(username="a@b.com", email="a@b.com", password=PW)
        self.client.login(username="a@b.com", password=PW)
        resp = self.client.get(reverse("core:home"))
        self.assertContains(resp, reverse("accounts:dashboard"))
