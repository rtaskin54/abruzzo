# Araştırma: Ödeme sağlayıcısı seçimi (iyzico / PayTR / Param / diğerleri)

Tarih: 2026-12-08 · Bilet: [03-odeme-saglayicisi](../issues/03-odeme-saglayicisi.md)

Kısıtlar (map.md): Django + HTMX, kart verisi sunucumuza değmeyecek (hosted form/iframe + 3D Secure), Demo birkaç gün içinde, Canlı sonra.

İşaretler: **[R]** resmi kaynakta doğrulandı · **[3P]** yalnızca üçüncü taraf kaynak · **[?]** doğrulanamadı / teklif usulü.

---

## 1. Özet karşılaştırma

| Ölçüt | iyzico | PayTR | Param (ParamPOS) |
|---|---|---|---|
| Sandbox'a erişim | Self-servis kayıt, **dakikalar içinde**, firma belgesi gerekmez [R] | Ayrı sandbox yok; anahtarlar mağaza panelinde, **üye işyeri başvurusu gerekir** [R/?] | Dokümanda herkese açık test bilgileri var, ama **sunucunun statik IP'sinin Param'a bildirilmesi** gerekiyor [3P, doküman 403 verdi] |
| Hosted form / iframe | Checkout Form: gömülü (base64 HTML/JS) veya `paymentPageUrl` ile iyzico'nun barındırdığı sayfa [R] | iFrame API: `https://www.paytr.com/odeme/guvenli/{token}` iframe [R] | 3D akışında bankanın sayfasına yönlendirme; ortak ödeme sayfası var ama doğrulanamadı [?] |
| 3D Secure | Form içinde sağlayıcıda; OTP sandbox'ta sabit `123456` [R] | Destekleniyor; "Smart Secure" risk bazlı 3D'ye yönlendirir [R] | `TP_WMD_UCD` → 3D → `TP_WMD_Pay` [3P] |
| Python | Resmi `pip install iyzipay` (Python 3.9+), checkout-form örnekleri var [R] | SDK yok, ama resmi dokümanda Python 3.6+ örnek kodu var; basit form-POST + HMAC [R] | **SOAP** (asmx/WSDL), resmi Python SDK yok [3P] |
| Sonuç doğrulama | Retrieve yanıtında HMAC-SHA256 `signature`; webhook'ta `X-IYZ-SIGNATURE-V3` [R] | Bildirim URL'ine POST + HMAC-SHA256 `hash`; yanıt düz metin `OK` [R] | SHA2B64 hash [3P] |
| Taksit | `enabledInstallments` dizisi, taksit/BIN servisi [R] | `max_installment` (0, 2–12), `no_installment` [R] | Var [3P] |
| Komisyon (yayımlanan) | **%4,29 + 0,25 TL** / başarılı işlem (BSMV dahil), kurulum ücreti yok [R] | **Yayımlanmıyor**, kişiye özel teklif; kurulum/aidat yok [R]. Üçüncü taraflar ~%1,99–2,80 diyor [3P] | Standart **%4,15**, ParamKart Business ile %2,19–2,29 [3P, param.com.tr arama özeti] |
| Para aktarımı | Standart entegrasyon: haftalık, **~3 hafta blokaj** (zamanla kısalabilir) [R] | Mağazaya tanımlı valörde; sayfa hem "ertesi iş günü" hem "1–3 iş günü" diyor [R] | Teklif usulü [?] |
| Canlı için belge | İmza sirküleri, vergi levhası, ortak kimlikleri, IBAN doğrulama; **şahıs şirketi kabul**; Sanal POS için şirket şart; onay ~24 saat [R] | Vergi levhası, imza sirküleri/beyannamesi, kimlik, ikametgâh, IBAN; şahıs şirketi kabul; başvuru ~2 saatte işleme alınır [R] | Teklif/başvuru [?] |

---

## 2. iyzico (önerilen)

