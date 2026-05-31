# Abruzzo · E-Ticaret

network.com.tr'den ilham alan, **sıcak İtalyan editoryal minimalizmi** estetiğinde
bir kadın giyim e-ticaret sitesi. Django (template + admin) + Tailwind + HTMX + Alpine.

> **Faz 1 (MVP — bu sürüm):** katalog/vitrin — keşfet, filtrele, ara, favori, sepet.
> **Faz 2 (sonraki):** üyelik + ödeme (iyzico/PayTR) + sipariş + kargo.

## Kurulum

```bash
python -m venv venv
venv/Scripts/python.exe -m pip install -r requirements.txt   # Windows
# (macOS/Linux: source venv/bin/activate && pip install -r requirements.txt)

cp .env.example .env            # gerekirse değerleri düzenle
venv/Scripts/python.exe manage.py migrate
venv/Scripts/python.exe manage.py createsuperuser
```

## Çalıştırma

```bash
venv/Scripts/python.exe manage.py runserver
```

- Vitrin: <http://127.0.0.1:8000/>
- Yönetim (admin): <http://127.0.0.1:8000/admin/>

## Ürün verisi

**Demo verisi** (tasarımı denemek için, placeholder görsellerle):

```bash
venv/Scripts/python.exe manage.py seed_demo          # 13 örnek ürün
venv/Scripts/python.exe manage.py seed_demo --flush  # önce demo ürünleri sil
```

**Gerçek Trendyol verisi** (Cloudflare nedeniyle tek seferlik tarayıcı yakalaması):
bkz. [`catalog/importers/data/README.md`](catalog/importers/data/README.md). Özet:
tarayıcıda mağaza sayfasında konsol snippet'i çalıştır → `abruzzo_products.json` indir →
`catalog/importers/data/` içine koy →

```bash
venv/Scripts/python.exe manage.py import_trendyol            # idempotent
venv/Scripts/python.exe manage.py import_trendyol --dry-run  # önizleme
```

**Zenginleştirme** — `import_trendyol` listeden tek görsel + fiyat getirir. Ürün
*detay* sayfaları (liste API'sinin aksine düz `requests`'e gerçek HTML döner) gezilerek
tam galeri (≤6 foto), özellik tablosu (Kumaş Tipi, Materyal, Kalıp…), kısa otomatik
açıklama ve gerçek beden varyantları eklenir. İdempotent ve kaldığı yerden devam eder:

```bash
venv/Scripts/python.exe manage.py enrich_trendyol            # tümünü zenginleştir
venv/Scripts/python.exe manage.py enrich_trendyol --dry-run --limit 5
venv/Scripts/python.exe manage.py enrich_trendyol --reimport --only 1107955549
venv/Scripts/python.exe manage.py enrich_trendyol --prices-only   # sadece fiyatları tazele (hızlı)
```

**Küratörlük** — ana sayfa "Öne Çıkanlar" vitrini ve hero görseli için her kategoriden
en güçlü (stokta, en zengin galerili) ürünü öne çıkan işaretler. Tekrar çalıştırılabilir;
admin'den elle de düzenlenebilir.

```bash
venv/Scripts/python.exe manage.py curate_featured            # kategori başına 1 öne çıkan
venv/Scripts/python.exe manage.py curate_featured --per-category 2 --max 12
```

**Kategori gruplama** — düz gelen kategorileri header'da düzenli bir dropdown menü
için üst başlıklar altında toplar: `Üst Giyim` (Sweatshirt, Kazak & Triko, Bluz & Gömlek,
Tişört, Atlet & Büstiyer) ve `Alt Giyim` (Pantolon, Tayt); Elbise & Tulum, Bebek & Çocuk,
Diğer üst seviyede kalır. İdempotent — kategorileri slug'a göre eşler, ürünleri taşımaz.

```bash
venv/Scripts/python.exe manage.py group_categories            # grupla
venv/Scripts/python.exe manage.py group_categories --dry-run  # önizleme
```

## Testler

```bash
venv/Scripts/python.exe manage.py test     # model + sepet + Trendyol parser
```

## Proje yapısı

```
config/      Django ayarları, kök URL'ler, sitemap
catalog/     Category/Product/Variant/Image/Attribute/Color/Size; PLP, PDP, arama; admin;
             alt-kategori (Üst/Alt Giyim) dropdown navigasyonu;
             importers/ (Trendyol liste + detay parser) + management/commands
             (seed_demo, import_trendyol, enrich_trendyol, curate_featured, group_categories)
cart/        Oturum tabanlı Cart sınıfı + HTMX mini-sepet
core/        Ana sayfa, bilgi sayfaları (hakkımızda/iletişim/iade/kargo/SSS),
             HTMX e-bülten + iletişim formu (Subscriber/ContactMessage modelleri + admin),
             robots, sitemap
templates/   base + sayfalar + partial'lar (network estetiği)
static/      app.css (tasarım sistemi), favicon
```

## Teknoloji notları

- **Tasarım:** Tailwind (CDN, geliştirme) + özel `app.css`. Tipografi: Fraunces (başlık) +
  Jost (arayüz). Renk: sıcak krem + kiremit aksan + sıcak siyah.
- **Etkileşim:** HTMX (sepet/parça güncelleme), Alpine.js (galeri, beden/renk, menü, favori).
- **Favori:** localStorage (üyelik gerektirmez); sepet: oturum tabanlı.

## Üretime geçişte yapılacaklar (Faz 2 / prod)

- Tailwind'i CDN yerine derle (PostCSS/CLI); HTMX & Alpine'ı vendor + SRI ekle.
- `DEBUG=False`, gerçek `SECRET_KEY`, PostgreSQL (`DATABASE_URL`), S3/CDN medya, WhiteNoise.
- Üyelik, ödeme (iyzico/PayTR), sipariş, kargo (Faz 2).
