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


class HeaderAuthTests(TestCase):
    def test_anonymous_sees_login_link(self):
        resp = self.client.get(reverse("core:home"))
        self.assertContains(resp, reverse("accounts:login"))

    def test_authenticated_sees_account_link(self):
        User.objects.create_user(username="a@b.com", email="a@b.com", password=PW)
        self.client.login(username="a@b.com", password=PW)
        resp = self.client.get(reverse("core:home"))
        self.assertContains(resp, reverse("accounts:dashboard"))
