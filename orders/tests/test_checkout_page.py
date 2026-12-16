"""Tek sayfalık ödeme ve sonuç sayfası (#37)."""
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.models import Address
from catalog.models import Product, ProductVariant, Size
from orders.models import Order

User = get_user_model()
PW = "Str0ngPass!23"


@override_settings(SHIPPING_FLAT_FEE=49.90, FREE_SHIPPING_THRESHOLD=750.00, COD_FEE=29.90)
class CheckoutPageTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="a@b.com", email="a@b.com", password=PW)
        self.product = Product.objects.create(title="Siyah Tayt", base_price=Decimal("200.00"))
        self.variant = ProductVariant.objects.create(
            product=self.product, size=Size.objects.create(name="S"), stock=5,
            price=Decimal("200.00"),
        )
        self.address = Address.objects.create(
            user=self.user, title="Ev", full_name="Ada L", phone="555",
            line1="Cadde 1", district="Kadıköy", city="İstanbul", is_default=True,
        )

    def _add(self, qty=1):
        self.client.post(reverse("cart:add"), {"variant_id": self.variant.id, "quantity": qty})

    def _order(self, method):
        return self.client.post(reverse("orders:checkout"), {
            "address": self.address.pk, "payment_method": method, "note": "",
        })

    def test_guest_goes_to_login_and_returns_to_checkout(self):
        self._add()
        resp = self.client.get(reverse("cart:detail"))
        self.assertContains(resp, reverse("orders:checkout"))
        resp = self.client.get(reverse("orders:checkout"))
        login_url = f"{reverse('accounts:login')}?next={reverse('orders:checkout')}"
        self.assertRedirects(resp, login_url)
        resp = self.client.post(login_url, {"username": "a@b.com", "password": PW})
        self.assertRedirects(resp, reverse("orders:checkout"))
        resp = self.client.get(reverse("orders:checkout"))
        self.assertContains(resp, "Siyah Tayt")

    def test_page_shows_address_payment_options_and_totals(self):
        self.client.force_login(self.user)
        self._add()
        resp = self.client.get(reverse("orders:checkout"))
        self.assertContains(resp, "Cadde 1")
        self.assertContains(resp, "Havale / EFT")
        self.assertContains(resp, "Kapıda Ödeme")
        self.assertContains(resp, "249,90 ₺")   # havale toplamı
        self.assertContains(resp, "279,80 ₺")   # kapıda toplamı (+29,90)
        self.assertNotContains(resp, "TC Kimlik")
        self.assertNotContains(resp, "TCKN")

    def test_havale_order_shows_confirmation_and_empties_cart(self):
        self.client.force_login(self.user)
        self._add(2)
        resp = self._order(Order.PaymentMethod.HAVALE)
        order = Order.objects.get()
        self.assertRedirects(resp, reverse("orders:confirmation", args=[order.order_number]),
                             fetch_redirect_response=False)
        resp = self.client.get(resp["Location"])
        self.assertContains(resp, "Siparişiniz alındı")
        self.assertContains(resp, order.order_number)
        self.assertContains(resp, "IBAN")
        resp = self.client.get(reverse("cart:detail"))
        self.assertContains(resp, "Sepetiniz boş")

    def test_kapida_order_total_includes_fee_on_confirmation(self):
        self.client.force_login(self.user)
        self._add()
        resp = self._order(Order.PaymentMethod.KAPIDA)
        resp = self.client.get(resp["Location"])
        self.assertContains(resp, "Kapıda Ödeme")
        self.assertContains(resp, "29,90 ₺")
        self.assertContains(resp, "279,80 ₺")

    def test_viewing_an_old_confirmation_keeps_current_cart(self):
        self.client.force_login(self.user)
        self._add()
        resp = self._order(Order.PaymentMethod.HAVALE)
        url = resp["Location"]
        self.client.get(url)
        self._add()  # yeni alışveriş
        self.client.get(url)  # eski onay sayfası yeniden açılıyor
        resp = self.client.get(reverse("cart:detail"))
        self.assertContains(resp, "Siyah Tayt")

    def test_out_of_stock_shows_message_and_creates_no_order(self):
        self.client.force_login(self.user)
        self._add(3)
        ProductVariant.objects.filter(pk=self.variant.pk).update(stock=1)
        resp = self.client.post(reverse("orders:checkout"), {
            "address": self.address.pk, "payment_method": Order.PaymentMethod.HAVALE,
            "note": "",
        }, follow=True)
        self.assertEqual(Order.objects.count(), 0)
        self.assertContains(resp, "Siyah Tayt")
        self.assertContains(resp, "Stokta 1 adet kaldı")

    def test_cart_that_cannot_be_ordered_goes_back_to_the_cart(self):
        self.client.force_login(self.user)
        self._add(3)
        ProductVariant.objects.filter(pk=self.variant.pk).update(stock=1)
        resp = self.client.get(reverse("orders:checkout"))
        self.assertRedirects(resp, reverse("cart:detail"))

    def test_line_no_longer_on_sale_is_reported_on_the_way_back(self):
        self.client.force_login(self.user)
        self._add()
        ProductVariant.objects.filter(pk=self.variant.pk).update(is_active=False)
        resp = self.client.get(reverse("orders:checkout"), follow=True)
        self.assertContains(resp, "Siyah Tayt artık satışta değil")
