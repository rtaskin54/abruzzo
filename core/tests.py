from django.test import TestCase
from django.urls import reverse

from core.models import ContactMessage, Subscriber


class InfoPageTests(TestCase):
    def test_info_pages_render(self):
        for name in ("core:about", "core:contact", "core:returns", "core:shipping", "core:faq"):
            with self.subTest(page=name):
                self.assertEqual(self.client.get(reverse(name)).status_code, 200)


class NewsletterTests(TestCase):
    def test_valid_subscription_creates_subscriber(self):
        resp = self.client.post(reverse("core:newsletter"), {"email": "a@b.com"})
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Teşekkürler")
        self.assertTrue(Subscriber.objects.filter(email="a@b.com").exists())

    def test_email_normalised_lowercase(self):
        self.client.post(reverse("core:newsletter"), {"email": "  A@B.COM "})
        self.assertTrue(Subscriber.objects.filter(email="a@b.com").exists())

    def test_invalid_email_rejected(self):
        resp = self.client.post(reverse("core:newsletter"), {"email": "gecersiz"})
        self.assertContains(resp, "Geçerli")
        self.assertEqual(Subscriber.objects.count(), 0)

    def test_duplicate_subscription_is_idempotent(self):
        self.client.post(reverse("core:newsletter"), {"email": "a@b.com"})
        self.client.post(reverse("core:newsletter"), {"email": "a@b.com"})
        self.assertEqual(Subscriber.objects.filter(email="a@b.com").count(), 1)

    def test_get_not_allowed(self):
        self.assertEqual(self.client.get(reverse("core:newsletter")).status_code, 405)


class ContactFormTests(TestCase):
    def test_valid_message_saved(self):
        resp = self.client.post(
            reverse("core:contact"),
            {"name": "Ada", "email": "ada@example.com", "message": "Merhaba"},
        )
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "alındı")
        msg = ContactMessage.objects.get()
        self.assertEqual(msg.name, "Ada")
        self.assertFalse(msg.is_read)

    def test_missing_fields_show_errors_and_save_nothing(self):
        resp = self.client.post(
            reverse("core:contact"),
            {"name": "", "email": "bozuk", "message": ""},
        )
        self.assertEqual(ContactMessage.objects.count(), 0)
        self.assertContains(resp, "girin")

    def test_get_shows_contact_details_without_form(self):
        # Demo: contact is e-mail/phone only, no form (#27)
        resp = self.client.get(reverse("core:contact"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "E-posta")
        self.assertContains(resp, "mailto:")
        self.assertNotContains(resp, "<textarea")
