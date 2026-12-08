# Django e-ticaret çatısı: django-oscar mı, Saleor mu, sıfırdan mı?

Type: research
Status: resolved
Blocked by: —

## Question

Birkaç günde Demo (katalog, varyantlı ürün, arama/filtre, sepet, üyelik, checkout + sandbox ödeme) çıkarıp sonra Canlı'ya büyütülecek bir site için, Django şablonları + HTMX + Tailwind ile uyumlu en iyi temel hangisi? django-oscar, Saleor, (varsa güncel diğerleri) ve sıfırdan Django'yu karşılaştır: güncel bakım durumu ve Django sürüm desteği, öğrenme eğrisi, şablon/tema özelleştirme, varyant ve stok modeli, Türk ödeme sağlayıcısı eklenebilirliği, güvenlik geçmişi. Çıktı: önerilen seçim ve gerekçesi.

## Answer

**Öneri: Hazır e-ticaret çatısı kullanmadan, sade Django 5.2 LTS** (Nisan 2028'e kadar destekli). Yanına olgun yardımcı paketler eklenir: django-allauth (üyelik), django-filter (filtre), django-htmx, iyzipay SDK (ya da PayTR için doğrudan HTTP), Tailwind CLI. Yönetim için Django admin yeterli.

Gerekçe:
- **Saleor elendi.** Yalnızca GraphQL kullanan headless bir platform; Django şablonu render etmiyor. Özel ödeme sağlayıcısı ayrı bir "Payment App" servisi olarak yazılıyor. 2026'da da birçok high seviyede güvenlik bildirimi (advisory) yayımlandı. Tek kişilik HTMX + Tailwind yığınına uymuyor.
- **django-oscar bakımlı ama bu iş için pahalı.** Son sürüm 4.2.1 (2026-09-29); Django 4.2/5.2/6.0 destekliyor, 6.1 CI'da test edilmiyor. Hazır vitrin şablonları Bootstrap 4 + jQuery, yani Tailwind için hepsi yeniden yazılacak. App forking/`get_class` mekanizması ve haystack bağımlılığı öğrenme maliyeti getiriyor. Ebeveyn/çocuk ürün + StockRecord/Strategy modeli tek satıcılı küçük bir katalog için fazla katmanlı. Ödeme tarafında yalnızca iskelet veriyor (`handle_payment`, `RedirectRequired`); iyzico/PayTR entegrasyonu yine bize kalıyor.
- **Diğer çatılar uygun değil.** django-SHOP (2021) ve Shuup (2021) ölü; django-salesman headless (REST).
- **Sade Django'nun artıları.** Basit bir `Product` + `Variant` (beden/renk/SKU/fiyat/stok) modeli Trendyol'un ana ürün + barkodlu varyant yapısına doğrudan eşlenir. Ödeme işinin zor kısmı her seçenekte zaten bizde.
- **Risk.** Sipariş/ödeme güvenliği tamamen bize kalıyor: sunucuda fiyat hesabı, atomik stok düşümü, idempotent ve imza/tutar doğrulamalı callback, IDOR kontrolü, anonim sepet birleştirme. Bunlar bilet 06'ya girmeli.
- **Alternatif.** Geliştirici Oscar'ı zaten biliyorsa ya da Müşteri Canlı'da gelişmiş kampanya/kupon motoru istiyorsa, Oscar 4.2.x + Django 5.2 + kendi Tailwind şablonlarımız makul bir seçenek. Bu kararın Demo'dan önce verilmesi gerekir.

Ayrıntılar ve kaynaklar: [research/02-django-eticaret-catisi.md](../research/02-django-eticaret-catisi.md)
