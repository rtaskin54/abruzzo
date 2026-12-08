# Ödeme sağlayıcısı: iyzico, PayTR, Param… hangisi?

Type: research
Status: resolved
Blocked by: —

## Question

Demo'da sandbox ödeme, Canlı'da gerçek ödeme için hangi Türk ödeme sağlayıcısını seçmeliyiz? iyzico, PayTR, Param (ve uygun başka sağlayıcılar) için karşılaştır: sandbox'a kayıt olmadan/ hızlıca erişim, hosted ödeme formu/iframe + 3D Secure, Python SDK veya REST kolaylığı, webhook/callback doğrulaması, komisyon ve para çekme süreleri, Canlı'ya geçiş için istenen belgeler (şahıs/limited şirket), taksit desteği. Çıktı: önerilen sağlayıcı + Demo için hemen kullanılabilir test bilgileri nerede.

## Answer

**Öneri: iyzico (Checkout Form).** Demo'da iyzico sandbox kullanılır. Canlı'da da varsayılan olarak iyzico kalır; yalnızca anahtar ve URL değişir. Ancak Canlı öncesinde Müşteri'nin hem iyzico hem PayTR'den oran teklifi alması önerilir: iyzico'nun yayımlanan oranı %4,29 + 0,25 TL, aktarım ~3 hafta blokajla haftalık. PayTR oranlarını yayımlamıyor; üçüncü taraf kaynaklara göre ~%2 ve ertesi gün aktarım. Ödeme katmanı küçük bir arayüz arkasında tutulursa PayTR'ye geçiş kolay olur. Param, SOAP ve test ortamı için IP beyaz listesi gerektirdiği için elendi.

Gerekçe: iyzico'da sandbox self-servis, belge gerekmiyor. Resmi `iyzipay` Python SDK'sı var. Kart verisi ve 3D Secure tamamen iyzico'nun hosted formunda kalıyor. Sonuç, `token` ile sorgulanıp HMAC-SHA256 imzasıyla doğrulanıyor. Taksit `enabledInstallments` ile yönetiliyor. PayTR'de anahtarlar ancak üye işyeri başvurusundan sonra mağaza panelinde görünüyor; bu, Demo takvimi için risk.

**Demo test bilgileri, hemen:**
1. <https://sandbox-merchant.iyzipay.com/auth/register> adresinden kayıt ol → Ayarlar > Firma Ayarları > API Anahtarları: `sandbox-` önekli API Key + Secret Key.
2. `pip install iyzipay`, `base_url = sandbox-api.iyzipay.com`.
3. Test kartları: `5890040000000016` (başarılı), `4111111111111129` (yetersiz bakiye). SKT gelecekte herhangi bir tarih, CVV herhangi bir değer. 3D SMS kodu her zaman `123456`.
4. `callbackUrl` HTTPS olmalı ve Demo'nun parola korumasından muaf tutulmalı.

Canlı için: şahıs şirketi kabul ediliyor. Gereken belgeler vergi levhası, imza sirküleri/beyannamesi, kimlik ve IBAN; onay ~24 saat.

Detay ve kaynaklar: [research/03-odeme-saglayicisi.md](../research/03-odeme-saglayicisi.md)
