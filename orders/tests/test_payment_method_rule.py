"""Ödeme yöntemi farkları orders/payment_methods.py'deki politikada yaşar.

Şablonlar ve kod siparişe sorar (order.awaiting_online_payment,
order.awaiting_bank_transfer, order.payment_policy); payment_method'u bir değerle
== / != / in ile karşılaştırmaz. Sorgu filtreleri (payment_method=...) serbest.
"""
import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase

COMPARISON = re.compile(
    r"payment_method\s*(==|!=|\bnot\s+in\b|\bin\b)"
    r"|(==|!=)\s*[\w.\"']*payment_method\b"
)
SKIP_DIRS = {"tests", "migrations", "venv", "node_modules", ".git", "__pycache__"}


def _sources():
    base = Path(settings.BASE_DIR)
    yield from (base / "templates").rglob("*.html")
    yield from (base / "templates").rglob("*.txt")
    for path in base.rglob("*.py"):
        rel = path.relative_to(base)
        if SKIP_DIRS.intersection(rel.parts) or rel.name.startswith("test_"):
            continue
        yield path


class PaymentMethodComparisonRuleTests(SimpleTestCase):
    def test_pattern_flags_literal_comparisons(self):
        for line in (
            '{% if order.payment_method == "kart" %}',
            "if order.payment_method != Order.PaymentMethod.HAVALE:",
            'if "kart" == order.payment_method:',
            "if order.payment_method in (Order.PaymentMethod.KART,):",
        ):
            self.assertRegex(line, COMPARISON)
        for line in (
            "Order.objects.filter(payment_method=Order.PaymentMethod.KART)",
            "{{ order.get_payment_method_display }}",
            'payment_method=form.cleaned_data["payment_method"],',
        ):
            self.assertNotRegex(line, COMPARISON)

    def test_no_source_compares_payment_method_to_a_value(self):
        offenders = []
        for path in _sources():
            for no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                if COMPARISON.search(line):
                    offenders.append(f"{path.relative_to(settings.BASE_DIR)}:{no}: {line.strip()}")
        self.assertEqual(
            offenders, [],
            "payment_method değerle karşılaştırılmış. Siparişe sor (order.payment_policy, "
            "order.awaiting_online_payment, order.awaiting_bank_transfer) ya da "
            "orders/payment_methods.py'deki PaymentPolicy'ye bir alan ekle.",
        )
