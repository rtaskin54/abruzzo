"""Vitrin listeleri (#35): kategori, "Yeni" ve arama. Yalnızca HTTP yanıtı üzerinden."""

import html
import re
from datetime import timedelta
from decimal import Decimal
from urllib.parse import urlencode

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from catalog.models import Category, Product


def make_product(title, category, price="100.00", **kwargs):
    return Product.objects.create(
        title=title, category=category, base_price=Decimal(price), **kwargs
    )


CARD_TITLE = re.compile(r"<h3[^>]*>(.*?)</h3>", re.S)


def shown_titles(resp):
    """Ürün kartlarındaki adlar, sayfada göründükleri sırayla."""
    return [html.unescape(t.strip()) for t in CARD_TITLE.findall(resp.content.decode())]


class CategoryListingTests(TestCase):
    def setUp(self):
        self.sweat = Category.objects.create(name="Sweatshirt", order=1)
        self.tayt = Category.objects.create(name="Tayt", order=2)

    def url(self, **params):
        base = reverse("catalog:category", args=[self.sweat.slug])
        if params:
            base += "?" + urlencode(params)
        return base

    def test_lists_only_active_products_of_that_category(self):
        make_product("Gri Kapüşonlu Sweatshirt", self.sweat)
        make_product("Gizli Bebek Sweatshirt", self.sweat, is_active=False)
        make_product("Siyah Yüksek Bel Tayt", self.tayt)

        resp = self.client.get(self.url())

        self.assertContains(resp, "Gri Kapüşonlu Sweatshirt")
        self.assertNotContains(resp, "Gizli Bebek Sweatshirt")
        self.assertNotContains(resp, "Siyah Yüksek Bel Tayt")

    def test_default_order_is_newest_by_id(self):
        first = make_product("Birinci", self.sweat, "300.00")
        make_product("İkinci", self.sweat, "100.00")
        make_product("Üçüncü", self.sweat, "200.00")
        # Gerçek veride created_at hepsi aynı gün; ona güvenilmez.
        Product.objects.filter(pk=first.pk).update(created_at=timezone.now() + timedelta(days=1))

        resp = self.client.get(self.url())

        self.assertEqual(shown_titles(resp), ["Üçüncü", "İkinci", "Birinci"])

    def test_price_sorts(self):
        make_product("Orta", self.sweat, "200.00")
        make_product("Ucuz", self.sweat, "100.00")
        make_product("Pahalı", self.sweat, "300.00")

        up = self.client.get(self.url(sirala="fiyat-artan"))
        down = self.client.get(self.url(sirala="fiyat-azalan"))

        self.assertEqual(shown_titles(up), ["Ucuz", "Orta", "Pahalı"])
        self.assertEqual(shown_titles(down), ["Pahalı", "Orta", "Ucuz"])

    def test_price_filter_combines_with_sort(self):
        make_product("Ucuz", self.sweat, "100.00")
        make_product("Orta", self.sweat, "200.00")
        make_product("Orta Üstü", self.sweat, "250.00")
        make_product("Pahalı", self.sweat, "300.00")

        resp = self.client.get(
            self.url(min_fiyat="150", max_fiyat="260", sirala="fiyat-azalan")
        )

        self.assertEqual(shown_titles(resp), ["Orta Üstü", "Orta"])

    def test_unknown_sort_and_bad_price_fall_back_gracefully(self):
        make_product("Eski", self.sweat, "100.00")
        make_product("Yeni Gelen", self.sweat, "200.00")

        resp = self.client.get(self.url(sirala="isim", min_fiyat="abc"))

        self.assertEqual(resp.status_code, 200)
        self.assertEqual(shown_titles(resp), ["Yeni Gelen", "Eski"])

    def test_page_offers_price_filter_and_three_sorts(self):
        make_product("Gri Sweatshirt", self.sweat)

        resp = self.client.get(self.url())

        for label in ("En Yeni", "Fiyat ↑", "Fiyat ↓"):
            self.assertContains(resp, label)
        self.assertContains(resp, 'name="min_fiyat"')
        self.assertContains(resp, 'name="max_fiyat"')
        self.assertNotContains(resp, "İsim (A-Z)")


LOAD_MORE = re.compile(r'hx-get="([^"]+)"[^>]*>\s*Daha fazla göster', re.S)


def load_more_url(resp):
    """'Daha fazla göster' butonunun HTMX adresi; buton yoksa None."""
    match = LOAD_MORE.search(resp.content.decode())
    return html.unescape(match.group(1)) if match else None


