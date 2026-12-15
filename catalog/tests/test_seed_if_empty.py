import json
from io import StringIO
from pathlib import Path

from django.apps import apps
from django.core.management import call_command
from django.db.models import CharField
from django.test import TestCase

from catalog.models import Category, Product, ProductAttribute

TINY = str(Path(__file__).resolve().parent / "fixtures" / "seed_tiny.json")
DEMO_FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "catalog_demo.json"


class SeedIfEmptyTests(TestCase):
    def test_loads_when_catalog_empty(self):
        self.assertEqual(Product.objects.count(), 0)
        call_command("seed_if_empty", fixture=TINY, stdout=StringIO())
        self.assertTrue(Product.objects.filter(slug="seed-test-urun").exists())

    def test_skips_when_catalog_not_empty(self):
        Product.objects.create(title="Var Olan", base_price="50.00")
        call_command("seed_if_empty", fixture=TINY, stdout=StringIO())
        # tiny fixture YÜKLENMEMELİ
        self.assertFalse(Product.objects.filter(slug="seed-test-urun").exists())
        self.assertEqual(Product.objects.count(), 1)


class DemoFixtureTests(TestCase):
    """The committed fixture is the prepare_demo_catalog output (#33)."""

    def test_default_seed_loads_the_prepared_demo_catalog(self):
        call_command("seed_if_empty", stdout=StringIO())

        self.assertEqual(
            list(Category.objects.values_list("name", flat=True)),
            ["Sweatshirt", "Kazak & Triko", "Bluz & Gömlek", "Elbise & Tulum", "Pantolon", "Tayt", "Tişört & Atlet"],
        )
        self.assertEqual(Product.objects.filter(is_active=True).count(), 379)
        self.assertEqual(Product.objects.filter(is_active=False).count(), 27)
        self.assertFalse(ProductAttribute.objects.filter(name__in=["Kutu Durumu", "Renk"]).exists())

    def test_fixture_char_fields_fit_postgres_limits(self):
        # SQLite ignores max_length; Postgres rejects the row on deploy.
        data = json.loads(DEMO_FIXTURE.read_text(encoding="utf-8"))
        too_long = []
        for obj in data:
            model = apps.get_model(obj["model"])
            for name, value in obj["fields"].items():
                field = model._meta.get_field(name)
                if isinstance(field, CharField) and isinstance(value, str) and len(value) > field.max_length:
                    too_long.append((obj["model"], obj["pk"], name, len(value)))
        self.assertEqual(too_long, [])
