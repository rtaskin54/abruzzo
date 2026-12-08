# Araştırma: Django e-ticaret çatısı — django-oscar, Saleor, diğerleri, sıfırdan Django

Bilet: [02-django-eticaret-catisi](../issues/02-django-eticaret-catisi.md)
Tarih: 2026-12-08. Veriler PyPI JSON API, GitHub API (`gh api`), OSV.dev ve resmi dokümanlardan bu tarihte çekildi.

## Kısa sonuç

**Sade Django** (çatısız) + birkaç olgun yardımcı paket (django-allauth, django-filter, django-htmx, iyzipay SDK'sı). Django sürümü **5.2 LTS**.
django-oscar güçlü ve bakımlı ama birkaç günlük HTMX + Tailwind Demo için hem öğrenme hem şablon maliyeti fazla. Saleor bu yığınla mimari olarak uyumsuz (yalnızca GraphQL, headless). Diğer adaylar ya ölü ya headless.
Gerekçe ve ayrıntılar aşağıda.

## 1. Django sürüm zemini

| Seri | Son sürüm | Ana destek sonu | Uzatılmış destek sonu |
|---|---|---|---|
| 5.2 LTS | 5.2.20 | 3 Ara 2025 | **Nisan 2028** |
| 6.0 | 6.0.11 | 4 Ağu 2026 | Nisan 2027 |
| 6.1 | 6.1.4 | Nisan 2027 | Aralık 2027 |

Kaynak: <https://www.djangoproject.com/download/>. Son güvenlik sürümleri 2026-12-02'de çıktı (PyPI `Django`). Bir sonraki LTS olan 6.2 Nisan 2027'de bekleniyor.
→ Canlı'ya büyüyecek proje için en uzun destek **5.2 LTS**'te. Oscar ve Saleor da 5.2'yi destekliyor (aşağıda).

## 2. Adaylar: bakım durumu ve Django desteği

| Aday | Son sürüm (tarih) | Django desteği | Durum |
|---|---|---|---|
| **django-oscar** | 4.2.1 (2026-09-29); 4.2 (2026-08-05); 4.1 (2025-10-29) | Sınıflandırıcılar: 4.2, 5.2, 6.0. Bağımlılık: `django>=4.2,<6.2`. CI matrisi: 4.2 / 5.2 / 6.0 (6.1 test edilmiyor) | Aktif. Son push 2026-12-02, ~6.6k yıldız |
| **Saleor** | 3.23.53 (2026-12-07). Neredeyse her gün sürüm çıkıyor | `django[bcrypt]~=5.2.20`, `requires-python >=3.12,<3.13` | Çok aktif (~23.6k yıldız). PyPI'deki `saleor` paketi 2020'de kalmış, kurulum repo veya Docker ile yapılıyor |
| django-salesman | 1.3.0 (2025-09-24) | Django 5 | Bakımlı ama **headless** (REST API). Tek geliştirici, ~400 yıldız |
| django-SHOP | 1.2.4 (2021-02-02) | Django 2.1–3.0 | **Ölü**. 2021'den beri yalnızca doküman yazım düzeltmeleri var |
| Shuup | 3.1.0 (2021-08-17) | — | **Ölü**. Son push 2024-03 |
| wagtail-shop | 0.1.0b2 (2018) | Django 2.1 | Ölü |

Kaynaklar: PyPI JSON (`https://pypi.org/pypi/<paket>/json`), GitHub API (`repos/<repo>`, `releases`). Ayrıca `django-oscar/django-oscar` içindeki `pyproject.toml` ve `.github/workflows/test.yml`, `saleor/saleor` içindeki `pyproject.toml` dosyalarına bakıldı.

Oscar 4.2 sürüm notu: "Django 6 support … Reworked catalogue bulk actions … Node Sass removed" (<https://github.com/django-oscar/django-oscar/releases/tag/4.2>).

Gerçekçi seçenekler **django-oscar, Saleor ve sade Django**. Salesman headless olduğu için yığınımıza (sunucu tarafı şablon) uymuyor. Geri kalanlar terk edilmiş.

## 3. Mimari uyum: Django şablonları + HTMX + Tailwind

- **Saleor:** README'de açıkça "GraphQL native, API-only platform", "Headless and API only – APIs are the only way to interact, configure, or extend the backend" yazıyor. Vitrin ve yönetim paneli ayrı projeler (React/Next.js). Saleor Django şablonu render etmiyor. HTMX + Django şablonu kullanmak için Saleor'un önüne bir Django/BFF katmanı yazıp GraphQL'i çağırmak gerekir; bu da iki servis ve çift iş demek. README'nin kendisi de uyarıyor: "If you are a single developer working with a small business that doesn't have high traffic … using a service-oriented approach might feel more complex" (<https://github.com/saleor/saleor>). → **Elendi.**
- **django-oscar:** Sunucu tarafında render eden klasik bir Django uygulaması, yani mimari olarak uyumlu. Ancak hazır şablonları **Bootstrap 4.6 + jQuery** üzerine kurulu (`package.json`: `"bootstrap": "^4.6.2"`, `"jquery": "^3.7.1"`). Tailwind'e geçmek için vitrin şablonlarını (base, katalog, ürün detayı, sepet, checkout adımları, hesap sayfaları) baştan yazmak gerekir. Özelleştirme şablonu "fork" ederek ya da `{% extends 'oscar/base.html' %}` ile blok bazında yapılıyor (<https://django-oscar.readthedocs.io/en/latest/howto/how_to_customise_templates.html>). Tailwind kullanılınca blok bazlı override pek işe yaramaz, pratikte neredeyse tüm şablonlar fork edilir. Oscar'ın dashboard'u da Bootstrap kullanıyor, ama yönetim tarafı olduğu için o haliyle kalabilir.
- **Sade Django:** Şablonlar baştan Tailwind + HTMX ile yazılır. Çatıyla çakışan bir şey yok.

## 4. Öğrenme eğrisi (birkaç günlük Demo açısından)

- **Oscar:** Domain-driven bir çatı. Özelleştirme "app forking" (`oscar_fork_app`) ve `get_class` / `get_model` dinamik yükleme mekanizmasıyla yapılıyor. Bağımlılık listesi uzun: django-haystack (arama), django-treebeard (kategori ağacı), django-extra-views, django-tables2, django-widget-tweaks, phonenumbers, Babel, purl, factory-boy (`pyproject.toml`). Arama haystack üzerinden çalıştığı için ayrıca bir arama arka ucu (Whoosh/Solr/Elasticsearch) ya da basit backend kurmak gerekiyor. Not: django-haystack 3.4.0 (2026-06) sınıflandırıcılarında Django 6.x yok. Oscar'ı ilk kez kullanan biri için "Oscar'ın yolunu öğrenmek" birkaç günlük takvimin önemli bir kısmını yer. Daha önce Oscar kullanmış biri için ise hızlıdır.
- **Saleor:** GraphQL, uygulamalar (apps), webhook'lar, ayrı dashboard ve vitrin. Tek kişilik birkaç günlük iş için en dik eğri bu.
- **Sade Django:** Öğrenilecek yeni çatı yok. Gereken model sayısı az: Kategori, Ürün, Varyant (beden/renk, SKU, fiyat, stok), Sepet (oturum veya DB), Sipariş/SiparişSatırı, Ödeme. Sepet ve checkout akışını yazmak geliştiricinin sorumluluğunda kalıyor.

## 5. Varyant ve stok modeli

- **Oscar:** Ebeveyn/çocuk ürün modeli kullanıyor: "Only child products can have stock records (read: pricing information) on them". Ürün sınıfı (ProductClass) stok takibi yapılıp yapılmayacağını ve kargo gerekip gerekmediğini belirliyor. Fiyat ve stoğu farklı olan varyasyonlar için çocuk ürün, betimleyici ya da filtrelemeye yönelik veriler için öznitelik (attribute) öneriliyor (<https://django-oscar.readthedocs.io/en/latest/topics/modelling_your_catalogue.html>). Stok StockRecord (partner bazlı) üzerinde tutuluyor, fiyat/stok seçimi "strategy" ile yapılıyor. Güçlü ama soyut bir model; tek satıcı ve tek depo için fazla katmanlı.
- **Saleor:** Product → ProductVariant, depo bazlı Stock ve kanal (channel) bazlı fiyat. Çok güçlü ama bizi ilgilendirmiyor (elendi).
- **Sade Django:** `Product` (ortak bilgiler) + `Variant` (beden, renk, SKU, fiyat, `stock` alanı). Bu yapı, Trendyol ürün modeline (ana ürün + barkodlu varyantlar) doğrudan eşlenebilir. Stok düşümünü `select_for_update()` / `F()` ifadeleriyle atomik yazmak gerekir.

## 6. Türk ödeme sağlayıcısı (iyzico / PayTR) eklemek

- **Oscar:** Resmi rehbere göre `PaymentDetailsView` alt sınıflanıp `handle_payment` override ediliyor. Sağlayıcının sayfasına yönlendirme için `RedirectRequired` kullanılıyor; başarılı ödemede `Source` / `SourceType` / `Transaction` kaydı ve `add_payment_event` çağrılıyor (<https://django-oscar.readthedocs.io/en/latest/howto/how_to_integrate_payment.html>). Yani mekanizma temiz. Ancak hazır bir iyzico ya da PayTR entegrasyonu yok (GitHub'da "oscar iyzico" araması sonuç vermedi; "oscar paytr" yalnızca alakasız, Fin sağlayıcısı Paytrail için bir repo döndürdü). Callback/3DS dönüş view'ını yine kendimiz yazacağız.
- **Saleor:** Özel ödeme sağlayıcısı, `HANDLE_PAYMENTS` izinli ayrı bir "Payment App" (ayrı servis) olarak yazılıyor ve senkron webhook'larla (ör. `PAYMENT_GATEWAY_INITIALIZE_SESSION`, Transaction API) bağlanıyor. Eski Python eklenti yolu "legacy" (<https://docs.saleor.io/developer/extending/apps/building-payment-app>, <https://docs.saleor.io/developer/payments/payment-apps>). Tek kişi için ek bir servis demek.
- **Sade Django:** iyzico'nun resmi Python SDK'sı `iyzipay` (1.0.46, 2026-02-18, <https://github.com/iyzico/iyzipay-python>) ile Checkout Form başlatma ve callback view'ı yazılıyor. Hosted form + 3DS sabit kararıyla birebir örtüşüyor. Topluluk paketi `django-iyzico` (0.2.2, 2025-12, Beta, 2 yıldız) üretim için yeterince olgun değil; en fazla referans olarak bakılabilir. `django-payments` (jazzband, 4.1.0, 2026-08, Django 6.1 destekli) genel bir soyutlama sunuyor ama iyzico/PayTR sağlayıcısı içermiyor (sağlayıcı dizinleri: stripe, paypal, braintree, mercadopago…). Bu küçük iş için gereksiz bir katman.
- **Sonuç:** Ödeme entegrasyonunun asıl işi (sağlayıcı API'si, callback doğrulama, idempotency) **her seçenekte bizde kalıyor**. Oscar yalnızca sipariş ve ödeme kayıtları için bir iskelet veriyor.
- Sağlayıcı seçiminin kendisi ayrı bilette: [03-odeme-saglayicisi](../issues/03-odeme-saglayicisi.md).

## 7. Güvenlik geçmişi

- **Saleor:** GitHub Security Advisories'te çok sayıda kayıt var, 2026'da da sürüyor. Örnekler: GHSA-6whj-8p3f-2xqp (2026-07-27, high: anonim sipariş birleştirme yoluyla hesap ele geçirme), GHSA-xqqq-qhgq-gx53 (2026-07-27, GraphQL yetki atlatma), GHSA-r6fj-f4r9-36gr (2026-01-23, high: GraphQL IDOR), GHSA-666h-2p49-pg95 (2026-01-21, high: dosya yükleme ile stored XSS), GHSA-24jw-f244-qfpp ve GHSA-gqqv-xwx3-jj4h (2026-04-08, high: GraphQL DoS). Ayrıca 2022–2025 arasında başka orta seviye kayıtlar var (`gh api repos/saleor/saleor/security-advisories`). Bu bir yandan aktif ve şeffaf bir güvenlik sürecini, diğer yandan geniş bir saldırı yüzeyini (GraphQL) gösteriyor. Yamaları takip etmek, sık yükseltme gerektiriyor.
- **django-oscar:** Repoda yayımlanmış GHSA kaydı yok, OSV.dev'de de `django-oscar` için kayıt yok (sorgu 2026-12-08). SECURITY.md özel bildirim kanalı tanımlıyor. Ancak "kayıt yok" ile "güvenli" aynı şey değil: 4.1 sürüm notlarında güvenlikle ilgili düzeltmeler var. Anonim sipariş durum sayfasına e-posta doğrulaması eklenmiş, ThankYouView'ın süper kullanıcılara son siparişi göstermesi düzeltilmiş, `redirect_url` doğrulaması eklenmiş (<https://github.com/django-oscar/django-oscar/releases/tag/4.1>). Bunlar advisory olarak yayımlanmamış.
- **Sade Django:** Çekirdek Django'nun güvenlik süreci düzenli (son yamalar 2026-12-02'de çıktı). Ancak uygulama katmanındaki güvenlik (IDOR, sipariş sahipliği, fiyatın sunucuda hesaplanması, callback imza doğrulaması, stok yarışı) tamamen bizim sorumluluğumuzda. Saleor'un 2026 advisory'leri (anonim sipariş birleştirme, IDOR, dosya yükleme XSS) aynı zamanda **bizim kendi kontrol listemiz için iyi birer örnek**: [06-guvenlik-kontrol-listesi](../issues/06-guvenlik-kontrol-listesi.md).

## 8. Karşılaştırma özeti

| Ölçüt | Sade Django | django-oscar | Saleor |
|---|---|---|---|
| Bakım / Django desteği | Django 5.2 LTS (Nisan 2028'e kadar) | İyi; 4.2/5.2/6.0 (6.1 CI'da yok) | Çok iyi; yalnızca 5.2, Py 3.12 |
| Şablon + HTMX + Tailwind uyumu | Tam | Mimari uygun, şablonlar Bootstrap 4/jQuery → vitrin şablonları yeniden yazılır | Uyumsuz (headless, GraphQL) |
| Demo'ya süre (Oscar'ı bilmeyen için) | Kısa–orta; her şey yazılır ama basit | Orta–uzun; çatıyı öğrenme + şablonları yeniden yazma | Uzun |
| Varyant/stok | Kendi basit modelimiz, Trendyol'a kolay eşlenir | Ebeveyn/çocuk + StockRecord + strategy (güçlü, katmanlı) | Variant + depo stoku + kanal |
| Türk ödeme sağlayıcısı | iyzipay SDK + kendi view'larımız | `handle_payment` + `RedirectRequired`; hazır entegrasyon yok | Ayrı Payment App servisi |
| Hazır gelenler | Django admin, allauth | Sipariş durumları, kupon/kampanya, dashboard, stok tahsisi, e-posta şablonları | Hepsi + çok kanal/depo |
| Güvenlik | Uygulama katmanı bizde | Yayımlanmış advisory yok; olgun kod | 2026'da birçok high advisory; geniş yüzey |

## 9. Öneri

**Sade Django 5.2 LTS** + şu olgun yardımcı paketler:
- `django-allauth` (65.23.1, 2026-12-04, Django 4.2–6.1): üyelik, e-posta doğrulama.
- `django-filter` (26.2, 2026-10): katalog filtreleri.
- `django-htmx` (1.29.0, 2026-08): HTMX yardımcıları.
- `iyzipay` (1.0.46) ya da PayTR için doğrudan HTTP istemcisi: ödeme.
- Tailwind için CLI derlemesi (veya `django-tailwind` 4.6.0).
- Arama: Demo'da `icontains`/Postgres sorgusu; Canlı'da gerekirse PostgreSQL full-text (`django.contrib.postgres.search`).
- Yönetim: Django admin (harita kararıyla uyumlu).

**Gerekçe:**
1. Sabit kararlar (sunucu tarafı şablon + HTMX + Tailwind, hosted ödeme formu, Django admin yeterli) Oscar'ın en büyük getirilerini (Bootstrap vitrin, kendi dashboard'u) nötralize ediyor. Oscar'ın maliyetleri (öğrenme, fork mekanizması, haystack bağımlılığı) ise kalıyor.
2. Ürün yelpazesi küçük, tek satıcı, tek depo var. Canlı'da stok kaynağı muhtemelen Trendyol olacak. Basit bir `Product`/`Variant` modeli Trendyol'un "ana ürün + barkodlu varyant" yapısına Oscar'ın StockRecord/Partner/Strategy katmanlarından çok daha kolay eşlenir.
3. Ödeme entegrasyonunun zor kısmı her seçenekte bize düşüyor. Oscar burada ciddi bir iş tasarrufu sağlamıyor.
4. Saleor headless/GraphQL olduğu için yığınla uyumsuz. Diğer Django e-ticaret paketleri ölü (django-SHOP, Shuup) ya da headless (Salesman).

**Bu seçimin riskleri ve önlemleri:**
- Sipariş/ödeme akışındaki tipik hatalar: fiyatı her zaman sunucuda hesapla; stok düşümünü atomik yap (`select_for_update`); callback'i imza ve tutar doğrulamasıyla idempotent işle; siparişlere sahiplik kontrolü koy (IDOR); anonim sepeti hesaba birleştirirken dikkatli ol (Saleor GHSA-6whj-8p3f-2xqp dersi). Bunlar güvenlik kontrol listesine (bilet 06) girmeli.
- Canlı'da kupon/kampanya, iade ve çok aşamalı sipariş durumu ihtiyacı büyürse bunları kendimiz yazmamız gerekecek. Bu noktada Oscar'ın `order` / `offer` tasarımı referans olarak incelenebilir.

**Ne zaman Oscar'a dönülmeli:** Geliştirici Oscar'ı zaten iyi biliyorsa ya da Müşteri Canlı'da gelişmiş kampanya/kupon motoru ve hazır sipariş yönetim paneli istiyorsa, Oscar 4.2.x (Django 5.2 ile) makul bir alternatif. Bu durumda vitrin şablonları yine Tailwind + HTMX ile yeniden yazılır, Oscar'ın dashboard'u olduğu gibi kullanılır. Bu karar Demo'dan önce verilmeli: Demo sade Django ile yapılırsa sonradan Oscar'a geçiş, veri modeli göçü anlamına gelir.

## Kaynaklar

- Django sürüm/destek tablosu: <https://www.djangoproject.com/download/>
- PyPI JSON API: `https://pypi.org/pypi/{django-oscar,saleor,django-SHOP,django-salesman,shuup,wagtail-shop,django-payments,django-iyzico,iyzipay,Django,django-allauth,django-htmx,django-filter,django-haystack,django-tailwind}/json`
- django-oscar: <https://github.com/django-oscar/django-oscar> (`pyproject.toml`, `package.json`, `.github/workflows/test.yml`, `SECURITY.md`, sürümler 4.1/4.2/4.2.1)
- Oscar katalog modeli: <https://django-oscar.readthedocs.io/en/latest/topics/modelling_your_catalogue.html>
- Oscar ödeme entegrasyonu: <https://django-oscar.readthedocs.io/en/latest/howto/how_to_integrate_payment.html>
- Oscar şablon özelleştirme: <https://django-oscar.readthedocs.io/en/latest/howto/how_to_customise_templates.html>
- Saleor: <https://github.com/saleor/saleor> (README, `pyproject.toml`), güvenlik: <https://github.com/saleor/saleor/security/advisories>
- Saleor ödeme uygulamaları: <https://docs.saleor.io/developer/payments/payment-apps>, <https://docs.saleor.io/developer/extending/apps/building-payment-app>
- OSV.dev sorgusu (`django-oscar`, PyPI): <https://api.osv.dev/v1/query>, boş sonuç
- django-salesman: <https://github.com/dinoperovic/django-salesman>; django-SHOP: <https://github.com/awesto/django-shop>; Shuup: <https://github.com/shuup/shuup>
- iyzipay-python: <https://github.com/iyzico/iyzipay-python>; django-iyzico: <https://github.com/aladagemre/django-iyzico>; django-payments: <https://github.com/jazzband/django-payments>
