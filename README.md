# Abruzzo · E-Ticaret Demo'su

Abruzzo kadın giyim markası için tıklanabilir bir Demo mağaza. Django (template + admin) +
Tailwind v4 + HTMX + Alpine. Vitrin, ürün detayı, favoriler, sepet, üyelik ve tek sayfalık
ödeme: Havale/EFT, Kapıda ödeme ve iyzico sandbox ile Kart. Demo tek paylaşılan parolayla
(Basic Auth) korunur ve arama motorlarına kapalıdır.

## Kurulum

```bash
python -m venv venv
venv/Scripts/python.exe -m pip install -r requirements.txt   # Windows
# (macOS/Linux: source venv/bin/activate && pip install -r requirements.txt)

cp .env.example .env            # DEBUG=True ile; gerekirse değerleri düzenle
venv/Scripts/python.exe manage.py migrate
venv/Scripts/python.exe manage.py seed_if_empty      # Demo katalogunu (fixture) yükler
venv/Scripts/python.exe manage.py createsuperuser
npm install                     # Tailwind CLI + Playwright
```

## Çalıştırma

```bash
venv/Scripts/python.exe manage.py runserver
npm run css:watch               # şablonlarda sınıf değiştirirken
```

- Vitrin: <http://127.0.0.1:8000/>
- Yönetim (admin): <http://127.0.0.1:8000/admin/>

Kart ödemesini yerelde denemek için `.env`'e iyzico sandbox anahtarlarını
(`IYZICO_API_KEY`, `IYZICO_SECRET_KEY`, gerekirse `IYZICO_SUBMERCHANT_KEY`) girin.
`BASIC_AUTH_PASSWORD` boşken parola kapısı kapalıdır.

## Ürün verisi

Katalog repoya işlenmiş bir fixture'dan gelir: `catalog/fixtures/catalog_demo.json`.
`seed_if_empty` onu yalnızca veritabanı boşsa yükler (Render'da da başlangıç komutunda).

Fixture, ham içe aktarmadan (`catalog/demo/kaynak_katalog.json`) idempotent
`prepare_demo_catalog` komutuyla üretilir: Demo'ya ait olmayan ürünleri gizler, bilgi kartı
görsellerini siler, 7 kategoriye eşler, elle gözden geçirilmiş `catalog/demo/ad_temizligi.csv`
adlarını uygular ve gereksiz özellik satırlarını atar. Yeniden üretme adımları
[docs/demo-katalog.md](docs/demo-katalog.md)'de.

## Komutlar

```bash
venv/Scripts/python.exe manage.py seed_if_empty         # boş DB'ye katalog fixture'ı
venv/Scripts/python.exe manage.py prepare_demo_catalog  # ham katalog -> Demo katalogu
venv/Scripts/python.exe manage.py ensure_superuser      # DJANGO_SUPERUSER_* env'lerinden admin
venv/Scripts/python.exe manage.py warm_thumbnails       # görsel varyantlarını üret / önbelleği ısıt
npm run css:build                                       # static/css/app.css (repoya işlenir)
```

## Testler

```bash
DEBUG=True venv/Scripts/python.exe manage.py test   # Django testleri
npm test                                            # Playwright: temel akış, masaüstü + mobil
```

## Proje yapısı

```
config/      ayarlar (env ile), kök URL'ler
catalog/     ürün modelleri, kategori/ürün/arama sayfaları, favoriler, Demo katalog komutları
cart/        oturum tabanlı sepet + sepet sayfası
orders/      sipariş, ödeme sayfası, iyzico istemcisi ve callback, admin iptali
accounts/    e-posta ile giriş, adres defteri, Hesabım
core/        ana sayfa, bilgi sayfaları, Basic Auth / noindex middleware, ücret kuralları
templates/   şablonlar
assets/      Tailwind kaynağı (app.css)
static/      derlenmiş CSS, vendored HTMX/Alpine
tests/       Playwright E2E
```

Mimari, tuzaklar ve deploy (Render + Neon Postgres + R2) ayrıntıları: [CLAUDE.md](CLAUDE.md).
