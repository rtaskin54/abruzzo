"""Ürün detayı + sepete ekleme (#36). Seam: Django test client."""
import io
import re
import shutil
import tempfile
from decimal import Decimal

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from catalog.models import (
    Category, Product, ProductAttribute, ProductImage, ProductVariant, Size,
)


def _variant_inputs(html):
    """Sayfadaki sepete ekleme formunun variant_id alanları (tip, değer, disabled)."""
    return [
        (m.group(0), m.group("value"))
        for m in re.finditer(r'<input[^>]*name="variant_id"[^>]*value="(?P<value>\d+)"[^>]*>', html)
    ]


class SizedProductTests(TestCase):
    """Bedenli Ürün: kutular sayfada, sabit sırada, tükenen devre dışı."""

    def setUp(self):
        self.product = Product.objects.create(title="Gri Sweatshirt", base_price=Decimal("450.00"))
        # DB'deki Size.order karışık (fixture'da S/M=0, XS=0, M=6...); sabit sıra kullanılmalı.
        self.v = {}
        for name, order, stock in [
            ("L/XL", 1, 3), ("XL", 8, 0), ("S/M", 0, 5), ("M", 6, 2), ("XS", 0, 7), ("2XL", 11, 1),
        ]:
            size = Size.objects.create(name=name, order=order)
            self.v[name] = ProductVariant.objects.create(product=self.product, size=size, stock=stock)
        self.url = reverse("catalog:product", args=[self.product.slug])

    def _inputs(self):
        html = self.client.get(self.url).content.decode()
        by_id = {str(v.id): name for name, v in self.v.items()}
        return [(by_id[value], tag) for tag, value in _variant_inputs(html)]

    def test_sizes_are_selectable_boxes_in_fixed_order(self):
        inputs = self._inputs()
        self.assertEqual([name for name, _ in inputs], ["XS", "M", "XL", "2XL", "S/M", "L/XL"])
        self.assertTrue(all('type="radio"' in tag for _, tag in inputs))

    def test_out_of_stock_size_is_disabled(self):
        inputs = dict(self._inputs())
        self.assertIn("disabled", inputs["XL"])
        for name in ["XS", "M", "2XL", "S/M", "L/XL"]:
            self.assertNotIn("disabled", inputs[name])

    def test_numeric_sizes_ascend(self):
        product = Product.objects.create(title="Pantolon", base_price=Decimal("500.00"))
        ids = {}
        for name, order in [("40", 3), ("36", 9), ("38", 0), ("34", 5)]:
            v = ProductVariant.objects.create(
                product=product, size=Size.objects.create(name=name, order=order), stock=3
            )
            ids[str(v.id)] = name
        html = self.client.get(reverse("catalog:product", args=[product.slug])).content.decode()
        self.assertEqual([ids[v] for _, v in _variant_inputs(html)], ["34", "36", "38", "40"])

    def test_low_stock_label(self):
        resp = self.client.get(self.url)
        self.assertContains(resp, "Son 2")
        self.assertContains(resp, "Son 1")
        self.assertNotContains(resp, "Son 3")

    def test_has_size_section(self):
        self.assertContains(self.client.get(self.url), "Beden seç")


class HtmxAddToCartTests(TestCase):
    """Sepete ekleme HTMX ile: üstte bildirim + başlıktaki sepet sayacı."""

    def setUp(self):
        self.product = Product.objects.create(title="Gri Sweatshirt", base_price=Decimal("450.00"))
        self.m = ProductVariant.objects.create(
            product=self.product, size=Size.objects.create(name="M"), stock=5
        )
        self.xl = ProductVariant.objects.create(
            product=self.product, size=Size.objects.create(name="XL"), stock=0
        )

    def _add(self, data):
        return self.client.post(reverse("cart:add"), data, HTTP_HX_REQUEST="true")

    def _cart_count(self, html):
        m = re.search(r'<span[^>]*id="cart-count"[^>]*>\s*(\d+)\s*</span>', html)
        return m and (m.group(0), int(m.group(1)))

    def test_toast_names_the_size_and_links_to_cart(self):
        resp = self._add({"variant_id": self.m.id})
        self.assertContains(resp, "Sepete eklendi")
        self.assertContains(resp, "Beden M")
        self.assertContains(resp, f'href="{reverse("cart:detail")}"')
        self.assertContains(resp, "Sepete git")

    def test_response_updates_header_cart_count_out_of_band(self):
        self._add({"variant_id": self.m.id})
        tag, count = self._cart_count(self._add({"variant_id": self.m.id}).content.decode())
        self.assertEqual(count, 2)
        self.assertIn("hx-swap-oob", tag)
        # sonraki tam sayfa da aynı sayıyı gösterir
        page = self.client.get(reverse("catalog:product", args=[self.product.slug]))
        self.assertEqual(self._cart_count(page.content.decode())[1], 2)

    def test_missing_size_adds_nothing_and_asks_for_size(self):
        resp = self._add({})
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Lütfen beden seçin")
        self.assertNotContains(resp, "Sepete eklendi")
        self.assertContains(self.client.get(reverse("cart:detail")), "Sepetiniz boş")

    def test_out_of_stock_size_is_not_added(self):
        resp = self._add({"variant_id": self.xl.id})
        self.assertNotContains(resp, "Sepete eklendi")
        self.assertContains(resp, "tükendi")
        self.assertContains(self.client.get(reverse("cart:detail")), "Sepetiniz boş")

    def test_without_htmx_falls_back_to_cart_page(self):
        resp = self.client.post(reverse("cart:add"), {"variant_id": self.m.id})
        self.assertRedirects(resp, reverse("cart:detail"))


