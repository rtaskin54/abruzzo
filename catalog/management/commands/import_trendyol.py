"""Import the Abruzzo catalog from a captured Trendyol JSON file.

Trendyol's storefront sits behind Cloudflare bot protection, so the product
data is captured once via a real browser session into a JSON file. This command
reads that file and upserts the catalog (idempotent on ``trendyol_id``),
downloading product images from the open Trendyol CDN.

    python manage.py import_trendyol --file catalog/importers/data/abruzzo_products.json
    python manage.py import_trendyol --dry-run
    python manage.py import_trendyol --limit 10
"""
from pathlib import Path

import requests
from django.conf import settings
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from catalog.importers import trendyol
from catalog.models import Category, Product, ProductImage, ProductVariant, Size

DEFAULT_FILE = Path(settings.BASE_DIR) / "catalog" / "importers" / "data" / "abruzzo_products.json"

IMG_HEADERS = {
    "User-Agent": (  # noqa: E501
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
    ),
    "Referer": "https://www.trendyol.com/",
}


class Command(BaseCommand):
    help = "Import the catalog from a captured Trendyol JSON file."

    def add_arguments(self, parser):
        parser.add_argument("--file", default=str(DEFAULT_FILE), help="Capture JSON path")
        parser.add_argument("--limit", type=int, default=0, help="Only import the first N products")
        parser.add_argument("--dry-run", action="store_true", help="Report without writing")
        parser.add_argument("--skip-images", action="store_true", help="Do not download images")
        parser.add_argument("--reimport-images", action="store_true", help="Re-download images even if present")

    def handle(self, *args, **opts):
        path = Path(opts["file"])
        if not path.exists():
            raise CommandError(
                f"Capture dosyası bulunamadı: {path}\n"
                "Önce ürünleri yakalayıp bu yola kaydedin (bkz. README / capture adımı)."
            )

        items = trendyol.load_capture(path)
        # Keep only Abruzzo's own products (drop cross-sell items from other sellers)
        items = [it for it in items if "1196260" in (it.get("trendyol_url") or "")]
        if opts["limit"]:
            items = items[: opts["limit"]]
        self.stdout.write(f"{len(items)} ürün işlenecek (dry-run={opts['dry_run']}).")

        created = updated = images = skipped = 0
        for it in items:
            if opts["dry_run"]:
                self.stdout.write(
                    f"  - {it['title'][:55]:55} | {it['base_price']:>9} TL | "
                    f"{(it['category'] or '-'):16} | {len(it['images'])} gorsel"
                )
                continue
            try:
                with transaction.atomic():
                    c, u, im = self._upsert(it, opts)
                    created += c
                    updated += u
                    images += im
            except Exception as exc:  # keep going on a single bad product
                skipped += 1
                self.stderr.write(self.style.WARNING(f"  ! {it['title'][:40]} atlandı: {exc}"))

        if not opts["dry_run"]:
            self.stdout.write(self.style.SUCCESS(
                f"Bitti. {created} yeni, {updated} güncellenen ürün, {images} görsel indirildi"
                f"{f', {skipped} atlandı' if skipped else ''}. "
                f"Toplam {Product.objects.count()} ürün, {ProductVariant.objects.count()} varyant."
            ))

    def _upsert(self, it, opts):
        category = None
        if it["category"]:
            category, _ = Category.objects.get_or_create(name=it["category"])

        product, was_created = Product.objects.update_or_create(
            trendyol_id=it["trendyol_id"],
            defaults={
                "title": it["title"],
                "base_price": it["base_price"],
                "category": category,
                "trendyol_url": it["trendyol_url"],
                "is_active": True,
            },
        )

        size = None
        if it["variant_value"] and not it["is_one_size"]:
            size, _ = Size.objects.get_or_create(name=it["variant_value"])
        ProductVariant.objects.update_or_create(
            product=product, size=size, color=None,
            defaults={"stock": it["stock"] or 10, "is_active": True},
        )

        downloaded = 0
        want_images = not opts["skip_images"] and (
            opts["reimport_images"] or not product.images.exists()
        )
        if want_images:
            if opts["reimport_images"]:
                product.images.all().delete()
            for i, url in enumerate(it["images"][:6]):
                content = self._download(url)
                if content:
                    image = ProductImage(product=product, alt=it["title"], order=i)
                    image.image.save(f"{product.trendyol_id}-{i}.jpg", content, save=True)
                    downloaded += 1

        return int(was_created), int(not was_created), downloaded

    def _download(self, url):
        try:
            resp = requests.get(url, headers=IMG_HEADERS, timeout=20)
            if resp.ok and resp.headers.get("content-type", "").startswith("image"):
                return ContentFile(resp.content)
        except requests.RequestException:
            pass
        return None
