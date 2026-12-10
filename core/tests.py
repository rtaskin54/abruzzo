from django.test import TestCase
from django.urls import reverse

from core.models import ContactMessage, Subscriber


class InfoPageTests(TestCase):
    def test_info_pages_render(self):
        for name in ("core:about", "core:contact", "core:returns", "core:shipping", "core:faq"):
            with self.subTest(page=name):
                self.assertEqual(self.client.get(reverse(name)).status_code, 200)

    def test_about_page_tells_the_brand_story(self):
        resp = self.client.get(reverse("core:about"))
        self.assertContains(resp, "Trendyol")
        self.assertContains(resp, "kadın giyim")

    def test_shipping_page_shows_threshold_cod_fee_and_return_window(self):
        with self.settings(FREE_SHIPPING_THRESHOLD=1234.0, COD_FEE=55.0):
            resp = self.client.get(reverse("core:shipping"))
        self.assertContains(resp, "1.234")
        self.assertContains(resp, "55")
        self.assertContains(resp, "14 gün")
        self.assertContains(resp, "İade")

    def test_faq_answers_questions_and_gives_contact_details(self):
        with self.settings(CONTACT_EMAIL="yardim@ornek.com", CONTACT_PHONE="0212 111 22 33"):
            resp = self.client.get(reverse("core:faq"))
        self.assertContains(resp, "Hangi ödeme yöntemlerini")
        self.assertContains(resp, "yardim@ornek.com")
        self.assertContains(resp, "0212 111 22 33")

    def test_contact_page_uses_contact_settings(self):
        with self.settings(CONTACT_EMAIL="yardim@ornek.com", CONTACT_PHONE="0212 111 22 33"):
            resp = self.client.get(reverse("core:contact"))
        self.assertContains(resp, "mailto:yardim@ornek.com")
        self.assertContains(resp, "0212 111 22 33")
        self.assertNotContains(resp, "<form")

    def test_footer_links_the_three_info_pages_and_contact(self):
        resp = self.client.get(reverse("core:home"))
        for name in ("core:about", "core:shipping", "core:faq", "core:contact"):
            with self.subTest(link=name):
                self.assertContains(resp, f'href="{reverse(name)}"')


class NoNewsletterOrContactFormTests(TestCase):
    """Demo: the newsletter and contact form stay in code but nothing links to them (#41)."""

    def test_no_page_links_newsletter_or_contact_form(self):
        pages = [
            reverse(n) for n in (
                "core:home", "core:about", "core:contact", "core:shipping", "core:faq",
                "core:returns", "catalog:product_list", "catalog:favorites", "cart:detail",
            )
        ]
        for url in pages:
            with self.subTest(url=url):
                resp = self.client.get(url)
                self.assertNotContains(resp, reverse("core:newsletter"))
                self.assertNotContains(resp, "<textarea")
                self.assertNotIn("bülten", resp.content.decode().lower())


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
