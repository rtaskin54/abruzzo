from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase
from django.urls import reverse

from accounts.models import Address
from catalog.models import Product, ProductVariant, Size
from orders.models import Order

User = get_user_model()
PW = "Str0ngPass!23"


class CheckoutTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="a@b.com", email="a@b.com", password=PW
        )
        self.size = Size.objects.create(name="M", order=1)
        self.product = Product.objects.create(title="Elbise", base_price=Decimal("200.00"))
        self.variant = ProductVariant.objects.create(
            product=self.product, size=self.size, stock=5, price=Decimal("200.00")
        )
        self.address = Address.objects.create(
            user=self.user, title="Ev", full_name="Ada L", phone="555",
            line1="Cadde 1", district="Kadıköy", city="İstanbul",
        )

    def _add_to_cart(self, qty=1):
        self.client.post(reverse("cart:add"),
                         {"variant_id": self.variant.id, "quantity": qty})

    def test_login_required(self):
        resp = self.client.get(reverse("orders:checkout"))
        self.assertRedirects(resp, f"/hesap/giris/?next={reverse('orders:checkout')}")

    def test_empty_cart_redirects_to_cart(self):
        self.client.force_login(self.user)
        resp = self.client.get(reverse("orders:checkout"))
        self.assertRedirects(resp, reverse("cart:detail"))

    def test_no_address_redirects_to_address_create(self):
        Address.objects.all().delete()
        self.client.force_login(self.user)
        self._add_to_cart()
        resp = self.client.get(reverse("orders:checkout"))
        expected = reverse("accounts:address_create") + f"?next={reverse('orders:checkout')}"
        self.assertRedirects(resp, expected, fetch_redirect_response=False)

    def test_get_renders_checkout(self):
        self.client.force_login(self.user)
        self._add_to_cart()
        resp = self.client.get(reverse("orders:checkout"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Elbise")

    def test_successful_order_clears_cart_and_emails(self):
        self.client.force_login(self.user)
        self._add_to_cart(qty=2)
        resp = self.client.post(reverse("orders:checkout"), {
            "address": self.address.pk,
            "payment_method": Order.PaymentMethod.HAVALE,
            "note": "",
        })
        order = Order.objects.get()
        self.assertRedirects(resp, reverse("orders:confirmation", args=[order.order_number]))
        self.assertEqual(order.items.count(), 1)
        self.variant.refresh_from_db()
        self.assertEqual(self.variant.stock, 3)
        # cart cleared once the result page is shown
        self.client.get(resp["Location"])
        resp2 = self.client.get(reverse("cart:detail"))
        self.assertContains(resp2, "Sepetiniz boş")
        # confirmation email sent
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn(order.order_number, mail.outbox[0].subject)
        self.assertIn("IBAN", mail.outbox[0].body)

    def test_kapida_confirmation_email_has_no_bank_info(self):
        self.client.force_login(self.user)
        self._add_to_cart(qty=1)
        self.client.post(reverse("orders:checkout"), {
            "address": self.address.pk,
            "payment_method": Order.PaymentMethod.KAPIDA,
            "note": "",
        })
        self.assertEqual(len(mail.outbox), 1)
        self.assertNotIn("IBAN", mail.outbox[0].body)

    def test_kapida_order_total_includes_cod_fee(self):
        self.client.force_login(self.user)
        self._add_to_cart(qty=1)
        self.client.post(reverse("orders:checkout"), {
            "address": self.address.pk,
            "payment_method": Order.PaymentMethod.KAPIDA,
            "note": "",
        })
        order = Order.objects.get()
        self.assertEqual(order.cod_fee, Decimal("29.90"))
        self.assertEqual(order.total, order.subtotal + order.shipping_cost + Decimal("29.90"))

    def test_insufficient_stock_redirects_with_error(self):
        self.client.force_login(self.user)
        self._add_to_cart(qty=5)
        ProductVariant.objects.filter(pk=self.variant.pk).update(stock=1)
        resp = self.client.post(reverse("orders:checkout"), {
            "address": self.address.pk,
            "payment_method": Order.PaymentMethod.KAPIDA,
            "note": "",
        }, follow=True)
        self.assertEqual(Order.objects.count(), 0)
        self.assertContains(resp, "Stokta 1 adet kaldı")
