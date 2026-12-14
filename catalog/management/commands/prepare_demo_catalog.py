"""Prepare the imported catalog for the Demo (idempotent).

Runs, in order:
  1. hide products that don't belong in a women's-wear Demo (baby, byclasman, "Erkek")
     and the listed duplicate Trendyol listings (same product, same photos)
  2. delete the approved info-card images (size charts, logos, care cards)
  3. remap categories to the seven flat Demo categories
  4. apply the reviewed product-name CSV
  5. drop blacklisted spec rows (ProductAttribute)

    python manage.py prepare_demo_catalog
    python manage.py prepare_demo_catalog --write-names-csv [--force]
"""
import csv
import re
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from catalog.management.commands.set_category_intros import INTROS
from catalog.models import Category, Product, ProductAttribute, ProductImage

DATA_DIR = Path(__file__).resolve().parents[2] / "demo"

# "Bebek" as a product type, not the colour "Bebek Mavisi"/"Bebek Mavi".
HIDE_PATTERNS = [
    re.compile(r"\bbebek\b(?!\s+mavi)", re.IGNORECASE),
    re.compile(r"byclasman", re.IGNORECASE),
    re.compile(r"\bErkek\b"),
]

# The seven flat Demo categories, in display order: (slug, name).
DEMO_CATEGORIES = [
    ("sweatshirt", "Sweatshirt"),
    ("kazak-triko", "Kazak & Triko"),
    ("bluz-gomlek", "Bluz & Gömlek"),
    ("elbise-tulum", "Elbise & Tulum"),
    ("pantolon", "Pantolon"),
    ("tayt", "Tayt"),
    ("tisort-atlet", "Tişört & Atlet"),
]
# Old "Tişört" is renamed in place (keeps its pk) to become "Tişört & Atlet".
RENAMED = {"tisort": "tisort-atlet"}
# Old categories whose products move elsewhere before the category is deleted.
MERGED = {"atlet-bustiyer": "tisort-atlet", "diger": "sweatshirt"}
# "Bebek & Çocuk": the baby tees go to Tişört & Atlet (they're hidden anyway),
# the adult "Bebek Mavisi" sweatshirts that fell in by name go to Sweatshirt.
BABY_SLUG = "bebek-cocuk"
TEE_RX = re.compile(r"ti[şs][öo]rt", re.IGNORECASE)
EXTRA_INTROS = {
    "tisort-atlet": (
        "Gardırobun temeli: sade kesimler, hafif dokular. Tek başına ya da katmanlı giyilen tişört ve atletler."
    ),
}

# Spec rows that are wrong or useless to a shopper. "Renk" is the Trendyol
# filter colour (mostly "Beyaz", whatever the product); "Yıkama Talimatı" holds
# internal codes ("T44", "Type 1"); the rest are Trendyol taxonomy noise.
ATTRIBUTE_BLACKLIST = [
    "Kutu Durumu",
    "Renk",
    "Persona",
    "Sürdürülebilirlik Detayı",
    "Yıkama Talimatı",
    "Kemer/Kuşak Durumu",
    "Teknik",
]

# Rule-based name trimming. Only *proposes* names: the output CSV is reviewed by
# hand and committed, and the command applies the reviewed CSV.
NAME_NOISE = [  # removed wherever they appear (other brands, marketplace prefixes)
    "Genel Markalar Giyim",
    "byclasman",
    "KOZİA OUTDOORS",
    "UNCİA OUTDOORS",
    "AY MONTANA",
    "Abruzzo",
]
SEO_TAILS = [  # removed when they end the name (before an optional " - Renk")
    "Standart Fit Normal Kesim",
    "Nefes Alan Esnek",
    "Şık Modern",
    "Leg Warmer Ayak Isıtıcı",
]
_NOISE_RX = re.compile("|".join(re.escape(w) for w in NAME_NOISE), re.IGNORECASE)
_TAIL_RX = re.compile(r"\s+(?:" + "|".join(re.escape(t) for t in SEO_TAILS) + r")\s*$", re.IGNORECASE)
_FIRST_UPPER = {"i": "İ", "ı": "I"}


def propose_name(title: str) -> str:
    name = _NOISE_RX.sub(" ", title)
    base, sep, colour = name.partition(" - ")
    base = _TAIL_RX.sub("", " ".join(base.split()))
    name = " ".join((base + sep + colour).split())
    if name:
        name = _FIRST_UPPER.get(name[0], name[0].upper()) + name[1:]
    return name


