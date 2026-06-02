# Faz 2 · Dilim 1 — Üyelik & Checkout (Tasarım Dökümanı)

**Tarih:** 2026-06-01
**Durum:** Onaylandı (brainstorming) · 2026-06-01 revize: kapıda ödeme farkı, checkout'tan adres ekleme linki, e-posta hata log'u
**Kapsam:** Üyelik (hesap) + Sipariş/Checkout, **üyelik zorunlu** (misafir checkout yok). Gerçek kart ödemesi (iyzico/PayTR) bu dilimde **yok** — Faz 2 Dilim 2'ye bırakıldı.

---

## 1. Amaç & kapsam

ABRUZZO mağazasına üye girişi gerektiren, uçtan uca çalışan bir sipariş hattı eklemek: kullanıcı kayıt/giriş yapar, adres defterinden seçim yapar, sepetini Havale/EFT veya Kapıda ödeme ile siparişe dönüştürür, siparişlerini "Hesabım"dan görür. Favoriler hesaba senkronlanır.

### Kapsam içi
- E-posta + şifre ile kayıt/giriş/çıkış (e-posta doğrulama **yok**), şifre sıfırlama (e-posta linki)
- "Hesabım" paneli, adres defteri (çoklu adres CRUD), sipariş geçmişi
- Tek sayfa (2 kolon) checkout, üyelik kapısı (`@login_required`); checkout içinden "+ Yeni adres ekle" linkiyle adres ekleme
- `Order` / `OrderItem` modelleri (snapshot'lı), atomik stok düşme
- Ödeme yöntemleri: Havale/EFT + Kapıda ödeme (kapıda ödemede yapılandırılabilir hizmet farkı; `payment_method` ileride karta genişler)
- Sipariş onay sayfası + onay e-postası (geliştirmede konsol backend)
- Favori senkronu: misafir=localStorage / üye=DB + giriş-anı merge

### Kapsam dışı (sonraki dilimler)
- Gerçek kart/online ödeme (iyzico/PayTR/Stripe) — Faz 2 Dilim 2
- Kupon/indirim kodu, kargo takip no, kurumsal fatura & vergi no, ayrı fatura adresi
- Sipariş iptali/iade akışı, kargo entegrasyonu

---

## 2. Mimari kararlar

| Karar | Seçim | Gerekçe |
|---|---|---|
| Üyelik modeli | Misafir checkout **yok** — alışveriş için üyelik zorunlu | Kullanıcı tercihi |
| Checkout ekranı | Tek sayfa, 2 kolon (sol form / sağ sabit özet) | Butik/temiz tasarıma uygun, hızlı |
| Kullanıcı modeli | **Django varsayılan `User`** + özel e-posta auth backend | `AUTH_USER_MODEL` değişimi ilk migrate sonrası mevcut 406-ürünlük yerel DB'yi sıfırlamayı gerektirirdi; backend yaklaşımı aynı "e-posta ile giriş" deneyimini risksiz verir |
| Kimlik doğrulama | E-posta + şifre, doğrulama yok; şifre sıfırlama e-posta ile | En az sürtünme (MVP) |
| Adres | Adres defteri (çoklu kayıtlı adres) | Üyelik modeline uygun, tekrar alışverişi hızlandırır |
| Fatura | Teslimat adresi = fatura, bireysel | MVP sadeliği |
| Ödeme (şimdilik) | Havale/EFT + Kapıda ödeme | Uçtan uca test edilebilir, karta genişler |
| Favoriler | Hesaba senkron (çift mod + giriş-anı merge) | Üyelik avantajı, cihazlar arası |

### Yeni Django app'leri
- **`accounts`** — kayıt, giriş, çıkış, şifre sıfırlama, Hesabım paneli, adres defteri, e-posta auth backend
- **`orders`** — `Order`/`OrderItem`, checkout view, sipariş onay sayfası, sipariş listesi/detay
- **Favoriler** — mevcut `catalog` app'ine `Favorite` modeli + senkron endpoint'leri eklenir (favoriler şu an catalog'da yaşıyor)

---

## 3. Veri modeli

> **Snapshot ilkesi:** Sipariş verildiğinde ürün adı/fiyatı/beden/renk `OrderItem`'a kopyalanır. Ürün sonradan zamlanır, silinir veya yeniden adlandırılırsa geçmiş siparişler değişmez (muhasebe doğruluğu).

### `accounts.Address`
- `user` → FK(User, CASCADE)
- `title` — "Ev", "İş" vb. (CharField)
- `full_name`, `phone`
- `line1`, `line2` (opsiyonel)
- `district` (İlçe), `city` (İl), `postal_code`
- `is_default` (BooleanField) — varsayılan teslimat adresi
- Meta: bir kullanıcıda tek `is_default` (kaydetmede normalize edilir)

### `orders.Order`
- `user` → FK(User, PROTECT) — üyelik zorunlu, null değil
- `order_number` — benzersiz, okunabilir (örn. `AB-20260601-XXXX`)
- `status` — choices: `pending` (Ödeme bekleniyor), `confirmed` (Onaylandı), `shipped` (Kargoda), `delivered` (Teslim edildi), `cancelled` (İptal)
- `payment_method` — choices: `havale`, `kapida` (ileride `card` eklenir)
- `subtotal`, `shipping_cost`, `cod_fee` (kapıda ödeme farkı), `total` (DecimalField)
- **Adres snapshot'ı:** `full_name`, `phone`, `line1`, `line2`, `district`, `city`, `postal_code`, `email`
- `note` (opsiyonel müşteri notu)
- `created_at`, `updated_at`

**Sipariş durumu ↔ ödeme:** Havale seçilirse `status=pending`; Kapıda seçilirse `status=confirmed`.

**Kapıda ödeme farkı:** Kapıda seçilirse `cod_fee = settings.COD_FEE` (varsayılan 29.90 TL), `total`'a eklenir; Havale'de `cod_fee = 0`.

### `orders.OrderItem`
- `order` → FK(Order, CASCADE)
- `variant` → FK(ProductVariant, SET_NULL, null=True) — ürün silinse bile kalem kalır
- **Snapshot:** `product_title`, `size`, `color`, `unit_price`
- `quantity`, `line_total`

### `catalog.Favorite`
- `user` → FK(User, CASCADE)
- `product` → FK(Product, CASCADE)
- `created_at`
- Meta: `unique_together = (user, product)`

---

## 4. Akışlar

### Checkout (sepet → onay)
1. Sepette ürün varken kullanıcı "Siparişi Tamamla" der.
2. **Üyelik kapısı:** giriş yoksa → `/hesap/giris/?next=/sepet/odeme/`; giriş sonrası checkout'a döner.
3. **Checkout sayfası** (tek sayfa, 2 kolon):
   - Sol: kayıtlı adres seç (RadioSelect) · "+ Yeni adres ekle" linki (adres formuna gider, kaydınca `?next` ile checkout'a döner) · ödeme yöntemi (Havale / Kapıda) · sipariş notu (ops.)
   - Sağ (sabit): kalemler · ara toplam · kargo · kapıda ödeme farkı (kapıda seçiliyse) · **TOPLAM** (ödeme yöntemine göre Alpine ile canlı güncellenir; sunucu otoritedir)
4. "Siparişi Tamamla" → **atomik transaction**:
   1. Sepet boş mu / adres geçerli mi kontrol
   2. Her kalem stoğu `select_for_update` ile kilitle
   3. Stok yetersizse → **iptal**, hangi ürün olduğu kullanıcıya bildirilir
   4. `Order` + `OrderItem` (snapshot) oluştur, stok düş
   5. Sepeti temizle
5. **Sipariş Alındı sayfası:** sipariş no + özet; Havale ise banka IBAN/hesap bilgisi, Kapıda ise "kargoda ödeyin" notu. Onay e-postası gönderilir.
6. Sipariş `Hesabım › Siparişlerim`'de listelenir (detay sayfası ile).

### Favori senkronu
- **Misafir:** mevcut davranış — localStorage (`$store.fav`).
- **Üye:** kalp ikonu sunucu endpoint'ine yazar; favoriler DB'den okunur.
- **Giriş anında merge:** kullanıcı girince localStorage'daki favori ID'leri tek seferlik bir POST ile hesaba taşınır, çakışmalar yok sayılır (`get_or_create`).

---

## 5. URL / sayfa haritası

| URL | Görünüm |
|---|---|
| `/hesap/kayit/` · `/hesap/giris/` · `/hesap/cikis/` | Kayıt / Giriş / Çıkış |
| `/hesap/sifre-sifirla/…` (4 view) | Şifre sıfırlama (Django yerleşik) |
| `/hesap/` | Hesabım paneli |
| `/hesap/siparislerim/` · `/hesap/siparis/<no>/` | Sipariş listesi / detay |
| `/hesap/adreslerim/` · `/hesap/adres/ekle/` · `/hesap/adres/<id>/duzenle/` · `/hesap/adres/<id>/sil/` | Adres defteri CRUD |
| `/sepet/odeme/` | Checkout (`@login_required`) |
| `/siparis/tamam/<no>/` | Sipariş Alındı onay sayfası |
| `/favori/sync/` (POST) | Giriş-anı favori merge endpoint'i |

---

## 6. Ayarlar / altyapı

- `AUTHENTICATION_BACKENDS` — özel e-posta backend + Django'nun ModelBackend'i
- `LOGIN_URL = /hesap/giris/`, `LOGIN_REDIRECT_URL`, `LOGOUT_REDIRECT_URL`
- `EMAIL_BACKEND`: `DEBUG` ise `console`, değilse SMTP (env'den) · `DEFAULT_FROM_EMAIL`
- Kargo: `SHIPPING_FLAT_FEE = 49.90`, `FREE_SHIPPING_THRESHOLD = 750.00` (eşik üstü ücretsiz) — settings'te yapılandırılabilir
- Kapıda ödeme farkı: `COD_FEE = 29.90` (env'den `COD_FEE`) — kapıda ödemede toplama eklenir
- Onay e-postası: gönderim hatası `fail_silently` ile yutulmaz; `logging` ile loglanır, sipariş akışı bozulmaz
- Havale banka bilgisi: settings/env'de sabit (IBAN, hesap adı)
- Header: giriş durumuna göre "Giriş" ↔ "Hesabım" + çıkış linki; mevcut `base.html`/tasarım sistemi takip edilir
- Kayıt sonrası otomatik giriş

---

## 7. Hata durumları

- Boş sepette checkout → sepete yönlendir + mesaj
- Stok değişti/yetmiyor (submit anında) → sipariş oluşmaz, eksik ürün(ler) bildirilir, kullanıcı sepeti düzeltir
- Adres seçilmedi/eksik → form doğrulama hatası
- Eşzamanlı sipariş → `select_for_update` kilidi stoğu eksiye düşürmez
- Sipariş oluşturma kısmen başarısız olursa → transaction rollback (her şey ya hep ya hiç)
- Başka kullanıcının sipariş/adres detayına erişim → 404 (sahiplik kontrolü)
- Onay e-postası gönderilemezse → hata loglanır, sipariş yine de başarılı sayılır (e-posta kritik yol değil)

---

## 8. Test stratejisi

### Django unit testleri
- Sipariş oluşturma + stok düşme atomikliği; stok yetersizse iptal + rollback
- Adres CRUD + tek `is_default` normalizasyonu
- E-posta ile auth: kayıt, giriş, çıkış, şifre sıfırlama token akışı
- Checkout doğrulama: boş sepet, yetersiz stok, eksik adres
- **Üyelik kapısı:** giriş yokken `/sepet/odeme/` → `/hesap/giris/?next=...` yönlendirmesi
- Sahiplik: başka kullanıcının siparişine/adresine erişim 404
- Favori merge: giriş-anı localStorage ID'lerinin DB'ye taşınması (idempotent)

### Playwright E2E (mevcut pakete eklenir, data-bağımsız)
- Kayıt → giriş → sepete ekle → checkout → sipariş onayı (uçtan uca)
- Adres ekle → checkout'ta seç
- Giriş kapısı yönlendirmesi
- Favori senkron: giriş sonrası kalp durumu DB'den gelir
- `seed_demo` yeterli ürün sağlar; testler kendi kullanıcısını oluşturur. Görsel testler win32 baseline'a bağlı, CI'da atlanır (mevcut kural).

---

## 9. Sonraki dilimler (bu spec dışı)
- **Faz 2 Dilim 2:** Gerçek kart ödemesi (iyzico/PayTR) — `payment_method=card`, 3D Secure, ödeme webhook'u, `pending → confirmed` geçişi
- İleride: kupon/indirim, kargo takip & entegrasyon, kurumsal fatura, sipariş iptal/iade
