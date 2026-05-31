"""Seed the catalog with realistic demo products so the storefront can be built
and reviewed before the real Trendyol import is wired up.

Idempotent: safe to run repeatedly. Generates simple placeholder images with
Pillow so product grids and galleries render with real <img> layout.

    python manage.py seed_demo
    python manage.py seed_demo --flush   # delete demo products first
"""
from decimal import Decimal
from io import BytesIO

from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.db import transaction
from PIL import Image, ImageDraw, ImageFont

from catalog.models import Category, Color, Product, ProductImage, ProductVariant, Size

SIZES = ["34", "36", "38", "40", "42", "S", "M", "L", "XL"]

COLORS = [
    ("Siyah", "#1a1a1a"),
    ("Beyaz", "#f5f5f0"),
    ("Lacivert", "#1f2a44"),
    ("Bej", "#d8c9b0"),
    ("Yeşil", "#3f5d4e"),
    ("Bordo", "#5e1f2a"),
    ("Pembe", "#e3b9c4"),
    ("Mavi", "#3b5b8c"),
]

CATEGORIES = ["Elbise", "Bluz", "Tişört", "Tayt", "Kazak", "Etek"]

# (title, category, price, material, [color names], [size names], featured)
PRODUCTS = [
    ("Saten Midi Elbise", "Elbise", "1299.90", "%100 Polyester saten", ["Siyah", "Bordo", "Lacivert"], ["36", "38", "40", "42"], True),  # noqa: E501
    ("Çiçek Desenli Gömlek Elbise", "Elbise", "899.90", "%100 Viskon", ["Beyaz", "Mavi"], ["S", "M", "L"], True),
    ("Triko Kemerli Midi Elbise", "Elbise", "1099.90", "%50 Akrilik %50 Pamuk", ["Bej", "Siyah", "Yeşil"], ["S", "M", "L", "XL"], False),  # noqa: E501
    ("V Yaka Saten Bluz", "Bluz", "599.90", "%100 Polyester", ["Beyaz", "Siyah", "Pembe"], ["36", "38", "40"], True),
    ("Volanlı Şifon Bluz", "Bluz", "649.90", "%100 Polyester şifon", ["Bordo", "Lacivert"], ["S", "M", "L"], False),
    ("Basic Pamuklu Tişört", "Tişört", "299.90", "%100 Pamuk", ["Beyaz", "Siyah", "Yeşil", "Mavi"], ["S", "M", "L", "XL"], True),  # noqa: E501
    ("Baskılı Oversize Tişört", "Tişört", "399.90", "%100 Pamuk", ["Siyah", "Bej"], ["S", "M", "L"], False),
    ("Yüksek Bel Toparlayıcı Tayt", "Tayt", "449.90", "%92 Polyester %8 Elastan", ["Siyah", "Lacivert"], ["S", "M", "L", "XL"], True),  # noqa: E501
    ("Ribana Dokulu Tayt", "Tayt", "379.90", "%95 Pamuk %5 Elastan", ["Siyah", "Bej"], ["S", "M", "L"], False),
    ("Boğazlı Triko Kazak", "Kazak", "799.90", "%70 Akrilik %30 Yün", ["Bej", "Bordo", "Yeşil"], ["S", "M", "L"], True),
    ("Yumuşak Dokulu Oversize Kazak", "Kazak", "899.90", "%100 Akrilik", ["Lacivert", "Siyah"], ["S", "M", "L", "XL"], False),  # noqa: E501
    ("Pileli Midi Etek", "Etek", "699.90", "%100 Polyester", ["Siyah", "Bordo"], ["36", "38", "40", "42"], True),
    ("Deri Görünümlü Mini Etek", "Etek", "549.90", "Suni deri", ["Siyah", "Bej"], ["36", "38", "40"], False),
]

CARE = "30°C'de hassas yıkama. Ütü düşük ısıda. Kuru temizlemeye uygun değildir. Çamaşır suyu kullanmayınız."

