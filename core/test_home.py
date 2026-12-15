"""Ana sayfa (#34): kapak, kategori şeridi ve "Yeni" şeridi.

"Yeni" = `-id` sırasıyla son 24 aktif Ürün (spec #27). Testler yalnızca
görünen metne ve sıraya bakar.
"""

from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from catalog.models import Category, Product


class HomeNewStripTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.category = Category.objects.create(name="Sweatshirt", order=1)
        # 30 aktif ürün; id sırası = oluşturma sırası. Başlıklar sıfır dolgulu ki
        # "Ürün 1" "Ürün 10"un içinde geçmesin.
        cls.products = [
            Product.objects.create(
                title=f"Ürün {i:02d}", category=cls.category, base_price=Decimal("100")
            )
            for i in range(1, 31)
        ]
        # En yüksek id'li ama gizli: şeritte görünmemeli.
        cls.hidden = Product.objects.create(
            title="Gizli Ürün", category=cls.category, base_price=Decimal("100"),
            is_active=False,
        )

    def get_home(self):
        resp = self.client.get(reverse("core:home"))
        self.assertEqual(resp.status_code, 200)
        return resp.content.decode()

    def test_new_strip_shows_latest_24_active_products_newest_first(self):
        html = self.get_home()
        expected = [f"Ürün {i:02d}" for i in range(30, 6, -1)]  # 30 → 7
        positions = [html.find(title) for title in expected]
        self.assertNotIn(-1, positions, "son 24 aktif ürünün hepsi görünmeli")
        self.assertEqual(positions, sorted(positions), "en yeni (yüksek id) önce")
        for i in range(1, 7):
            self.assertNotIn(f"Ürün {i:02d}", html)

    def test_hidden_products_are_not_shown(self):
        self.assertNotIn("Gizli Ürün", self.get_home())


class HomeSectionsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.category = Category.objects.create(name="Kazak & Triko", order=1)
        Product.objects.create(
            title="Krem Triko Kazak", category=cls.category, base_price=Decimal("650")
        )

    def setUp(self):
        self.resp = self.client.get(reverse("core:home"))

    def test_has_cover_category_strip_and_new_strip(self):
        self.assertContains(self.resp, "Her güne sade parçalar")  # kapak başlığı
        self.assertContains(self.resp, "Kazak &amp; Triko")  # kategori şeridi
        self.assertContains(self.resp, "Krem Triko Kazak")  # "Yeni" şeridi

    def test_no_discount_newsletter_or_add_to_cart(self):
        html = self.resp.content.decode().casefold()
        for text in ("indirim", "newsletter", "bülten", "sepete ekle"):
            with self.subTest(text=text):
                self.assertNotIn(text, html)
        self.assertNotContains(self.resp, reverse("core:newsletter"))
