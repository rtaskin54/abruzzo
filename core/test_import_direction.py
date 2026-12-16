"""Uygulamalar arası içe aktarma yönü: orders, cart'ı ve core'u içe aktarabilir; tersi olmaz.

cart ve core, orders'tan bir şeye ihtiyaç duyduğunda orders onlara bağlanır
(örnek: cart.signals.before_pricing). Testler bu kuralın dışında.
"""
import ast
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase

# uygulama -> içe aktaramayacağı uygulamalar
FORBIDDEN = {
    "cart": {"orders"},
    "core": {"orders"},
}


def _is_test(path):
    return path.name == "tests.py" or path.name.startswith("test_") or "tests" in path.parts


def _imported_apps(path):
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield node.lineno, alias.name.split(".")[0]
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            yield node.lineno, node.module.split(".")[0]


class ImportDirectionTests(SimpleTestCase):
    def test_apps_import_only_downstream(self):
        base = Path(settings.BASE_DIR)
        violations = []
        for app, forbidden in FORBIDDEN.items():
            for path in (base / app).rglob("*.py"):
                rel = path.relative_to(base)
                if _is_test(rel) or "migrations" in rel.parts:
                    continue
                for lineno, imported in _imported_apps(path):
                    if imported in forbidden:
                        violations.append(f"{rel}:{lineno} imports {imported}")
        self.assertEqual(
            violations, [],
            "cart ve core, orders'ı içe aktarmaz; orders onlara bağlanır (signal).",
        )
