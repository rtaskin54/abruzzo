# Abruzzo Ücretsiz Demo Deploy — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Mevcut Abruzzo storefront'unu Render'a ücretsiz, işlevsel ve kalıcı bir demo olarak almak (gerçek 406 ürün + R2 media + Postgres), müşteri gösterimi için.

**Architecture:** Render web service (gunicorn) + Render Postgres (free) + Cloudflare R2 media (django-storages). Statik WhiteNoise manifest ile. Veri `dumpdata` fixture'ından `seed_if_empty` komutuyla bir kez yüklenir; media tek seferlik R2'ye sync edilir. Config env-driven; `DEBUG=False`'ta güvenlik ayarları devreye girer.

**Tech Stack:** Django 5.1, gunicorn, whitenoise, django-storages + boto3, psycopg2-binary, Cloudflare R2, Render Blueprint (`render.yaml`).

Spec: `docs/superpowers/specs/2026-06-02-demo-deploy-design.md`. Branch: `chore/demo-deploy`.

---

## Notlar (tüm görevler için)

- Python yorumlayıcı: `venv\Scripts\python.exe` (Windows). Bu plan komutlarda `python` yazar; lokalde `venv\Scripts\python.exe` kullan.
- Mevcut testler `DEBUG=True` + SQLite ile koşar; **prod dalları (R2/whitenoise-manifest/security) yalnız `DEBUG=False` veya R2 env varken aktifleşmeli** ki testler bozulmasın.
- Her görev sonunda `python manage.py test` yeşil kalmalı (118 test).

---

## Task 1: Production bağımlılıklarını aktifle

**Files:**
- Modify: `requirements.txt`

- [ ] **Step 1: `requirements.txt`'i güncelle**

`# --- Production extras (uncomment when deploying) ---` bloğunu şununla değiştir:

```
# --- Production / deploy ---
psycopg2-binary>=2.9
whitenoise>=6.6
gunicorn>=21.2
django-storages>=1.14
boto3>=1.34
```

- [ ] **Step 2: Lokalde kur (doğrulama)**

Run: `venv\Scripts\python.exe -m pip install -r requirements.txt`
Expected: whitenoise, django-storages, boto3, gunicorn, psycopg2-binary kurulur (hatasız).

- [ ] **Step 3: Import doğrula**

Run: `venv\Scripts\python.exe -c "import whitenoise, storages, boto3, gunicorn; print('ok')"`
Expected: `ok`

- [ ] **Step 4: Commit**

```bash
git add requirements.txt
git commit -m "build(deploy): aktif production bağımlılıkları (gunicorn, whitenoise, django-storages, boto3, psycopg2)"
```

---

## Task 2: settings.py — STORAGES, WhiteNoise, R2, güvenlik, e-posta

**Files:**
- Modify: `config/settings.py`

- [ ] **Step 1: WhiteNoise middleware ekle**

`MIDDLEWARE` listesinde `SecurityMiddleware`'den hemen SONRA satır ekle:

```python
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "django_htmx.middleware.HtmxMiddleware",
]
```

- [ ] **Step 2: E-posta bloğunu env-override edilebilir yap**

Mevcut `# --- Email ---` bloğunu (DEBUG if/else) şununla değiştir:

```python
# --- Email ---
# Demo: console backend (e-postalar log'a düşer, SMTP hesabı gerekmez).
# Prod (kalıcı): EMAIL_BACKEND env'den smtp'ye çevrilir + SMTP env'leri.
EMAIL_BACKEND = env(
    "EMAIL_BACKEND",
    default="django.core.mail.backends.console.EmailBackend"
    if DEBUG
    else "django.core.mail.backends.smtp.EmailBackend",
)
EMAIL_HOST = env("EMAIL_HOST", default="")
EMAIL_PORT = env.int("EMAIL_PORT", default=587)
EMAIL_HOST_USER = env("EMAIL_HOST_USER", default="")
EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD", default="")
EMAIL_USE_TLS = env.bool("EMAIL_USE_TLS", default=True)
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", default="Abruzzo <noreply@abruzzo.local>")
```

