# Spec: Sepetin fiyatı tek hesaptan

Dal `refactor/sepet-fiyati`, PR #64. İş `/improve-codebase-architecture` adayı 3'ten çıktı. Kararlar kullanıcıyla mülakatta verildi. Q1–Q11 incelemeye verilen metnin aynısı; o metin `$TEMP`'te kaybolmuştu ve oturum log'undan geri yazıldı.

## Kararlar

- **Q1** Satıştan kalkan satır (varyant ya da Ürün pasif ya da silinmiş): sepetten çıkarılır, tutara katılmaz; Alıcı bir kez "X artık satışta değil, sepetinizden çıkarıldı" uyarısı görür. Sipariş anında fark edilirse sipariş oluşmaz, Alıcı uyarıyla sepete döner.
- **Q2** Sepetteki adet stoğu aşarsa: sepet sayfası satırda "Stokta N adet kaldı" diye uyarır ve ödemeye geçişi engeller. Sipariş anındaki kilitli kontrol kalır. Sessizce kırpılmaz.
- **Q3** Kavram adı "Tutar dökümü": ara toplam, kargo, yönteme bağlı ek ücret, toplam. Sepet, ödeme sayfası, Sipariş ve e-posta aynı etiketlerle gösterir; ek ücret etiketi "Kapıda ödeme farkı".
- **Q4** Döküm tek bir şablon parçasından çizilir (sepet, ödeme sayfası, sipariş özeti). Sipariş detayındaki ikinci "Ödeme özeti" bölümü silinir. E-posta düz metin, kendi kopyası ama aynı etiketler.
- **Q5** Kapsam dışı: fiyatın ödeme sayfası açıkken değişmesi.
- **Q6** Kapsam dışı: liste/ürün sayfasındaki base_price vs effective_price farkı.
- **Q7** Saf price_cart(quantities, variants, ...) -> PricedCart (satırlar: birim fiyat, satır toplamı, stok yetmiyorsa kalan adet; satıştan kalkanlar; breakdown; ücretsiz kargoya kalan; orderable). İki adapter: Cart.priced() (varyantları yükler, kalkanları session'dan siler; sepet ve ödeme sayfası) ve create_order_from_cart (kilitli varyantlarla). Cart.quantities() açık fonksiyon; cart.cart'a dışarıdan uzanma biter. Yeni dosya cart/pricing.py; core/pricing.py ücret kurallarını tutar.
   Uygulamada kabul edilen ayar: cart ile orders birbirini import etmediği için (CLAUDE.md) price_cart ödeme yöntemi almaz; PricedCart.breakdown_for(extra_fee) yöntemin ek ücretiyle dökümü verir; PriceBreakdown core/pricing.py'de.
- **Q8** Sipariş anında sipariş edilemezse create_order_from_cart tek hata yükseltir: CartNotOrderable; session'a dokunmaz; view Alıcı'yı sepete gönderir, sepet sayfası neyin değiştiğini gösterir. OutOfStockError ve view'daki mesaj döngüsü silinir.
- **Q9** Sepet sayfasında orderable değilse "Ödemeye geç" devre dışı + kısa açıklama; ödeme sayfası GET'te sipariş edilemez sepet Alıcı'yı sepete yönlendirir.
- **Q10** Order.breakdown kayıtlı tutarlardan aynı PriceBreakdown tipini verir; ortak parça yalnızca breakdown alır.
- **Q11** price_cart kayıtsız modellerle DB'siz, sabit tutarlarla test edilir (Kapıda, ücretsiz kargo eşiği, kalkan satır, yetmeyen stok); Cart.priced ve create_order_from_cart için ince entegrasyon testleri (pasif varyant siparişe girmez, sipariş edilemez sepet CartNotOrderable); kodun hesabını tekrarlayan testler silinir ya da sabit tutarlara çevrilir.

## İncelemeden sonra verilen kararlar

- **İçe aktarma yönü** (Q7'deki ayarın gerekçesini düzeltir; ayarın kendisi geçerli). `orders`, `cart`'ı içe aktarabilir; `cart` ve `core`, `orders`'ı içe aktarmaz. Kuralı `core/test_import_direction.py` denetliyor (`b93a719`, #65, #66).
- **Yarım kalan Kart ödemelerinin tuttuğu stok, sepet hesaplanmadan önce bırakılır.** `Cart.priced()` `cart.signals.before_pricing` gönderir, `orders` bu signal'a `OrdersConfig.ready`'de bağlanır. Böylece sepet sayfası ve ödeme sayfasındaki GET isteği bu stoğu "yetmiyor" saymaz (`b93a719`, `c709fc2`).
- **E-posta Tutar dökümünü `order.breakdown`'dan alır.** Kargo ücretsizse "Ücretsiz" yazar (Q3, Q4; `b93a719`).
- **Stoğu biten satır "Bu beden tükendi" der** (Q2'deki "Stokta 0 adet kaldı" yerine; `b93a719`).
- **"Sipariş özeti" başlığı kalır.** Kaçınılan ad yalnızca "Ödeme özeti" (Q4; `b93a719`, GLOSSARY).
