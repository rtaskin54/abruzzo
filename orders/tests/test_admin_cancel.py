"""Admin'de sipariş iptali stoğu iade eder (öykü 53). Seam: admin, Django test client."""
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from orders.models import Order

from .test_card_payment import CardOrderMixin

User = get_user_model()
ACTION = "cancel_with_stock_return"


@override_settings(BASIC_AUTH_PASSWORD="")
class AdminCancelTests(CardOrderMixin, TestCase):
    """CardOrderMixin: 5 stoklu varyanttan 2 adetlik PENDING kart siparişi (stok 3)."""

    def setUp(self):
        super().setUp()
        self.client.force_login(User.objects.create_superuser("admin", "admin@x.com", "x"))
        self.change_url = reverse("admin:orders_order_change", args=[self.order.pk])

    def status(self):
        self.order.refresh_from_db()
        return self.order.status

    def run_action(self, *orders):
        return self.client.post(reverse("admin:orders_order_changelist"), {
            "action": ACTION, "_selected_action": [o.pk for o in orders],
        }, follow=True)

    def change_form_data(self, **overrides):
        """Değişiklik formunu olduğu gibi geri gönderen POST verisi (+ değişiklikler)."""
        resp = self.client.get(self.change_url)
        data = {}
        form = resp.context["adminform"].form
        for name in form.fields:
            value = form[name].value()
            data[name] = "" if value is None else value
        for inline in resp.context["inline_admin_formsets"]:
            formset = inline.formset
            for key, value in formset.management_form.initial.items():
                data[f"{formset.prefix}-{key}"] = value
            for item_form in formset.forms:
                for name in item_form.fields:
                    value = item_form[name].value()
                    data[item_form.add_prefix(name)] = "" if value is None else value
        data.update(overrides)
        return data

    def save_change_form(self, **overrides):
        return self.client.post(self.change_url, self.change_form_data(**overrides), follow=True)

    # --- toplu işlem ---

    def test_action_cancels_pending_order_and_returns_stock(self):
        resp = self.run_action(self.order)
        self.assertContains(resp, "Seçili siparişleri iptal et (stok iade edilir)")
        self.assertEqual(self.status(), Order.Status.CANCELLED)
        self.assertEqual(self.stock(), 5)

    def test_action_twice_does_not_return_stock_twice(self):
        self.run_action(self.order)
        self.run_action(self.order)
        self.assertEqual(self.stock(), 5)

    def test_action_leaves_confirmed_order_and_says_so(self):
        Order.objects.filter(pk=self.order.pk).update(status=Order.Status.CONFIRMED)
        resp = self.run_action(self.order)
        self.assertContains(resp, "iptal edilemedi")
        self.assertEqual(self.status(), Order.Status.CONFIRMED)
        self.assertEqual(self.stock(), 3)

    # --- değişiklik formu ---

    def test_changing_status_to_cancelled_returns_stock_once(self):
        resp = self.save_change_form(status=Order.Status.CANCELLED, note="müşteri vazgeçti")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(self.status(), Order.Status.CANCELLED)
        self.assertEqual(self.order.note, "müşteri vazgeçti")  # diğer alanlar da kaydedilir
        self.assertEqual(self.stock(), 5)
        self.save_change_form(note="tekrar kaydedildi")
        self.assertEqual(self.stock(), 5)

    def test_confirmed_order_cannot_be_cancelled_from_change_form(self):
        Order.objects.filter(pk=self.order.pk).update(status=Order.Status.CONFIRMED)
        resp = self.save_change_form(status=Order.Status.CANCELLED)
        self.assertContains(resp, "Yalnızca ödeme bekleyen siparişler iptal edilebilir")
        self.assertEqual(self.status(), Order.Status.CONFIRMED)
        self.assertEqual(self.stock(), 3)

    def test_cancelled_order_cannot_be_reopened(self):
        # İade edilmiş stok yeniden düşülmez; yeniden açmak stoğu kaydırırdı.
        self.run_action(self.order)
        resp = self.save_change_form(status=Order.Status.PENDING)
        self.assertContains(resp, "İptal edilmiş sipariş yeniden açılamaz")
        self.assertEqual(self.status(), Order.Status.CANCELLED)
        self.assertEqual(self.stock(), 5)

    def test_other_status_changes_still_work(self):
        Order.objects.filter(pk=self.order.pk).update(status=Order.Status.CONFIRMED)
        self.save_change_form(status=Order.Status.SHIPPED)
        self.assertEqual(self.status(), Order.Status.SHIPPED)
        self.assertEqual(self.stock(), 3)