- [ ] **Step 3: STORAGES + R2 bloğu ekle**

`# --- Static & media ---` bloğunun ALTINA (MEDIA_ROOT satırından sonra) ekle:

```python
# --- Storage backends (Django 5 STORAGES) ---
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}
# Prod statik: WhiteNoise sıkıştırılmış + hash'li manifest (yalnız DEBUG=False).
if not DEBUG:
    STORAGES["staticfiles"]["BACKEND"] = "whitenoise.storage.CompressedManifestStaticFilesStorage"

# Media: S3-uyumlu (Cloudflare R2) — yalnız bucket env'i verildiyse, aksi halde dosya sistemi.
AWS_STORAGE_BUCKET_NAME = env("AWS_STORAGE_BUCKET_NAME", default="")
if AWS_STORAGE_BUCKET_NAME:
    STORAGES["default"] = {"BACKEND": "storages.backends.s3.S3Storage"}
    AWS_S3_ENDPOINT_URL = env("AWS_S3_ENDPOINT_URL")
    AWS_ACCESS_KEY_ID = env("AWS_ACCESS_KEY_ID")
    AWS_SECRET_ACCESS_KEY = env("AWS_SECRET_ACCESS_KEY")
    AWS_S3_REGION_NAME = env("AWS_S3_REGION_NAME", default="auto")
    AWS_QUERYSTRING_AUTH = False          # imzasız, public-read media URL'leri
    AWS_S3_FILE_OVERWRITE = False
    _custom_domain = env("AWS_S3_CUSTOM_DOMAIN", default="")
    if _custom_domain:
        AWS_S3_CUSTOM_DOMAIN = _custom_domain
    # easy-thumbnails üretilen thumbnail'ları da default (R2) storage'a yazsın
    THUMBNAIL_DEFAULT_STORAGE_ALIAS = "default"
```

- [ ] **Step 4: Güvenlik bloğu ekle**

Dosya sonuna (Trendyol bloğundan önce ya da sonra) ekle:

```python
# --- Security (yalnız DEBUG=False; Render TLS'i proxy'de sonlandırır) ---
if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_CONTENT_TYPE_NOSNIFF = True
    SECURE_HSTS_SECONDS = env.int("SECURE_HSTS_SECONDS", default=3600)  # demo'da kısa
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    CSRF_TRUSTED_ORIGINS = env.list(
        "CSRF_TRUSTED_ORIGINS", default=["https://*.onrender.com"]
    )
```

- [ ] **Step 5: Mevcut testler bozulmadı (DEBUG=True yolu)**

