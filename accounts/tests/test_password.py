from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase
from django.urls import reverse

User = get_user_model()
PW = "Str0ngPass!23"


class PasswordResetTests(TestCase):
    def setUp(self):
        User.objects.create_user(username="a@b.com", email="a@b.com", password=PW)

    def test_pages_render(self):
        for name in ("password_reset", "password_reset_done", "password_reset_complete"):
            with self.subTest(page=name):
                self.assertEqual(
                    self.client.get(reverse(f"accounts:{name}")).status_code, 200
                )

    def test_request_sends_email(self):
        resp = self.client.post(reverse("accounts:password_reset"), {"email": "a@b.com"})
        self.assertRedirects(resp, reverse("accounts:password_reset_done"))
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("a@b.com", mail.outbox[0].to)

    def test_unknown_email_no_leak(self):
        # Django still redirects to 'done' (no account-existence leak)
        resp = self.client.post(reverse("accounts:password_reset"), {"email": "no@one.com"})
        self.assertRedirects(resp, reverse("accounts:password_reset_done"))
        self.assertEqual(len(mail.outbox), 0)


class PasswordChangeTests(TestCase):
    def setUp(self):
        User.objects.create_user(username="a@b.com", email="a@b.com", password=PW)

    def test_requires_login(self):
        resp = self.client.get(reverse("accounts:password_change"))
        self.assertEqual(resp.status_code, 302)
        self.assertIn(reverse("accounts:login"), resp.url)

    def test_change_password(self):
        self.client.login(username="a@b.com", password=PW)
        resp = self.client.post(
            reverse("accounts:password_change"),
            {"old_password": PW, "new_password1": "NewP@ss!456", "new_password2": "NewP@ss!456"},
        )
        self.assertRedirects(resp, reverse("accounts:password_change_done"))
        self.client.logout()
        self.assertTrue(self.client.login(username="a@b.com", password="NewP@ss!456"))