_MEDIA = tempfile.mkdtemp(prefix="pdp-test-")


def _png(name):
    buf = io.BytesIO()
    Image.new("RGB", (1000, 1500), "gray").save(buf, format="PNG")
    return SimpleUploadedFile(name, buf.getvalue(), content_type="image/png")


@override_settings(MEDIA_ROOT=_MEDIA)
class GalleryAndInfoTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(_MEDIA, ignore_errors=True)
        super().tearDownClass()

    def setUp(self):
        self.product = Product.objects.create(
            title="Krem Triko", base_price=Decimal("520.00"), description="Yumuşak örme triko."
        )
        for i in range(3):
            ProductImage.objects.create(product=self.product, image=_png(f"k{i}.png"), order=i)
        ProductAttribute.objects.create(product=self.product, name="Materyal", value="Pamuk", order=0)
        ProductAttribute.objects.create(product=self.product, name="Kalıp", value="Oversize", order=1)
        ProductVariant.objects.create(product=self.product, size=Size.objects.create(name="M"), stock=3)
        self.url = reverse("catalog:product", args=[self.product.slug])

    def test_gallery_shows_every_photo_from_detail_thumbnails(self):
        html = self.client.get(self.url).content.decode()
        detail_srcs = re.findall(r'<img[^>]*\ssrc="[^"]*900x1350[^"]*"', html)
        self.assertEqual(len(detail_srcs), 3)
        self.assertIn("1 / 3", html)
        # 'thumb' varyantı R2'de üretilmiş değil; kullanılmamalı
        self.assertNotIn("120x160", html)

    def test_description_and_attribute_table(self):
        resp = self.client.get(self.url)
        self.assertContains(resp, "Yumuşak örme triko.")
        self.assertContains(resp, "Ürün özellikleri (2)")
        self.assertContains(resp, "Materyal")
        self.assertContains(resp, "Oversize")

    def test_no_colour_picker_size_chart_or_discount(self):
        resp = self.client.get(self.url)
        self.assertNotContains(resp, "Renk")
        self.assertNotContains(resp, "Beden tablosu")
        self.assertNotContains(resp, "İndirim")

    def test_add_form_posts_with_htmx(self):
        html = self.client.get(self.url).content.decode()
        form = re.search(r'<form[^>]*action="%s"[^>]*>' % reverse("cart:add"), html).group(0)
        self.assertIn("hx-post", form)
        self.assertIn('id="toast"', html)


class SizelessProductTests(TestCase):
    """Bedeni olmayan (tek varyantlı) Ürün."""

    def setUp(self):
        self.category = Category.objects.create(name="Tayt")
        self.product = Product.objects.create(
            title="Siyah Tayt", base_price=Decimal("300.00"), category=self.category
        )
        self.variant = ProductVariant.objects.create(product=self.product, stock=4)
        self.url = reverse("catalog:product", args=[self.product.slug])

    def test_no_size_section(self):
        resp = self.client.get(self.url)
        self.assertContains(resp, "Sepete ekle")
        self.assertNotContains(resp, "Beden seç")
        self.assertNotContains(resp, "Lütfen beden seçin")

    def test_form_posts_the_single_variant_directly(self):
        html = self.client.get(self.url).content.decode()
        inputs = _variant_inputs(html)
        self.assertEqual([v for _, v in inputs], [str(self.variant.id)])
        self.assertIn('type="hidden"', inputs[0][0])

    def test_single_standard_size_variant_counts_as_sizeless(self):
        # Fixture'da 37 aktif Ürün'ün tek varyantı "Standart"/"MSTD" bedenli.
        product = Product.objects.create(title="Şal", base_price=Decimal("200.00"))
        variant = ProductVariant.objects.create(
            product=product, size=Size.objects.create(name="Standart"), stock=2
        )
        resp = self.client.get(reverse("catalog:product", args=[product.slug]))
        self.assertNotContains(resp, "Beden seç")
        inputs = _variant_inputs(resp.content.decode())
        self.assertEqual([v for _, v in inputs], [str(variant.id)])
        self.assertIn('type="hidden"', inputs[0][0])

        toast = self.client.post(
            reverse("cart:add"), {"variant_id": variant.id}, HTTP_HX_REQUEST="true"
        )
        self.assertContains(toast, "Sepete eklendi")
        self.assertNotContains(toast, "Beden")

    def test_one_tap_add_puts_it_in_the_cart(self):
        resp = self.client.post(
            reverse("cart:add"), {"variant_id": self.variant.id}, HTTP_HX_REQUEST="true"
        )
        self.assertEqual(resp.status_code, 200)
        cart = self.client.get(reverse("cart:detail"))
        self.assertContains(cart, "Siyah Tayt")
