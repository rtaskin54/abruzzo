# Spec: Sipariş durumu geçişleri tek modülde

Dal `refactor/siparis-durumu`, PR #63. İş `/improve-codebase-architecture` adayı 2'den çıktı. Kararlar kullanıcıyla mülakatta verildi. Q1–Q13 incelemeye verilen metnin aynısı; o metin `$TEMP`'te kaybolmuştu ve oturum log'undan geri yazıldı.

## Kararlar

- **Q1** "Onaylandı" = sipariş hazırlanabilir; ödemeyle ilgisi yok (ödendi bilgisi paid_at). Sözlüğe yazılır.
- **Q2** İzinli geçişler: Ödeme bekleniyor -> Onaylandı (ödeme alındı: Havale'yi admin işaretler, Kart'ı callback); Ödeme bekleniyor -> İptal (stok iade); Onaylandı -> Kargoda -> Teslim edildi; Teslim edildi ve İptal son durum; geri dönüş yok.
- **Q3** Yalnızca ödenmemiş Onaylandı (Kapıda) iptal edilebilir (stok iade); ödenmiş sipariş (Kart onaylanmış) iptal edilemez. Para iadesi kodlanmaz.
- **Q4** Admin, fraud incelemesindeki Kart siparişini onaylayabilir: yalnızca iyzico ödeme kimliği olan Kart siparişi için Ödeme bekleniyor -> Onaylandı. Kimliksiz Kart siparişini elle onaylamak yasak.
- **Q5** Admin: durum alanı salt okunur; her geçiş için eylem ("Ödeme alındı", "Kargoya verildi", "Teslim edildi", "İptal et"); sipariş sayfasında tek sipariş için düğmeler.
- **Q6** Şablonlardaki order.status == "cancelled" karşılaştırmaları kalkar, order.is_cancelled gibi sorgular gelir; test_payment_method_rule.py benzeri bir kural testi durum literallerini yakalar.
- **Q7** Interface: confirm_payment, ship, deliver, cancel fiilleri; her biri siparişi kilitler, durumu yeniden okur, izinliyse yan etkiyi (stok, paid_at) uygular, True/False döner, hata yükseltmez. Ayrıca available_actions(order); admin düğmeleri ondan çizilir.
- **Q8** Modül orders/status.py; cancel_order oraya taşınır; apply_payment_result CONFIRMED yazmak yerine confirm_payment çağırır.
- **Q9** deliver, ödemesi olmayan (Kapıda) siparişe paid_at yazar.
- **Q10** Liste sayfasında dört toplu eylem; uygun olmayanlar atlanır ve sayısı bildirilir. Sipariş sayfasında yalnızca izinli geçişlerin düğmeleri.
- **Q11** Kural testi şablonlarda ve views.py dosyalarında durumla değer karşılaştırmasını yakalar; orders/status.py, modeller ve sorgu filtreleri (status=...) muaf.
- **Q12** Geçiş matrisi orders/status.py interface'inden test edilir (her durum x fiil: izin, stok, paid_at). test_admin_cancel.py silinir; admin eylemlerinin modülü çağırdığını gösteren birkaç ince test gelir.
- **Q13** Kapsam dışı: Alıcı'nın kendi iptali, durum e-postaları, Kart para iadesi, iade/değişim.

## İncelemeden sonra verilen kararlar

- **Fraud incelemesindeki Kart siparişi iptal edilemez** (Q3'ün yorumu). "Para alındı" tanımı `paid_at` ile birlikte iyzico ödeme kimliğini de sayıyor. Admin böyle bir siparişi reddederse sipariş `PENDING` kalır ve stoğu tutulur. Kullanıcı bu açığı para iadesi işine erteledi (`c641526`; `docs/orders.md`, "Cancelling").
- **Admin formu yalnızca değişen alanları kaydeder.** Salt okunur durum ve ödeme alanlarını ezmez; durumu yalnızca `orders/status.py` yazar (`d39e7ab`).
