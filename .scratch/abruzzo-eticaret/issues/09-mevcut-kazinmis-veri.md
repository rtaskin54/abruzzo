# Kazınmış mevcut 406 ürün ve görseller Demo'da kullanılabilir mi?

Type: grilling
Status: resolved
Blocked by: —

## Question

Mevcut katalog Trendyol'dan kazınarak oluşturuldu (bkz. 08). Bu, 01'deki "kazıma yok, Müşteri onayı" kararıyla çelişiyor. Demo bu veriyle mi gösterilecek? Gösterilecekse hangi koşulla (Müşteri'nin yazılı onayı, ürünler ve görseller Müşteri'nin kendi malı olduğu için)? `enrich_trendyol --prices-only` gibi Trendyol'a tekrar istek atan komutlar Demo'da kullanılmaya devam edecek mi? Repo public olduğu için `abruzzo_products.json` ve görseller repoda kalacak mı?

## Answer

Kullanıcı kararı (2026-12-08): Kazınarak alınmış mevcut 406 ürün ve görseller **Demo'da kullanılabilir**. 01'deki "kazıma yok" kararı Demo için mevcut veriye istisna tanıyor; Canlı'da Satıcı API'si kararı geçerliliğini koruyor.

Alt kararlar (kullanıcı önerileri kabul etti): Demo'da Trendyol'a tekrar istek atan komutlar (`enrich_trendyol --prices-only` vb.) kullanılmayacak, veri sabit kalacak. `abruzzo_products.json` ve `catalog/fixtures/catalog_demo.json` public repoda kalacak, çünkü Demo deploy'u fixture'a bağlı.
