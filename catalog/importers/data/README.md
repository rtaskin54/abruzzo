# Trendyol ürün verisini yakalama

Trendyol mağaza sayfası **Cloudflare bot korumasının** arkasında olduğu için ürünler
ancak gerçek bir tarayıcı oturumundan çekilebilir. Aşağıdaki adım, ürünleri **kendi
tarayıcında** (taze IP — rate-limit yok) tek seferde bir JSON dosyasına indirir.

## Adımlar

1. Tarayıcında şu sayfayı aç: <https://www.trendyol.com/magaza/abruzzo-m-1196260>
2. Geliştirici Araçları → **Console** (F12).
3. Aşağıdaki snippet'i yapıştırıp Enter'a bas. `abruzzo_products.json` inecek.
4. İnen dosyayı bu klasöre koy: `catalog/importers/data/abruzzo_products.json`
5. İçe aktar:
   ```bash
   venv/Scripts/python.exe manage.py import_trendyol
   # önizleme için:  --dry-run    |  ilk N ürün:  --limit 20
   ```

## Console snippet

```js
(async () => {
  const mk = (pi) =>
    "https://apigw.trendyol.com/discovery-sellerstore-gateway-service/api/search/" +
    "?channelId=1&storefrontId=1&countryCode=TR&language=tr&q=" +
    encodeURIComponent(`sr/?mid=1196260&pi=${pi}&sst=SCORE&culture=tr-TR`);
  const seen = new Set(), products = [];
  for (let pi = 1; pi <= 40; pi++) {
    let d;
    try { d = await (await fetch(mk(pi), { headers: { accept: "application/json" } })).json(); }
    catch (e) { break; }
    const ps = (d.result && d.result.products) || [];
    if (!ps.length) break;
    let added = 0;
    for (const p of ps) {
      if (seen.has(p.id)) continue;
      seen.add(p.id); added++;
      products.push({
        id: p.id, name: p.name, url: p.url,
        price: p.price ? (p.price.discountedPrice || p.price.current || p.price.originalPrice) : null,
        originalPrice: p.price ? p.price.originalPrice : null,
        images: p.images || [], category: p.category ? p.category.name : null,
        brand: p.brand ? p.brand.name : null, stock: p.stock,
        isOneSize: p.isOneSize, variantValue: p.variantValue,
      });
    }
    if (!added) break;
    await new Promise((r) => setTimeout(r, 400));
  }
  const blob = new Blob([JSON.stringify({ total: products.length, products })], { type: "application/json" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = "abruzzo_products.json";
  a.click();
  console.log("Yakalanan ürün sayısı:", products.length);
})();
```

> Not: İçe aktarma **idempotent**'tir (tekrar çalıştırmak güvenli). Görseller açık
> Trendyol CDN'inden indirilir; `--skip-images` ile atlayabilir, `--reimport-images`
> ile yeniden indirebilirsin. Trendyol'da fiyat/stok değişince yeniden yakalayıp
> içe aktarman yeterli.
