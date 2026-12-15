"""Load the catalog fixture only if the catalog is empty (idempotent deploy seed).

    python manage.py seed_if_empty                 # loads 'catalog_demo'
    python manage.py seed_if_empty --fixture path  # loads a specific fixture
"""
from django.core.management import call_command
from django.core.management.base import BaseCommand

from catalog.models import Product


class Command(BaseCommand):
    help = "Katalog boşsa ürün fixture'ını yükler; doluysa hiçbir şey yapmaz."

    def add_arguments(self, parser):
        parser.add_argument("--fixture", default="catalog_demo")

    def handle(self, *args, **options):
        if Product.objects.exists():
            self.stdout.write("Katalog dolu — seed atlandı.")
            return
        fixture = options["fixture"]
        self.stdout.write(f"Katalog boş — {fixture} yükleniyor…")
        call_command("loaddata", fixture, stdout=self.stdout, stderr=self.stderr)
        self.stdout.write(self.style.SUCCESS(f"{Product.objects.count()} ürün yüklendi."))
