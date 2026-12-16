"""Parayı geri veren çağrılar yalnızca izinli yerlerden yapılır.

iyzico'nun iptal ve iade uçlarını yalnızca orders/refunds.py çağırır; onu da yalnızca
orders/status.py'nin `refund` geçişi. Böylece her iade kilit, kayıt ve durum kuralından
geçer (docs/orders.md, Refunds). Testler ve .scratch/ (sandbox betikleri) kuralın dışındadır.
"""
import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase

ALLOWED_CALLERS = {
    "cancel_payment": "orders/refunds.py",
    "refund_transaction": "orders/refunds.py",
    "return_card_payment": "orders/status.py",
}
CALL = re.compile(r"(?<!def )\b(" + "|".join(ALLOWED_CALLERS) + r")\s*\(")
SKIP_DIRS = {"migrations", "tests", "venv", "node_modules", ".git", ".scratch", "__pycache__"}


def _sources():
    base = Path(settings.BASE_DIR)
    for path in base.rglob("*.py"):
        parts = path.relative_to(base).parts
        if not SKIP_DIRS.intersection(parts) and not path.name.startswith("test_"):
            yield path


class RefundCallerRuleTests(SimpleTestCase):
    def test_pattern_flags_calls_not_definitions(self):
        for line in (
            "reference = iyzico.cancel_payment(order.iyzico_payment_id, conversation_id=c)",
            "iyzico.refund_transaction(tx.transaction_id, tx.paid_price, conversation_id=c)",
            "refunds.return_card_payment(order)",
        ):
            self.assertRegex(line, CALL)
        for line in (
            "def cancel_payment(payment_id, *, conversation_id):",
            "def return_card_payment(order):",
            "`return_card_payment`'ı yalnızca orders/status.py çağırır",
        ):
            self.assertNotRegex(line, CALL)

    def test_money_is_returned_only_through_refunds_and_status(self):
        base = Path(settings.BASE_DIR)
        offenders = []
        for path in _sources():
            where = path.relative_to(base).as_posix()
            for no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                for match in CALL.finditer(line):
                    if ALLOWED_CALLERS[match.group(1)] != where:
                        offenders.append(f"{where}:{no}: {line.strip()}")
        self.assertEqual(
            offenders, [],
            "Para iadesi izinli yerin dışından çağrılmış. İadeyi status.refund(order) ile yap; "
            "iyzico'nun iptal/iade uçlarını yalnızca orders/refunds.py çağırır.",
        )
