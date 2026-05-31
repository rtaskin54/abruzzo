"""Curate the homepage "Öne Çıkanlar" selection (and, via it, the hero image).

Picks the strongest product from each category — in stock, with the richest
photo gallery (tie-break: higher price) — and flags it ``is_featured``. This
gives a diverse, photogenic featured row spanning the catalog. Re-runnable;
clears the previous selection first. Curators can still override in the admin.

    python manage.py curate_featured
    python manage.py curate_featured --per-category 2 --max 12
"""
from django.core.management.base import BaseCommand
from django.db.models import Count

from catalog.models import Category, Product


class Command(BaseCommand):
    help = "Flag a diverse, photogenic set of products as featured for the homepage."

    def add_arguments(self, parser):
        parser.add_argument("--per-category", type=int, default=1, help="Top products per category")
        parser.add_argument("--max", type=int, default=12, help="Overall cap on featured products")
        parser.add_argument("--dry-run", action="store_true", help="Report without writing")

    def handle(self, *args, **opts):
        picks = []
        for category in Category.objects.filter(is_active=True, parent__isnull=True):
            best = (
                Product.objects.filter(is_active=True, category=category, variants__stock__gt=0)
                .annotate(n_images=Count("images", distinct=True))
                .filter(n_images__gt=0)
                .order_by("-n_images", "-base_price")
                .distinct()[: opts["per_category"]]
            )
            picks.extend(best)

        # richest galleries first, then capped
        picks = sorted(picks, key=lambda p: (p.images.count(), p.base_price), reverse=True)[: opts["max"]]

        self.stdout.write(f"{len(picks)} ürün öne çıkan olarak seçilecek (dry-run={opts['dry_run']}):")
        for p in picks:
            self.stdout.write(f"  - {p.images.count()} görsel | {p.base_price:>9} TL | {p.category} | {p.title[:45]}")

        if not opts["dry_run"]:
            Product.objects.filter(is_featured=True).update(is_featured=False)
            Product.objects.filter(id__in=[p.id for p in picks]).update(is_featured=True)
            self.stdout.write(self.style.SUCCESS(f"Bitti. {len(picks)} ürün öne çıkan olarak işaretlendi."))
