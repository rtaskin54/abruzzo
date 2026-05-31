from django.test import TestCase
from django.urls import reverse

from catalog.context_processors import navigation
from catalog.models import Category, Product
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

    def test_get_renders_empty_form(self):
        resp = self.client.get(reverse("core:contact"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "contact-form")


class NavigationContextTests(TestCase):
    """The header nav must surface parent categories whose products live only
    in their sub-categories, and hide empty ones."""

    def _nav(self):
        return navigation(None)["nav_categories"]

    def test_parent_with_child_products_appears_with_live_children(self):
        parent = Category.objects.create(name="Üst Giyim", order=10)
        child = Category.objects.create(name="Bluz", parent=parent, order=1)
        Product.objects.create(title="Bluz 1", category=child)
        nav = self._nav()
        self.assertIn("Üst Giyim", [c.name for c in nav])
        top = next(c for c in nav if c.name == "Üst Giyim")
        self.assertEqual([c.name for c in top.live_children], ["Bluz"])

    def test_empty_parent_is_excluded(self):
        Category.objects.create(name="Boş Üst", order=20)
        self.assertNotIn("Boş Üst", [c.name for c in self._nav()])

    def test_standalone_with_direct_products_appears(self):
        cat = Category.objects.create(name="Elbise", order=30)
        Product.objects.create(title="Elbise 1", category=cat)
        nav = self._nav()
        self.assertIn("Elbise", [c.name for c in nav])
        top = next(c for c in nav if c.name == "Elbise")
        self.assertEqual(list(top.live_children), [])
