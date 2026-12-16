# Araştırma: iyzico tam iade için hangi uç (iptal / iade / iade V2)

Tarih: 2026-12-16 · Dal: `feat/para-iadesi`

Bağlam: Admin, ödenmiş bir Kart siparişini butona basarak **tam** iade eder (kargo dahil `order.total`). Bu, fraud incelemesindeki (`fraudStatus=0`) siparişleri de kapsar. Bugün sipariş başına yalnızca `iyzico_payment_id` ve `token` saklanıyor (`orders/iyzico.py`).

İşaretler: **[R]** resmi kaynakta (docs.iyzico.com ya da iyzico'nun GitHub'daki resmi SDK kaynağı) doğrulandı · **[?]** doğrulanamadı.

---

## 0. Sonuç / öneri

1. **İki adımlı akış: önce İptal (`/payment/cancel`), olmazsa İade (`/payment/refund`, kalem başına).**
   - İptal yalnızca `paymentId` ister, tutar almaz ve her zaman tamdır. Aynı gün (bankanın gün sonundan önce) çalışır, ekstrede kayıt bırakmaz. Tam iade isteğimizle birebir örtüşür. [R]
   - Gün sonu geçtiyse İade v1 kullanılır: sepetteki **her kalem** (ürünler + `KARGO`) için ayrı bir `paymentTransactionId` + `price` çağrısı yapılır. Kalemlerin toplamı `order.total`'a eşittir. [R]
