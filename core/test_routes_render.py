"""Every storefront route renders (no 500) on the new skeleton templates (#32).
Pages are filled in by later tickets; this only guards that the site stays
navigable for guests and members."""

from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from accounts.models import Address
from catalog.models import Category, Product, ProductVariant, Size
from orders.models import Order

User = get_user_model()
PW = "Str0ngPass!23"


class RouteRenderTests(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name="Sweatshirt", order=1)
        self.product = Product.objects.create(
            title="Gri Kapüşonlu Sweatshirt", category=self.category,
            base_price=Decimal("450.00"),
        )
        self.variant = ProductVariant.objects.create(
            product=self.product, size=Size.objects.create(name="M"),
            stock=5, price=Decimal("450.00"),
        )
        self.user = User.objects.create_user(
            username="a@b.com", email="a@b.com", password=PW, first_name="Ada"
        )
        self.address = Address.objects.create(
            user=self.user, title="Ev", full_name="Ada L", phone="555",
            line1="Cadde 1", district="Kadıköy", city="İstanbul",
        )
        self.order = Order.objects.create(
            user=self.user, payment_method=Order.PaymentMethod.HAVALE,
            subtotal=Decimal("450.00"), shipping_cost=Decimal("49.90"),
            total=Decimal("499.90"), full_name="Ada L", phone="555",
            email="a@b.com", line1="Cadde 1", district="Kadıköy", city="İstanbul",
        )

    def _assert_ok(self, urls):
        for url in urls:
            with self.subTest(url=url):
                resp = self.client.get(url)
                self.assertEqual(resp.status_code, 200, url)

    def test_public_pages_render_for_guest(self):
        self._assert_ok([
            reverse("core:home"),
            reverse("core:about"),
            reverse("core:contact"),
            reverse("core:returns"),
            reverse("core:shipping"),
            reverse("core:faq"),
            reverse("catalog:product_list"),
            reverse("catalog:category", args=[self.category.slug]),
            reverse("catalog:product", args=[self.product.slug]),
            reverse("catalog:search") + "?q=sweat",
            reverse("catalog:search"),
            reverse("catalog:favorites"),
            reverse("catalog:favorites_list") + f"?ids={self.product.id}",
            reverse("cart:detail"),
            reverse("accounts:login"),
            reverse("accounts:register"),
            reverse("accounts:password_reset"),
            reverse("accounts:password_reset_done"),
            reverse("accounts:password_reset_complete"),
            reverse("accounts:password_reset_confirm", args=["x", "y"]),
        ])

    def test_product_shows_title_and_price(self):
        resp = self.client.get(reverse("catalog:product", args=[self.product.slug]))
        self.assertContains(resp, "Gri Kapüşonlu Sweatshirt")
        self.assertContains(resp, "450")

    def test_listing_shows_product_title(self):
        resp = self.client.get(reverse("catalog:category", args=[self.category.slug]))
        self.assertContains(resp, "Gri Kapüşonlu Sweatshirt")

    def test_listing_htmx_fragment_renders(self):
        resp = self.client.get(reverse("catalog:product_list"), HTTP_HX_REQUEST="true")
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Gri Kapüşonlu Sweatshirt")

    def test_member_pages_render(self):
        self.client.force_login(self.user)
        self.client.post(reverse("cart:add"), {"variant_id": self.variant.id, "quantity": 1})
        self._assert_ok([
            reverse("cart:detail"),
            reverse("orders:checkout"),
            reverse("orders:confirmation", args=[self.order.order_number]),
            reverse("orders:order_list"),
            reverse("orders:order_detail", args=[self.order.order_number]),
            reverse("accounts:dashboard"),
            reverse("accounts:address_list"),
            reverse("accounts:address_create"),
            reverse("accounts:address_edit", args=[self.address.pk]),
            reverse("accounts:password_change"),
            reverse("accounts:password_change_done"),
            reverse("catalog:favorites"),
        ])

    def test_cart_shows_line_after_add(self):
        resp = self.client.post(
            reverse("cart:add"), {"variant_id": self.variant.id, "quantity": 1},
            HTTP_HX_REQUEST="true",
        )
        self.assertEqual(resp.status_code, 200)
        resp = self.client.get(reverse("cart:detail"))
        self.assertContains(resp, "Gri Kapüşonlu Sweatshirt")

    def test_unknown_url_renders_404_page(self):
        resp = self.client.get("/olmayan-sayfa/")
        self.assertEqual(resp.status_code, 404)
        self.assertContains(resp, "Sayfa bulunamadı", status_code=404)
        self.assertContains(resp, reverse("core:home"), status_code=404)
