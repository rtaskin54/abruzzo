"""Sepet sayfası (#37): satırlar, adet değiştirme, ürün çıkarma, kargo ve toplam."""
from decimal import Decimal

from django.test import TestCase, override_settings
from django.urls import reverse

from catalog.models import Product, ProductVariant, Size


@override_settings(SHIPPING_FLAT_FEE=49.90, FREE_SHIPPING_THRESHOLD=750.00)
class CartPageTests(TestCase):
    def setUp(self):
        self.product = Product.objects.create(title="Gri Sweatshirt", base_price=Decimal("200.00"))
        self.variant = ProductVariant.objects.create(
            product=self.product, size=Size.objects.create(name="M"), stock=10,
            price=Decimal("200.00"),
        )

    def _add(self, qty):
        self.client.post(reverse("cart:add"), {"variant_id": self.variant.id, "quantity": qty})

    def test_shows_subtotal_shipping_and_total_below_threshold(self):
        self._add(2)
        resp = self.client.get(reverse("cart:detail"))
        self.assertContains(resp, "Gri Sweatshirt")
        self.assertContains(resp, "400,00 ₺")   # ara toplam
        self.assertContains(resp, "49,90 ₺")    # kargo
        self.assertContains(resp, "449,90 ₺")   # toplam
        self.assertContains(resp, "350,00 ₺")   # ücretsiz kargoya kalan

    def test_free_shipping_at_threshold(self):
        self._add(4)
        resp = self.client.get(reverse("cart:detail"))
        self.assertContains(resp, "800,00 ₺")
        self.assertContains(resp, "Ücretsiz")
        self.assertNotContains(resp, "49,90 ₺")

    def test_update_quantity_changes_totals(self):
        self._add(1)
        resp = self.client.post(
            reverse("cart:update"), {"variant_id": self.variant.id, "quantity": 3},
            follow=True,
        )
        self.assertContains(resp, "600,00 ₺")
        self.assertContains(resp, "649,90 ₺")

    def test_update_quantity_htmx_returns_updated_summary(self):
        self._add(1)
        resp = self.client.post(
            reverse("cart:update"), {"variant_id": self.variant.id, "quantity": 4},
            HTTP_HX_REQUEST="true",
        )
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "800,00 ₺")
        self.assertContains(resp, "Ücretsiz")

    def test_remove_empties_cart(self):
        self._add(1)
        resp = self.client.post(
            reverse("cart:remove"), {"variant_id": self.variant.id}, follow=True,
        )
        self.assertContains(resp, "Sepetiniz boş")
        self.assertNotContains(resp, "Gri Sweatshirt")

    def test_cart_links_to_checkout(self):
        self._add(1)
        resp = self.client.get(reverse("cart:detail"))
        self.assertContains(resp, reverse("orders:checkout"))

    def test_quantity_above_stock_warns_and_blocks_checkout(self):
        self._add(3)
        ProductVariant.objects.filter(pk=self.variant.pk).update(stock=1)
        resp = self.client.get(reverse("cart:detail"))
        self.assertContains(resp, "Stokta 1 adet kaldı")
        self.assertNotContains(resp, f'href="{reverse("orders:checkout")}"')

    def test_line_no_longer_on_sale_is_removed_once_with_a_notice(self):
        self._add(1)
        Product.objects.filter(pk=self.product.pk).update(is_active=False)
        resp = self.client.get(reverse("cart:detail"))
        self.assertContains(resp, "Gri Sweatshirt artık satışta değil")
        self.assertContains(resp, "Sepetiniz boş")
        resp = self.client.get(reverse("cart:detail"))
        self.assertNotContains(resp, "artık satışta değil")

    def test_sold_out_line_says_so(self):
        self._add(2)
        ProductVariant.objects.filter(pk=self.variant.pk).update(stock=0)
        resp = self.client.get(reverse("cart:detail"))
        self.assertContains(resp, "Bu beden tükendi")