class Command(BaseCommand):
    help = "Katalogu Demo'ya hazırlar: gizleme, bilgi kartı silme, kategori eşleme, ad CSV'si, özellik kara listesi."

    def add_arguments(self, parser):
        parser.add_argument("--info-cards", default=str(DATA_DIR / "bilgi_karti_gorselleri.txt"))
        parser.add_argument("--duplicates", default=str(DATA_DIR / "tekrar_eden_urunler.txt"))
        parser.add_argument("--names-csv", default=str(DATA_DIR / "ad_temizligi.csv"))
        parser.add_argument(
            "--write-names-csv",
            action="store_true",
            help="Katalogu değiştirmeden, kural tabanlı ad önerilerini --names-csv dosyasına yazar.",
        )
        parser.add_argument("--force", action="store_true", help="--write-names-csv: mevcut CSV'nin üzerine yaz")

    def handle(self, *args, **opts):
        if opts["write_names_csv"]:
            self.write_names_csv(Path(opts["names_csv"]), opts["force"])
            return
        with transaction.atomic():
            self.hide_products(opts["duplicates"])
            self.delete_info_cards(opts["info_cards"])
            self.remap_categories()
            self.apply_names(opts["names_csv"])
            self.drop_blacklisted_attributes()

    def hide_products(self, duplicates_path):
        ids = [
            p.pk
            for p in Product.objects.filter(is_active=True).only("pk", "title")
            if any(rx.search(p.title) for rx in HIDE_PATTERNS)
        ]
        # One trendyol_id per line; "#" starts a comment (whole line or trailing).
        duplicate_tids = {
            line.split("#", 1)[0].strip()
            for line in Path(duplicates_path).read_text(encoding="utf-8").splitlines()
        } - {""}
        ids += Product.objects.filter(is_active=True, trendyol_id__in=duplicate_tids).values_list("pk", flat=True)
        n = Product.objects.filter(pk__in=ids).update(is_active=False, is_featured=False)
        self.stdout.write(f"1. Gizlenen ürün: {n}")

    def delete_info_cards(self, path):
        names = {
            line.strip()
            for line in Path(path).read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.lstrip().startswith("#")
        }
        deleted = kept = 0
        touched = set()
        for img in ProductImage.objects.filter(image__in=names).order_by("product_id", "order", "id"):
            if img.product.images.count() <= 1:
                kept += 1
                self.stderr.write(self.style.WARNING(f"  ! son görsel korunuyor: {img.image.name}"))
                continue
            touched.add(img.product_id)
            img.delete()
            deleted += 1
        for product_id in touched:
            for order, img in enumerate(ProductImage.objects.filter(product_id=product_id)):
                if img.order != order:
                    ProductImage.objects.filter(pk=img.pk).update(order=order)
        self.stdout.write(f"2. Silinen bilgi kartı görseli: {deleted} (korunan son görsel: {kept})")

    def remap_categories(self):
        for old, new in RENAMED.items():
            cat = Category.objects.filter(slug=old).first()
            if cat and not Category.objects.filter(slug=new).exists():
                cat.slug = new
                cat.save(update_fields=["slug"])

        targets = {}
        for order, (slug, name) in enumerate(DEMO_CATEGORIES, 1):
            cat, _ = Category.objects.get_or_create(
                slug=slug, defaults={"name": name, "description": INTROS.get(slug, "")}
            )
            intro = EXTRA_INTROS.get(slug)
            cat.name, cat.parent, cat.order, cat.is_active = name, None, order, True
            if intro:
                cat.description = intro
            cat.save()
            targets[slug] = cat

        for old, new in MERGED.items():
            Product.objects.filter(category__slug=old).update(category=targets[new])
        for p in Product.objects.filter(category__slug=BABY_SLUG):
            target = targets["tisort-atlet" if TEE_RX.search(p.title) else "sweatshirt"]
            Product.objects.filter(pk=p.pk).update(category=target)

        leftovers = Category.objects.exclude(slug__in=targets)
        stray = Product.objects.filter(category__in=leftovers)
        if stray.exists():
            raise CommandError(
                "Eşlenmemiş kategoride ürün var: "
                + ", ".join(sorted(set(stray.values_list("category__slug", flat=True))))
            )
        n, _ = leftovers.delete()
        self.stdout.write(f"3. Kategoriler 7 tek seviyeye eşlendi (silinen eski kategori: {n})")

    def read_names(self, path):
        max_len = Product._meta.get_field("title").max_length
        names = {}
        with open(path, encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                new = (row.get("yeni_ad") or "").strip()
                if not new:
                    continue
                if len(new) > max_len:
                    raise CommandError(f"Ad {max_len} karakteri aşıyor ({row['trendyol_id']}): {new[:40]}…")
                names[row["trendyol_id"].strip()] = new
        return names

    def apply_names(self, path):
        names = self.read_names(path)
        changed = 0
        for p in Product.objects.filter(trendyol_id__in=names):
            new = names[p.trendyol_id]
            if p.title != new:
                # update(), not save(): keeps updated_at, so a rebuild dumps a byte-identical fixture
                Product.objects.filter(pk=p.pk).update(title=new)
                changed += 1
            p.images.exclude(alt=new).update(alt=new)
        missing = len(names) - Product.objects.filter(trendyol_id__in=names).count()
        if missing:
            self.stderr.write(self.style.WARNING(f"  ! CSV'de olup katalogda olmayan ürün: {missing}"))
        self.stdout.write(f"4. Ad CSV'si uygulandı (değişen ad: {changed})")

    def drop_blacklisted_attributes(self):
        n, _ = ProductAttribute.objects.filter(name__in=ATTRIBUTE_BLACKLIST).delete()
        self.stdout.write(f"5. Kara listedeki özellik satırı silindi: {n}")

    def write_names_csv(self, path, force):
        if path.exists() and not force:
            raise CommandError(f"{path} zaten var (elle gözden geçirilmiş olabilir). Üzerine yazmak için --force.")
        path.parent.mkdir(parents=True, exist_ok=True)
        rows = Product.objects.order_by("pk").values_list("trendyol_id", "title")
        changed = 0
        with open(path, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(["trendyol_id", "eski_ad", "yeni_ad"])
            for tid, title in rows:
                new = propose_name(title)
                changed += new != title
                w.writerow([tid, title, new])
        self.stdout.write(f"{path}: {len(rows)} satır yazıldı ({changed} ad kırpıldı). Gözden geçirip commit'leyin.")