class LoadMoreTests(TestCase):
    def setUp(self):
        self.sweat = Category.objects.create(name="Sweatshirt", order=1)
        self.base = reverse("catalog:category", args=[self.sweat.slug])

    def make_many(self, n, price="100.00"):
        return [make_product(f"Ürün {i:02d}", self.sweat, price) for i in range(n)]

    def test_first_page_shows_24_and_a_load_more_button(self):
        self.make_many(30)

        resp = self.client.get(self.base)

        self.assertEqual(len(shown_titles(resp)), 24)
        self.assertIsNotNone(load_more_url(resp))

    def test_load_more_appends_the_rest_and_then_disappears(self):
        self.make_many(30)
        first = self.client.get(self.base)

        more = self.client.get(self.base + load_more_url(first), HTTP_HX_REQUEST="true")

        self.assertEqual(more.status_code, 200)
        # Parça: yalnızca kalan 6 kart, sayfa iskeleti yok, buton yok.
        self.assertEqual(len(shown_titles(more)), 6)
        self.assertNotContains(more, "<html")
        self.assertIsNone(load_more_url(more))
        seen = set(shown_titles(first)) | set(shown_titles(more))
        self.assertEqual(len(seen), 30)

    def test_load_more_keeps_filter_and_sort(self):
        for i in range(26):
            make_product(f"Uygun {i:02d}", self.sweat, str(100 + i))
        for i in range(5):
            make_product(f"Pahalı {i}", self.sweat, "900.00")
        params = "?" + urlencode({"max_fiyat": "500", "sirala": "fiyat-artan"})
        first = self.client.get(self.base + params)

        more = self.client.get(self.base + load_more_url(first), HTTP_HX_REQUEST="true")

        self.assertEqual(shown_titles(more), ["Uygun 24", "Uygun 25"])
        self.assertIsNone(load_more_url(more))

    def test_no_button_when_everything_fits(self):
        self.make_many(24)

        resp = self.client.get(self.base)

        self.assertEqual(len(shown_titles(resp)), 24)
        self.assertIsNone(load_more_url(resp))


class NewPageTests(TestCase):
    def setUp(self):
        self.sweat = Category.objects.create(name="Sweatshirt", order=1)
        self.tayt = Category.objects.create(name="Tayt", order=2)

    def test_shows_last_24_active_products_newest_first(self):
        for i in range(30):
            make_product(f"Ürün {i:02d}", self.sweat if i % 2 else self.tayt)
        make_product("Gizli Son Ürün", self.sweat, is_active=False)

        resp = self.client.get(reverse("catalog:new"))

        self.assertEqual(resp.status_code, 200)
        self.assertEqual(shown_titles(resp), [f"Ürün {i:02d}" for i in range(29, 5, -1)])
        self.assertIsNone(load_more_url(resp))

    def test_new_link_in_header_points_to_new_page(self):
        make_product("Gri Sweatshirt", self.sweat)

        resp = self.client.get(reverse("core:home"))

        self.assertContains(resp, f'href="{reverse("catalog:new")}"')


class SearchTests(TestCase):
    def setUp(self):
        self.sweat = Category.objects.create(name="Sweatshirt", order=1)
        self.tayt = Category.objects.create(name="Tayt", order=2)

    def search(self, q, **extra):
        return self.client.get(reverse("catalog:search") + "?" + urlencode({"q": q}), **extra)

    def test_finds_active_products_by_name(self):
        make_product("Gri Kapüşonlu Sweatshirt", self.sweat)
        make_product("Siyah Kapüşonlu Kazak", self.sweat)
        make_product("Gizli Kapüşonlu", self.sweat, is_active=False)
        make_product("Siyah Tayt", self.tayt, description="kapüşonlu değil")

        resp = self.search("kapüşonlu")

        self.assertEqual(sorted(shown_titles(resp)),
                         ["Gri Kapüşonlu Sweatshirt", "Siyah Kapüşonlu Kazak"])

    def test_no_results_shows_empty_message(self):
        make_product("Gri Sweatshirt", self.sweat)

        resp = self.search("pijama")

        self.assertEqual(shown_titles(resp), [])
        self.assertContains(resp, "sonuç bulunamadı")

    def test_is_the_plain_list_without_filter_and_sort(self):
        make_product("Gri Sweatshirt", self.sweat)

        resp = self.search("gri")

        self.assertNotContains(resp, 'name="min_fiyat"')
        self.assertNotContains(resp, 'name="sirala"')

    def test_load_more_continues_search(self):
        for i in range(26):
            make_product(f"Gri Ürün {i:02d}", self.sweat)
        make_product("Siyah Ürün", self.sweat)
        first = self.search("gri")

        more = self.client.get(reverse("catalog:search") + load_more_url(first),
                               HTTP_HX_REQUEST="true")

        self.assertEqual(shown_titles(more), ["Gri Ürün 01", "Gri Ürün 00"])
