import { test, expect } from '@playwright/test';

/**
 * Add-to-cart flow (real browser):
 * PLP → PDP → select variant → "Sepete Ekle" (htmx POST /sepet/ekle/)
 * → HX-Trigger "cart-open" opens the Alpine drawer with the line item.
 */
test.describe('Sepete ekleme akışı', () => {
  test('varyant seçip sepete ekleyince drawer açılır ve ürün görünür', async ({ page }) => {
    // 1) Ürün listesinden ilk ürünün detay sayfasına git
    await page.goto('/urunler/');
    await page.locator('article.product-card a[href*="/urun/"]').first().click();
    await page.waitForURL('**/urun/**');

    // Alpine yüklenmiş olsun (x-data handler'ları bağlanmış olsun)
    await page.waitForFunction(() => !!(window as any).Alpine);

    const productTitle = (await page.locator('h1').first().innerText()).trim();

    // 2) Renk varsa ilkini seç (yuvarlak swatch butonları)
    const colorSwatches = page.locator('button[type="button"].rounded-full');
    if (await colorSwatches.count() > 0) {
      await colorSwatches.first().click();
    }

    // 3) Beden varsa ilk stokta olanı (disabled olmayan) seç
    const sizeButtons = page.locator('button.min-w-\\[48px\\]');
    if (await sizeButtons.count() > 0) {
      await page.locator('button.min-w-\\[48px\\]:not([disabled])').first().click();
    }

    // 4) "Sepete Ekle" butonu artık aktif olmalı
    const addButton = page.locator('form[hx-post*="ekle"] button[type="submit"]');
    await expect(addButton).toBeEnabled();
    await expect(addButton).toHaveText('Sepete Ekle');
    await addButton.click();

    // 5) Drawer açılmalı (Alpine $store.ui.cart = true, cart-open event ile)
    const drawer = page.locator('aside.panel');
    await expect(drawer).toBeVisible();

    // 6) Eklenen ürün drawer içinde görünmeli + özet alanı render olmalı
    await expect(drawer.getByText(productTitle, { exact: false }).first()).toBeVisible();
    await expect(drawer.getByText('Ara Toplam')).toBeVisible();

    // 7) Header sepet sayacı (hx-swap-oob ile) görünür olmalı
    await expect(page.locator('#cart-count')).toBeVisible();
  });

  test('drawer kapatma butonu çalışır', async ({ page }) => {
    // Önce bir ürün ekle
    await page.goto('/urunler/');
    await page.locator('article.product-card a[href*="/urun/"]').first().click();
    await page.waitForURL('**/urun/**');
    await page.waitForFunction(() => !!(window as any).Alpine);

    const colorSwatches = page.locator('button[type="button"].rounded-full');
    if (await colorSwatches.count() > 0) await colorSwatches.first().click();
    const sizeButtons = page.locator('button.min-w-\\[48px\\]');
    if (await sizeButtons.count() > 0) {
      await page.locator('button.min-w-\\[48px\\]:not([disabled])').first().click();
    }

    const addButton = page.locator('form[hx-post*="ekle"] button[type="submit"]');
    await addButton.click();

    const drawer = page.locator('aside.panel');
    await expect(drawer).toBeVisible();

    // Kapat butonuna bas → drawer gizlenmeli
    await drawer.getByRole('button', { name: 'Kapat' }).click();
    await expect(drawer).toBeHidden();
  });
});
