"""Flag the newest N products as 'Yeni' for the storefront card badge.

Because the catalog was bootstrapped in a single bulk import, every product
shares roughly the same ``created_at`` — so a naive "created in the last N days"
rule would badge the whole catalog. Instead we flag a bounded set: the newest N
products (by created_at, then id). Idempotent and re-runnable; the admin can
still toggle ``is_new`` by hand afterwards.

    python manage.py mark_new            # newest 24
    python manage.py mark_new --count 12
"""
from django.core.management.base import BaseCommand

from catalog.models import Product


class Command(BaseCommand):
    help = "Mark the newest N active products as 'Yeni' (clears the flag on the rest)."

    def add_arguments(self, parser):
        parser.add_argument("--count", type=int, default=24, help="How many newest products to flag")

    def handle(self, *args, **opts):
        count = opts["count"]
        newest_ids = list(
            Product.objects.filter(is_active=True)
            .order_by("-created_at", "-id")
            .values_list("id", flat=True)[:count]
        )
        Product.objects.filter(is_new=True).exclude(id__in=newest_ids).update(is_new=False)
        flagged = Product.objects.filter(id__in=newest_ids).update(is_new=True)
        self.stdout.write(self.style.SUCCESS(f"{flagged} ürün 'Yeni' işaretlendi (en yeni {count})."))
