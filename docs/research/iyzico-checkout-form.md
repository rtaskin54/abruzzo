# Araştırma: iyzico Checkout Form mevcut Django sipariş akışına nasıl bağlanır?

Tarih: 2026-12-09 · Bilet: [#20](https://github.com/rtaskin54/abruzzo/issues/20) · Harita: [#17](https://github.com/rtaskin54/abruzzo/issues/17)

İşaretler: **[R]** resmi kaynakta (iyzico dokümanı / resmi SDK kaynak kodu / Django dokümanı) doğrulandı · **[K]** repodaki kod okunarak tespit edildi · **[?]** doğrulanamadı, denenmesi gerekiyor.

Bu not bulgu ve öneri içerir; karar insana aittir (bkz. §7 "Açık sorular").

---

## 1. Kısa cevap

1. Kart ödemesinde sipariş **ödeme öncesinde** `create_order_from_cart` ile oluşturulur. Durumu "ödeme bekleniyor" olur ve stok o anda düşer, yani stok rezerve edilir. Sonra müşteri iyzico'nun barındırdığı sayfaya (`paymentPageUrl`) yönlendirilir.
2. iyzico, ödeme bitince tarayıcıyı `callbackUrl`'e **POST** ile geri gönderir. Gövdede yalnızca `token` vardır. Sunucu bu token ile **retrieve** çağrısı yapar, yanıttaki `signature`'ı HMAC-SHA256 ile doğrular ve `paymentStatus == "SUCCESS"` ise siparişi onaylar.
3. Başarısız ya da yarım kalan ödemede sipariş iptal edilir ve stok `F("stock") + qty` ile **geri bırakılır**. Token 30 dakika (`tokenExpireTime: 1800`) geçerli olduğundan, süresi dolmuş bekleyen siparişleri bir temizlik komutu kapatır.
4. Sıfırdan yazılması gerekenler: yeni ödeme yöntemi (`kart`), iyzico alanları (`iyzico_token`, `iyzico_payment_id`, `paid_at`), CSRF'ten muaf ve oturuma güvenmeyen bir callback view'ı, stok iadesi yapan bir `cancel_order` servisi ve idempotent onay mantığı.

---

## 2. iyzico Checkout Form akışı (birincil kaynaklar)

### 2.1 Ortamlar
- Sandbox API `https://sandbox-api.iyzipay.com`, canlı API `https://api.iyzipay.com`. İkisinin mimarisi aynı; yalnızca URL ve anahtarlar değişir. [R] [Live vs Sandbox](https://docs.iyzico.com/en/getting-started/preliminaries/live-vs-sandbox)
- Sandbox hesabı `sandbox-merchant.iyzipay.com` üzerinden self-servis açılır. API Key ve Secret Key panelde görünür. [R] [Sandbox](https://docs.iyzico.com/en/getting-started/preliminaries/sandbox). Ayrıntılar: önceki araştırma `.scratch/abruzzo-eticaret/research/03-odeme-saglayicisi.md` (wayfinder dalı).

### 2.2 Adım 1: Initialize
- `POST /payment/iyzipos/checkoutform/initialize/auth/ecom`. Header: `Authorization: IYZWSv2 <base64 imzalı hash>`. [R] [CF-Initialize](https://docs.iyzico.com/en/payment-methods/checkoutform/cf-implementation/cf-initialize). Resmi Python SDK ise `/payment/iyzipos/checkoutform/initialize/ecom` yolunu kullanıyor (`iyzipay/iyzipay_resource.py`, `CheckoutFormInitialize.create`). [R] Pratikte SDK'nın yolu kullanılır; aradaki fark dokümanda açıklanmıyor. [?]
- Zorunlu alanlar: `price`, `paidPrice`, `currency`, `callbackUrl`, `buyer`, `shippingAddress` (en az bir ürün PHYSICAL ise), `billingAddress`, `basketItems`. İsteğe bağlı alanlar: `locale`, `conversationId`, `basketId`, `paymentGroup`, `enabledInstallments`. [R] [CF Başlatma (TR, OpenAPI şeması)](https://docs.iyzico.com/odeme-metotlari/odeme-formu/cf-entegrasyonu/cf-baslatma)
- `buyer` alanında `identityNumber` (TCKN), `gsmNumber`, `registrationAddress`, `city` ve `country` **zorunlu**. [R] (aynı şema)
- `callbackUrl` hakkında doküman şunu diyor: "Geçerli bir ssl sertifikasına sahip olmalıdır." [R] (aynı şema)
- Yanıt alanları: `token`, `checkoutFormContent` (gömülü form için script), `paymentPageUrl` (iyzico'nun barındırdığı sayfa), `tokenExpireTime: 1800` ve `signature`. [R] [CF Sample Imp.](https://docs.iyzico.com/en/payment-methods/checkoutform/cf-implementation/cf-sample-imp.). Örnekte `paymentPageUrl` değeri `https://sandbox-cpp.iyzipay.com?token=…` biçiminde.
- Doküman token'ın saklanmasını istiyor: "Its expected that merchants saves `token` parameter to confront and validate payment at the very end of payment journey." [R] (CF Sample Imp.)

### 2.3 Tutar alanlarının anlamı
| Alan | Anlamı | Abruzzo eşlemesi (öneri) |
|---|---|---|
| `price` | Sepet toplamı. **`basketItems` fiyatlarının toplamına eşit olmalı**, aksi halde hata **5062** "Total item price must be equal to price" döner. [R] [Error Codes](https://docs.iyzico.com/en/add-ons/error-codes) | `subtotal + shipping_cost` |
| `paidPrice` | Kartdan çekilecek toplam (taksit farkı vb. dahil) [R] | `order.total`. Taksit kapalıyken `price` ile aynıdır. |
| `basketItems[].price` | Kalem fiyatı. **0 olamaz** (hata 5050). [R] (Error Codes) | Her `OrderItem` için `line_total`. Kargo ücretliyse ayrı bir "Kargo" kalemi eklenir, ücretsizse kalem hiç gönderilmez. |
| `basketId` | Sepet kimliği; retrieve yanıtında geri gelir ve imzaya dahildir [R] | `order.order_number` |
| `conversationId` | İstek/yanıt eşleştirme kimliği, olduğu gibi geri döner [R] | `order.order_number` |
| `paymentGroup` | `PRODUCT` (varsayılan) [R] | `PRODUCT` |

Kargonun ayrı bir sepet kalemi olarak gönderilmesi, 5062 kuralından çıkarılmış bir **tasarım çıkarımıdır**. Dokümanda "kargo şöyle gönderilir" diye bir ifade yok. [?]

### 2.4 Adım 2: Hosted form ve 3DS
- Müşteri `paymentPageUrl`'e yönlendirilir. Kart bilgisi ve 3DS doğrulaması iyzico ile banka arasında kalır; kart verisi Abruzzo sunucusuna hiç gelmez. 3DS'li işlemlerde retrieve yanıtında `mdStatus` alanı görünür ("`mdStatus` parameter will only appear on 3DS operations"). [R] (CF Sample Imp.)
- Sandbox'taki örnek `checkoutFormContent` içinde `bankTransferEnabled:true` ve `payWithIyzicoEnabled:true` görülüyor. Yani formda kart dışında iyzico üzerinden havale gibi asenkron seçenekler de çıkabilir. [R] (CF Sample Imp.) Bunların panelden kapatılıp kapatılamayacağı doğrulanmadı. [?]

### 2.5 Adım 3: Callback
- "iyzico will automatically redirect the page to the address given in the "callbackUrl" parameter. Redirection `POST` includes; **token**". [R] (CF Sample Imp.)
- Bu çağrı **tarayıcı üzerinden yapılan, siteler arası (cross-site) bir POST**'tur. Django açısından üç sonucu var:
  - Callback isteğinde CSRF token yoktur, bu yüzden view'ın `@csrf_exempt` olması gerekir. [R] [Django CSRF](https://docs.djangoproject.com/en/5.1/ref/csrf/)
  - Django'nun varsayılan `SESSION_COOKIE_SAMESITE` değeri `'Lax'`'tır. [R] [Django settings](https://docs.djangoproject.com/en/5.1/ref/settings/#session-cookie-samesite) Lax çerezleri siteler arası POST ile gönderilmez. [R] [MDN SameSite](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Set-Cookie#samesitesamesite-value) Bu nedenle callback view'ında **`request.user` anonim, `request.session` boş olabilir**. Repo bu ayarı değiştirmiyor. [K] `config/settings.py`
  - Sonuç: callback siparişi **token ile** bulmalı, `@login_required` kullanmamalı ve sepeti oradan temizlememeli. İş bitince 303 ile kendi GET sayfamıza (örneğin `orders:confirmation`) yönlendirmeli. O GET isteğinde çerezler gelir.

### 2.6 Adım 4: Retrieve ve imza doğrulama
- `POST /payment/iyzipos/checkoutform/auth/ecom/detail`. Gövde: `token` (zorunlu), `conversationId` ve `locale`. [R] [CF-Retrieve](https://docs.iyzico.com/en/payment-methods/checkoutform/cf-implementation/cf-retrieve)
- Önemli yanıt alanları [R] (CF-Retrieve, CF Sample Imp.):
  - `status`: isteğin kendisinin sonucu (`success` / `failure`).
  - `paymentStatus`: ödemenin sonucu. Mutlu yolda değeri `"SUCCESS"`.
  - `fraudStatus`: `1` onaylı, `0` incelemede ("wait for notification before shipping"), `-1` reddedildi.
  - Diğerleri: `paymentId`, `basketId`, `conversationId`, `price`, `paidPrice`, `currency`, `itemTransactions[].paymentTransactionId` (iade için saklanmalı), `signature`.
- **İmza**: retrieve için alanlar şu sırayla `:` ile birleştirilir: `paymentStatus:paymentId:currency:basketId:conversationId:paidPrice:price:token`. Ortaya çıkan metin secretKey ile HMAC-SHA256'dan geçirilir ve hex kodlanır. `price` ve `paidPrice` sondaki sıfırları atılmış biçimde girer (`10.50` yerine `10.5`, `10.0` yerine `10`). Initialize yanıtının imzası `conversationId:token` üzerinden hesaplanır. [R] [Response Signature Validation](https://docs.iyzico.com/en/advanced/response-signature-validation)
- **SDK tuzağı:** resmi SDK'daki `verify_signature()` sonucu **döndürmüyor**, yalnızca `print('Signature verified:', verified)` yazıyor. Ayrıca `==` ile karşılaştırıyor; sabit zamanlı karşılaştırma yapmıyor. [R] [`iyzipay_resource.py`](https://github.com/iyzico/iyzipay-python/blob/master/iyzipay/iyzipay_resource.py). Bu yüzden doğrulamayı kendimiz yazmalıyız. SDK'nın `calculate_hmac_sha256_signature()` ve `strip_zero()` yardımcıları kullanılabilir, karşılaştırma `hmac.compare_digest` ile yapılır. Bu sorunları düzelten PR [#108](https://github.com/iyzico/iyzipay-python/pull/108) hâlâ açık. [R]
- İmza doğru olsa bile ek kontroller gerekir: `basketId`/`conversationId` siparişle eşleşmeli ve `paidPrice == order.total` olmalı. Bunlar resmi bir kural değil, savunmacı bir öneridir.

### 2.7 Webhook (isteğe bağlı)
- iyzico sunucudan sunucuya JSON bildirim gönderebilir. 2xx yanıt alana kadar 15 dakikada bir dener, en fazla 3 kez. HPP (Checkout Form) bildirimlerinde imza şöyle hesaplanır: `X-IYZ-SIGNATURE-V3 = HMAC-SHA256-hex(secretKey + iyziEventType + iyziPaymentId + token + paymentConversationId + status)`. Bu imzanın gönderilmesi için hesapta özelliğin açılması gerekiyor; bunun için iyzico ile e-posta üzerinden iletişime geçmek gerekiyor. [R] [Webhook](https://docs.iyzico.com/en/advanced/webhook)
- Webhook, müşteri ödeyip callback'ten önce tarayıcıyı kapattığı durumu da yakalar. Ancak Demo için şart değil: aynı durumu, temizlik komutunun retrieve sorgusu da kapatır (§4.4).

### 2.8 Sandbox test kartları [R] [Test Cards](https://docs.iyzico.com/en/add-ons/test-cards)
| Kart | Sonuç |
|---|---|
| 5528790000000008 | Başarılı (Halkbank MC kredi) |
| 4766620000000001 | Başarılı (Denizbank Visa banka kartı) |
| 4111111111111129 | Bakiye yetersiz |
| 4129111111111111 | Do not honour |
| 4124111111111116 | Geçersiz CVC2 |
| 4151111111111112 | 3DS başlatılamadı |
| 4125111111111115 | Süresi dolmuş kart |

- Son kullanma tarihi ve CVC rastgele girilebilir, ancak geçerli biçimde olmalı ve tarih gelecekte olmalı. [R] Sandbox 3DS SMS kodu `123456`'dır; bu bilgi önceki araştırmadan (03) alındı, test kartları sayfasında geçmiyor. [?]

### 2.9 Resmi Python SDK (`iyzipay`)
- Son sürüm **1.0.46**, yayın tarihi 2026-02-18. PyPI sınıflandırıcılarında Python 3.9–3.13 ve **3.12** var. [R] [PyPI](https://pypi.org/project/iyzipay/). Repodaki son commit de 2026-02-18 tarihli. [R] [GitHub](https://github.com/iyzico/iyzipay-python). Bakımı **sınırlı ama sürüyor**: arada yıllarca ara olsa da 2023, 2024 ve 2026'da sürüm çıkmış; açık PR'lar bekliyor.
- SDK yalnızca standart kütüphanedeki `http.client` ile çalışıyor. Projenin prod ortamı Python 3.12.6 (`render.yaml`) [K]. SDK projeye kurularak denenmedi. [?]
- İki risk tespit edildi [R] (`iyzipay_resource.py`):
  1. HTTP header'ları **sınıf düzeyinde paylaşılan bir dict** içinde tutuluyor (`header = {...}` ve her istekte `self.header.update(...)`). Prod'da gunicorn `--threads 4` ile çalışıyor [K] `render.yaml`. Aynı anda iki ödeme isteği gelirse `Authorization`/`x-iyzi-rnd` değerleri birbirine karışabilir (yarış koşulu). PR #108 bu sorunu da ele alıyor.
  2. `HTTPSConnection` **timeout verilmeden** açılıyor. iyzico yanıt vermezse istek, gunicorn'un 120 saniyelik worker timeout'una kadar bekler.
- Çözüm seçenekleri: (a) SDK çağrılarını `threading.Lock` ile sarmak (en basiti; timeout sorunu kalır) ya da (b) SDK yerine `requests` ile yaklaşık 40 satırlık ince bir istemci yazmak. Bu istemci IYZWSv2 header'ı (`HMAC-SHA256(randomKey + uriPath + body)` → `base64("apiKey:..&randomKey:..&signature:..")`, SDK'daki `generate_v2_hash`) ve timeout'u kendisi yönetir.

---

## 3. Mevcut kod: bugün ne var? [K]

- `orders/services.py::create_order_from_cart` tek bir `transaction.atomic` içinde çalışıyor. Sepetteki varyantları `select_for_update` ile kilitliyor, stok yetmezse `OutOfStockError` fırlatıp her şeyi geri alıyor. `Order` ve `OrderItem` kayıtlarını oluşturuyor ve stoğu `F("stock") - qty` ile **hemen** düşüyor.
- Durum ödeme yöntemine göre belirleniyor: `HAVALE` ise `PENDING` ("Ödeme bekleniyor"), diğerlerinde `CONFIRMED`. `PaymentMethod` yalnızca `HAVALE` ve `KAPIDA` içeriyor.
- `orders/views.py::checkout`: `@login_required` korumalı. Siparişi oluşturuyor, ardından `cart.clear()`, onay e-postası ve `orders:confirmation`'a yönlendirme yapıyor.
- `Order` modelinde ödeme sağlayıcısına ait hiçbir alan yok (token, payment id, ödeme zamanı). **Stok iadesi yapan bir iptal servisi de yok.** `CANCELLED` durumu tanımlı ama hiçbir yer stoğu geri vermiyor.
- `cart/cart.py::Cart` session'da `{variant_id: {"quantity": n}}` olarak tutuluyor. Bu yapı callback'te session olmayabileceği için önemli (§2.5).
- `Order.total` kart için `subtotal + shipping_cost` olur (`cod_fee_for` sadece KAPIDA'da sıfırdan büyük).

---

## 4. Birleşme noktaları

### 4.1 Sipariş ne zaman oluşturulmalı?
| | A) Ödeme öncesi sipariş + stok rezervasyonu (**önerilen**) | B) Ödeme sonrası sipariş |
|---|---|---|
| Akış | `create_order_from_cart` (status `AWAITING_PAYMENT`), sonra initialize, sonra yönlendirme | Sepet anlık görüntüsü ve token saklanır, sonra initialize ve yönlendirme; callback SUCCESS gelince `create_order_from_cart` çağrılır |
| Stok | Yönlendirmeden önce düşer, yani rezerve edilir | Ödeme alındıktan sonra düşer |
| Risk | Terk edilen ödemede stok 30+ dakika kilitli kalır; temizlik gerekir | Para çekildikten sonra `OutOfStockError` çıkabilir; bu durumda **iade (refund)** akışı gerekir |
| Mevcut kod | Servis neredeyse olduğu gibi kullanılabilir | Sepet anlık görüntüsü için ayrı bir model ya da session gerekir; callback'te session olmayabilir (§2.5) |
| `basketId` | Doğal olarak `order_number` | Ayrı bir deneme (attempt) kimliği gerekir |

### 4.2 A seçeneğinde akış
1. **checkout POST** (`payment_method=kart`): `create_order_from_cart(...)` ile `status=AWAITING_PAYMENT`, stok düşer. Sonra iyzico initialize çağrılır; yanıttaki imza (`conversationId:token`) doğrulanır ve `order.iyzico_token` kaydedilir. Ardından `redirect(paymentPageUrl)`. **Sepet henüz temizlenmez**, çünkü ödeme başarısız olursa müşteri tekrar deneyebilmeli. Initialize hata dönerse sipariş hemen `cancel_order` ile iptal edilir.
2. **callback POST** (`@csrf_exempt`, `@require_POST`, girişsiz): `token` ile retrieve çağrılır ve imza doğrulanır. `transaction.atomic` içinde `Order.objects.select_for_update().get(iyzico_token=token)` ile sipariş kilitlenir.
   - Sipariş artık `AWAITING_PAYMENT` değilse hiçbir şey yapılmaz; bu **idempotency** sağlar (çift POST, yenileme, webhook ile yarışma).
   - `paymentStatus == "SUCCESS"`, tutarlar eşleşiyor ve imza doğruysa: `CONFIRMED`, `iyzico_payment_id`, `paid_at`, ardından onay e-postası (`transaction.on_commit` ile).
   - Değilse `cancel_order(order)`, yani `CANCELLED` ve stok iadesi.
   - En sonda 303 ile `orders:payment_result` (GET) sayfasına yönlendirilir.
3. **sonuç GET** (`@login_required`, çerezler artık geliyor): sipariş `CONFIRMED` ise `cart.clear()` ve onay sayfası gösterilir. `CANCELLED` ise "Ödeme alınamadı" mesajı verilir; sepet durduğu için müşteri tekrar deneyebilir.

### 4.3 Stok iadesi: `cancel_order` (yeni servis)
`transaction.atomic` içinde siparişi `select_for_update` ile kilitler. Durum zaten `CANCELLED` ise çıkar. Değilse her `OrderItem` için `ProductVariant.objects.filter(pk=item.variant_id).update(stock=F("stock") + item.quantity)` çalıştırır (`variant` NULL ise atlanır) ve durumu `CANCELLED` yapar. Bu servis `create_order_from_cart`'taki düşümün aynadaki karşılığıdır ve admin'den yapılan iptallerde de işe yarar.

### 4.4 Terk edilen ödemeler
- Token 1800 saniye (30 dakika) geçerli [R]. Müşteri sekmeyi kapatırsa callback hiç gelmez.
- Önerilen `expire_pending_payments` komutu: `AWAITING_PAYMENT` durumunda ve 35 dakikadan eski siparişler için önce **retrieve** çağırır. Ödeme gerçekten alınmışsa sipariş onaylanır (callback kaçmış demektir); alınmamışsa `cancel_order` uygulanır.
- Render free planda cron yok (bu bilgi `render.yaml`'daki planla tutarlı, ama Render tarafında ayrıca doğrulanmadı [?]). Demo için iki basit yol var:
  - **Tembel temizlik:** checkout ya da admin listesi açılırken eski bekleyen siparişleri temizlemek.
  - Komutu `startCommand` içinde çalıştırmak.
- Ek önlem: aynı kullanıcı yeni bir kart ödemesi başlattığında, önceki `AWAITING_PAYMENT` siparişleri için de aynı kontrol ve iptal uygulanır. Böylece müşterinin yeniden denemesi kendi eski stoğuna takılmaz.

### 4.5 Eksik model alanları ve durumlar (önerilen migration)
- `PaymentMethod.KART = "kart", "Kredi / Banka Kartı"`.
- `Status.AWAITING_PAYMENT`. Alternatif olarak mevcut `PENDING` yeniden kullanılabilir, fakat şu an havale siparişi demek ve `order_detail.html` banka bilgisini `payment_method == "havale" and status == "pending"` koşuluna bağlıyor [K]. Ayrı bir durum daha açık olur, ancak etiket çakışmasın: PENDING'in etiketi zaten "Ödeme bekleniyor". Bu bir karar noktası (§7).
- `iyzico_token = CharField(max_length=64, blank=True, db_index=True)` (unique olması da düşünülebilir; Postgres'te `max_length` gerçekten uygulanır, CLAUDE.md'deki uyarıya bakın), `iyzico_payment_id = CharField(max_length=64, blank=True)`, `paid_at = DateTimeField(null=True, blank=True)`.
- İsteğe bağlı: `payment_raw = JSONField(null=True)` (retrieve yanıtı; hata ayıklama ve iade için `paymentTransactionId` saklar).
- `create_order_from_cart` içindeki durum seçimi kart için `AWAITING_PAYMENT` dönecek şekilde genişletilmeli. Ayrıca onay e-postası artık checkout view'ında değil, ödeme onaylandığında gönderilmeli.

### 4.6 Buyer ve adres eşlemesi
- `buyer.id = user.pk`, `name`/`surname` (`Address.full_name` bölünerek), `email = user.email`, `gsmNumber = address.phone` (`+90…` biçimine çevrilmeli [?]), `registrationAddress`/`city = address`, `country = "Turkey"`, `ip` (Render bir proxy arkasında; `X-Forwarded-For`).
- **`identityNumber` (TCKN) zorunlu, ama sistemde böyle bir alan yok.** iyzico'nun kendi sandbox örnekleri sabit bir değer kullanıyor (CF Sample Imp. içinde `"identityNumber":"74300864791"`). Demo için sabit değer yeterli. Canlıda ne yapılacağı açık soru.

### 4.7 Yerel geliştirme
- Doküman `callbackUrl` için SSL istiyor [R]. Callback tarayıcı üzerinden yapılan bir POST olduğundan, `http://127.0.0.1:8000` adresine sandbox'ta yönlendirme yapılıp yapılmadığı **denenmedi**. [?] Olmazsa Render'daki HTTPS demo adresinde ya da bir tünel üzerinden test edilir.
- Testler iyzico'ya gitmemeli: ince istemci (ya da SDK sarmalayıcısı) tek bir modülde toplanıp birim testlerinde mock'lanır. İmza doğrulaması için gerçek HMAC ile sahte bir yanıt üretilip test edilir.

---

## 5. Önerilen en basit yol (birkaç günlük Demo)

1. A seçeneği: siparişi ödeme öncesinde `AWAITING_PAYMENT` ile oluştur, stok rezerve edilsin. Mevcut atomik servis aynen kullanılır.
2. `paymentPageUrl`'e tam sayfa yönlendirme yap. Gömülü `checkoutFormContent` script'i ve HTMX ile uğraşma.
3. Callback view'ı: `csrf_exempt`, girişsiz, token ile sipariş bul, retrieve, `compare_digest` ile imza doğrula, `select_for_update` ile idempotent onay veya iptal, ardından 303 ile GET sonuç sayfası. Sepet temizliği ve kullanıcı mesajları bu GET sayfasında yapılır.
4. `cancel_order` servisi ile stok iadesi, ayrıca tembel temizlikle 35 dakikadan eski bekleyen siparişlerin kapatılması.
5. Webhook, taksit (`enabledInstallments`), iade, `fraudStatus=0` için inceleme akışı ve kayıtlı kart **Demo kapsamı dışında** kalır.
6. HTTP katmanında iki yol var: SDK + `threading.Lock` (en hızlı), ya da `requests` ile ince istemci (timeout ve thread güvenliği dahil). İkincisi kabaca yarım gün daha sürer; seçim insana ait.

---

## 6. Kaynaklar
- iyzico, CF-Initialize: https://docs.iyzico.com/en/payment-methods/checkoutform/cf-implementation/cf-initialize
- iyzico, CF Başlatma (TR, OpenAPI şeması): https://docs.iyzico.com/odeme-metotlari/odeme-formu/cf-entegrasyonu/cf-baslatma
- iyzico, CF-Retrieve: https://docs.iyzico.com/en/payment-methods/checkoutform/cf-implementation/cf-retrieve
- iyzico, CF Sample Imp. (callback POST, tokenExpireTime, paymentStatus SUCCESS): https://docs.iyzico.com/en/payment-methods/checkoutform/cf-implementation/cf-sample-imp.
- iyzico, Response Signature Validation: https://docs.iyzico.com/en/advanced/response-signature-validation
- iyzico, Webhook: https://docs.iyzico.com/en/advanced/webhook
- iyzico, Error Codes (5050, 5062): https://docs.iyzico.com/en/add-ons/error-codes
- iyzico, Test Cards: https://docs.iyzico.com/en/add-ons/test-cards
- iyzico, Live vs Sandbox: https://docs.iyzico.com/en/getting-started/preliminaries/live-vs-sandbox
- iyzipay-python (kaynak, `iyzipay/iyzipay_resource.py`, `samples/*checkout_form*.py`): https://github.com/iyzico/iyzipay-python
- iyzipay-python PR #108 (verify_signature / thread safety): https://github.com/iyzico/iyzipay-python/pull/108
- PyPI iyzipay: https://pypi.org/project/iyzipay/
- Django, `SESSION_COOKIE_SAMESITE`: https://docs.djangoproject.com/en/5.1/ref/settings/#session-cookie-samesite
- Django, CSRF: https://docs.djangoproject.com/en/5.1/ref/csrf/
- MDN, SameSite: https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Set-Cookie#samesitesamesite-value
- Repo: `orders/models.py`, `orders/services.py`, `orders/views.py`, `cart/cart.py`, `templates/orders/order_detail.html`, `render.yaml`, `config/settings.py`

---

## 7. Açık sorular (insanın karar vermesi gerekenler)
1. **Sipariş ödeme öncesinde mi oluşturulsun (A), sonrasında mı (B)?** Öneri A.
2. **Durum:** yeni `AWAITING_PAYMENT` mı eklensin, yoksa `PENDING` mi yeniden kullanılsın? Etiketler nasıl olacak ("Ödeme bekleniyor" ile "Kart ödemesi bekleniyor" ayrımı)?
3. **Rezervasyon süresi:** terk edilen ödemede stok ne kadar kilitli kalsın (öneri 35 dk), ve temizlik nasıl çalışsın (tembel temizlik mi, startCommand mi, harici cron mu)?
4. **HTTP katmanı:** SDK + lock mu, yoksa `requests` ile ince istemci mi?
5. **TCKN:** Demo'da sabit bir değer kullanılabilir. Canlıda checkout'ta TCKN istenecek mi?
6. **Kapsam:** iyzico formundaki havale/BKM/"iyzico ile öde" gibi kart dışı seçenekler kapatılacak mı (panelden mümkün mü, doğrulanmadı)? Taksit açılacak mı (açılırsa `paidPrice` ile `order.total` farklılaşır)?
7. **`fraudStatus = 0` (inceleme)** durumunda sipariş onaylansın mı, yoksa ayrı bir durumda mı beklesin?
8. Yerelde HTTP callback çalışıyor mu? Denenmesi gerekiyor; çalışmazsa test Render üzerinde ya da bir tünelle yapılır.