### Sandbox – nasıl hemen alınır
- Kayıt: <https://sandbox-merchant.iyzipay.com/auth/register> → giriş → **Ayarlar > Firma Ayarları / Merchant Settings > API Anahtarları > Detayı göster**. Her hesapta `merchantId`, `sandbox-` önekli API Key ve Secret Key. [R] [Sandbox](https://docs.iyzico.com/en/getting-started/preliminaries/sandbox)
- Firma belgesi istenmez; e-posta doğrulaması gerekip gerekmediği dokümanda yazmıyor. [?]
- API: sandbox `https://sandbox-api.iyzipay.com`, canlı `https://api.iyzipay.com`; mimari aynı, sadece URL ve anahtarlar farklı. [R] [Live vs Sandbox](https://docs.iyzico.com/en/getting-started/preliminaries/live-vs-sandbox)
- Sandbox'ta SMS/OTP her zaman `123456`. [R] [Sandbox TR](https://docs.iyzico.com/on-hazirliklar/sandbox)
- Test kartları (SKT gelecekte herhangi bir tarih, CVV doğru formatta herhangi bir değer) [R] [Test kartları](https://docs.iyzico.com/ek-bilgiler/test-kartlari):
  - Başarılı: `5890040000000016` (Akbank MC debit), `4603450000000000` (Denizbank Visa kredi)
  - Hata: `4111111111111129` (yetersiz bakiye), `4125111111111115` (süresi geçmiş kart)

### Entegrasyon (Checkout Form)
1. `POST /payment/iyzipos/checkoutform/initialize/auth/ecom`: `price`, `paidPrice`, `currency`, `callbackUrl` (geçerli SSL zorunlu), `buyer`, `shippingAddress` (fiziksel ürün varsa), `billingAddress`, `basketItems`, isteğe bağlı `enabledInstallments`, `basketId`, `conversationId`. Yanıtta `token`, `checkoutFormContent` (base64 HTML/JS, sayfaya gömülür) ve `paymentPageUrl` (iyzico'nun barındırdığı sayfa) döner. [R] [CF başlatma](https://docs.iyzico.com/odeme-metotlari/odeme-formu/cf-entegrasyonu/cf-baslatma)
2. Müşteri, kart bilgilerini ve 3D'yi iyzico tarafında tamamlar, sonra `callbackUrl`'e döner. Dönüşte token'ın POST ile geldiği yaygın bilinir ama sayfada açıkça yazmıyor. [?]
3. `POST /payment/iyzipos/checkoutform/auth/ecom/detail` ile `token` sorgulanır. `paymentStatus`, `paymentId`, `fraudStatus` (1 onay / 0 inceleme / -1 red; yalnızca 1 ise kargola), `installment` döner. [R] [CF sorgulama](https://docs.iyzico.com/odeme-metotlari/odeme-formu/cf-entegrasyonu/cf-sorgulama)
- **Demo için en sade yol:** HTMX/JS ile uğraşmadan `paymentPageUrl`'e redirect et. Gömülü form isteğe bağlı.
- `callbackUrl` SSL ister. Demo test adresinin HTTPS olması yeterli; localhost için tünel (ngrok vb.) gerekir.

### İmza doğrulama [R] [İmza doğrulama](https://docs.iyzico.com/ek-servisler/imza-yanitinin-dogrulanmasi)
- HMAC-SHA256 (anahtar = secretKey), hex digest, alanlar `:` ile birleştirilir.
- Initialize: `conversationId:token`
- Retrieve: `paymentStatus:paymentId:currency:basketId:conversationId:paidPrice:price:token`. Fiyatlardaki sondaki sıfırlar atılır (`10.50` → `10.5`, `50.00` → `50`).

### Webhook (opsiyonel, Canlı'da önerilir) [R] [Webhook](https://docs.iyzico.com/ek-servisler/webhook)
- Panel: Ayarlar > Firma Ayarları > İşyeri Bildirimleri (HTTPS URL).
- `X-IYZ-SIGNATURE-V3` başlığı **hesapta özellik açılırsa** gönderilir. Açtırmak için entegrasyon@iyzico.com'a yazılır. HPP için imza: `HMAC-SHA256(secretKey, secretKey + iyziEventType + iyziPaymentId + token + paymentConversationId + status)` hex.
- İlk bildirim 10–15 sn içinde gelir. 2xx dönülmezse 15 dakikada bir, 3 kez yeniden denenir.
- Sandbox'ta webhook desteği dokümanda belirtilmemiş. [?] Demo'da gerek yok, callback + retrieve yeterli.

### Python
- `pip install iyzipay`, Python 3.9+; `base_url: 'sandbox-api.iyzipay.com'`. iyzico GitHub org'unda; örnekler: `initialize_checkout_form.py`, `retrieve_checkout_form_result.py`, `retrieve_installments.py`. [R] [iyzipay-python](https://github.com/iyzico/iyzipay-python), [samples](https://github.com/iyzico/iyzipay-python/tree/master/samples)
- Güncel sürüm ve tarih PyPI'dan okunamadı. [?]

### Fiyat ve aktarım [R] [Fiyatlandırma](https://www.iyzico.com/fiyatlandirma)
- Kurumsal: **%4,29 + 0,25 TL** / başarılı işlem (BSMV dahil; KDV durumu belirtilmemiş). Başlangıç veya sabit ücret yok.
- Taksit vade farkları bankaya göre değişir ve panelde gösterilir (yayımlanmıyor).
- Aktarım (standart entegrasyon): haftalık; Çarşamba–Salı haftası **3 hafta sonra** ödenir. Blokaj süresi zamanla kısalabilir.
- Not: Oranlar pazarlıkla düşebilir; ciroya göre teklif istenmeli. [?]

### Canlı için belgeler [R] [Gerekli evraklar](https://www.iyzico.com/destek/yardim-merkezi/basvuru/gerekli-evraklar)
- İmza sirküleri (şahısta imza beyannamesi), vergi levhası, ortakların kimlik fotokopileri, IBAN doğrulaması (olmazsa hesap cüzdanı/banka belgesi). Vergi levhasındaki isim IBAN sahibiyle eşleşmeli. Satılan ürüne göre ek izin istenebilir.
- **Şahıs şirketi kabul edilir.** Sanal POS için şirket (şahıs veya tüzel) şart. Şirketi olmayanlar yalnızca "Link" ürünü alabilir.
- Onay süresi ~24 saat (ek belge istenirse uzar). Canlı anahtarlar sandbox'tan tamamen ayrıdır. [R] [Kontrol listesi](https://docs.iyzico.com/on-hazirliklar/entegrasyon-kontrol-listesi)

---

## 3. PayTR

- **Erişim:** Entegrasyon bilgileri (merchant_id, merchant_key, merchant_salt) "Mağaza Paneli > Destek & Kurulum > Entegrasyon Bilgileri"nde; yalnızca Ana Kullanıcı / Teknik Kullanıcı görebilir. [R] [iFrame API](https://dev.paytr.com/iframe-api) Herkese açık self-servis sandbox bulunamadı. Anahtarlar için üye işyeri başvurusu (online, "genelde 2 saatte işleme alınır") gerekir. [R] [paytr.com/en](https://www.paytr.com/en) Onay öncesi test mağazası verilip verilmediği doğrulanamadı. [?] **Demo'yu birkaç gün içinde göstermek için risk.**
- **iFrame:** Sunucudan `POST https://www.paytr.com/odeme/api/get-token` → `iframe src=https://www.paytr.com/odeme/guvenli/{token}` + iframeResizer. `paytr_token = base64(HMAC-SHA256(merchant_key, merchant_id+user_ip+merchant_oid+email+payment_amount+user_basket+no_installment+max_installment+currency+test_mode+merchant_salt))`. `test_mode=1` canlı mağazada test işlemi yapmayı sağlar. Resmi Python 3.6+ örneği var. [R] [Adım 1](https://dev.paytr.com/iframe-api/iframe-api-1-adim)
- **Bildirim URL:** POST alanları `merchant_oid, status, total_amount, hash, payment_type, currency, payment_amount, test_mode…`. Doğrulama: `base64(HMAC-SHA256(merchant_key, merchant_oid+merchant_salt+status+total_amount))`. Yanıt yalnızca düz `OK` olmalı. Tekrar bildirim gelebilir (idempotent olmalı). Oturum kullanılmaz, login korumasının arkasına konmaz. [R] [Adım 2](https://dev.paytr.com/iframe-api/iframe-api-2-adim) → Demo parola korumalıysa bu URL korumadan muaf tutulmalı (iyzico callback'i için de aynı).
- **Test kartları:** iFrame'de otomatik dolduruluyor. Direkt API için `4355 0843 5508 4358`, `5406 6754 0667 5403`, SKT 12/30, CVV 000. [R] [Test kartları](https://dev.paytr.com/direkt-api/test-kart-bilgileri)
- **Taksit:** Tüm banka kartlarıyla. `max_installment` 0 veya 2–12. [R] [Sanal POS](https://www.paytr.com/en/virtual-pos)
- **Komisyon:** Yayımlanmıyor; sektör, hacim ve valöre göre teklif. Kurulum, entegrasyon ve aidat ücreti yok. [R] Üçüncü taraflar 7 gün valörle %2,19'dan başlayan, ertesi gün ödemeyle ~%1,99–2,80 aralığında oranlar aktarıyor. [3P] [karekod.org](https://www.karekod.org/blog/sanal-pos-komisyon-oranlari/), [kobitime](https://kobitime.com/sanal-pos-ucretleri-ve-sanal-pos-firmalari-2026/)
- **Aktarım:** "Ertesi iş günü" hesaba geçer; SSS'de "1–3 iş günü" yazıyor. Taksitli satışlar anlaşılan vadede tek seferde ödenir. [R]
- **Belgeler:** Kimlik, ticaret sicil (şirketse), vergi no/levhası, imza sirküleri, IBAN, ikametgâh. Şahıs şirketi (vergi levhalı) başvurabilir. Sitede SSL, Mesafeli Satış Sözleşmesi ve iade koşullarının bulunması incelemeyi hızlandırır. [R]

## 4. Param (ParamPOS / TurkPos)

- Resmi geliştirici sitesi (dev.param.com.tr) otomatik erişime 403 verdi. Aşağıdakiler arama sonucu özetlerinden alındı. [3P]
- **SOAP/WSDL** servisleri (`turkpos.ws/service_*.asmx`). Test bilgileri dokümanda herkese açık: CLIENT_CODE `10738`, kullanıcı/şifre `Test`, GUID `0c13d406-873b-403b-9c09-a5766840d98c`. **Test ortamına erişim için sunucunun statik çıkış IP'sinin entegrasyon@param.com.tr'ye bildirilmesi gerekiyor.**
- 3D akışı: `TP_WMD_UCD` (hash = SHA2B64(CLIENT_CODE+GUID+taksit+tutar+toplam+sipariş_id)), ardından banka 3D sayfası, sonra `mdStatus` 1–4 ise `TP_WMD_Pay`.
- Komisyon: standart **%4,15**, ParamKart Business ile %2,19–2,29 (param.com.tr sayfa özetleri; doğrudan açılamadı). Aktarım süresi ve belgeler: [?]
- **Değerlendirme:** SOAP, IP beyaz listesi ve hosted ödeme sayfasının belirsizliği yüzünden Demo hızına uymuyor.

## 5. Diğerleri (kısa)

- **Craftgate:** Ödeme orkestrasyonu, yani birden fazla banka POS'u veya sağlayıcı arasında yönlendirme yapar. Resmi Python client (`pip install craftgate`, sandbox `sandbox-api.craftgate.io`) ve ortak ödeme sayfası var. [R] [craftgate-python-client](https://github.com/craftgate/craftgate-python-client), [Ortak ödeme sayfası](https://craftgate.io/en/products/payment-form-common-payment-page) Kendi başına "para toplayan" değil; banka veya PSP anlaşmaları ayrıca gerekir. Tek markalı küçük bir B2C site için ağır bir seçim, ciro büyüyünce değerlendirilebilir.
- **Stripe:** Türkiye'de üye işyeri olarak desteklenmiyor (genel bilgi, bu araştırmada ayrıca doğrulanmadı). [?]
- Sipay, Moka United, banka sanal POS'ları (Garanti, Akbank vb.): hepsi başvuru ve anlaşma gerektiriyor; Demo için hızlı sandbox avantajı yok. İncelenmedi.

## 6. Sonuç

1. **Demo:** iyzico sandbox. Kayıt dakikalar sürer, belge gerekmez. Resmi Python SDK var, Checkout Form ile kart verisi ve 3DS tamamen iyzico'da kalır, test kartları ve sabit OTP dokümante edilmiş.
2. **Canlı:** Varsayılan olarak aynı entegrasyon (iyzico), yalnızca anahtar ve URL değişir. Ancak iyzico'nun yayımlanan oranı (%4,29 + 0,25 TL, ~3 hafta blokaj) PayTR'nin teklif usulü oranlarına (~%2, ertesi gün) göre pahalı olabilir. **Müşteri'den hem iyzico hem PayTR teklifi alınmalı.** PayTR seçilirse ödeme katmanı küçük bir arayüz (`start_payment(order) -> redirect/iframe`, `verify_callback(request) -> result`) arkasında tutulduğu için geçiş birkaç saatlik iş olur.
3. Her iki sağlayıcıda da callback/bildirim URL'i **parola korumasından muaf** olmalı ve HTTPS gerektirir. İmza/hash doğrulaması ve idempotent sipariş güncellemesi Demo'da baştan yapılmalı.