HEX_RGB = {
    "Siyah": (38, 38, 38), "Beyaz": (235, 233, 226), "Lacivert": (31, 42, 68),
    "Bej": (216, 201, 176), "Yeşil": (63, 93, 78), "Bordo": (94, 31, 42),
    "Pembe": (227, 185, 196), "Mavi": (59, 91, 140),
}


def _font(size, bold=False):
    for path in (
        f"C:/Windows/Fonts/{'arialbd' if bold else 'arial'}.ttf",
        "/Library/Fonts/Arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ):
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def _center(draw, text, font, width, y, fill):
    try:
        w = draw.textlength(text, font=font)
    except Exception:
        w = len(text) * 12
    draw.text(((width - w) / 2, y), text, font=font, fill=fill)


def make_image(title, color_name):
    base = HEX_RGB.get(color_name, (220, 216, 210))
    # light tint background derived from the colour
    bg = tuple(min(255, int(c * 0.35 + 200 * 0.65)) for c in base)
    w, h = 800, 1100
    img = Image.new("RGB", (w, h), bg)
    d = ImageDraw.Draw(img)
    d.rectangle([36, 36, w - 36, h - 36], outline=(255, 255, 255), width=2)
    ink = (40, 40, 40) if sum(bg) > 380 else (245, 245, 240)
    _center(d, "ABRUZZO", _font(54, bold=True), w, h // 2 - 90, ink)
    _center(d, title.upper(), _font(28), w, h // 2 + 0, ink)
    _center(d, color_name, _font(24), w, h // 2 + 60, ink)
    buf = BytesIO()
    img.save(buf, "JPEG", quality=85)
    return ContentFile(buf.getvalue())


class Command(BaseCommand):
    help = "Seed the catalog with demo products."

    def add_arguments(self, parser):
        parser.add_argument("--flush", action="store_true", help="Delete demo products first")

    @transaction.atomic
    def handle(self, *args, **options):
        if options["flush"]:
            n, _ = Product.objects.filter(trendyol_id__isnull=True).delete()
            self.stdout.write(self.style.WARNING(f"Flushed demo products ({n} rows)."))

        sizes = {name: Size.objects.get_or_create(name=name, defaults={"order": i})[0]
                 for i, name in enumerate(SIZES)}
        colors = {name: Color.objects.get_or_create(name=name, defaults={"hex": hx})[0]
                  for name, hx in COLORS}
        categories = {name: Category.objects.get_or_create(name=name, defaults={"order": i})[0]
                      for i, name in enumerate(CATEGORIES)}

        created = 0
        for order, (title, cat, price, material, color_names, size_names, featured) in enumerate(PRODUCTS):
            product, was_created = Product.objects.get_or_create(
                title=title,
                defaults={
                    "category": categories[cat],
                    "base_price": Decimal(price),
                    "material": material,
                    "care_info": CARE,
                    "is_featured": featured,
                    "order": order,
                    "description": (
                        f"{title}, modern kesimi ve {material.lower()} dokusuyla "
                        "günlük ve özel kullanıma uygun şık bir parça. Abruzzo koleksiyonu."
                    ),
                },
            )
            if not was_created:
                continue
            created += 1

            # variants: every colour × every size
            for cname in color_names:
                for sname in size_names:
                    ProductVariant.objects.get_or_create(
                        product=product, size=sizes[sname], color=colors[cname],
                        defaults={"stock": 12, "is_active": True},
                    )
            # one gallery image per colour
            for i, cname in enumerate(color_names):
                img = make_image(title, cname)
                pi = ProductImage(product=product, alt=f"{title} - {cname}",
                                  color=colors[cname], order=i)
                pi.image.save(f"{product.slug}-{i}.jpg", img, save=True)

        self.stdout.write(self.style.SUCCESS(
            f"Seed complete. Created {created} new products "
            f"({Product.objects.count()} total, {ProductVariant.objects.count()} variants)."
        ))
