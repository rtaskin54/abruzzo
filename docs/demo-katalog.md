# Demo catalog

## Fixture flow
The catalog comes from a committed fixture, not from Trendyol. `catalog/demo/kaynak_katalog.json` is the raw 406-product import (input only; don't edit). `prepare_demo_catalog` (idempotent) turns it into the Demo catalog: hides baby/men/other-brand products and the duplicate Trendyol listings in `catalog/demo/tekrar_eden_urunler.txt` (`is_active=False`), deletes the info-card images listed in `catalog/demo/bilgi_karti_gorselleri.txt`, remaps to the seven flat categories, applies the human-reviewed names in `catalog/demo/ad_temizligi.csv`, and drops blacklisted spec rows. Its output is dumped to `catalog/fixtures/catalog_demo.json`, which `seed_if_empty` loads on an empty DB (locally and in Render's startCommand). To regenerate after editing the CSV, use a throwaway DB:

```bash
export DEBUG=True DATABASE_URL=sqlite:///_demo_build.sqlite3 PYTHONUTF8=1
venv/Scripts/python.exe manage.py migrate -v0
venv/Scripts/python.exe manage.py loaddata catalog/demo/kaynak_katalog.json
venv/Scripts/python.exe manage.py prepare_demo_catalog
venv/Scripts/python.exe manage.py dumpdata catalog --exclude catalog.Favorite --indent 2 -o catalog/fixtures/catalog_demo.json
rm -f _demo_build.sqlite3
```

## Trendyol data pipeline (historical)
How `kaynak_katalog.json` was originally built. The listing API is Cloudflare-blocked and detail pages now return 403, so `import_trendyol` / `enrich_trendyol` no longer run end-to-end; parsers live in `catalog/importers/`. `curate_featured` and `group_categories` predate the Demo: the storefront no longer shows "Öne Çıkanlar" or Üst/Alt Giyim grouping, so their output is cosmetic.
