from django.contrib.auth import authenticate, get_user_model
from django.test import TestCase
from django.urls import reverse

User = get_user_model()
PW = "Str0ngPass!23"


class EmailBackendTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="a@b.com", email="a@b.com", password=PW
        )

    def test_authenticate_by_email(self):
        self.assertEqual(authenticate(username="a@b.com", password=PW), self.user)

    def test_authenticate_email_case_insensitive(self):
        self.assertEqual(authenticate(username="A@B.COM", password=PW), self.user)

    def test_wrong_password_returns_none(self):
        self.assertIsNone(authenticate(username="a@b.com", password="nope"))

    def test_unknown_email_returns_none(self):
        self.assertIsNone(authenticate(username="x@y.com", password=PW))


class RegistrationTests(TestCase):
    def _post(self, **over):
        data = {
            "first_name": "Ada",
            "last_name": "Lovelace",
            "email": "ada@example.com",
            "password1": PW,
            "password2": PW,
        }
        data.update(over)
        return self.client.post(reverse("accounts:register"), data)

    def test_get_renders_form(self):
        resp = self.client.get(reverse("accounts:register"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "E-posta")

    def test_valid_registration_creates_user_and_logs_in(self):
        resp = self._post()
        self.assertRedirects(resp, reverse("accounts:dashboard"))
        user = User.objects.get(email="ada@example.com")
        self.assertEqual(user.username, "ada@example.com")
        self.assertEqual(user.first_name, "Ada")
        self.assertIn("_auth_user_id", self.client.session)

    def test_registration_honours_next(self):
        # Misafir ödemeye geçerken üye olursa ödemeye geri döner.
        resp = self.client.post(
            reverse("accounts:register") + "?next=/sepet/odeme/",
            {"first_name": "Ada", "last_name": "L", "email": "ada@example.com",
             "password1": PW, "password2": PW},
        )
        self.assertRedirects(resp, "/sepet/odeme/", fetch_redirect_response=False)

    def test_registration_ignores_offsite_next(self):
        resp = self.client.post(
            reverse("accounts:register") + "?next=https://evil.example/",
            {"first_name": "Ada", "last_name": "L", "email": "ada@example.com",
             "password1": PW, "password2": PW},
        )
        self.assertRedirects(resp, reverse("accounts:dashboard"))

    def test_password_mismatch_rejected(self):
        resp = self._post(password2="Different!99")
        self.assertContains(resp, "eşleşmiyor")
        self.assertFalse(User.objects.filter(email="ada@example.com").exists())

    def test_duplicate_email_rejected(self):
        User.objects.create_user(username="ada@example.com", email="ada@example.com", password=PW)
        resp = self._post()
        self.assertContains(resp, "zaten")
        self.assertEqual(User.objects.filter(email="ada@example.com").count(), 1)

    def test_weak_password_rejected(self):
        resp = self._post(password1="12345", password2="12345")
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(User.objects.filter(email="ada@example.com").exists())


class LoginLogoutTests(TestCase):
    def setUp(self):
        User.objects.create_user(username="a@b.com", email="a@b.com", password=PW)

    def test_login_page_renders(self):
        resp = self.client.get(reverse("accounts:login"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "E-posta")

    def test_login_page_has_no_forgot_password_link(self):
        resp = self.client.get(reverse("accounts:login"))
        self.assertNotContains(resp, reverse("accounts:password_reset"))
        self.assertNotContains(resp, "unuttum")

    def test_login_page_register_link_keeps_next(self):
        resp = self.client.get(reverse("accounts:login") + "?next=/sepet/odeme/")
        self.assertContains(resp, reverse("accounts:register") + "?next=/sepet/odeme/")

    def test_login_with_email_redirects_dashboard(self):
        resp = self.client.post(
            reverse("accounts:login"), {"username": "a@b.com", "password": PW}
        )
        self.assertRedirects(resp, reverse("accounts:dashboard"))

    def test_login_honours_next(self):
        resp = self.client.post(
            reverse("accounts:login") + "?next=/sepet/",
            {"username": "a@b.com", "password": PW},
        )
        self.assertRedirects(resp, "/sepet/")

    def test_wrong_password_shows_error(self):
        resp = self.client.post(
            reverse("accounts:login"), {"username": "a@b.com", "password": "nope"}
        )
        self.assertEqual(resp.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_logout_post_redirects_home_and_clears_session(self):
        self.client.login(username="a@b.com", password=PW)
        resp = self.client.post(reverse("accounts:logout"))
        self.assertRedirects(resp, reverse("core:home"))
        self.assertNotIn("_auth_user_id", self.client.session)
