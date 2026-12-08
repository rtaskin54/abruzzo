# Demo için Abruzzo ürün verisini nasıl elde ederiz?

Type: research
Status: resolved
Blocked by: —

## Question

Satıcı API anahtarı olmadan, Demo'yu gerçek Abruzzo ürünleriyle (ad, açıklama, fiyat, görseller, varyant/beden-renk, kategori) beslemenin seçenekleri neler ve hangisini önerirsin? Değerlendir: Trendyol herkese açık sayfalarından kazıma (kullanım koşulları/robots.txt, teknik zorluk, bot koruması, görsellerin telif/hotlink durumu), Trendyol'un herkese açık/yarı-açık JSON uç noktaları, Müşteri'nin satıcı panelinden Excel ürün dışa aktarımı, manuel giriş. Ayrıca Satıcı API'sinin ürün modelini (alanlar, varyant yapısı) özetle ki Demo'nun veri modeli Canlı'ya uyumlu olsun. Çıktı: önerilen yöntem + riskler + Demo ürün veri şeması önerisi.

## Answer

Ayrıntılar ve kaynaklar: [research/01-demo-urun-verisi.md](../research/01-demo-urun-verisi.md)

**Önerilen yöntem:** Veriyi **Müşteri'nin rızasıyla, Müşteri'den** alıyoruz. Kazıma yapmıyoruz.
1. Müşteri'den yazılı (e-posta yeterli) kullanım onayı ve **orijinal ürün fotoğrafları** alınır.
2. Ürün metni/fiyat/varyant verisi için, hangisi önce gelirse:
   - (a) **Satıcı panelinden ürün listesi Excel dışa aktarımı** (Ürün Listesi / Toplu Ürün İşlemleri; tam menü adı ve sütunlar Müşteri'nin panelinde teyit edilecek), ya da
   - (b) Müşteri'nin API anahtarıyla **tek seferlik salt-okuma çekimi**: `GET https://apigw.trendyol.com/integration/product/sellers/{sellerId}/products/approved` (Basic auth, `User-Agent: "{sellerId} - SelfIntegration"`). Prod'da IP izni gerekmez.
3. İkisi de gecikirse: 10–20 vitrin ürünü **elle hazırlanmış fixture** olarak girilir. Bu, Demo için yeterli ve en öngörülebilir seçenek.
4. Görseller her durumda **kendi depolamamıza** kopyalanır. Trendyol CDN'ine (`cdn.dsmcdn.com`) hotlink yapılmaz.

**Temel riskler:**
- Kazıma ve belgelenmemiş JSON uç noktaları: Trendyol Cloudflare arkasında ve basit istemcileri `403 proxy-reason: blocked malicious bot` ile reddediyor. Sözleşmede otomatik araç/kazıma yasağı olduğu aktarılıyor (güncel metin doğrulanamadı). `/gw/` ve liste/arama sayfaları robots.txt'de yasaklı. Bu yol reddedildi.
- Görsel hakları fotoğrafçıda ya da Trendyol stüdyosunda olabilir, Müşteri onayı şart.
- API anahtarı yazma yetkisi de verir: `.env`'de tutulmalı, yalnızca GET çağrılmalı, gerekirse sonradan yenilenmeli.
- Excel sütunları doğrulanmadı: önce örnek dosya istenmeli.
- Product V1 API kaldırıldı veya kaldırılıyor: Canlı'da yalnızca V2/V3 kullanılmalı.

**Demo ürün veri şeması (Satıcı API'siyle uyumlu, content → variant):**
- `Brand(name, trendyol_brand_id?)`, `Category(name, slug, parent, trendyol_category_id?)`
- `Product` (= Trendyol content / Model Kodu): `product_main_id` (≤40, unique), `trendyol_content_id?`, `title` (≤100), `slug`, `description` (HTML), `brand`, `category`, `attributes` JSON, `is_active`, `source` (manual/excel/trendyol_api)
- `ProductImage`: `product`, `variant?`, `position` (0–7), `file` (kendi depolamamız), `source_url?`
- `Variant` (= SKU): `barcode` (≤40, unique, `[A-Za-z0-9._-]`), `stock_code?`, `trendyol_variant_id?`, `size?`, `color?` (≤50), `attributes` JSON, `list_price ≥ sale_price` (decimal, KDV dahil), `vat_rate` (0/1/10/20), `quantity`, `is_active`

Canlı'da `approved products` yanıtı bu tablolara birebir upsert edilir (`productMainId` → Product, `barcode` → Variant). Stok/fiyat yazma: `POST /integration/inventory/sellers/{sellerId}/products/price-and-inventory` (≤1000 öğe, asenkron, aynı gövde 15 dk içinde tekrar gönderilemez).
