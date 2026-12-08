# Harita: Abruzzo e-ticaret sitesi

Label: wayfinder:map

## Destination

Abruzzo için **repoda zaten büyük ölçüde yazılmış** Django e-ticaret sitesinin **Demo**'sunu (vitrin + sepet + üyelik + sandbox ödeme, gerçek Abruzzo ürünleriyle, parola korumalı test adresinde) birkaç günde tamamlamaya yetecek **uygulanabilir spesifikasyon** + Müşteri onaylarsa **Canlı**'ya geçişin yol haritası (mimari düzeyde kararlar; uygulanmaz).

## Notes

- Alan: Türkiye'de B2C e-ticaret; Müşteri = Abruzzo sahibi (Trendyol satıcısı), siz onun için siteyi kuruyorsunuz. Terimler: `GLOSSARY.md`.
- Sabit kararlar (charting sırasında alındı):
  - Kendimiz yazıyoruz: **Python/Django**, sunucu tarafı render: **Django şablonları + HTMX + Tailwind** (SPA yok).
  - Kart verisi asla bizim sunucumuza değmez; sağlayıcının hosted form/iframe'i + 3D Secure.
  - Güvenlik Demo'da baştan uygulanır; yasal metinler (KVKK, Mesafeli Satış, e-fatura, İYS) Canlı aşamasında.
  - Demo internette, parola korumalı + noindex test adresinde.
  - Canlıda ürün verisi Trendyol Satıcı API'sinden; Demo için anahtar olmayabilir.
  - **Zaman kısıtı: Demo birkaç gün içinde gösterilecek** — her karar buna göre en sade seçeneği tercih eder.
- Her oturumda `grilling` + `domain-modeling` skill'leri; dil Türkçe.

## Decisions so far

<!-- kapanan her bilet için bir satır: [başlık](link): özet -->

- [Demo için Abruzzo ürün verisini nasıl elde ederiz?](issues/01-demo-urun-verisi.md): Kazıma yapılmayacak (Cloudflare bot engeli, robots.txt, sözleşme riski). Veri Müşteri'nin onayıyla gelecek: panelden Excel dışa aktarımı ya da tek seferlik salt-okuma Satıcı API çekimi, olmazsa elle hazırlanmış 10–20 ürün. Şema Satıcı API'sinin ürün → varyant (barkod) yapısını izliyor; görseller bizde barındırılıyor.
- [Django e-ticaret çatısı: django-oscar mı, Saleor mu, sıfırdan mı?](issues/02-django-eticaret-catisi.md): Sade Django 5.2 LTS + allauth, django-filter, django-htmx, iyzipay, Tailwind CLI. Saleor headless/GraphQL olduğu için elendi. Oscar bakımlı ama Bootstrap şablonları ve öğrenme eğrisi bu takvime uymuyor.
- [Ödeme sağlayıcısı: iyzico, PayTR, Param… hangisi?](issues/03-odeme-saglayicisi.md): Demo için iyzico Checkout Form (belgesiz sandbox, resmi Python SDK, barındırılan 3DS formu, HMAC doğrulaması). Canlı için Müşteri iyzico ve PayTR'den komisyon teklifi almalı (oran ve ödeme süresi farkı).
- [Demo ve Canlı için hosting nerede?](issues/04-hosting.md): Demo için Render Frankfurt (~$13/ay, PITR yedekli; ücretsiz katman uygun değil). Canlı için Türkiye'de barındırma (Türk VPS ya da Huawei Cloud İstanbul), çünkü KVKK yurt dışı aktarım yükünden (SS-2 sözleşmesi ve bildirim) kaçınılıyor.
- [Mevcut kod tabanı hangi kararları zaten vermiş?](issues/08-mevcut-kod-tabani.md): Repodaki kod Demo'nun çoğunu uyguluyor (katalog, sepet, üyelik, sipariş, 406 ürün, tasarım, testler, Render + R2). Çelişkiler: veri kazınarak alınmış, kart ödemesi yok, Render free planında, parola koruması ve noindex yok. Hedef artık "mevcut Demo'yu tamamlamak".
- [Kazınmış mevcut 406 ürün ve görseller Demo'da kullanılabilir mi?](issues/09-mevcut-kazinmis-veri.md): Evet, Demo için kullanılabilir. Canlı'da Satıcı API'si kararı geçerli.

## Not yet specified

- **Trendyol ↔ site senkronizasyonu (Canlı)**: ortak stok nasıl tutulur, yön (Trendyol ana kaynak mı?), sıklık/webhook, siparişlerin Trendyol stoğuna yansıması, fiyat farklılaştırma olacak mı. Satıcı API araştırması ve Müşteri'nin anahtarı netleşince biletlenir.
- **Canlı ödeme sağlayıcısı sözleşmesi**: iyzico mu PayTR mi; Müşteri'nin teklif karşılaştırmasına bağlı.
- **Canlı operasyon**: kargo entegrasyonu (hangi firma, etiket), iade/değişim akışı, e-fatura/e-arşiv entegratörü, sipariş bildirimleri (e-posta/SMS).
- **Canlı yasal uyum**: KVKK aydınlatma + çerez onayı, Mesafeli Satış Sözleşmesi, ön bilgilendirme formu, İYS, VERBİS gerekip gerekmediği.
- **Canlı yönetim paneli**: Django admin yeterli mi, Müşteri ne yönetmek isteyecek.
- **Alan adı, marka varlıkları, SEO**: domain, e-posta altyapısı, Müşteri'den alınacak logo/görsel hakları.
- **Demo sonrası geçiş**: Demo verisinden Canlı verisine geçiş, Demo'da alınan kestirmelerin hangileri Canlı öncesi kapatılmalı.

## Out of scope

- Mobil uygulama.
- Çok dil / çok para birimi (yalnızca Türkçe, TL).
- Trendyol dışı pazaryeri entegrasyonları (Hepsiburada vb.).
- Demo'da özel yönetim paneli (Django admin yeterli).
- Trendyol'dan Satıcı API dışında sürekli veri çekimi (Canlı'da kazıma yok).
