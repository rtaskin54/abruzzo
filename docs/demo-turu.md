# Abruzzo Demo turu

Bu sayfa Müşteri'nin Demo'yu kendi başına gezmesi içindir. Demo'da gerçek Abruzzo ürünleri, sepet, üyelik ve test modunda kartla ödeme var. **Hiçbir ödemede gerçek para çekilmez.**

## Giriş

- **Adres:** Demo'nun test adresi size ayrıca iletilir.
- **Site parolası:** Demo parola korumalıdır. Parola bu dokümanda yer almaz, size ayrı bir kanaldan iletilir. Tarayıcı kullanıcı adı ve parola sorduğunda bu parolayı girin.

## Test Alıcı hesabı

Hazır bir Alıcı hesabı var. Hesapta kayıtlı bir teslimat adresi bulunduğu için ödeme adımına hemen geçebilirsiniz.

- E-posta ve parola, sunucudaki `DEMO_SHOPPER_EMAIL` ve `DEMO_SHOPPER_PASSWORD` ortam değişkenlerinden gelir. Değerler bu dokümanda yer almaz, size site parolasıyla birlikte iletilir.
- Hesap, her açılışta `ensure_demo_shopper` komutuyla oluşturulur. Hesap zaten varsa komut ona dokunmaz.
- İsterseniz hazır hesabı kullanmak yerine kendi e-postanızla yeni üye de olabilirsiniz.

## Tur senaryosu

1. **Ana sayfa** (`/`): Kapak görselini, kategori şeridini ve "Yeni" ürün şeridini inceleyin.
2. **Kategori:** Üst menüden bir kategori seçin. Ürünleri fiyat aralığına göre süzüp sıralayabilirsiniz. Kalp simgesiyle bir ürünü favorilere ekleyin.
3. **Ürün:** Bir ürüne girin. Galeriyi gezin, ürün özelliklerine bakın, bir beden seçin.
4. **Sepet:** "Sepete ekle"ye basın. Üst menüdeki sepet sayısı güncellenir. Sepet sayfasında (`/sepet/`) adedi değiştirin ve ücretsiz kargo eşiğini görün.
5. **Kayıt / giriş:** "Ödemeye geç"e basın. Ödeme için üyelik gerekir. Test Alıcı hesabıyla giriş yapın ya da yeni üye olun.
6. **Kartla ödeme:** Ödeme sayfasında kayıtlı adresi seçin, ödeme yöntemi olarak **Kart**'ı seçin. Açılan iyzico test sayfasında aşağıdaki test kartlarından birini girin.
7. **Hesabım** (`/hesap/`): "Son siparişler" bölümünde yeni siparişinizi, "Teslimat adresi" bölümünde kayıtlı adresinizi görün. Üstteki bağlantılardan "Siparişlerim" ve "Adreslerim" sayfalarına geçebilir, "Favorilerim"de 2. adımda eklediğiniz ürünü bulabilirsiniz.

## Test kartları (iyzico sandbox)

| Durum | Kart numarası | Son kullanma | CVC |
|---|---|---|---|
| Başarılı ödeme | `5528 7900 0000 0008` | Gelecekteki herhangi bir tarih (ör. `12/30`) | `123` |
| Reddedilen ödeme ("Kart limiti yetersiz") | `4111 1111 1111 1129` | Gelecekteki herhangi bir tarih (ör. `12/30`) | `123` |

- Kart sahibi adı alanına herhangi bir isim yazabilirsiniz.
- 3D Secure kutusunu işaretlerseniz test sayfası bir doğrulama kodu gösterir. O kodu girin.
- Reddedilen kartla ödeme sayfası hatayı gösterir ve aynı sayfada başka kartla yeniden denemenize izin verir.

## Canlı'da gelecekler

Aşağıdakiler bilerek Demo'ya alınmadı. Müşteri onayından sonra Canlı'da eklenecek:

- **Beden tablosu:** Ölçü verisi henüz yok. Uydurma ölçü göstermek yerine ölçüler Müşteri'den alınacak.
- **Gerçek ödeme:** Demo iyzico'nun test ortamını kullanıyor. Canlı'da gerçek iyzico hesabı ve ödeme sözleşmesi gerekecek.
- **E-posta:** Demo gerçek e-posta göndermez (sipariş onayı, üyelik vb.). "Şifremi unuttum", bülten aboneliği ve iletişim formu da Demo'da yok.
- **İndirim / eski fiyat** gösterimi.
- **Yasal uyum, kargo entegrasyonu, e-fatura** ve **Trendyol ile stok/ürün senkronizasyonu.**
