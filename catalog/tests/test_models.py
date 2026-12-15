from decimal import Decimal

from django.test import TestCase

from catalog.models import Product, ProductVariant, Size, tr_slugify


class SlugTests(TestCase):
    def test_turkish_characters_transliterated(self):
        self.assertEqual(tr_slugify("Çiçekli Şık Güzel Öğe"), "cicekli-sik-guzel-oge")

    def test_product_autoslug(self):
        p = Product.objects.create(title="Şık Bluz İndirim")
        self.assertEqual(p.slug, "sik-bluz-indirim")

    def test_unique_slug_collision(self):
        a = Product.objects.create(title="Aynı İsim")
        b = Product.objects.create(title="Aynı İsim")
        self.assertNotEqual(a.slug, b.slug)
        self.assertTrue(b.slug.startswith("ayni-isim"))


class VariantTests(TestCase):
    def setUp(self):
        self.product = Product.objects.create(title="Bluz", base_price=Decimal("100.00"))
        self.size = Size.objects.create(name="M")

    def test_effective_price_falls_back_to_base(self):
        v = ProductVariant.objects.create(product=self.product, size=self.size, stock=3)
        self.assertEqual(v.effective_price, Decimal("100.00"))

    def test_effective_price_override(self):
        v = ProductVariant.objects.create(
            product=self.product, size=self.size, price=Decimal("80.00"), stock=3
        )
        self.assertEqual(v.effective_price, Decimal("80.00"))

    def test_product_in_stock(self):
        self.assertFalse(self.product.in_stock)
        ProductVariant.objects.create(product=self.product, size=self.size, stock=5)
        self.assertTrue(self.product.in_stock)

    def test_available_sizes(self):
        ProductVariant.objects.create(product=self.product, size=self.size, stock=1)
        self.assertEqual(list(self.product.available_sizes), [self.size])

    def test_size_label_is_the_size_name_except_for_standard_sizes(self):
        sized = ProductVariant.objects.create(product=self.product, size=self.size, stock=1)
        std = ProductVariant.objects.create(
            product=self.product, size=Size.objects.create(name="STD"), stock=1)
        no_size = ProductVariant.objects.create(product=self.product, stock=1)
        self.assertEqual(sized.size_label, "M")
        self.assertEqual(std.size_label, "")
        self.assertEqual(no_size.size_label, "")

    def test_selectable_variants_are_active_and_in_size_order(self):
        ProductVariant.objects.create(product=self.product, size=Size.objects.create(name="L"), stock=1)
        ProductVariant.objects.create(product=self.product, size=self.size, stock=0)
        ProductVariant.objects.create(
            product=self.product, size=Size.objects.create(name="S"), stock=1, is_active=False)
        self.assertEqual(
            [v.size.name for v in self.product.selectable_variants], ["M", "L"])
        self.assertTrue(self.product.has_sizes)
        self.assertFalse(self.product.sold_out)

    def test_single_variant_product_has_no_sizes(self):
        ProductVariant.objects.create(
            product=self.product, size=Size.objects.create(name="STD"), stock=0)
        self.assertFalse(self.product.has_sizes)
        self.assertTrue(self.product.sold_out)
