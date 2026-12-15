"""The shared `base` layout (#32): header + category strip, trust band, footer,
self-hosted scripts and the central favourite heart. Tested through the Django
test client, on visible text and served URLs only."""

import json
import re
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from catalog.models import Category, Favorite, Product

User = get_user_model()


class CategoryStripTests(TestCase):
    def setUp(self):
        self.tayt = Category.objects.create(name="Tayt", order=6)
        self.sweat = Category.objects.create(name="Sweatshirt", order=1)
        Product.objects.create(title="Siyah Tayt", category=self.tayt)
        Product.objects.create(title="Gri Sweat", category=self.sweat)

    def _strip(self):
        html = self.client.get(reverse("core:home")).content.decode()
        match = re.search(r'<nav[^>]*aria-label="Kategoriler"[^>]*>(.*?)</nav>', html, re.S)
        self.assertIsNotNone(match, "category strip missing")
        return match.group(1)

    def test_strip_lists_yeni_then_categories_in_order(self):
        strip = self._strip()
        positions = [strip.find(label) for label in ("Yeni", "Sweatshirt", "Tayt")]
        self.assertNotIn(-1, positions)
        self.assertEqual(positions, sorted(positions))

    def test_strip_links_to_category_pages(self):
        self.assertIn(reverse("catalog:category", args=[self.tayt.slug]), self._strip())

    def test_category_without_active_products_is_hidden(self):
        empty = Category.objects.create(name="Elbise & Tulum", order=4)
        Product.objects.create(title="Gizli Elbise", category=empty, is_active=False)
        Category.objects.create(name="Boş Kategori", order=5)
        strip = self._strip()
        self.assertNotIn("Elbise &amp; Tulum", strip)
        self.assertNotIn("Boş Kategori", strip)


class LayoutChromeTests(TestCase):
    def test_trust_band_and_footer_on_every_page(self):
        for name in ("core:home", "core:about", "cart:detail"):
            with self.subTest(page=name):
                resp = self.client.get(reverse(name))
                self.assertContains(resp, "Ücretsiz kargo")
                self.assertContains(resp, "14 gün")
                self.assertContains(resp, "Kapıda ödeme")
                # footer: info pages + contact details, no newsletter form
                self.assertContains(resp, reverse("core:shipping"))
                self.assertContains(resp, reverse("core:about"))
                self.assertContains(resp, reverse("core:faq"))
                self.assertContains(resp, "mailto:")
                self.assertNotContains(resp, reverse("core:newsletter"))

    def test_free_shipping_threshold_comes_from_settings(self):
        with self.settings(FREE_SHIPPING_THRESHOLD=1234.0):
            resp = self.client.get(reverse("core:home"))
        self.assertContains(resp, "1.234")

    def test_header_links_cart_search_and_favorites(self):
        resp = self.client.get(reverse("core:home"))
        self.assertContains(resp, reverse("cart:detail"))
        self.assertContains(resp, reverse("catalog:search"))
        self.assertContains(resp, reverse("catalog:favorites"))


class AssetTests(TestCase):
    def test_scripts_are_self_hosted(self):
        html = self.client.get(reverse("core:home")).content.decode()
        srcs = re.findall(r'<script[^>]*\ssrc="([^"]+)"', html)
        self.assertTrue(any(re.search(r"/static/vendor/htmx-2\.[\d.]+\.min\.js$", s) for s in srcs))
        self.assertTrue(any(re.search(r"/static/vendor/alpine-3\.[\d.]+\.min\.js$", s) for s in srcs))
        for src in srcs:
            self.assertTrue(src.startswith("/static/"), f"external script: {src}")

    def test_compiled_css_and_google_fonts(self):
        resp = self.client.get(reverse("core:home"))
        self.assertContains(resp, "/static/css/app.css")
        self.assertContains(resp, "fonts.googleapis.com/css2?family=Instrument+Serif")
        self.assertNotContains(resp, "cdn.tailwindcss.com")


class FavoriteHeartTests(TestCase):
    """The heart store is configured once in base: guests use localStorage,
    members are seeded with their server-side favourites."""

    def _fav_config(self, resp):
        match = re.search(
            r'<script id="fav-config" type="application/json">(.*?)</script>',
            resp.content.decode(), re.S,
        )
        self.assertIsNotNone(match, "fav-config missing from base")
        return json.loads(match.group(1))

    def test_guest_heart_uses_local_storage(self):
        cfg = self._fav_config(self.client.get(reverse("core:home")))
        self.assertFalse(cfg["auth"])
        self.assertEqual(cfg["ids"], [])

    def test_member_heart_is_seeded_from_server(self):
        user = User.objects.create_user(username="a@b.com", email="a@b.com", password="pw")
        product = Product.objects.create(title="Bluz", base_price=Decimal("100"))
        Favorite.objects.create(user=user, product=product)
        self.client.force_login(user)
        cfg = self._fav_config(self.client.get(reverse("core:home")))
        self.assertTrue(cfg["auth"])
        self.assertEqual(cfg["ids"], [product.id])
        self.assertEqual(cfg["toggleUrl"], reverse("catalog:favorite_toggle"))
        self.assertEqual(cfg["syncUrl"], reverse("catalog:favorite_sync"))