2. **İade V2 (`/v2/payment/refund`, `paymentId` ile) bu proje için önerilmez.** İngilizce resmi doküman, sepette birden fazla ürün olan siparişlerde kullanılmasını açıkça önermiyor ("strictly not recommended"). Bizim sepetimizde kargo da ayrı kalem olduğu için hemen her siparişte ≥2 kalem var. [R] Tam tutarla V2 çağrısının tüm kalemlere dağıtılıp dağıtılmadığı dokümante edilmemiş. [?]
3. **Saklanması gereken yeni alanlar:**
   - Kalem başına `paymentTransactionId` (ve iade için kalemin `paidPrice`'ı). Bunlar CF sonuç sorgusunun (`retrieve`) yanıtındaki `itemTransactions[]` içinde geliyor. Bugün okunmuyor. [R] İki seçenek var: (a) ödeme onaylanınca `OrderItem` ve kargo için saklamak, (b) iade anında saklı `token` ile `retrieve`'i yeniden çağırıp `itemTransactions`'ı oradan almak. (b), CF sonucunun günler sonra da sorgulanabildiğini varsayar. Bu doğrulanmadı [?], bu yüzden (a) daha güvenli. `itemId` olarak `I{item.pk}` ve `KARGO` gönderildiği için eşleme kolaydır.
   - İade kaydı: iadenin zamanı, yolu (`cancel` / `refund`), iade edilen tutar ve denetim için iyzico referansları (`cancelHostReference` / `refundHostReference`, `authCode`). Yarıda kalan bir kalem bazlı iadeyi kaldığı yerden sürdürmek için kalem başına "iade edildi" bilgisi de gerekir. İdempotentlik anahtarı yok (bkz. §5).
4. **İmza:** İade v1 yanıtı imzalıdır: `paymentId:price:currency:conversationId`, HMAC-SHA256 hex. Bu, mevcut `_signature`/`_signature_ok` ve `amount()` ile birebir doğrulanabilir. **İptal yanıtında imza yok.** Bu yüzden iptal sonucu `status` + `paymentId` eşleşmesiyle kabul edilir, istenirse ardından ödeme sorgulanarak teyit edilir. [R]
5. **Fraud incelemesindeki ödeme:** Dokümanlar, `fraudStatus=0` iken iptal ya da iade yapılıp yapılamayacağını söylemiyor. [?] `-1` sonucunda ödeme "iade edildi ve hileli olarak işaretlendi" sayılır. Yani iyzico'nun kendi reddi zaten parayı geri verir; aynı ödemeyi bir de bizim iade etmemiz başarısız dönmeli. [R/?] Admin butonu, iyzico'nun yanıtını (`errorCode`/`errorMessage`) olduğu gibi göstermeli. Bu konu sandbox'ta denenmeli ya da entegrasyon@iyzico.com'a sorulmalı.

---

## 1. Üç ucun karşılaştırması

| | İptal (Cancel) | İade (Refund v1) | İade V2 (Amount Base Refund) |
|---|---|---|---|
| Yol | `POST /payment/cancel` | `POST /payment/refund` | `POST /v2/payment/refund` |
| Kimlik | `paymentId` | `paymentTransactionId` (kalem) | `paymentId` |
| Tutar | Yok, her zaman tam | `price` zorunlu, tam ya da kısmi | `price` zorunlu, tam ya da kısmi |
| Zaman | Ödemenin yapıldığı gün (banka mutabakatından önce) | 365 gün içinde, 7/24 | 365 gün (genel kural) |
| Kısmi | Desteklenmez | Kalem tutarına kadar, art arda birden fazla | Ödeme tutarına kadar |
| Yanıt imzası | Yok | Var | Var |
| Çok kalemli sepet | Sorun yok | Kalem başına çağrı | **Önerilmiyor** (EN doküman) |

Kaynaklar: [İptal ve İade (TR)](https://docs.iyzico.com/ek-servisler/iptal-ve-iade), [Refund & Cancel (EN)](https://docs.iyzico.com/en/advanced/refund-and-cancel) [R]

- "iyzico üzerinden yapılan bir ödeme 365 gün içerisinde 7/24 iade edilebilmektedir." [R] (TR sayfa)
- İptal: "bankalar kendi mutabakatlarını gerçekleştirmeden önce … ödemenin alındığı gün içinde herhangi bir ödemeyi iptal edebilmektedir." Ekstrede giriş/çıkış kaydı oluşmaz, kısmi iptal yoktur. [R]
- "Refund or Cancel a payment only after the payment is charged." [R] (EN uyarı kutusu)
- İade v1: tutar, kalemin `itemTransaction.paidPrice`'ını ya da kalan iade edilebilir tutarı aşamaz. Kurala uyulduğu sürece art arda birden fazla iade yapılabilir. [R]
- İade V2: "Ödeme kırılımı belirtilmez; iade edilecek kırılım sistem tarafından otomatik belirlenir." [R] (TR) EN sayfadaki uyarı kutusu: "It is strictly not recommended to use the Refund V2 service for orders with more than one product in the basket." [R] TR sayfada bu uyarı yok. Hangi kırılımın seçildiği ve tam tutarın birden çok kırılıma yayılıp yayılmadığı yazmıyor. [?]
- Gün sonu kuralı: [Test ve Doğrulama](https://docs.iyzico.com/on-hazirliklar/test-ve-dogrulama) (TC-REF-12), aynı gün gönderilen iade için bankaya bağlı olarak `10223` (gün sonu yapılmalı) dönebileceğini ve "sistem bu durumda iptale yönlendirir" dediğini belirtiyor. [R] Bu cümle iyzico'nun iadeyi kendiliğinden iptale çevirdiği anlamına mı geliyor, yoksa entegrasyonun iptale geçmesi gerektiği mi, net değil. [?] Güvenli yorum: `10223` gelirse biz iptal çağırırız. Tersine, iptalin gün sonundan sonra hangi kodla reddedildiği dokümante edilmemiş. [?]

### SDK'larda uçlar [R]
- Python SDK yalnızca v1'leri içeriyor: `Cancel` → `/payment/cancel`, `Refund` → `/payment/refund`. V2 yok. [iyzipay-python `iyzipay/iyzipay_resource.py`](https://github.com/iyzico/iyzipay-python/blob/master/iyzipay/iyzipay_resource.py)
- Node: `lib/resources/RefundV2.js` → `/v2/payment/refund`; `lib/resources/Refund.js`, `lib/resources/Cancel.js`. [iyzipay-node](https://github.com/iyzico/iyzipay-node/tree/master/lib)
- PHP: `src/Iyzipay/Model/AmountBaseRefund.php` → `/v2/payment/refund`; `Refund.php`, `Cancel.php`. [iyzipay-php](https://github.com/iyzico/iyzipay-php/tree/master/src/Iyzipay/Model)
- Java: `Refund.create` → `/payment/refund`, `Refund.createV2` → `/v2/payment/refund`, `Cancel.create` → `/payment/cancel`. [iyzipay-java `model/Refund.java`](https://github.com/iyzico/iyzipay-java/blob/master/src/main/java/com/iyzipay/model/Refund.java)

---

## 2. İstek alanları

### İptal `/payment/cancel` [R]
| Alan | Zorunlu | Not |
|---|---|---|
| `paymentId` | evet | `order.iyzico_payment_id` |
| `locale` | hayır | `tr` / `en` |
| `conversationId` | hayır | Yanıtta geri döner, `order.order_number` uygun |
| `ip` | hayır | Admin'in IP'si |
| `reason` | hayır | `double_payment`, `buyer_request`, `fraud`, `other` |
| `description` | hayır | Gönderilirse `reason` zorunlu (TR doküman) |

Kaynaklar: TR/EN doküman, [node `CreateCancelRequest.js`](https://github.com/iyzico/iyzipay-node/blob/master/lib/requests/CreateCancelRequest.js) (`locale, conversationId, paymentId, ip, reason, description`). `reason` değerlerinin büyük/küçük harfi: TR doküman `OTHER, FRAUD, BUYER_REQUEST, DOUBLE_PAYMENT` gösteriyor, SDK sabitleri küçük harf gönderiyor ([php `Model/RefundReason.php`](https://github.com/iyzico/iyzipay-php/blob/master/src/Iyzipay/Model/RefundReason.php): `"double_payment"`, `"buyer_request"`, `"fraud"`, `"other"`). Gönderilecek biçim olarak **SDK'daki küçük harf** esas alınmalı. İkisinin de kabul edilip edilmediği doğrulanamadı. [?] EN doküman, iptal için `reason`/`description` alanlarını listelemiyor.

### İade v1 `/payment/refund` [R]
| Alan | Zorunlu | Not |
|---|---|---|
| `paymentTransactionId` | evet | Kalemin işlem kimliği (`itemTransactions[].paymentTransactionId`) |
| `price` | evet | Kalemin iade tutarı; ≤ `itemTransaction.paidPrice` − önceki iadeler |
| `currency` | hayır | `TRY` |
| `locale`, `conversationId`, `ip` | hayır | |
| `reason`, `description` | hayır | İptaldeki gibi |

Kaynaklar: TR/EN doküman, [node `CreateRefundRequest.js`](https://github.com/iyzico/iyzipay-node/blob/master/lib/requests/CreateRefundRequest.js), [java `RefundSample.java`](https://github.com/iyzico/iyzipay-java/blob/master/src/test/java/com/iyzipay/sample/RefundSample.java) (`should_refund_fraudulent_payment`: `reason=FRAUD`).

### İade V2 `/v2/payment/refund` [R]
`paymentId` (zorunlu), `price` (zorunlu), `locale`, `conversationId`, `currency`, `ip`. `reason`/`description` yok. Kaynaklar: TR/EN doküman, [node `CreateRefundV2Request.js`](https://github.com/iyzico/iyzipay-node/blob/master/lib/requests/CreateRefundV2Request.js), [php `Request/AmountBaseRefundRequest.php`](https://github.com/iyzico/iyzipay-php/blob/master/src/Iyzipay/Request/AmountBaseRefundRequest.php), [java `request/CreateRefundV2Request.java`](https://github.com/iyzico/iyzipay-java/blob/master/src/main/java/com/iyzipay/request/CreateRefundV2Request.java).

### `paymentTransactionId` nereden gelir [R]
CF sonuç sorgusu (`/payment/iyzipos/checkoutform/auth/ecom/detail`) ödeme kaynağının alanlarını döner: `fraudStatus` ve `itemTransactions[]`. Her kalemde `itemId`, `paymentTransactionId`, `transactionStatus`, `price`, `paidPrice`, `subMerchantKey`, `subMerchantPrice` vb. bulunur. [java `model/PaymentResource.java`](https://github.com/iyzico/iyzipay-java/blob/master/src/main/java/com/iyzipay/model/PaymentResource.java) (`CheckoutForm extends PaymentResource`), [java `model/PaymentItem.java`](https://github.com/iyzico/iyzipay-java/blob/master/src/main/java/com/iyzipay/model/PaymentItem.java). Mevcut `retrieve()` bunları okumuyor.

---

## 3. Yanıt alanları [R]

- **İptal:** `status, locale, systemTime, conversationId, paymentId, price, currency, authCode, hostReference, cancelHostReference`. **`signature` yok.** Kaynaklar: TR/EN doküman; [java `model/Cancel.java`](https://github.com/iyzico/iyzipay-java/blob/master/src/main/java/com/iyzipay/model/Cancel.java) (imza alanı ve `verifySignature` yok, `ResponseSignatureGenerator`'ı uygulamıyor); [php `Model/Cancel.php`](https://github.com/iyzico/iyzipay-php/blob/master/src/Iyzipay/Model/Cancel.php).
- **İade v1:** `status, locale, systemTime, conversationId, paymentId, paymentTransactionId, price, currency, authCode, hostReference, refundHostReference, retryable, signature`. Kaynaklar: TR/EN doküman, [java `model/Refund.java`](https://github.com/iyzico/iyzipay-java/blob/master/src/main/java/com/iyzipay/model/Refund.java).
- **İade V2:** v1 ile aynı, yalnızca `paymentTransactionId` yok. Kaynak: doküman. Node birim testindeki örnek yanıt: `{"status":"success","conversationId":"123456789","paymentId":"25180208","price":15,"currency":"TRY","authCode":"581421","hostReference":"…","refundHostReference":"…","retryable":false,"signature":"…"}`. [node `test/unit/RefundV2Test.js`](https://github.com/iyzico/iyzipay-node/blob/master/test/unit/RefundV2Test.js) Yanıtta `price` bir JSON sayısıdır. Mevcut `parse_float=Decimal` ve `amount()` bunu `"15"` yapar.
- **Hata yanıtı (hepsi):** `status: "failure"`, `errorCode`, `errorMessage`, `locale`, `systemTime`, `conversationId`, `paymentId`, `paymentTransactionId`, `price`, `retryable`. Her zamanki gibi HTTP 200 + `status`'a bakılır. `retryable`, tekrar denenip denenemeyeceğini söyler. [R] (TR doküman)

---

## 4. İmza ve kimlik doğrulama

### İstek kimlik doğrulaması (IYZWSv2) [R]
Mevcut `_post` ile **aynı**: `HMAC-SHA256(secret, rnd + path + gövde)` hex, sonra `base64("apiKey:…&randomKey:…&signature:…")`, `Authorization: IYZWSv2 …`. Üç SDK da üç uç için aynı V2 başlık üreticisini kullanıyor:
- [java `IyziAuthV2Generator.java`](https://github.com/iyzico/iyzipay-java/blob/master/src/main/java/com/iyzipay/IyziAuthV2Generator.java): `dataToSign = randomString + path + json(request)`.
- php: `Cancel::create`, `Refund::create`, `AmountBaseRefund::create` → `parent::getHttpHeadersV2($uri, $request, $options)`.
- java: `Refund.create`/`createV2`/`Cancel.create` → `getHttpHeadersV2(path, …)`.

Yani yeni uçlar için `_post(path, payload)` doğrudan kullanılabilir.

### Yanıt imzası [R]
[İmza yanıtının doğrulanması](https://docs.iyzico.com/ek-servisler/imza-yanitinin-dogrulanmasi) tablosu:
- İade `/payment/refund`: `paymentId, price, currency, conversationId`
- Tutar Bazlı İade `/v2/payment/refund`: `paymentId, price, currency, conversationId`
- İptal: tabloda yok.

Java SDK'da aynı sıra: `Refund.verifySignature` = `generateSignature(secretKey, [paymentId, price, currency, conversationId])`, `:` ile birleştirilir, `BigDecimal` için `stripTrailingZeros().toPlainString()`, `null` → `""`, hex küçük harf. Java örneklerinde hem `create` hem `createV2` için `assertTrue(refund.verifySignature(...))` var. [java `ResponseSignatureGenerator.java`](https://github.com/iyzico/iyzipay-java/blob/master/src/main/java/com/iyzipay/ResponseSignatureGenerator.java), [java `RefundSample.java`](https://github.com/iyzico/iyzipay-java/blob/master/src/test/java/com/iyzipay/sample/RefundSample.java)

Mevcut istemciyle karşılaştırma: aynı yaklaşım. `_signature_ok(":".join([paymentId, amount(price), currency, conversationId]), data["signature"])`. `amount()`, Java'nın `stripTrailingZeros().toPlainString()`'iyle aynı işi yapıyor. Başarısız yanıtlarda imza beklenmez (retrieve'deki gibi).

Çelişki: Node örneği `samples/IyziPayRefundV2Samples.js` V2 yanıtını `[paymentId, conversationId]` ile doğruluyor. [R, ama doküman ve Java ile çelişiyor] Bu örnek sonucu yalnızca `console.log` ediyor, assert etmiyor. Doküman tablosu ve Java'nın assert'li örneği esas alınmalı. `RefundV2Test.js`'teki sahte imza, `secretKey="secretKey"` ile iki sıradan hiçbirini tutmuyor (yerelde denendi). Sahte veri olduğu anlaşılıyor.

---

## 5. Hata kodları ve idempotentlik

| Kod | Anlam | Kaynak |
|---|---|---|
| `10223` | Gün sonu yapılmalı: aynı gün gönderilen iadede bankaya bağlı olarak döner → iptale geç | [Hata kodları](https://docs.iyzico.com/ek-bilgiler/hata-kodlari), Test ve Doğrulama TC-REF-12 [R] |
| `10237` | Debit kart işlemlerinde iade yapılamaz (banka izin vermiyor, iyzico ile iletişim) | Hata kodları [R] |
| `5086` | Üye işyerine ait ödeme kaydı bulunamadı (iptal isteğinde yanlış `paymentId`) | Hata kodları [R] |
| `10245` | Kırılıma verilen iade tutarı + önceki iadeler kırılım tutarından büyük olamaz (dokümanda alternatif ödeme yöntemleri için anlatılıyor) | Hata kodları [R] |
| `1000` / `1001` | Geçersiz imza / API bilgileri bulunamadı (sandbox anahtarı + canlı URL) | Hata kodları, TC-NEG-20 [R] |

- **İdempotentlik anahtarı yok.** İsteklerde böyle bir alan bulunmuyor. `conversationId` yalnızca yanıtta geri dönüyor. [R] (istek şemaları)
- **İkinci iptal:** "Zaten iptal edilmiş bir ödemenin ikinci kez iptal edilmesi başarısız olmalı ve tutar ikinci kez iade edilmemelidir" (TC-REF-09). Dönen hata kodu dokümante edilmemiş. [R/?]
- **Kalanı aşan iade:** başarısız olmalı ve iade kaydı oluşmamalı (TC-REF-05). Kod belirtilmemiş. [R/?]
- **İptal edilmiş ödemeye iade** ya da **iade edilmiş ödemeye iptal** için kod bulunamadı. [?]
- **İptal/iade edilemeyen test kartı:** sandbox'ta `5406670000000009` ile yapılan ödeme başarılı olur, ama iptal ve iade başarısız döner (TC-REF-07). Hata yolunu test etmek için kullanışlı. [R] [Test ve Doğrulama](https://docs.iyzico.com/on-hazirliklar/test-ve-dogrulama)
- **Tasarım sonucu:** Çifte iadeyi iyzico reddediyor gibi görünüyor, ama koda güvenilmemeli. Yerelde, iyzico çağrısından önce siparişi `select_for_update` ile kilitlemek ve "iade sürüyor/tamamlandı" durumu tutmak gerekir. Kalem bazlı iadede, yarıda kalan bir çağrı dizisi yalnızca iade edilmemiş kalemlerle sürdürülmeli. Zaman aşımında (yanıt alınamadı) sonuç bilinmez. `retryable` ya da ödeme sorgusuyla teyit edilmeden yeniden denenmemeli. [?: iyzico'nun ödeme sorgusunun iade durumunu nasıl gösterdiği bu araştırmada incelenmedi]

---

## 6. Fraud incelemesi, sandbox, marketplace

- **fraudStatus:** `0` incelemede (teslimatı durdur), `1` onay, `2` incelemeden sonra onay, `-1` incelemeden sonra red: "Ödeme iade edildi ve hileli olarak işaretlendi". İnceleme sonucu e-postayla, panelde tanımlı bildirim URL'ine POST (`{"paymentId":…,"fraudStatus":-1}`) ile ya da ödeme sorgusuyla öğrenilir. [R] [Fraud Bildirimleri](https://docs.iyzico.com/ek-servisler/fraud-bildirimleri)
- **İnceleme sürerken (`0`) iptal/iade:** dokümanlarda yok. [?] Java SDK'da `reason=FRAUD` ile iade örneği var (`should_refund_fraudulent_payment`). Bu, satıcının fraud gerekçesiyle iade yapabildiğini gösteriyor, ama incelemedeki ödemeye özel değil. [R/?]
- **Sandbox:** Uçların sandbox'ta (`https://sandbox-api.iyzipay.com`) var olduğu, mimarinin canlıyla aynı olduğu genel kuraldan çıkıyor. Test senaryoları (TC-REF-*) iptal ve iadeyi sandbox'ta test edilecek akışlar olarak listeliyor. [R] Sandbox'ta "gün sonu" ne zaman oluyor, aynı gün iade `10223` dönüyor mu, gece iptal reddediliyor mu: dokümante edilmemiş. [?] Kendi denemelerimizle görülmeli.
- **Marketplace / `subMerchantKey`:** İade dokümanlarında marketplace'e özel bir alan ya da kural yok. İptal ve iade istekleri `subMerchantKey` almıyor. [R: istek şemaları] Marketplace hesapta kalemlerin `itemTransactions[].subMerchantKey`/`subMerchantPrice` ile döndüğü biliniyor (`PaymentItem.java`). İadenin alt üye işyeri payını nasıl düşürdüğü ya da onay gerekip gerekmediği doğrulanamadı. [?] Herkese açık örnek sandbox anahtarlarıyla (marketplace) yapılan denemenin, kendi standart sandbox hesabında farklı sonuç verebileceği akılda tutulmalı.
- **Debit kart:** Bazı bankalar debit kart işleminde iadeye izin vermiyor (`10237`). Aynı gün iptal bu durumda da tek temiz yol olabilir. [R/?]

---

## 7. Doğrulanamayanlar (özet)

- V2'nin tam tutarı birden çok kırılıma dağıtıp dağıtmadığı; TR sayfada çok ürün uyarısının neden olmadığı.
- `fraudStatus=0` iken iptal/iade davranışı; `-1`'de iadeyi kimin yaptığı (iyzico mu, biz mi).
- "Zaten iptal edildi / zaten iade edildi" durumlarının hata kodları; iptalin gün sonundan sonraki red kodu.
- TC-REF-12'deki "sistem bu durumda iptale yönlendirir" cümlesinin tam anlamı.
- Sandbox'ta gün sonu zamanlaması; marketplace hesaplarda iadenin etkisi.
- CF sonucunun (`retrieve`, token ile) günler sonra hâlâ sorgulanabilir olup olmadığı.
- `reason` değerlerinin büyük harf (doküman) / küçük harf (SDK) kabulü.

---

## 8. Sandbox denemesi (2026-12-16)

Betik: `.scratch/abruzzo-eticaret/sandbox/iade_denemesi.py`. Standart (marketplace olmayan) sandbox hesabı, 3D'siz `/payment/auth`, 2 kalem (600 + kargo 49,90), PR #70'in istemcisi (`cancel_payment`, `refund_transaction`).

| Deneme | Sonuç |
|---|---|
| Ödeme (5528 7900 0000 0008) | `itemTransactions` geldi (`itemId` I1/KARGO, `paidPrice` "600.00000000"), `fraudStatus=1` |
| Aynı gün iptal | Başarılı. `cancelHostReference` sandbox'ta sabit sahte değer (`mock00001iyzihostrfn-02`) |
| İkinci iptal | `8514` "Bu işlem önceden başlatıldı ve devam etmektedir" |
| İptalden sonra kalem iadesi / iadeden sonra iptal | `5088` "Ödeme önceden iptal edilmiştir" |
| Aynı gün kalem başına iade (iki kalem) | İkisi de başarılı: sandbox aynı gün iadeyi kabul ediyor, `10223` dönmüyor. Yanıt imzası (`paymentId:price:currency:conversationId`) ve tutar doğrulaması gerçek yanıtta geçti |
| Kalanı aşan ikinci iade | `5093` "…iade tutarı … kırılımın tutarından büyük olamaz" |
| İadesiz test kartı (5406 6700 0000 0009): iptal ve iade | İkisi de `10220` "Ödeme alınamadı" |
| Marketplace anahtarı standart hesapla | Ödeme `5076` "Standard üye işyeri için subMerchantKey veya subMerchantPrice gönderilemez" |

Denenemeyenler: gün sonundan sonraki iptal reddi (sandbox gün sonunu taklit etmiyor gibi), fraud incelemesindeki (`fraudStatus=0`) ödeme (sandbox'ta oluşturulamıyor), Checkout Form `retrieve` yanıtındaki `itemTransactions` (aynı ödeme kaynağı modeli; burada `/payment/auth` yanıtı görüldü).
