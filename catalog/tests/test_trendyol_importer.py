from decimal import Decimal
from pathlib import Path

from django.test import SimpleTestCase

from catalog.importers import trendyol

FIXTURE = Path(__file__).parent / "fixtures" / "abruzzo_capture_sample.json"
DETAIL_FIXTURE = Path(__file__).parent / "fixtures" / "abruzzo_detail_sample.html"


class HiResTests(SimpleTestCase):
    def test_upgrades_render_width(self):
        url = "https://cdn.dsmcdn.com/mnresize/400/-/ty1/prod/x/1_org_zoom.jpg"
        self.assertIn("/mnresize/1200/-/", trendyol.hi_res(url))
        self.assertNotIn("/mnresize/400/-/", trendyol.hi_res(url))

    def test_custom_width(self):
        url = "https://cdn.dsmcdn.com/mnresize/400/-/a/1.jpg"
        self.assertIn("/mnresize/800/-/", trendyol.hi_res(url, 800))

    def test_handles_empty_and_unmatched(self):
        self.assertEqual(trendyol.hi_res(""), "")
        self.assertEqual(trendyol.hi_res("https://x/y.jpg"), "https://x/y.jpg")


class NormalizeTests(SimpleTestCase):
    def test_maps_core_fields(self):
        raw = {
            "id": 123, "name": "  Saten Bluz ", "url": "/abruzzo/x-p-123",
            "price": 314.1, "originalPrice": 349,
            "images": ["https://cdn/mnresize/400/-/a.jpg"],
            "category": "Bluz", "stock": 5, "variantValue": "38", "isOneSize": False,
        }
        n = trendyol.normalize(raw)
        self.assertEqual(n["trendyol_id"], "123")
        self.assertEqual(n["title"], "Saten Bluz")
        self.assertEqual(n["base_price"], Decimal("314.10"))
        self.assertEqual(n["original_price"], Decimal("349.00"))
        self.assertEqual(n["category"], "Bluz")
        self.assertEqual(n["stock"], 5)
        self.assertEqual(n["variant_value"], "38")
        self.assertTrue(n["trendyol_url"].startswith("https://www.trendyol.com/"))
        self.assertIn("/mnresize/1200/-/", n["images"][0])

    def test_falls_back_to_original_price(self):
        n = trendyol.normalize({"id": 1, "name": "X", "originalPrice": 100})
        self.assertEqual(n["base_price"], Decimal("100.00"))

    def test_defaults_stock_when_missing(self):
        n = trendyol.normalize({"id": 1, "name": "X"})
        self.assertEqual(n["stock"], 10)

    def test_rejects_unusable(self):
        self.assertIsNone(trendyol.normalize({"id": None, "name": ""}))
        self.assertIsNone(trendyol.normalize({"name": "no id"}))
        self.assertIsNone(trendyol.normalize({"id": 5, "name": ""}))


class LoadCaptureTests(SimpleTestCase):
    def test_loads_and_skips_unusable(self):
        items = trendyol.load_capture(FIXTURE)
        # fixture has 3 entries, one is unusable (id 0 / empty name)
        self.assertEqual(len(items), 2)
        self.assertTrue(all(i["title"] for i in items))
        self.assertTrue(all(i["base_price"] is not None for i in items))
        bluz = next(i for i in items if i["category"] == "Bluz")
        self.assertEqual(bluz["trendyol_id"], "1107955549")


class CategoryInferenceTests(SimpleTestCase):
    def test_infers_from_keywords(self):
        self.assertEqual(trendyol.infer_category("Capri Tayt Yüksek Bel"), "Tayt")
        self.assertEqual(trendyol.infer_category("Bebek Tişört 0-3 Yaş"), "Bebek & Çocuk")
        self.assertEqual(trendyol.infer_category("V Yaka Saten Bluz"), "Bluz & Gömlek")
        self.assertEqual(trendyol.infer_category("Boğazlı Triko Kazak"), "Kazak & Triko")
        self.assertEqual(trendyol.infer_category("Pileli Midi Etek"), "Etek")

    def test_unknown_defaults_to_diger(self):
        self.assertEqual(trendyol.infer_category("Şal Fular Aksesuar"), "Diğer")