Run: `venv\Scripts\python.exe manage.py test`
Expected: `Ran 118 tests ... OK` (R2/manifest/security dalları DEBUG=True'da kapalı olduğundan etkilenmez).

- [ ] **Step 6: System check temiz**

Run: `venv\Scripts\python.exe manage.py check`
Expected: `System check identified no issues`.

- [ ] **Step 7: Commit**

```bash
git add config/settings.py
git commit -m "feat(deploy): STORAGES (R2 media + whitenoise statik), prod güvenlik ayarları, env-override e-posta"
```

---

## Task 3: `manage.py check --deploy` ve collectstatic doğrulaması (DEBUG=False)

**Files:** (sadece doğrulama; gerekirse statik referans düzeltmesi)

- [ ] **Step 1: Geçici prod ortamıyla deploy-check**

Run (PowerShell, tek satır):
`$env:DEBUG="False"; $env:SECRET_KEY="x"; $env:ALLOWED_HOSTS="example.com"; venv\Scripts\python.exe manage.py check --deploy; Remove-Item Env:DEBUG,Env:SECRET_KEY,Env:ALLOWED_HOSTS`
Expected: SSL/HSTS/cookie uyarıları **görünmemeli** (ayarladık). Kalan uyarı varsa (örn. SECRET_KEY zayıf) not et; demo için kritik değil.

- [ ] **Step 2: collectstatic + manifest build (DEBUG=False)**

Run (PowerShell):
`$env:DEBUG="False"; $env:SECRET_KEY="x"; $env:ALLOWED_HOSTS="example.com"; venv\Scripts\python.exe manage.py collectstatic --noinput; Remove-Item Env:DEBUG,Env:SECRET_KEY,Env:ALLOWED_HOSTS`
Expected: `staticfiles/` oluşur, manifest hatasız. **Hata "Missing staticfiles manifest entry"** çıkarsa → ilgili template `{% static %}` referansı eksik dosyaya işaret ediyordur; o statik dosyayı `static/`'e ekle veya referansı düzelt, tekrar koş.

- [ ] **Step 3: staticfiles/ gitignore'da mı doğrula**

Run: `git check-ignore staticfiles`
Expected: `staticfiles` (zaten ignore'da; commit edilmez).

- [ ] **Step 4 (varsa düzeltme): Commit**

Yalnız Step 2'de statik düzeltme gerektiyse:
```bash
git add static/ templates/
git commit -m "fix(static): collectstatic manifest için eksik statik referansı düzelt"
```
Düzeltme gerekmediyse bu görevde commit yok.

---

## Task 4: `seed_if_empty` yönetim komutu (TDD)

Build sırasında veriyi yalnız katalog boşsa yükler (kullanıcı kayıt/siparişlerini ezmez).

**Files:**
- Create: `catalog/management/commands/seed_if_empty.py`
- Create: `catalog/tests/fixtures/seed_tiny.json` (test için minik fixture)
- Create test: `catalog/tests/test_seed_if_empty.py`

- [ ] **Step 1: Minik test fixture'ı oluştur** (`catalog/tests/fixtures/seed_tiny.json`)

```json
[
  {"model": "catalog.product", "pk": 990001, "fields": {"title": "Seed Test Ürün", "slug": "seed-test-urun", "base_price": "100.00", "is_active": true}}
]
```

- [ ] **Step 2: Failing test yaz** (`catalog/tests/test_seed_if_empty.py`)

```python
from pathlib import Path

from django.core.management import call_command
from django.test import TestCase

from catalog.models import Product

TINY = str(Path(__file__).resolve().parent / "fixtures" / "seed_tiny.json")


class SeedIfEmptyTests(TestCase):
    def test_loads_when_catalog_empty(self):
        self.assertEqual(Product.objects.count(), 0)
        call_command("seed_if_empty", fixture=TINY)
        self.assertTrue(Product.objects.filter(slug="seed-test-urun").exists())

    def test_skips_when_catalog_not_empty(self):
        Product.objects.create(title="Var Olan", base_price="50.00")
        call_command("seed_if_empty", fixture=TINY)
        # tiny fixture YÜKLENMEMELİ
        self.assertFalse(Product.objects.filter(slug="seed-test-urun").exists())
        self.assertEqual(Product.objects.count(), 1)
```

- [ ] **Step 3: Testi koş, FAIL gör**

Run: `venv\Scripts\python.exe manage.py test catalog.tests.test_seed_if_empty`
Expected: FAIL — `Unknown command: 'seed_if_empty'` / CommandError.

- [ ] **Step 4: Komutu yaz** (`catalog/management/commands/seed_if_empty.py`)

```python
"""Load the catalog fixture only if the catalog is empty (idempotent deploy seed).

    python manage.py seed_if_empty                 # loads 'catalog_demo'
    python manage.py seed_if_empty --fixture path  # loads a specific fixture
"""
from django.core.management import call_command
from django.core.management.base import BaseCommand

from catalog.models import Product


class Command(BaseCommand):
    help = "Katalog boşsa ürün fixture'ını yükler; doluysa hiçbir şey yapmaz."

    def add_arguments(self, parser):
        parser.add_argument("--fixture", default="catalog_demo")

    def handle(self, *args, **options):
        if Product.objects.exists():
            self.stdout.write("Katalog dolu — seed atlandı.")
            return
        fixture = options["fixture"]
        self.stdout.write(f"Katalog boş — {fixture} yükleniyor…")
        call_command("loaddata", fixture)
        self.stdout.write(self.style.SUCCESS(f"{Product.objects.count()} ürün yüklendi."))
```

- [ ] **Step 5: Testi koş, PASS gör**

Run: `venv\Scripts\python.exe manage.py test catalog.tests.test_seed_if_empty`
Expected: `Ran 2 tests ... OK`.

- [ ] **Step 6: Commit**

```bash
git add catalog/management/commands/seed_if_empty.py catalog/tests/test_seed_if_empty.py catalog/tests/fixtures/seed_tiny.json
git commit -m "feat(deploy): seed_if_empty komutu — katalog boşsa fixture yükle (TDD)"
```

---

## Task 5: Gerçek katalog fixture'ını üret (`catalog_demo.json`)

Lokal SQLite'taki gerçek 406 ürünü fixture'a aktarır (Favorite hariç — kullanıcıya bağlı).

**Files:**
- Create: `catalog/fixtures/catalog_demo.json` (loaddata isimle bulsun diye app fixtures dizini)

- [ ] **Step 1: fixtures dizinini oluştur**

Run: `mkdir catalog\fixtures` (zaten varsa atla)

- [ ] **Step 2: dumpdata ile fixture üret**

Run (tek satır):
`venv\Scripts\python.exe manage.py dumpdata catalog --exclude catalog.Favorite --indent 2 -o catalog/fixtures/catalog_demo.json`
Expected: dosya oluşur (birkaç MB).

- [ ] **Step 3: Fixture'ı doğrula (ürün sayısı)**

Run: `venv\Scripts\python.exe -c "import json; d=json.load(open('catalog/fixtures/catalog_demo.json', encoding='utf-8')); print(sum(1 for o in d if o['model']=='catalog.product'), 'ürün;', len(d), 'kayıt')"`
Expected: ~`406 ürün; <çok daha fazla> kayıt` (varyant+görsel+özellik dahil).

- [ ] **Step 4: Boş DB'ye yüklenebilirlik testi (geçici test DB)**

Run: `venv\Scripts\python.exe manage.py test catalog.tests.test_seed_if_empty` (fixture app dizininde olduğundan `seed_if_empty` varsayılanı da artık çözülebilir; test yine tiny fixture kullanır, regresyon kontrolü)
Expected: `OK`.

- [ ] **Step 5: Fixture'ı git'e ekle (gitignore istisnası gerekebilir)**

Run: `git check-ignore catalog/fixtures/catalog_demo.json`
Expected: çıktı YOK (ignore değil). Eğer ignore'luysa `.gitignore`'a `!catalog/fixtures/catalog_demo.json` istisnası ekle.

- [ ] **Step 6: Commit**

```bash
git add catalog/fixtures/catalog_demo.json
git commit -m "data(deploy): gerçek 406 ürünlük katalog fixture'ı (demo seed)"
```

---

## Task 6: `render.yaml` blueprint

**Files:**
- Create: `render.yaml`

- [ ] **Step 1: `render.yaml` oluştur**

```yaml
databases:
  - name: abruzzo-db
    plan: free

services:
  - type: web
    name: abruzzo
    runtime: python
    plan: free
    buildCommand: |
      pip install -r requirements.txt
      python manage.py collectstatic --noinput
      python manage.py migrate --noinput
      python manage.py seed_if_empty
    startCommand: gunicorn config.wsgi:application
    healthCheckPath: /
    envVars:
      - key: PYTHON_VERSION
        value: 3.12.6
      - key: DEBUG
        value: "False"
      - key: SECRET_KEY
        generateValue: true
      - key: ALLOWED_HOSTS
        sync: false            # deploy sonrası gerçek host: <isim>.onrender.com
      - key: EMAIL_BACKEND
        value: django.core.mail.backends.console.EmailBackend
      - key: DATABASE_URL
        fromDatabase:
          name: abruzzo-db
          property: connectionString
      - key: AWS_STORAGE_BUCKET_NAME
        sync: false
      - key: AWS_S3_ENDPOINT_URL
        sync: false
      - key: AWS_ACCESS_KEY_ID
        sync: false
      - key: AWS_SECRET_ACCESS_KEY
        sync: false
```

- [ ] **Step 2: YAML geçerliliğini doğrula**

Run: `venv\Scripts\python.exe -c "import yaml; yaml.safe_load(open('render.yaml', encoding='utf-8')); print('valid yaml')"`
Expected: `valid yaml` (PyYAML venv'de yoksa: `venv\Scripts\python.exe -m pip install pyyaml` sonra tekrar).

- [ ] **Step 3: Commit**

```bash
git add render.yaml
git commit -m "feat(deploy): render.yaml blueprint (web + free postgres + R2 env)"
```

---

## Task 7: `.env.example` güncelle

**Files:**
- Modify: `.env.example`

- [ ] **Step 1: Prod/R2 env'lerini ekle**

`.env.example` sonuna ekle:

```
# --- Production / deploy (Render) ---
# DEBUG=False
# ALLOWED_HOSTS=abruzzo.onrender.com
# CSRF_TRUSTED_ORIGINS=https://abruzzo.onrender.com
# SECURE_HSTS_SECONDS=3600
# EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend   # demo: log'a yaz

# --- Media: Cloudflare R2 (S3-uyumlu) ---
# AWS_STORAGE_BUCKET_NAME=abruzzo-media
# AWS_S3_ENDPOINT_URL=https://<accountid>.r2.cloudflarestorage.com
# AWS_ACCESS_KEY_ID=
# AWS_SECRET_ACCESS_KEY=
# AWS_S3_REGION_NAME=auto
# AWS_S3_CUSTOM_DOMAIN=        # opsiyonel: ileride R2 önünde CDN/özel alan adı
```

- [ ] **Step 2: Commit**

```bash
git add .env.example
git commit -m "docs(deploy): .env.example'a R2 + prod env'leri"
```

---

## Task 8: CI'da prod config'in import edildiğini doğrula (regresyon kapısı)

Mevcut CI (E2E) zaten testleri koşuyor. Bu görev push edip CI'nin hâlâ yeşil olduğunu garanti eder.

- [ ] **Step 1: Branch'i push et**

```bash
git push -u origin chore/demo-deploy
```

- [ ] **Step 2: PR aç**

```bash
gh pr create --base main --head chore/demo-deploy --title "chore: ücretsiz demo deploy altyapısı (Render + R2 + Postgres)" --body "Spec/plan: docs/superpowers. Config + seed komutu + render.yaml + fixture. Deploy adımları (R2/Render hesabı) PR sonrası manuel."
```

- [ ] **Step 3: CI'yı izle**

Run: `gh run watch $(gh run list --branch chore/demo-deploy --limit 1 --json databaseId -q '.[0].databaseId') --exit-status`
Expected: `completed / success` (118 test + E2E yeşil — config değişiklikleri DEBUG=True test yolunu bozmadı).

---

## Task 9: Cloudflare R2 kurulumu + media sync (KULLANICI AKSİYONU)

> Bu görev kullanıcının Cloudflare hesabını ve lokal media'sını gerektirir. Komutlar kullanıcı tarafından `! <komut>` ile veya kendi terminalinde çalıştırılır.

- [ ] **Step 1: R2 bucket + API token oluştur**

Cloudflare dashboard → R2 → "Create bucket" (`abruzzo-media`). Sonra R2 → "Manage API Tokens" → S3 Auth için Access Key ID + Secret oluştur. Account endpoint'i not et: `https://<accountid>.r2.cloudflarestorage.com`.

- [ ] **Step 2: Bucket'ı public-read yap**

Bucket → Settings → Public access: R2.dev alt alan adını aç (veya özel alan adı). Bu URL'ler `AWS_S3_CUSTOM_DOMAIN` ya da varsayılan endpoint ile servis edilecek. (Demo için R2.dev public URL yeterli.)

- [ ] **Step 3: rclone ile lokal media'yı yükle**

`rclone` kur (https://rclone.org/downloads/). `rclone config` ile bir `r2` remote tanımla (provider: Cloudflare R2, access key/secret, endpoint). Sonra:
```bash
rclone sync media r2:abruzzo-media --progress
```
Expected: 1824 dosya (~577MB) R2'ye yüklenir; key yapısı `products/...` korunur.

- [ ] **Step 4: Yüklemeyi doğrula**

```bash
rclone size r2:abruzzo-media
```
Expected: ~1824 nesne / ~577 MB.

---

## Task 10: Render deploy + smoke test (KULLANICI AKSİYONU)

- [ ] **Step 1: Blueprint'ten oluştur**

Render dashboard → "New" → "Blueprint" → repo'yu seç (`chore/demo-deploy` merge sonrası `main`). Render `render.yaml`'ı okur, web service + Postgres oluşturur.

- [ ] **Step 2: Secret env'leri panele gir**

Web service → Environment: `AWS_STORAGE_BUCKET_NAME=abruzzo-media`, `AWS_S3_ENDPOINT_URL=https://<accountid>.r2.cloudflarestorage.com`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`. (Opsiyonel: `AWS_S3_CUSTOM_DOMAIN` = R2.dev public host.)

- [ ] **Step 3: ALLOWED_HOSTS'u gerçek host'a ayarla**

İlk deploy sonrası host belli olur (`abruzzo.onrender.com`). `ALLOWED_HOSTS=abruzzo.onrender.com` ve gerekiyorsa `CSRF_TRUSTED_ORIGINS=https://abruzzo.onrender.com` gir → manuel redeploy.

- [ ] **Step 4: İlk deploy ve build log'unu izle**

Build: `pip install` → `collectstatic` → `migrate` (Postgres'e tüm app'ler) → `seed_if_empty` (406 ürün loaddata). Start: `gunicorn`. Build log'unda "X ürün yüklendi" gör.

- [ ] **Step 5: Smoke checklist (canlı URL)**

- [ ] Ana sayfa açılıyor (hero + featured).
- [ ] PLP `/urunler/` ürünler + **R2 görselleri** yükleniyor.
- [ ] PDP galeri + beden + "Sepete Ekle".
- [ ] Kayıt → oto-login → Hesabım.
- [ ] Checkout → sipariş → onay (IBAN). E-posta Render log'unda.
- [ ] Favori (üye): kalp DB'ye yazıyor, reload'da dolu.
- [ ] `/admin/` giriş (önce `createsuperuser`: Render Shell'den `python manage.py createsuperuser`).

- [ ] **Step 6: Müşteriye linki paylaş**

Not: free web service ~30-50s cold start ile uyanır; ilk açılış yavaş olabilir.

---

## Tamamlanma kriterleri

- Config + seed komutu + render.yaml + fixture main'de (PR merged), CI yeşil.
- R2'de 577MB media; Render'da canlı demo; smoke checklist ✓.
- Lokal geliştirme bozulmadı (`DEBUG=True` + SQLite, 118 test yeşil).
- Kalıcı faz (SMTP/CDN/domain/kart/Tailwind compile) ayrı iş olarak ertelenmiş.
