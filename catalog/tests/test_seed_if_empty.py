from pathlib import Path

from django.core.management import call_command
from django.test import TestCase

from catalog.models import Product

TINY = str(Path(__file__).resolve().parent / "fixtures" / "seed_tiny.json")


class SeedIfEmptyTests(TestCase):
    def test_loads_when_catalog_empty(self):
        self.assertEqual(Product.objects.count(), 0)
        call_command("seed_if_empty", fixture=TINY)
        self.assertTrue(Product.objects.filter(slug="seed-test-urun").exists())

    def test_skips_when_catalog_not_empty(self):
        Product.objects.create(title="Var Olan", base_price="50.00")
        call_command("seed_if_empty", fixture=TINY)
        # tiny fixture YÜKLENMEMELİ
        self.assertFalse(Product.objects.filter(slug="seed-test-urun").exists())
        self.assertEqual(Product.objects.count(), 1)
