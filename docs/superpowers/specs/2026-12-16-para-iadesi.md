# Spec: Para iadesi (ödenmiş siparişin kargodan önce iptali)

Dal `feat/para-iadesi`. Issue yok; kararlar kullanıcıyla mülakatta (`/grilling para iadesi`) verildi. Sipariş durumu spec'inin (`2026-12-16-siparis-durumu.md`) Q3/Q13'te dışarıda bıraktığı Kart para iadesini ve fraud açığını ele alır.

## Kararlar

- **Q1** Kapsam: ödenmiş siparişin kargodan önce iptali + para iadesi. Teslimattan sonra 14 gün iade (ürünün geri gönderilmesi) kapsam dışı; kuralları Müşteri'nin `docs/musteri-sorulari.md` Q19 cevabına bağlı, ayrı iş.
- **Q2** İadeyi yalnızca admin başlatır; Alıcı iptal/iade talebi oluşturamaz.
- **Q3** Fraud incelemesindeki Kart siparişini (Ödeme bekleniyor + iyzico ödeme kimliği) admin reddedebilir: para iyzico'dan iade edilir, sipariş İptal'e geçer, stok geri döner. Sipariş durumu spec'inden ertelenen açık böylece kapanır.
- **Q4** Kart iadesi iyzico API'siyle otomatik: admin eyleme basar, site iyzico'ya iade isteği yollar. Başarılıysa iade kaydedilir; başarısızsa hiçbir şey değişmez (durum, stok, alanlar) ve admin'e hata mesajı gösterilir. Hangi iyzico ucu (aynı gün cancel / refund, ödeme kimliği / işlem kimliğiyle) uygulayıcının araştırma işi.
- **Q5** Havale iadesi site dışında: admin parayı bankadan geri gönderir, site yalnızca kaydeder. Banka entegrasyonu yok.
- **Q6** Durum İptal edildi kalır; yeni "İade edildi" durumu yok. Siparişe `refunded_at` eklenir; Kart'ta iyzico'nun iade yanıtındaki kimlik de saklanır. `GLOSSARY.md`'deki **İptal** tanımı güncellenir: "Ödenmiş Sipariş iptal edilemez" yerine kargodan önce iptal edilebilir, ödendiyse para iade edilir.
- **Q7** İadeli iptal yalnızca: parası alınmış Onaylandı sipariş (Kart ya da Havale) ve ödeme kimliği olan Ödeme bekleniyor sipariş (fraud incelemesi). Kargoda ve Teslim edildi'de yok.
- **Q8** Yalnızca tam iade: siparişin toplamı (kargo dahil). Kalem bazlı / kısmi iade yok.
- **Q9** Admin'de mevcut "İptal et (stok iade edilir)"dan ayrı bir eylem: "İptal et ve parayı iade et", yalnızca parası alınmış siparişlerde izinli. Diğer geçişler gibi liste sayfasında toplu eylem (atlananlar sayılır) ve sipariş sayfasında düğme; `orders/status.py` içinde yaşar.
- **Q10** Havale'de admin önce parayı gönderir, sonra eyleme basar; eylem stoğu döndürür, İptal'e geçirir, `refunded_at` yazar. Dekont/not alanı yok.
- **Q11** Alıcı sipariş detayında ve geçmişinde "İptal edildi · Ücret iade edildi (tarih)" görür. E-posta yok.

## Notlar

- Kapıda bu işin dışında: para teslimatta alındığından kargodan önce iade edilecek para yok; mevcut ödenmemiş iptal akışı aynen kalır.
- `docs/orders.md` ("There are no refunds", "Known gap") ve `orders/status.py` (`_can_cancel` yorumu, modül docstring'i) iş sırasında güncellenir.

## Araştırmadan sonra verilen kararlar

Araştırma: `.scratch/abruzzo-eticaret/research/05-iyzico-iade-ucu.md`.

- **Kart iadesi iki adımlı.** Önce aynı gün iptal (`/payment/cancel`, ödeme kimliğiyle, tam). iyzico reddederse (gün sonu geçmiş) her sepet kalemi (ürünler + kargo) `/payment/refund` ile kendi işlem kimliğiyle iade edilir. Ödeme kimliğiyle çalışan v2 iade, iyzico'nun EN dokümanı çok kalemli sepette önermediği için kullanılmaz.
- **Kalem kırılımları saklanır.** Ödeme sonucu uygulanırken `itemTransactions` yeni `CardTransaction` tablosuna yazılır. Bu işten önce ödenmiş siparişlerde iade anında `retrieve` ile çekilir. Kırılımların toplamı sipariş tutarını tutmazsa iade yapılmaz.
- **Q4'ün yorumu (yarıda kalan iade).** iyzico'da idempotentlik anahtarı yok. Kalem başına iadede bir kalem iade edilip sonraki başarısız olursa sipariş durumu ve stok değişmez, admin hatayı görür. İade edilen kalem ise kayıtlı kalır, çünkü para gerçekten döndü. Yeniden denemede yalnızca kalan kalemler iade edilir.
- **İptal zaman aşımı.** Sonuç bilinmez: iade yapılmaz, admin'e önce iyzico panelinden bakması söylenir.
- **`5088` iade tamamlandı sayılır** (sandbox denemesinden sonra, research/05 §8). İptale ya da kalem iadesine gelen "Ödeme önceden iptal edilmiştir" yanıtı, paranın tamamının zaten döndüğünü gösterir. Sipariş İptal'e geçer, böylece zaman aşımından sonraki yeniden deneme takılı kalmaz. Yanıtta iyzico referansı yok (sandbox'ta görüldü). Q6'nın yerine kayda `5088 (önceden iptal edilmiş)` izi yazılır.
