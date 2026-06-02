# Plan 3 — Favori Senkronu (catalog)

**Faz 2, Dilim 3** · Tarih: 2026-06-02 · Önkoşul: Plan 1 (accounts) + Plan 2 (orders) MERGED.
Spec: `docs/superpowers/specs/2026-06-01-uyelik-checkout-design.md` (§3 `catalog.Favorite`, §4 Favori senkronu).

## Amaç

Favorileri hesaba bağlamak: **misafir = localStorage** (mevcut davranış korunur), **üye = DB otorite**.
Üye giriş yaptığında localStorage'daki favoriler tek seferlik hesaba taşınır (merge), sonra
localStorage temizlenir. Cihazlar arası kalıcılık + üyelik avantajı.

## Kararlar (kullanıcı ile, 2026-06-02)

1. **Üye favori modeli → DB otorite + store'u sunucudan tohumla.** Üye için DB tek doğru kaynak.
   Sayfa açılışında kullanıcının DB favori ID'leri Alpine store'a sunucudan enjekte edilir (template JSON).
   `toggle()` üyede sunucuya POST atıp store'u günceller. Misafir akışı aynen localStorage kalır.
2. **/favoriler/ sayfası → üyeye sunucu-render (DB), misafire mevcut fetch.** Giriş varsa grid
   server-side DB'den render edilir (anında dolu, SEO); misafirde mevcut `?ids=` fetch akışı korunur.
3. **Merge sonrası → localStorage temizle.** Başarılı `/favori/sync/` sonrası localStorage boşaltılır;
   üye oturumunda DB otorite. Çıkışta misafir boş localStorage ile başlar.

## Mevcut durum (Faz 1 — değişecek noktalar)

- `templates/base.html` (≈satır 44-58): Alpine `$store.fav` — `ids` localStorage'dan, `has/toggle/count`.
- Kalp ikonu **merkezi**: `templates/partials/_product_card.html` ve `templates/catalog/product_detail.html`
  sadece `$store.fav.toggle(id)` / `$store.fav.has(id)` çağırır → **bu şablonlara dokunmaya gerek yok.**
- `templates/catalog/favorites.html`: `x-init` ile `/favoriler/liste/?ids=` fetch eder.
- `catalog/views.py`: `favorites` (sayfa), `favorites_list` (id'lerden kart grid).
- `catalog/urls.py`: `favoriler/`, `favoriler/liste/`.

## Yapılacaklar

### 1. Model — `catalog.Favorite`
`catalog/models.py`:
```python
class Favorite(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="favorites")
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="favorited_by")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("user", "product")
        ordering = ("-created_at",)
```
- Migration: `makemigrations catalog` + `migrate` (yalnızca tablo ekler; 406 ürünlük DB sıfırlanmaz).
- Admin (ops.): `Favorite` kaydı — list_display(user, product, created_at), autocomplete.

### 2. Context processor — üye favori ID'lerini şablona ver
`catalog/context_processors.py` içine `user_favorites(request)`:
- Auth ise: `list(Favorite.objects.filter(user=request.user).values_list("product_id", flat=True))` → `{"user_fav_ids": [...]}`.
- Değilse: `{"user_fav_ids": []}`.
- `config/settings.py` TEMPLATES context_processors'a ekle (mevcut `navigation` ile aynı yere).

### 3. Alpine store — üye-farkındalığı (`templates/base.html`)
Tek dosya değişikliği; `$store.fav`'ı genişlet:
- `isAuth: {{ user.is_authenticated|yesno:"true,false" }}`
- `ids`: auth ise `{{ user_fav_ids|json_script }}`'ten oku (server tohumu), değilse localStorage.
- `toggle(id)`:
  - **misafir:** mevcut localStorage davranışı.
  - **üye:** optimistik store güncelle + `POST /favori/toggle/` ({product_id}); hata olursa geri al.
- **init (merge):** auth **ve** localStorage'da `abruzzo_fav` doluysa → `POST /favori/sync/` ({ids})
  → başarıda `localStorage.removeItem('abruzzo_fav')` + store ids'i sunucu tohumuyla bırak. (idempotent:
  sonraki yüklemelerde localStorage boş → sync yok.)
