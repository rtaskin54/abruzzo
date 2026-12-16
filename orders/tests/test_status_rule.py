"""Sipariş durumu kuralları orders/status.py'de ve Order'ın sorgularında yaşar.

Şablonlar ve view'lar siparişe sorar (order.is_cancelled, order.awaiting_online_payment,
status.available_actions); durumu bir değerle == / != / in ile karşılaştırmaz.
Modeller, orders/status.py ve sorgu filtreleri (status=...) bu kuralın dışındadır.
"""
import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase

COMPARISON = re.compile(
    r"\.status\s*(==|!=|\bnot\s+in\b|\bin\b)"
    r"|(==|!=)\s*[\w.\"']*\.status\b"
)
SKIP_DIRS = {"migrations", "venv", "node_modules", ".git", "__pycache__"}


def _sources():
    base = Path(settings.BASE_DIR)
    yield from (base / "templates").rglob("*.html")
    yield from (base / "templates").rglob("*.txt")
    for path in base.rglob("views.py"):
        if not SKIP_DIRS.intersection(path.relative_to(base).parts):
            yield path


class OrderStatusComparisonRuleTests(SimpleTestCase):
    def test_pattern_flags_literal_comparisons(self):
        for line in (
            '{% if order.status == "cancelled" %}',
            "{% if order.status == 'cancelled' %} text-muted{% endif %}",
            "if order.status != Order.Status.CANCELLED:",
            "if Order.Status.SHIPPED == order.status:",
            "if order.status in (Order.Status.PENDING,):",
        ):
            self.assertRegex(line, COMPARISON)
        for line in (
            "Order.objects.filter(status=Order.Status.PENDING)",
            "{{ order.get_status_display }}",
            "response.status_code = 303",
            'if resp.status_code == 200:',
            '<div role="status">',
        ):
            self.assertNotRegex(line, COMPARISON)

    def test_no_template_or_view_compares_order_status_to_a_value(self):
        offenders = []
        for path in _sources():
            for no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                if COMPARISON.search(line):
                    offenders.append(f"{path.relative_to(settings.BASE_DIR)}:{no}: {line.strip()}")
        self.assertEqual(
            offenders, [],
            "Sipariş durumu değerle karşılaştırılmış. Siparişe sor (order.is_cancelled vb.) "
            "ya da geçiş kuralını orders/status.py'ye ekle.",
        )
