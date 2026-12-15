# Araştırma: Demo için Abruzzo ürün verisi + Trendyol Satıcı API ürün modeli

Bilet: [../issues/01-demo-urun-verisi.md](../issues/01-demo-urun-verisi.md)
Tarih: 2026-12-08. Kaynaklar mümkün olduğunca birincil: developers.trendyol.com, trendyol.com/robots.txt, Trendyol sunucusunun döndürdüğü HTTP başlıkları. İkincil kaynakla desteklenen veya doğrulanamayan iddialar **[doğrulanmadı]** diye işaretlendi.

## 1. Özet

- **Önerilen yol:** Müşteri'nin **rızası ve elinden** veri almak. Ya (a) Müşteri satıcı panelinden ürün listesini Excel olarak indirip görselleri (orijinal dosyalar) bize verir, ya da (b) Müşteri birkaç dakikalığına API anahtarını verir (prod'da IP izni gerekmez) ve tek seferlik bir `approved products` çekimi yaparız. Bu ikisi gecikirse **Demo için 10–20 ürünlük elle hazırlanmış bir fixture** (Müşteri'nin gönderdiği foto + metin) yeterlidir.
- **Kazıma önerilmez:** Trendyol, Cloudflare arkasında; tarayıcı olmayan istemciyi `403` + `proxy-reason: blocked malicious bot` başlığıyla reddediyor (aşağıda kanıt). Sözleşme metninin otomatik araç/kazıma yasağı içerdiği ikincil kaynakta aktarılıyor. Bot korumasını aşmak teknik olarak zahmetli, hukuken de gereksiz risk. Ürünler zaten Müşteri'nin olduğu için gerek de yok.
- **Veri modeli:** Satıcı API'si iki seviyeli: **içerik (content, `productMainId` = "Model Kodu")** → **varyant (`barcode`)**. Fiyat, stok, beden/renk gibi varyant öznitelikleri varyant seviyesinde duruyor. Demo şeması bunu birebir yansıtırsa Canlı'ya geçiş yalnızca bir içe aktarma komutundan ibaret olur.

## 2. Seçenekler

### 2.1 Herkese açık Trendyol sayfalarını kazımak

**robots.txt** ([https://www.trendyol.com/robots.txt](https://www.trendyol.com/robots.txt), 2026-12-08'de okundu):
- `User-agent: *` için ürün sayfalarının (`/*-p-*`) tamamı **yasaklı değil**. Yalnızca alt yollar yasaklı: `/*/*-p-*/reviews`, `/saticilar`, `/benzer-urunler`.
- Arama/liste sayfaları yasaklı: `/sr?`, `/sr/`, `/listing/`, `/koleksiyonlar/`. Bir mağazanın tüm ürünlerini listelemenin doğal yolu bunlar.
- `/gw/` (gateway/JSON) yasaklı. Görsel yolları için kural yok. `ia_archiver`/archive.org tamamen engelli.
- Not: robots.txt bir izin belgesi değildir. Hukuki çerçeveyi kullanım/üyelik sözleşmesi belirler.

**Bot koruması** (birincil gözlem, 2026-12-08). Basit bir `curl` isteği (`User-Agent: Mozilla/5.0`) `https://www.trendyol.com/uyelik_sozlesmesi` adresine şu cevabı aldı:
```
HTTP/1.1 403 Forbidden
proxy-reason: blocked malicious bot
Server: cloudflare
```
Yani statik sayfalar bile başsız istemciye kapalı. Kazımak için gerçek tarayıcı otomasyonu (Playwright vb.) ve bot tespitini atlatma gerekir. Bu hem kırılgan (birkaç günlük süre için riskli) hem de "teknik önlemi aşma" niteliği taşıdığı için hukuken daha zayıf bir konum.

**Kullanım koşulları / üyelik sözleşmesi:** Resmi metin (`trendyol.com/uyelik_sozlesmesi`) aynı bot koruması yüzünden otomatik olarak okunamadı. Bir forum alıntısına göre sözleşme şunları yasaklıyor: robot, örümcek (crawler/spider), veri madenciliği ve ekran kazıma yazılımları, ayrıca platform içeriğinin izinsiz kopyalanması/kullanılması ([R10.net alıntısı](https://www.r10.net/bilisim-hukuku/3596483-trendyol-botlarinin-bilisim-hukuku.html)) **[doğrulanmadı: güncel metin tarayıcıda okunmalı]**.

**Türk hukuku (genel çerçeve, hukuki görüş değildir) [doğrulanmadı]:**
- 5846 sayılı FSEK veri tabanı yapımcısına koruma tanır. Trendyol'un katalog/sayfa düzeni bu kapsamda değerlendirilebilir.
- TCK m.243–244 (bilişim sistemine izinsiz girme / sistemi engelleme). Kamuya açık sayfaları okumak tek başına "izinsiz giriş" sayılmayabilir ama bot korumasını aşmak tartışmayı zorlaştırır.
- **Görseller ve metinler:** Ürün fotoğrafları ve açıklamalar büyük ihtimalle Müşteri'nin (veya onun fotoğrafçısının) eseri. Müşteri yazılı olarak izin verirse telif sorunu pratikte kalkar. Ancak Trendyol stüdyosunda çekilmiş görseller varsa hak sahibi ayrıca netleştirilmeli (bkz. harita, "Müşteri'den alınacak logo/görsel hakları").

**Hotlink (Trendyol CDN'inden görsel göstermek):** Ürün görselleri `cdn.dsmcdn.com` alan adından servis ediliyor. Kök adrese yapılan istek Cloudflare + Trendyol yük dengeleyici başlıklarıyla `200` döndü. Yani CDN de Trendyol altyapısında. Hotlink'in sınırlanıp sınırlanmadığı test edilmedi. Önerilmez, çünkü: (1) Trendyol URL'yi istediği an değiştirebilir veya Referer engeli koyabilir, Demo sırasında görseller kırılabilir; (2) üçüncü taraf altyapıyı izinsiz kullanmak olur; (3) Satıcı API zaten görselleri **sizin verdiğiniz https URL'lerden** çekiyor (bkz. 3.3), yani ana kaynak Müşteri'nin elindeki dosyalardır. **Görselleri kendi depolamamıza indirip servis edin.**

**Sonuç:** Kaçınılmalı. Tek meşru kullanım: Müşteri'nin kendi ürün sayfasını tarayıcıda açıp elle kopyalamak (manuel giriş, 2.4).

### 2.2 Herkese açık / yarı açık JSON uç noktaları

- Trendyol'un web istemcisinin kullandığı JSON gateway'leri (`/gw/` ve `public.trendyol.com/...` biçimli adresler) **resmi olarak belgelenmemiş**. developers.trendyol.com yalnızca kimlik doğrulamalı Satıcı (Partner) API'sini belgeliyor. `/gw/` robots.txt'de yasaklı.
- Aynı Cloudflare koruması altındalar. Sözleşmesiz, sürümsüz ve haber vermeden değişebilirler.
- **Sonuç:** Kazımayla aynı risk sınıfında. Önerilmez.

### 2.3 Müşteri'nin satıcı panelinden Excel dışa aktarımı

- Trendyol Satıcı Bilgi Merkezi'ne göre toplu işlemler **Ürün Listesi > Toplu Ürün İşlemleri** altında. "Stok & Fiyat Güncelleme" şablonunda barkod, Piyasa Satış Fiyatı, Trendyol'da Satılacak Fiyat ve Ürün Stok Adedi var ([akademi.trendyol.com – Stok & Fiyat Güncelleme](https://akademi.trendyol.com/satici-bilgi-merkezi/detay/263)). Ürün Listesi ekranında mevcut ürünlerin "Excel'le İndir" ile dışa aktarılabildiği ikincil kaynaklarda geçiyor **[doğrulanmadı: menü adı ve sütunlar Müşteri'nin panelinde teyit edilmeli]**. Ürün bilgisi güncelleme Excel'iyle renk/beden/stok/fiyat değiştirilemediği de ikincil kaynaklarda belirtiliyor.
- Artıları: tamamen meşru (verinin sahibi veriyor), anahtar gerektirmez, birkaç dakikalık iş. Sütunlar büyük olasılıkla panel/API alanlarıyla aynı (barkod, model kodu, ürün adı, marka, kategori, fiyatlar, stok, KDV, görsel linkleri, öznitelikler).
- Eksileri: Görseller muhtemelen yalnızca **link** olarak gelir (CDN URL'leri). Görseller için Müşteri'den **orijinal foto klasörünü** istemek daha temiz. Sütun adları Türkçe ve kategoriye göre değişebilir, küçük bir eşleme betiği gerekir.

### 2.4 Manuel giriş

- Müşteri'den 10–20 vitrin ürünü için: ad, açıklama, fiyat (liste + satış), beden/renk varyantları, stok, kategori, 3–8 görsel. Biz Django fixture/YAML olarak gireriz. Alternatif olarak Django admin'den doğrudan da girilebilir.
- Demo için en öngörülebilir yol. Hacim küçük olduğu için birkaç saatlik iş.

### 2.5 Satıcı API'si (anahtar gelirse) — Demo'da tek seferlik çekim

- Anahtarlar panelde **Hesap Bilgilerim > Entegrasyon Bilgileri** sayfasında. Yalnızca panelin **ana (master) kullanıcısı** görebilir ([Authorization](https://developers.trendyol.com/v2.0/docs/authorization), [Getting Started](https://developers.trendyol.com/v3.0/docs/getting-started-1)).
- **Prod'da IP izni gerekmez.** Stage ortamında ise sunucu IP'lerinin Trendyol'a bildirilmesi gerekir ([Getting Started](https://developers.trendyol.com/v3.0/docs/getting-started-1)). Yani gerçek ürünleri okumak için prod anahtarıyla tek bir salt-okuma çekimi en kısa yol.
- Güvenlik notu: Anahtar yazma yetkisi de verir (fiyat/stok değiştirebilir). Demo'da `.env`'de tutulmalı, yalnızca `GET` uç noktaları çağrılmalı, çekimden sonra Müşteri isterse anahtarı yenileyebilir.

## 3. Trendyol Satıcı (Partner) API — ürün modeli özeti

### 3.1 Kimlik doğrulama, ortamlar, limitler

| Konu | Değer | Kaynak |
|---|---|---|
| Kimlik doğrulama | HTTP **Basic auth** (API Key : API Secret). Hatalı bilgide `401 ClientApiAuthenticationException` | [Authorization](https://developers.trendyol.com/v2.0/docs/authorization) |
| User-Agent (zorunlu) | `"{SellerId} - SelfIntegration"` (kendi yazılımı) veya `"{SellerId} - {Entegratör Adı}"` (≤30, alfanümerik). Yoksa `403` | [Authorization](https://developers.trendyol.com/v2.0/docs/authorization) |
| Prod taban URL | `https://apigw.trendyol.com` | [Approved products v2](https://developers.trendyol.com/v2.0/docs/product-filtering-approved-products-v2) |
| Stage taban URL | `https://stageapigw.trendyol.com` (ayrı hesap/anahtar + IP bildirimi) | aynı + [Getting Started](https://developers.trendyol.com/v3.0/docs/getting-started-1) |
| Genel hız sınırı | Aynı uç noktaya **10 saniyede en fazla 50 istek**. 51. istekte `429 too.many.requests` | [Authorization](https://developers.trendyol.com/v2.0/docs/authorization) |
| Ürün servis grupları (14.09.2026 sonrası) | Integration Read 1000–2000 istek/dk; Integration Write 200–600 istek/dk; Inventory & Price Write 350–2000 istek/dk (satıcı listeleme seviyesine göre). Barkod başına fiyat güncelleme 30 istek/dk | [Service Limitations](https://developers.trendyol.com/v2.0/docs/1-service-limitations) |
| Sürüm notu | Product **V1** servisleri kaldırılıyor. Belgeler 10.08.2026 ve 15.10.2026 tarihlerini veriyor, ikisi de geçti. **Yalnızca V2 uç noktaları kullanılmalı** | [Ürün V1 API Endpoint](https://developers.trendyol.com/docs/ürün-api-endpoint), [4 product filter](https://developers.trendyol.com/v3.0/docs/4-product-filter) |

Not: v3.0 belgeleri bazı uç noktalarda ek bir `storeFrontCode` başlığından bahsediyor ([v3 approved product](https://developers.trendyol.com/v3.0/docs/product-filter-approved-product-v2)). Canlı entegrasyonda teyit edilmeli.

### 3.2 Onaylı ürünleri listeleme (okuma) — Demo/Canlı içe aktarmanın kaynağı

`GET /integration/product/sellers/{sellerId}/products/approved` ([kaynak](https://developers.trendyol.com/v2.0/docs/product-filtering-approved-products-v2))

- Filtreler: `barcode`, `barcodes` (≤50), `contentId`, `productMainId`, `stockCode`, `brandIds`, `status` (`archived|blacklisted|locked|onSale|notOnSale`), `startDate`/`endDate` + `dateQueryType` (`VARIANT_CREATED_DATE|VARIANT_MODIFIED_DATE|CONTENT_MODIFIED_DATE`), `page`, `size` (≤100). `page × size ≤ 10.000`, üstü için `nextPageToken`.
- Yanıt yapısı (kısaltılmış):

```
content[]:                      # İÇERİK = ürün (model)
  contentId, productMainId      # productMainId = paneldeki "Model Kodu"
  brand {id, name}, category {id, name}
  title, description (HTML)
  images[] {url}
  attributes[] {attributeId, attributeName, attributeValueId?, attributeValue}   # ör. materyal, kalıp
  creationDate, lastModifiedDate
  variants[]:                   # VARYANT = satılabilir birim (SKU)
    variantId, barcode, stockCode
    attributes[] {...}          # ör. Beden=M, Renk=Siyah
    price {salePrice, listPrice, priceSeenByCustomer}
    stock {quantity, lastModifiedDate}
    vatRate, origin, onSale, archived, locked, blacklisted
    productUrl, channels [CORE|LUXE], deliveryOption {deliveryDuration}, cargoProviders
```

- Stok ve fiyat için yalnızca bu alanları döndüren ayrı bir varyant da var ([stock and price filter](https://developers.trendyol.com/v2.0/docs/product-filtering-approved-products-stock-and-price)). Canlı'daki periyodik senkronizasyon için uygun.

### 3.3 Ürün oluşturma alanları (yazma) — alan kısıtları için referans

`POST /integration/product/sellers/{sellerId}/v2/products`, istek başına ≤1000 öğe, asenkron (`batchRequestId` → `getBatchRequestResult`) ([Product Create v2](https://developers.trendyol.com/v2.0/docs/product-create-v2)).

| Alan | Zorunlu | Tip / kısıt |
|---|---|---|
| `barcode` | evet | string ≤40. Özel karakter olarak yalnızca `. - _` |
| `title` | evet | ≤100 |
| `productMainId` | evet | ≤40. **Varyantları gruplar** (Model Kodu) |
| `brandId`, `categoryId` | evet | Trendyol marka/kategori ID'leri |
| `quantity` | evet | int (stok) |
| `stockCode` | hayır | ≤100, satıcının iç stok kodu |
| `description` | evet | HTML, ≤30.000 |
| `listPrice`, `salePrice` | evet | `listPrice ≥ salePrice`. Liste fiyatı üstü çizili gösterilir |
| `vatRate` | evet | 0/1/10/20 |
| `images` | evet | barkod başına ≤8, **https URL**, 1200×1800 px, 96 dpi |
| `attributes` | evet | `{attributeId, attributeValueId}` veya `{attributeId, customAttributeValue}`. Renk ≤50 karakter |
| `dimensionalWeight`, `origin`, `deliveryOption.deliveryDuration`, `lotNumber`, `shipmentAddressId`, `returningAddressId`, `cargoProviders` | hayır | — |

Varyantlar (ör. bedenler), **aynı `productMainId`** ile, yalnızca `attributes` farklı olacak şekilde ayrı öğeler olarak gönderilir. Yani yazma tarafında model "düz" (her satır bir barkod), okuma tarafında "iç içe" (content → variants).

### 3.4 Stok ve fiyat güncelleme

`POST /integration/inventory/sellers/{sellerId}/products/price-and-inventory`. Gövde: `items[] {barcode, quantity?, salePrice?, listPrice?}`, istek başına ≤1000 öğe, asenkron (`batchRequestId`). Aynı gövde 15 dakika içinde tekrar gönderilemez ("15 dakika boyunca aynı isteği tekrarlı olarak atamazsınız!"), yalnızca değişenler gönderilmeli ([kaynak](https://developers.trendyol.com/v2.0/docs/stock-and-price-update-updatepriceandinventory)). Canlı'daki ortak stok konusu için (harita: "Trendyol ↔ site senkronizasyonu") temel uç nokta bu.

## 4. Demo için önerilen veri şeması (API uyumlu)

İlke: Trendyol'un **content → variant** ayrımını aynen al. Trendyol kimliklerini (`contentId`, `barcode`, `productMainId`) doğal anahtar olarak sakla, böylece Canlı'da `approved products` çıktısı aynı tablolara upsert edilir. Trendyol'a özgü kategori/öznitelik ID'lerini zorunlu kılma: Demo'da elle girilen veride bunlar yok.

```
Brand        id, name, trendyol_brand_id (null)
Category     id, name, slug, parent_id, trendyol_category_id (null)

Product      (= Trendyol content / Model)
  id
  product_main_id   str(40) unique      # Model Kodu
  trendyol_content_id  bigint null unique
  title         str(100)
  slug
  description   text (HTML, ≤30000)
  brand_id, category_id
  attributes    JSON [{name, value, trendyol_attribute_id?, trendyol_value_id?}]  # içerik seviyesi
  is_active, created_at, updated_at, source ("manual"|"excel"|"trendyol_api")

ProductImage
  product_id, variant_id (null → tüm varyantlar), position (0..7)
  file (kendi depolamamız; 1200x1800 önerilir), source_url (null)

Variant      (= Trendyol variant / SKU)
  id, product_id
  barcode       str(40) unique          # ana anahtar; yalnızca [A-Za-z0-9._-] + Türkçe harf
  stock_code    str(100) null
  trendyol_variant_id bigint null
  size          str null                # Demo filtreleri için düz alanlar
  color         str(50) null
  attributes    JSON [{name, value, ...}]  # tam öznitelik listesi (Beden, Renk, ...)
  list_price    decimal(12,2)           # üstü çizili fiyat, ≥ sale_price
  sale_price    decimal(12,2)
  vat_rate      smallint (0|1|10|20)
  quantity      int                     # satılabilir stok
  is_active
```

Eşleme notları:
- Excel / API'den içe aktarma: `productMainId` → `Product`, her `barcode` → `Variant`. `price.salePrice/listPrice`, `stock.quantity` ve `vatRate` alanları doğrudan eşlenir.
- `size`/`color`, varyant `attributes` içinden `attributeName in ("Beden","Renk")` ile türetilir. Kategoriye göre farklı adlar çıkabilir, bu yüzden ham JSON da saklanmalı.
- Fiyatlar KDV dahil satış fiyatı olarak saklanır (Trendyol'da da öyle görünür). KDV oranı fatura için tutulur.
- Demo'da `trendyol_*` alanları boş kalabilir. Canlı'da senkronizasyon bu alanları doldurur.

## 5. Riskler

1. **Kazıma / gizli JSON:** sözleşme ihlali riski (otomatik araç yasağı **[doğrulanmadı]**), Cloudflare bot engeli (gözlemlendi), kırılganlık. Müşteri'nin hesabıyla ilişkilendirilirse Müşteri'nin satıcı hesabına bile yansıyabilir. → Kullanılmayacak.
2. **Görsel hakları:** Görseller Müşteri'nin değil de fotoğrafçının ya da Trendyol stüdyosunun olabilir. → Müşteri'den yazılı (e-posta yeterli) "bu ürün verisi ve görselleri sitemde kullanılabilir" onayı alınmalı. Kaynak dosyalar Müşteri'den istenmeli.
3. **Hotlink:** CDN URL'leri kırılabilir veya engellenebilir. → Görseller kendi depolamamıza kopyalanmalı.
4. **API anahtarı paylaşımı:** Anahtar yazma yetkisi de verir. → `.env` / gizli yönetimi, yalnızca GET çağrıları, gerekirse sonradan anahtar yenileme. Bilgiyi yalnızca master kullanıcı görebildiği için Müşteri'nin kendisi bakmalı.
5. **Excel sütunlarının belirsizliği:** Menü adı ve sütunlar doğrulanmadı. → Müşteri'den önce örnek bir dosya istenmeli. İçe aktarma betiği küçük bir sütun eşleme sözlüğüyle yazılmalı.
6. **API sürüm geçişi:** V1 servisleri kaldırıldı veya kaldırılıyor, v3 belgeleri `storeFrontCode` gibi ek başlıklar istiyor. → Canlı entegrasyonda yalnızca V2/V3 uç noktaları kullanılmalı, başlıklar yazım anında belgeden doğrulanmalı.

## 6. Açık kalanlar / doğrulanması gerekenler

- Trendyol Üyelik Sözleşmesi / Site Kullanım Şartları'nın güncel metni (tarayıcıda okunmalı; otomatik erişim 403 verdi).
- Satıcı panelindeki ürün listesi dışa aktarımının tam menü adı ve sütun listesi (Müşteri'den ekran görüntüsü veya örnek dosya).
- `cdn.dsmcdn.com` hotlink davranışı (test edilmedi, gerek de yok).
- FSEK / TCK değerlendirmesi genel bilgidir. Canlı öncesi gerekirse avukata danışılmalı.