class NormalizeExtraTests(SimpleTestCase):
    def test_strips_brand_prefix(self):
        n = trendyol.normalize({"id": 9, "name": "Abruzzo Saten Bluz"})
        self.assertEqual(n["title"], "Saten Bluz")

    def test_category_inferred_when_missing(self):
        n = trendyol.normalize({"id": 9, "name": "Yüksek Bel Tayt"})
        self.assertEqual(n["category"], "Tayt")


class ParseDetailTests(SimpleTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.html = DETAIL_FIXTURE.read_text(encoding="utf-8")
        cls.parsed = trendyol.parse_detail(cls.html)

    def test_gallery_unions_jsonld_and_state(self):
        gallery = self.parsed["gallery"]
        # JSON-LD has 3 unique urls; _product.images adds 1 new (and 1 dup) -> 4
        self.assertEqual(len(gallery), 4)
        self.assertEqual(len(set(gallery)), 4)
        # the /mnresize/400/-/ url is upgraded to 1200
        self.assertTrue(any("/mnresize/1200/-/" in u for u in gallery))
        self.assertFalse(any("/mnresize/400/-/" in u for u in gallery))
        # the state-only image (…/x/…) is present
        self.assertTrue(any("/x/1_org_zoom.jpg" in u for u in gallery))

    def test_gallery_from_state_only(self):
        # a page with no JSON-LD images still yields the _product gallery
        html = (
            '<html><body><script>window._product={"images":'
            '["https://cdn.dsmcdn.com/ty1/prod/q/1_org_zoom.jpg",'
            '"https://cdn.dsmcdn.com/ty2/prod/w/1_org_zoom.jpg"],'
            '"merchantListing":{"merchant":{"id":1196260}}};</script></body></html>'
        )
        parsed = trendyol.parse_detail(html)
        self.assertEqual(len(parsed["gallery"]), 2)

    def test_attributes_are_key_value_pairs(self):
        attrs = dict(self.parsed["attributes"])
        self.assertEqual(attrs["Kumaş Tipi"], "Örme")
        self.assertEqual(attrs["Materyal"], "Poliamid")
        self.assertEqual(attrs["Kalıp"], "Dar Kalıp")
        self.assertEqual(len(self.parsed["attributes"]), 5)

    def test_sizes_color_price_name(self):
        self.assertEqual(self.parsed["sizes"], ["S/M", "L/XL"])
        self.assertEqual(self.parsed["color"], "Siyah")
        self.assertEqual(self.parsed["price"], Decimal("564.30"))
        self.assertTrue(self.parsed["name"].startswith("Abruzzo Capri Tayt"))

    def test_handles_empty_html(self):
        empty = trendyol.parse_detail("")
        self.assertEqual(empty["gallery"], [])
        self.assertEqual(empty["attributes"], [])
        self.assertIsNone(empty["price"])


class BuildDescriptionTests(SimpleTestCase):
    def test_weaves_attributes_into_sentence(self):
        attrs = [("Kumaş Tipi", "Örme"), ("Materyal", "Poliamid"),
                 ("Kalıp", "Dar Kalıp"), ("Desen", "Düz")]
        desc = trendyol.build_description("Capri Tayt", attrs)
        self.assertIn("kumaş", desc.lower())
        self.assertIn("poliamid", desc.lower())
        self.assertIn("Dar Kalıp", desc)
        self.assertIn("Abruzzo", desc)
        self.assertEqual(desc[0], desc[0].upper())

    def test_empty_when_no_usable_attributes(self):
        self.assertEqual(trendyol.build_description("X", []), "")
        self.assertEqual(trendyol.build_description("X", [("Garanti", "")]), "")
