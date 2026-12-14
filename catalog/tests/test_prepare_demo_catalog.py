import csv
import shutil
import tempfile
from io import StringIO
from pathlib import Path

from django.core.management import CommandError, call_command
from django.test import TestCase

from catalog.models import Category, Product, ProductAttribute, ProductImage

TINY = str(Path(__file__).resolve().parent / "fixtures" / "prepare_demo_tiny.json")


class PrepareDemoCatalogTests(TestCase):
    fixtures = [TINY]

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.info_cards = self.tmp / "bilgi_kartlari.txt"
        self.info_cards.write_text("", encoding="utf-8")
        self.names_csv = self.tmp / "adlar.csv"
        self.write_names([])
        self.duplicates = self.tmp / "tekrarlar.txt"
        self.duplicates.write_text("", encoding="utf-8")

    def write_names(self, rows):
        with open(self.names_csv, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(["trendyol_id", "eski_ad", "yeni_ad"])
            w.writerows(rows)

    def run_command(self, **extra):
        out = StringIO()
        options = {
            "info_cards": str(self.info_cards),
            "names_csv": str(self.names_csv),
            "duplicates": str(self.duplicates),
            **extra,
        }
        call_command("prepare_demo_catalog", stdout=out, stderr=StringIO(), **options)
        return out.getvalue()

    def test_hides_baby_byclasman_and_erkek_products_without_deleting(self):
        self.run_command()

        hidden = set(Product.objects.filter(is_active=False).values_list("trendyol_id", flat=True))
        self.assertEqual(hidden, {"1001", "1002", "1003"})
        # "Bebek Mavisi" bir renk adıdır; ürün görünür kalır
        self.assertTrue(Product.objects.get(trendyol_id="1004").is_active)
        self.assertEqual(Product.objects.count(), 8)

    def test_hides_listed_duplicate_listings_without_deleting(self):
        self.duplicates.write_text(
            "# aynı fotoğraf, iki Trendyol ilanı\n1006  # 1005'in tekrarı\n\n1008\n", encoding="utf-8"
        )

        self.run_command()

        hidden = set(Product.objects.filter(is_active=False).values_list("trendyol_id", flat=True))
        self.assertEqual(hidden, {"1001", "1002", "1003", "1006", "1008"})
        self.assertEqual(Product.objects.count(), 8)

    def test_deletes_listed_info_cards_and_renumbers_remaining_images(self):
        self.info_cards.write_text(
            "# yorum satırı\nproducts/1007-g1.jpg\n\nproducts/1008-g0.jpg\n", encoding="utf-8"
        )

        self.run_command()

        tisort = Product.objects.get(trendyol_id="1007")
        self.assertEqual(
            [(i.image.name, i.order) for i in tisort.images.all()],
            [("products/1007-g0.jpg", 0), ("products/1007-g2.jpg", 1)],
        )
        # bir ürünün son görseli silinmez: hiçbir ürün görselsiz kalmaz
        self.assertEqual(Product.objects.get(trendyol_id="1008").images.count(), 1)

    def test_remaps_to_seven_flat_ordered_categories(self):
        self.run_command()

        self.assertEqual(
            list(Category.objects.values_list("name", "slug", "parent", "order")),
            [
                ("Sweatshirt", "sweatshirt", None, 1),
                ("Kazak & Triko", "kazak-triko", None, 2),
                ("Bluz & Gömlek", "bluz-gomlek", None, 3),
                ("Elbise & Tulum", "elbise-tulum", None, 4),
                ("Pantolon", "pantolon", None, 5),
                ("Tayt", "tayt", None, 6),
                ("Tişört & Atlet", "tisort-atlet", None, 7),
            ],
        )

        def cat(tid):
            return Product.objects.get(trendyol_id=tid).category.slug

        self.assertEqual(cat("1004"), "sweatshirt")  # Bebek & Çocuk'a yanlışlıkla düşen
        self.assertEqual(cat("1005"), "sweatshirt")  # Diğer
        self.assertEqual(cat("1006"), "tisort-atlet")  # Atlet & Büstiyer
        self.assertEqual(cat("1007"), "tisort-atlet")  # Tişört
        self.assertEqual(cat("1008"), "pantolon")
        self.assertEqual(cat("1001"), "tisort-atlet")  # gizli bebek tişörtü de kategorisiz kalmaz

    def test_applies_reviewed_names_from_csv(self):
        self.write_names([
            ["1007", "Ekru Bisiklet Yaka ... Normal Kesim", "Ekru Çizgili Kadın Tişört"],
            ["1008", "KOZİA OUTDOORS Genç Kız Süveter Renkli Yumuşacık", ""],
        ])

        self.run_command()

        tisort = Product.objects.get(trendyol_id="1007")
        self.assertEqual(tisort.title, "Ekru Çizgili Kadın Tişört")
        self.assertEqual({i.alt for i in tisort.images.all()}, {"Ekru Çizgili Kadın Tişört"})
        # boş yeni_ad = dokunma
        self.assertEqual(
            Product.objects.get(trendyol_id="1008").title,
            "KOZİA OUTDOORS Genç Kız Süveter Renkli Yumuşacık",
        )

    def test_rejects_names_longer_than_the_title_column(self):
        self.write_names([["1007", "x", "A" * 201]])

        with self.assertRaises(CommandError):
            self.run_command()
        self.assertTrue(Product.objects.get(trendyol_id="1007").title.startswith("Ekru"))

    def snapshot(self):
        return {
            "categories": list(Category.objects.values_list("pk", "name", "slug", "parent", "order", "description")),
            "products": list(
                Product.objects.order_by("pk").values_list(
                    "pk", "title", "is_active", "is_featured", "category__slug"
                )
            ),
            "images": list(ProductImage.objects.order_by("pk").values_list("pk", "product", "image", "order", "alt")),
            "attributes": list(ProductAttribute.objects.order_by("pk").values_list("pk", "name", "value")),
        }

    def test_running_twice_gives_the_same_catalog(self):
        self.info_cards.write_text("products/1007-g1.jpg\n", encoding="utf-8")
        self.write_names([["1002", "Genel Markalar Giyim ...", "Beyaz Kadın Hoodie Sweat"],
                          ["1007", "Ekru ...", "Ekru Çizgili Kadın Tişört"]])

        self.run_command()
        first = self.snapshot()
        self.run_command()

        self.assertEqual(self.snapshot(), first)

    def test_write_names_csv_proposes_rule_trimmed_names_for_review(self):
        target = self.tmp / "yeni.csv"

        self.run_command(write_names_csv=True, names_csv=str(target))

        with open(target, encoding="utf-8-sig", newline="") as f:
            rows = {r["trendyol_id"]: (r["eski_ad"], r["yeni_ad"]) for r in csv.DictReader(f)}
        self.assertEqual(len(rows), 8)
        self.assertEqual(rows["1002"][1], "Beyaz Kadın Hoodie Sweat")
        self.assertEqual(rows["1007"][1], "Ekru Bisiklet Yaka Kısa Kollu Çizgili Kadın Tişört Bluz")
        self.assertEqual(rows["1008"][1], "Genç Kız Süveter Renkli Yumuşacık")
        self.assertEqual(rows["1005"][1], "Unisex sütlükahve swaet")
        self.assertEqual(rows["1003"], ("Erkek 2 İplik Sweatshirt - Lacivert",) * 2)
        # CSV yazmak katalogu değiştirmez
        self.assertTrue(Product.objects.get(trendyol_id="1003").is_active)

    def test_write_names_csv_does_not_overwrite_reviewed_csv_without_force(self):
        self.write_names([["1007", "x", "Elle düzeltilmiş"]])

        with self.assertRaises(CommandError):
            self.run_command(write_names_csv=True)
        self.assertIn("Elle düzeltilmiş", self.names_csv.read_text(encoding="utf-8-sig"))

    def test_drops_blacklisted_spec_rows(self):
        self.run_command()

        tisort = Product.objects.get(trendyol_id="1007")
        self.assertEqual(
            list(tisort.attributes.values_list("name", "value")), [("Kumaş Tipi", "Örme")]
        )
