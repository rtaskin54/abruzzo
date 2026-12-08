# Mevcut kod tabanı hangi kararları zaten vermiş?

Type: research
Status: resolved
Blocked by: —

## Question

Repoda Mayıs 2026'dan beri var olan Django kodu (catalog, cart, orders, accounts, core, Render dağıtımı, Playwright testleri, abruzzo_products.json) haritadaki hangi kararları zaten uygulamış, hangileriyle çelişiyor, Demo'ya ne kadar yakın? Çıktı: karar karar uzlaştırma + açık biletlerin (05, 06, 07) güncellenmesi gerekip gerekmediği.

## Answer

Mevcut kod (Haziran 2026, 49 commit) Demo'nun büyük kısmını **zaten uyguluyor**. Harita sıfırdan inşa varsayımıyla çizilmişti; artık hedef "mevcut Demo'yu tamamlamak". Kaynaklar: `CLAUDE.md`, `README.md`, `docs/superpowers/specs/2026-06-02-demo-deploy-design.md`, `config/settings.py`, `render.yaml`.

**Hazır olanlar:** sade Django (≥5.1,<6) + şablonlar + HTMX + Alpine + Tailwind (CDN); `catalog` (kategori ağacı, ürün/varyant/beden/renk/görsel/özellik, PLP/PDP/arama/filtre), oturum tabanlı `cart`, `accounts` (varsayılan User + e-posta ile giriş, adres defteri), `orders` (atomik stok düşümü, `select_for_update`), favoriler, bilgi sayfaları, sitemap; 406 ürünlük gerçek katalog; 118 unit testi + Playwright E2E + CI; tasarım ("sıcak İtalyan editoryal minimalizm", Fraunces + Jost, krem/kiremit); Render + R2 dağıtım tasarımı.

**Kararlarla karşılaştırma:**

| Karar | Mevcut kod | Durum |
|---|---|---|
| 01 Ürün verisi: kazıma yok, Müşteri onayı | 406 ürün, tarayıcı konsolundan yakalanan liste + `requests` ile detay sayfası kazıma; ~577 MB Trendyol görseli R2'de | ❌ **Çelişki** |
| 02 Sade Django 5.2 LTS | Sade Django `>=5.1,<6`; allauth yok (kendi EmailBackend'i) | ✅ Uyumlu (5.2'ye pinle) |
| 03 Demo'da iyzico sandbox kart ödemesi | Yalnız Havale/EFT + Kapıda ödeme; kart "ertelendi" | ⚠️ **Eksik** |
| 04 Demo: Render ücretli plan (free uygun değil) | Render **free** web + **free** Postgres (30 günde silinir → Haziran'dan beri büyük olasılıkla silindi); `abruzzo.onrender.com` 60 sn'de yanıt vermedi | ⚠️ **Çelişki** |
| Demo parola korumalı + noindex | Kodda yok | ⚠️ **Eksik** |
| 05 Görünüm (prototip) | Tam tasarım sistemi ve şablonlar mevcut | ✅ Büyük ölçüde cevaplanmış |
| 06 Güvenlik | `not DEBUG`'da SSL redirect, HSTS (3600), secure cookie, nosniff; parola doğrulayıcıları | ⚠️ Kısmi: giriş hız sınırlama, CSP, CDN script'leri için SRI, e-posta doğrulama yok |

**Sonuç:** 07 "gün gün inşa planı" değil, **mevcut koddan Demo'ya boşluk listesi** olmalı. 05 muhtemelen gereksiz.