- CSRF: `fetch` POST'larında `X-CSRFToken` header (base.html zaten `{{ csrf_token }}` veriyor; body JSON).

### 4. Endpoint'ler (`catalog/views.py` + `catalog/urls.py`)
- `favori/toggle/` → `favorite_toggle` (POST, `@login_required`): `product_id` al → `get_or_create`
  varsa **sil**, yoksa **ekle** → `JsonResponse({"favorited": bool, "count": n})`. Geçersiz id → 400.
- `favori/sync/` → `favorite_sync` (POST, `@login_required`): JSON `{ids:[...]}` → geçerli ürün id'leri
  için `bulk_create(..., ignore_conflicts=True)` veya döngüde `get_or_create` → `JsonResponse({"count": n})`.
  Geçersiz/var olmayan id'ler sessizce atlanır (spec: çakışmalar yok sayılır).
- İkisi de yalnız POST (`require_POST`), gövde `application/json`.

### 5. Favoriler sayfası — üyeye server-render (`favorites` view + `favorites.html`)
- `favorites` view: auth ise kullanıcının DB favori ürünlerini `_base_qs()` ile çek, `_favorites_grid.html`
  bağlamına ver; template'e `server_rendered=True` + `products` geçir.
- `favorites.html`: `{% if server_rendered %}` → `#fav-grid` içine grid'i doğrudan bas (x-init fetch yok,
  "Yükleniyor" yok). Aksi halde mevcut misafir x-init fetch akışı.

### 6. Dashboard — Favorilerim kartı (ops., tutarlılık)
`templates/accounts/dashboard.html`: mevcut Siparişlerim/Adreslerim kartlarının yanına Favorilerim
(adet = `user.favorites.count`, link `/favoriler/`).

## Testler

### Django unit (`catalog/tests*`)
- `Favorite` `unique_together` ihlali → IntegrityError.
- `favorite_toggle`: ekleme→silme döngüsü, `favorited`/`count` doğru; `@login_required` (anon → 302/403);
  geçersiz product_id → 400.
- `favorite_sync`: idempotent (iki kez aynı ids → tek kayıt seti); geçersiz id'ler atlanır; anon korunur.
- `favorites` view: üye → server-render grid (DB favorileri), bağlamda `server_rendered`; misafir → eski yol.

### E2E (`tests/favorites.spec.ts` genişlet, `--workers=1`)
- (mevcut) misafir: localStorage favori akışı bozulmadı.
- üye: giriş → PDP'de kalbe bas → reload → kalp **dolu** kalır (DB persist).
- merge: misafirken favori ekle → giriş yap → `/favoriler/` DB'de favoriyi gösterir; localStorage temizlenmiş.

## Doğrulama / done kriterleri
- `python manage.py test` yeşil (yeni testler dahil).
- `npx playwright test favorites.spec.ts --workers=1` yeşil (cross-browser).
- Misafir favori davranışı bire bir korunmuş.
- Üye: kalp DB'ye yazıyor, sayfa açılışında dolu geliyor, cihaz değişse de kalıcı.
- Giriş-anı merge bir kez çalışıp localStorage'ı temizliyor (idempotent).

## Riskler / notlar
- **CSRF**: fetch POST'ta `X-CSRFToken` şart; Django `JsonResponse` + `csrf` cookie zaten var.
- **Tohum tutarlılığı**: üye store'u yalnız sunucu `user_fav_ids`'ten beslenir; toggle sonrası store
  güncellenir ama reload otoriteyi yeniden DB'den alır → drift yok.
- **Migration**: dev `db.sqlite3`'e `migrate` çalıştırmayı unutma (Plan 2'de bu adım atlanınca E2E patlamıştı).
- Bu plan **tek PR** (Faz 2 Dilim 3); Plan 1/2 konvansiyonu: feature branch → PR → CI yeşil → merge commit.
