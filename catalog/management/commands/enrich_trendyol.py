"""Enrich already-imported products from their Trendyol detail pages.

The initial ``import_trendyol`` brings in one image + price per product from the
listing DOM. This command visits each product's detail page (which, unlike the
listing API, returns real HTML to plain ``requests``) and adds:

  * the full image gallery (up to 6 photos)
  * the specification table (Kumaş Tipi, Materyal, Kalıp, Desen, ...)
  * a short auto-generated Turkish blurb (Product.description)
  * real size variants (S/M, L/XL, 38, ...)

Idempotent and resumable: products that already have a gallery + attributes are
skipped unless ``--reimport`` is given.

    python manage.py enrich_trendyol
    python manage.py enrich_trendyol --limit 10
    python manage.py enrich_trendyol --dry-run
    python manage.py enrich_trendyol --reimport --only 1107955549
"""
import time

import requests
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.db import transaction

from catalog.importers import trendyol
from catalog.models import Product, ProductAttribute, ProductImage, ProductVariant, Size

MAX_IMAGES = 6
PAGE_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "tr-TR,tr;q=0.9,en;q=0.8",
    "Referer": "https://www.trendyol.com/",
}
IMG_HEADERS = {"User-Agent": PAGE_HEADERS["User-Agent"], "Referer": "https://www.trendyol.com/"}
MATERIAL_KEYS = ("kumaş tipi", "materyal")


class Command(BaseCommand):
    help = "Enrich products (gallery, specs, description, sizes) from Trendyol detail pages."

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=0, help="Only process the first N products")
        parser.add_argument("--only", default="", help="Only this trendyol_id")
        parser.add_argument("--dry-run", action="store_true", help="Report without writing")
        parser.add_argument("--reimport", action="store_true", help="Re-process already enriched products")
        parser.add_argument("--skip-images", action="store_true", help="Do not download gallery images")
        parser.add_argument("--update-price", action="store_true", help="Refresh base_price from the detail page")
        parser.add_argument(
            "--prices-only", action="store_true",
            help="Only refresh prices (fast; skips images/specs/sizes)",
        )
        parser.add_argument("--delay", type=float, default=0.4, help="Seconds to wait between products")

    def handle(self, *args, **opts):
        qs = Product.objects.exclude(trendyol_url="").exclude(trendyol_id__isnull=True).order_by("id")
        if opts["only"]:
            qs = qs.filter(trendyol_id=opts["only"])
        if opts["limit"]:
            qs = qs[: opts["limit"]]

        products = list(qs)
        total = len(products)
        self.stdout.write(f"{total} ürün zenginleştirilecek (dry-run={opts['dry_run']}).")

        done = skipped = failed = imgs = 0
        for i, product in enumerate(products, 1):
            already = product.attributes.exists() and product.images.count() > 1
            if not opts["prices_only"] and not opts["reimport"] and already:
                skipped += 1
                continue
            try:
                html = self._fetch(product.trendyol_url)
                parsed = trendyol.parse_detail(html)
                if opts["dry_run"]:
                    if opts["prices_only"]:
                        self.stdout.write(
                            f"  {i}/{total} {product.trendyol_id} | {product.base_price} -> {parsed['price']} TL"
                        )
                    else:
                        self.stdout.write(
                            f"  {i}/{total} {product.trendyol_id} | "
                            f"{len(parsed['gallery'])} görsel | {len(parsed['attributes'])} özellik | "
                            f"bedenler={parsed['sizes']}"
                        )
                else:
                    with transaction.atomic():
                        imgs += self._apply(product, parsed, opts)
                    done += 1
            except Exception as exc:  # keep going on a single bad page
                failed += 1
                self.stderr.write(self.style.WARNING(f"  ! {product.trendyol_id} atlandı: {exc}"))

            if i % 10 == 0 or i == total:
                self.stdout.write(f"  … {i}/{total} (işlendi={done}, atlandı={skipped}, hata={failed})")
                self.stdout.flush()
            if opts["delay"] and i < total:
                time.sleep(opts["delay"])

        if not opts["dry_run"]:
            self.stdout.write(self.style.SUCCESS(
                f"Bitti. {done} ürün zenginleştirildi, {imgs} görsel indirildi, "
                f"{skipped} atlandı (zaten zengin), {failed} hata."
            ))

    # ------------------------------------------------------------------ #
    def _fetch(self, url):
        last = "bilinmeyen hata"
        for attempt in range(3):
            try:
                resp = requests.get(url, headers=PAGE_HEADERS, timeout=25)
                if resp.status_code == 200 and "text/html" in resp.headers.get("content-type", ""):
                    return resp.text
                last = f"HTTP {resp.status_code}"
            except requests.RequestException as exc:
                last = str(exc)
            time.sleep(1.5 * (attempt + 1))
        raise RuntimeError(last)

    def _apply(self, product, parsed, opts):
        downloaded = 0

        # 0) price refresh (the only step in --prices-only mode)
        if (opts["update_price"] or opts["prices_only"]) and parsed["price"] and parsed["price"] > 0:
            if parsed["price"] != product.base_price:
                product.base_price = parsed["price"]
                product.save(update_fields=["base_price"])
        if opts["prices_only"]:
            return 0

        # 1) gallery — replace the single listing image with the full set
        if not opts["skip_images"] and parsed["gallery"]:
            for old in product.images.all():
                old.image.delete(save=False)
                old.delete()
            for idx, url in enumerate(parsed["gallery"][:MAX_IMAGES]):
                content = self._download(url)
                if content:
                    image = ProductImage(product=product, alt=product.title, order=idx)
                    image.image.save(f"{product.trendyol_id}-g{idx}.jpg", content, save=True)
                    downloaded += 1

        # 2) specification table
        if parsed["attributes"]:
            product.attributes.all().delete()
            ProductAttribute.objects.bulk_create([
                ProductAttribute(product=product, name=name[:80], value=value[:160], order=idx)
                for idx, (name, value) in enumerate(parsed["attributes"])
            ])

        # 3) material + auto description
        update_fields = []
        material = ", ".join(
            value for name, value in parsed["attributes"] if name.strip().lower() in MATERIAL_KEYS
        )
        if material:
            product.material = material[:200]
            update_fields.append("material")
        if parsed["attributes"] and (opts["reimport"] or not product.description.strip()):
            blurb = trendyol.build_description(product.title, parsed["attributes"])
            if blurb:
                product.description = blurb
                update_fields.append("description")
        if update_fields:
            product.save(update_fields=update_fields)

        # 4) real size variants
        if parsed["sizes"]:
            product.variants.filter(size__isnull=True).delete()
            for order, name in enumerate(parsed["sizes"]):
                size, _ = Size.objects.get_or_create(name=name[:20], defaults={"order": order})
                ProductVariant.objects.update_or_create(
                    product=product, size=size, color=None,
                    defaults={"stock": 10, "is_active": True},
                )

        return downloaded

    def _download(self, url):
        try:
            resp = requests.get(url, headers=IMG_HEADERS, timeout=20)
            if resp.ok and resp.headers.get("content-type", "").startswith("image"):
                return ContentFile(resp.content)
        except requests.RequestException:
            pass
        return None
