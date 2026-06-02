# Abruzzo — Ücretsiz Demo Deploy (Render) · Tasarım

Tarih: 2026-06-02 · Önkoşul: Faz 2 tamam (accounts + orders + favorites, main'de). Stack: Django 5 (template + admin) + Tailwind (CDN) + HTMX + Alpine, Türkçe UI, env-driven (`django-environ`).

## 1. Amaç ve kapsam

Mevcut Abruzzo storefront'unu **müşteriye göstermek için ücretsiz, işlevsel ve kalıcı bir demo** olarak canlıya almak. Müşteri tasarımı + akışı (katalog, sepet, üyelik, checkout, sipariş, favori) gerçek 406 ürünlük dolu vitrinde test edebilmeli ve verdiği kayıt/sipariş inceleme süresince kalmalı. Müşteri OK verince kalıcı production'a (gerçek SMTP, özel alan adı, CDN, kart ödeme, Tailwind compile) geçilecek — bu spec o fazı KAPSAMAZ.

**Maliyet hedefi: 0₺.** Emek minimum. Media çözümü (R2) bilerek kalıcı-seviye seçildi ki sonra tekrar yapılmasın.

## 2. Kararlar (kullanıcı ile, 2026-06-02)

| Konu | Karar | Gerekçe |
|---|---|---|
| Hedef | Render'a ücretsiz, işlevsel deploy | PaaS en hızlı yol; deklaratif `render.yaml` git'te |
| PaaS | **Render** (Railway elendi) | `render.yaml` blueprint git'te, reproducible; olgun Django dokümanı |
| DB | **Render Postgres (free, 90 gün)** | Kayıt/sipariş kalıcı; `DATABASE_URL` zaten destekli |
| Media (577MB) | **Cloudflare R2 free tier** (`django-storages`+`boto3`) | 10GB + sıfır egress; ücretsiz **ve** kalıcı çözüm |
| Veri seed | **dumpdata fixture → loaddata** | Sunucuda Trendyol kazımak kırılgan |
| E-posta | demo'da **console backend** (env override) | SMTP hesabı gerektirmez; kayıt oto-login, sipariş onayı zaten loglanıyor |
| Tailwind | demo'da **CDN** kalır | Compile kalıcı faza ertelendi |

## 3. Topoloji

```
Render Web Service (gunicorn)  ──TLS (Render proxy)──>  ziyaretçi
        │
        ├── Render Postgres (free)        ← üyelik / sipariş / favori (kalıcı)
        ├── Cloudflare R2 (media)         ← 577MB ürün görselleri (django-storages)
        └── WhiteNoise                     ← kendi statiğimiz (app.css, fontlar, brand-assets)
```

Render TLS'i proxy'de sonlandırır → uygulama `X-Forwarded-Proto` görür (`SECURE_PROXY_SSL_HEADER` şart).

## 4. Değişiklikler

### 4.1 Bağımlılıklar (`requirements.txt`)
Yorumdan çıkar / ekle: `psycopg2-binary`, `gunicorn`, `whitenoise`, `django-storages`, `boto3`.

### 4.2 `config/settings.py`
- **STORAGES (Django 5):**
  - `default` (media) → `storages.backends.s3.S3Storage` (R2 endpoint, bucket, keys env'den).
  - `staticfiles` → `whitenoise.storage.CompressedManifestStaticFilesStorage`.
- **WhiteNoise middleware** (`SecurityMiddleware`'den hemen sonra).
- **R2 ayarları (env):** `AWS_S3_ENDPOINT_URL`, `AWS_STORAGE_BUCKET_NAME`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_S3_REGION_NAME=auto`, `AWS_QUERYSTRING_AUTH=False` (public-read media), `AWS_S3_CUSTOM_DOMAIN` (opsiyonel, sonradan CDN için).
- **Güvenlik (yalnız `not DEBUG`):** `SECURE_PROXY_SSL_HEADER=("HTTP_X_FORWARDED_PROTO","https")`, `SECURE_SSL_REDIRECT=True`, `SECURE_HSTS_SECONDS=3600` (demo'da kısa), `SECURE_HSTS_INCLUDE_SUBDOMAINS`, `SESSION_COOKIE_SECURE=True`, `CSRF_COOKIE_SECURE=True`, `SECURE_CONTENT_TYPE_NOSNIFF=True`.
- **Host/CSRF:** `ALLOWED_HOSTS` env'e Render host'u; `CSRF_TRUSTED_ORIGINS=["https://*.onrender.com"]` (env'den genişletilebilir).
- **E-posta override:** `EMAIL_BACKEND` env'den okunabilir olsun (demo'da `console`).

### 4.3 `render.yaml` (blueprint, repo kökü)
- **services: web** (Python env)
  - `buildCommand`: `pip install -r requirements.txt` → `python manage.py collectstatic --noinput` → `python manage.py migrate` → ilk-seed `loaddata` (idempotent guard'lı; bkz 4.4).
  - `startCommand`: `gunicorn config.wsgi:application`.
  - `envVars`: `DEBUG=False`, `ALLOWED_HOSTS`, `SECRET_KEY` (generateValue), `DATABASE_URL` (fromDatabase), `EMAIL_BACKEND=...console`, R2 anahtarları (sync:false → panelden), `PYTHON_VERSION`.
- **databases: abruzzo-db** (free plan).

### 4.4 Veri & media seed
- **Fixture:** lokalde `dumpdata catalog --indent 2 --natural-foreign > fixtures/catalog_demo.json` (Category, Color, Size, Product, ProductVariant, ProductImage, ProductAttribute — featured/kategori-grup durumu Product alanlarında taşınır). Commit edilir.
  - Boyut beklentisi birkaç MB; sığar. Görsel **içerik** değil, yalnız `image` yol/ad alanları gelir (dosyalar R2'de).
- **loaddata guard:** build'de `loaddata` yalnız katalog boşsa çalışsın (örn. küçük bir `seed_if_empty` yönetim komutu veya `Product.objects.exists()` kontrolü) — her deploy'da veriyi ezmesin, kullanıcı kayıt/siparişlerini korusun.
- **Media → R2 (tek seferlik, manuel):** `rclone` veya `aws s3 sync` ile lokal `media/` → R2 bucket (aynı key yapısı: `products/...`). DB'deki `ProductImage.image` yolları değişmez. easy-thumbnails cache dosyaları da yüklenebilir ya da R2'de ilk istekte yeniden üretilir (storage backend'e yazar).
- **Tek seferlik komutlar (deploy sonrası, opsiyonel):** `curate_featured`, `group_categories` zaten fixture durumuna yansıdığından tekrar gerekmez.

### 4.5 `.env.example` güncelle
R2 ve prod env'leri (yorumlu) eklenir: endpoint/bucket/keys, `EMAIL_BACKEND`, `CSRF_TRUSTED_ORIGINS`.

## 5. Akış (deploy)

1. R2 bucket + API token oluştur (Cloudflare, ücretsiz; kart sormaz).
2. Lokal `media/` → R2'ye sync (tek sefer).
3. `fixtures/catalog_demo.json` üret + commit; settings/render.yaml/requirements değişiklikleri commit.
4. Render'da blueprint'ten servis + DB oluştur; R2 secret'larını panele gir.
5. İlk deploy: build (install→collectstatic→migrate→seed_if_empty loaddata)→ start.
6. Smoke: ana sayfa, PLP, PDP (R2 görselleri), sepet, kayıt, checkout (sipariş), favori (üye), admin. E-postalar Render log'unda.

## 6. Test / doğrulama

- Mevcut **118 Django unit + E2E suite CI'da yeşil** kalmalı (config değişiklikleri testleri bozmamalı; testler `DEBUG`/SQLite ile koşar).
- Yeni: settings prod dalının import-edilebilirliği (ör. `manage.py check --deploy` lokalde `DEBUG=False` ile uyarısız/az-uyarılı).
- Deploy sonrası manuel smoke checklist (§5.6).

## 7. Riskler / notlar

- **Render free web service uyur** (inaktivite sonrası ~30-50s cold start) — demo için kabul; müşteriye not düşülür.
- **Postgres free 90 gün** — demo penceresi için yeterli; bitiminde kalıcı plana geçiş.
- **R2 public-read:** `AWS_QUERYSTRING_AUTH=False` ile media URL'leri imzasız; bucket public-read policy gerekir. Hassas dosya yok (yalnız ürün görselleri).
- **collectstatic + WhiteNoise manifest:** Tailwind CDN dışındaki tüm statik (app.css, fontlar, brand-assets) manifest'e girmeli; eksik referans build'i kırabilir → lokalde `collectstatic` denemesi.
- **HSTS demo'da kısa** (3600s) tutuldu ki alan adı/strateji değişince kilitlenme olmasın.
- **Migration:** Postgres'e ilk `migrate` tüm app'ler için (accounts/orders/catalog/...) çalışmalı.

## 8. Kalıcı faza ertelenenler (bu spec dışı)

Tailwind compile + SRI · gerçek SMTP (transactional) · özel alan adı · R2 önünde CDN · gerçek kart ödeme (iyzico/PayTR) · free-tier yükseltmeleri · log/monitoring.
