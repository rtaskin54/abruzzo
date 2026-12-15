# Yeni Demo spesifikasyonu

**Kaynak harita:** [Harita: Yeni tasarımlı Abruzzo Demo'su](https://github.com/rtaskin54/abruzzo/issues/17)
**Bu dokümanı doğuran bilet:** [Yeni Demo spesifikasyonu: iş listesi ve sıra](https://github.com/rtaskin54/abruzzo/issues/24)
**Takvim:** birkaç gün. Her belirsizlikte en sade seçenek seçilir.

Bu doküman uygulamaya devredilecek tek spesifikasyondur. Haritadaki kararlar burada tekrar yazılmaz, yalnızca bağlantıyla verilir. Ayrıntı için ilgili bilete bakın. Terimler `GLOSSARY.md`'dedir (Müşteri, Alıcı, Demo, Canlı, Ürün).

## 1. Kapsam

Demo'nun tanımı sözlüktekiyle aynıdır: vitrin, sepet, üyelik ve sandbox ödeme. Site gerçek Abruzzo ürünleriyle, parola korumalı bir test adresinde yayınlanır.

- **Korunan:** Django arka ucu (modeller, `Cart`, `orders/services.py`, favoriler, üyelik, `EmailBackend`) ve Django testleri.
- **Sıfırdan yazılan:** şablonlar, CSS, frontend JS ve E2E testleri.
- **Eski projeden alınan:** yalnızca `catalog/fixtures/catalog_demo.json` ürün verisi ve R2'deki (`abruzzo-media`) fotoğraflar.

Kapsam dışı olanlar haritanın "Out of scope" bölümündedir. Bu biletle eklenenler:
- Beden tablosu (ölçü verisi yok, Canlı için Müşteri'den alınacak).
- İndirim / eski fiyat.
- Newsletter arayüzü, iletişim formu, "Şifremi unuttum".

## 2. Bağlı kararlar (özet + bağlantı)

| Konu | Karar |
|---|---|
| Görsel dil | [Yeni Demo'nun görsel dili ne olacak?](https://github.com/rtaskin54/abruzzo/issues/18) |
| PDP / sepet / ödeme akışı | [Ürün detayı, sepet ve ödeme akışı yeni tasarımda nasıl görünmeli?](https://github.com/rtaskin54/abruzzo/issues/19) |
| iyzico entegrasyonu | [iyzico Checkout Form mevcut Django sipariş akışına nasıl bağlanır?](https://github.com/rtaskin54/abruzzo/issues/20) + §4.2 |
| Altyapı | [Yeni Demo hangi altyapıda çalışacak?](https://github.com/rtaskin54/abruzzo/issues/21) |
| Kategori ve gezinme | [Kategori ağacı ve gezinme yeni tasarımda nasıl olsun?](https://github.com/rtaskin54/abruzzo/issues/22) |
| Görsel boyutları | [Yeni tasarımın görsel boyutları ne olacak?](https://github.com/rtaskin54/abruzzo/issues/23) |
| Güvenlik | [Demo'nun güvenlik kontrol listesi neler içerir?](https://github.com/rtaskin54/abruzzo/issues/12) |
| Frontend derleme | [Yeni frontend nasıl derlenip servis edilecek?](https://github.com/rtaskin54/abruzzo/issues/25) |

## 3. Sayfalar ve bileşenler

Önce mobil. Masaüstü, mobilin genişlemesidir (bkz. görsel dil).

| Sayfa | Notlar |
|---|---|
| `base` | Header, 7 kategori + "Yeni" şeridi, güven bandı, footer. HTMX 2 + Alpine 3 `static/vendor/`'dan. Favori kalbi `base`'de merkezi. |
| Ana sayfa | Kapak (sabit 4:5 dosya), kategori şeridi, **"Yeni" ürün şeridi**. "İndirimdekiler" bölümü **yok**. |
| Kategori listesi | Filtre yalnız fiyat. Sıralama: En Yeni / Fiyat ↑ / Fiyat ↓. "Daha fazla göster" ile 24'er ürün. 2:3 kart, sepete ekle butonu yok, **indirim rozeti yok**. |
| Ürün detayı | Kaydırmalı galeri, beden kutuları, altta sabit "Sepete ekle", eklenince üstte bildirim. **Bedeni olmayan ürünlerde beden bölümü hiç gösterilmez**, buton tek varyantı doğrudan ekler. Renk seçici yok. **Beden tablosu bağlantısı yok.** Özellik tablosu kara listeyle süzülür (§5). |
| Sepet | Ayrı sayfa. |
| Ödeme | Tek sayfa. Havale / Kapıda (+`COD_FEE`) / Kart (iyzico'ya tam sayfa yönlendirme). Misafir önce girişe yönlendirilir. TCKN alanı yok. |
| Ödeme sonucu | iyzico callback'inden sonra 303 ile gelinen GET sayfası. Sepet burada temizlenir. Sipariş onayı sayfada gösterilir. |
| Giriş / kayıt | E-posta + parola. **"Şifremi unuttum" bağlantısı yok.** |
| Hesabım | Siparişler listesi + sipariş detayı. Adres defteri mevcut haliyle. |
| Favoriler, arama | En sade haliyle. |
| Bilgi sayfaları | Statik metin: Hakkımızda, Kargo & İade, SSS. İletişim için yalnız e-posta/telefon, **form yok**. |
| 404 | Sade. |

Newsletter arayüzü yok. `Subscriber` modeli ve view'leri kodda kalır ama hiçbir yerden bağlantı verilmez.

## 4. Arka uç değişiklikleri

### 4.1 Sipariş modeli
- `PaymentMethod.KART` eklenir.
- Alanlar: `iyzico_token`, `iyzico_payment_id`, `paid_at`.
- **Yeni durum eklenmez.** Kartla verilen ödeme bekleyen siparişler mevcut `PENDING` ("Ödeme bekleniyor") durumunu kullanır, ayrımı `payment_method=KART` yapar.
- Yeni `cancel_order` servisi stoğu `F("stock") + qty` ile iade eder.

### 4.2 iyzico (Checkout Form, sandbox)
- Sipariş ödeme **öncesinde** `create_order_from_cart` ile `PENDING` olarak oluşturulur ve stok rezerve edilir. Ardından müşteri `paymentPageUrl`'e yönlendirilir.
- **İstemci:** SDK kullanılmaz. `requests` ile ince bir istemci yazılır: initialize + retrieve, timeout'lu, imza doğrulaması (`HMAC-SHA256`, `hmac.compare_digest`) bizde.
- **Callback:** `csrf_exempt`, girişe dayanmaz, siparişi token ile bulur, `select_for_update` ile kilitler, durum `PENDING` değilse hiçbir şey yapmaz (idempotent). Sonunda 303 ile sonuç sayfasına yönlendirir.
- **Başarı:** `paymentStatus == "SUCCESS"`, imza geçerli ve `fraudStatus == 1` ise sipariş → `CONFIRMED`, `paid_at` doldurulur.
- **`fraudStatus != 1`:** sipariş `PENDING` kalır ve admin'de görünür.
- **Başarısız / terk edilen ödeme:** `cancel_order` çağrılır.
- **Tembel temizlik (cron yok):** yeni sipariş oluşturulurken ve sipariş listesi açılırken 35 dakikadan eski `PENDING` + `KART` siparişler retrieve ile kontrol edilir. Ödenmişse onaylanır, ödenmemişse iptal edilir.
- `buyer.identityNumber`: Demo'da sabit sandbox değeri gönderilir. Canlı'da nasıl toplanacağı kapsam dışı.
- Taksit kapalı (`enabledInstallments=[1]`), formun diğer seçenekleri varsayılan.
- Kargo ücreti varsa sepette ayrı bir kalem olarak gönderilir (5062/5050 hataları).
- Webhook, taksit ve iade kapsam dışı.

### 4.3 Basic Auth, noindex, güvenlik
[Demo'nun güvenlik kontrol listesi](https://github.com/rtaskin54/abruzzo/issues/12)'ne göre:
- Tek paylaşılan parolayla Basic Auth middleware (muaf yollar: `/robots.txt` ve iyzico callback).
- `X-Robots-Tag: noindex`, robots.txt'de tam engel.
- Prod'da `SECRET_KEY` varsayılanı yok, `check --deploy` uyarısız geçer.
- Dependabot ve tek seferlik `pip-audit`.

### 4.4 E-posta
- Demo'da `EMAIL_BACKEND = console`. Gerçek e-posta gönderilmez.

### 4.5 Altyapı
[Yeni Demo hangi altyapıda çalışacak?](https://github.com/rtaskin54/abruzzo/issues/21)'ya göre: Render free (`abruzzo-demo`) + Neon Postgres (Frankfurt), R2 aynen (yeni token), dışarıdan uyanık tutma, eski servis askıya alınmış.

## 5. Veri ve görseller

Tek, idempotent bir **`prepare_demo_catalog`** komutu yazılır. Komut sırasıyla şunları yapar:
1. 23 ürünü gizler (bebek, byclasman, "Erkek" adlı; `is_active=False`).
2. Onaylı listeyle 178 bilgi kartı görselini siler.
3. Kategorileri 7 tek seviyeli kategoriye yeniden eşler ve sıralar.
4. **Ad temizliği:** kural tabanlı kırpma (bilinen önekler/ekler: "Genel Markalar Giyim", "byclasman", marka tekrarları, SEO kuyruğu) uygulanır, sonuç bir CSV'ye dökülür. CSV elle gözden geçirilip düzeltilir ve repoya işlenir. Komut onaylı CSV'yi uygular. Müşteri onayı aranmaz.
5. **Özellik tablosu:** gereksiz ya da yanlış satırlar için bir anahtar kara listesi uygulanır (ör. "Kutu Durumu", "Renk").

Komut yerelde çalıştırılır, sonuç `dumpdata` ile yeni bir fixture olarak repoya işlenir. Prod'da `seed_if_empty` bu fixture'ı Neon'a yükler. Thumbnail'lar R2'de zaten var. Yalnızca easy-thumbnails önbelleği Neon'da yerelden ısıtılır (bkz. görsel boyutları).

**"Yeni" ve "En Yeni":** `created_at` değerleri işe yaramadığı için sıralama `-id` ile yapılır. "Yeni" en son 24 üründür. Yeni alan eklenmez.

**İndirim:** model alanı eklenmez, indirim öğeleri arayüzde yoktur.

## 6. Testler

- **Django:** mevcut testler korunur. Şablon içeriğine bakan testler yeni şablonlarla birlikte güncellenir. Yeni testler: `cancel_order` stok iadesi, iyzico istemcisi (mock'lu; imza doğrulama, başarı, başarısızlık, fraud, idempotent callback, tembel temizlik), Basic Auth middleware (muaf yollar dahil), "Yeni" sıralaması, `prepare_demo_catalog` idempotentliği.
- **E2E:** eski spec'ler ve görsel snapshot'lar silinir. **Tek bir spec** yazılır: ana sayfa → kategori → ürün detayı → sepete ekle → giriş → **havale** ile ödeme → sipariş onayı, hem masaüstü hem mobil viewport'ta. iyzico yolu E2E'de test edilmez.
- **Elle duman testi:** deploy edilmiş Demo'da sandbox kartlarıyla bir başarılı (`5528790000000008`) ve bir başarısız (`4111111111111129`) ödeme denenir.

## 7. Müşteri'ye sunum

Çıktı tek sayfalık `docs/demo-turu.md` dosyasıdır:
- Tur senaryosu (ana sayfa → kategori → ürün → sepet → kayıt/giriş → kartla ödeme → Hesabım).
- Test Alıcı hesabı (bilgileri env'den okuyan idempotent bir komutla oluşturulur; `ensure_superuser` benzeri).
- Sandbox kart numaraları.
- "Canlı'da gelecekler" notu (beden tablosu, gerçek ödeme, e-posta ve benzerleri).

Basic Auth parolası dokümana **yazılmaz**, Müşteri'ye ayrı bir kanaldan iletilir.

## 8. İş listesi ve sıra

Önce iskelet, sonra derinlik.

**Gün 0: riskleri erken kapat**
1. Spike: yerelde iyzico sandbox callback'i çalışıyor mu? (initialize → ödeme → callback POST). Çalışmıyorsa tünel ya da deploy üzerinde test.
2. Render + Neon + R2 token + Basic Auth/noindex ile boş iskeletin deploy edilmesi, uyanık tutma servisinin kurulması.

**Gün 1: temel ve vitrin**
3. Eski şablonlar, `app.css`, eski E2E spec'leri ve snapshot'lar **tek commit'te** silinir.
4. `prepare_demo_catalog` komutu, ad CSV'si ve elle onay, yeni fixture.
5. Tailwind v4 derlemesi, `@theme` belirteçleri, `static/vendor/`, CI'da eski CSS kontrolü.
6. `base`, ana sayfa, kategori listesi.

**Gün 2: satın alma yolu**
7. Ürün detayı (bedensiz ürün durumu dahil), sepet, ödeme sayfası (havale/kapıda), ödeme sonucu.

**Gün 3: ödeme ve üyelik**
8. Sipariş modeli değişiklikleri, `cancel_order`, iyzico istemcisi, callback, tembel temizlik ve testleri.
9. Giriş/kayıt, Hesabım (siparişler), favoriler, arama, bilgi sayfaları, 404.

**Gün 4: kapanış**
10. E2E spec'i, güvenlik listesi, `check --deploy`, `pip-audit`, Dependabot.
11. Prod'a veri yükleme (`seed_if_empty`), thumbnail önbelleğinin ısıtılması, sandbox duman testi.
12. Test Alıcı komutu ve `docs/demo-turu.md`.
