"""Admin sipariş durumunu yalnızca orders/status.py geçişleriyle değiştirir.

Seam: admin, Django test client. Geçiş kuralları test_status.py'de; burada yalnızca
admin'in durum alanını kapattığı ve eylemleri/düğmeleri modüle bağladığı sınanır.
"""
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from orders.admin import STATUS_BUTTON_PREFIX
from orders.models import Order

from .test_card_payment import CardOrderMixin

User = get_user_model()


@override_settings(BASIC_AUTH_PASSWORD="")
class AdminStatusTests(CardOrderMixin, TestCase):
    """CardOrderMixin: 5 stoklu varyanttan 2 adetlik, ödenmemiş PENDING kart siparişi."""

    def setUp(self):
        super().setUp()
        self.client.force_login(User.objects.create_superuser("admin", "admin@x.com", "x"))
        self.change_url = reverse("admin:orders_order_change", args=[self.order.pk])

    def status(self):
        self.order.refresh_from_db()
        return self.order.status

    def run_action(self, action, *orders):
        return self.client.post(reverse("admin:orders_order_changelist"), {
            "action": action, "_selected_action": [o.pk for o in orders],
        }, follow=True)

    def press(self, button, **fields):
        """Sipariş sayfasını olduğu gibi geri gönderir ve bir durum düğmesine basar."""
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
        data.update(fields)
        data[f"{STATUS_BUTTON_PREFIX}{button}"] = "x"
        return self.client.post(self.change_url, data, follow=True)

    def test_status_cannot_be_edited_directly(self):
        resp = self.client.get(self.change_url)
        self.assertNotIn("status", resp.context["adminform"].form.fields)

    def test_page_offers_only_allowed_transitions(self):
        resp = self.client.get(self.change_url)

        def button(name):
            return f'name="{STATUS_BUTTON_PREFIX}{name}"'
        self.assertContains(resp, button("cancel"))
        self.assertNotContains(resp, button("ship"))
        self.assertNotContains(resp, button("confirm_payment"))  # kart, ödeme kimliği yok

    def test_button_saves_the_form_then_applies_the_transition(self):
        resp = self.press("cancel", note="müşteri vazgeçti")
        self.assertContains(resp, "İptal et (stok iade edilir)")
        self.assertEqual(self.status(), Order.Status.CANCELLED)
        self.assertEqual(self.order.note, "müşteri vazgeçti")
        self.assertEqual(self.stock(), 5)

    def test_bulk_action_applies_allowed_and_reports_skipped(self):
        resp = self.run_action("status_cancel", self.order)
        self.assertEqual(self.status(), Order.Status.CANCELLED)
        self.assertEqual(self.stock(), 5)
        resp = self.run_action("status_cancel", self.order)
        self.assertContains(resp, "1 sipariş atlandı")
        self.assertEqual(self.stock(), 5)

    def test_every_transition_has_a_bulk_action(self):
        resp = self.client.get(reverse("admin:orders_order_changelist"))
        for name in ("confirm_payment", "ship", "deliver", "cancel"):
            self.assertContains(resp, f'value="status_{name}"')
