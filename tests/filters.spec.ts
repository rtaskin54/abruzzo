import { test, expect, Page } from '@playwright/test';

/** "1.299,90 ₺" → 1299.9 */
function parseTL(s: string): number {
  const cleaned = s.replace(/[^\d.,]/g, '').replace(/\./g, '').replace(',', '.');
  return parseFloat(cleaned);
}

const PRICE = 'article.product-card .pt-4 > div:last-child';

/**
 * Read the visible product prices. Waits for the grid to render first —
 * allInnerTexts() does not auto-retry, so reading right after a navigation can
 * race the paint (notably in Firefox/WebKit).
 */
async function readPrices(page: Page): Promise<number[]> {
  await page.locator('article.product-card').first().waitFor({ state: 'visible' });
  return (await page.locator(PRICE).allInnerTexts()).map(parseTL);
}

/**
 * Filtering & sorting on the PLP (/urunler/). The filter is a plain GET form;
 * sorting is a dropdown of querystring links. Assertions verify real ordering
 * and that filters round-trip through the URL and server-rendered state.
 */
test.describe('Filtreleme & sıralama (/urunler/)', () => {
  test('fiyat artan sıralama ürünleri ucuzdan pahalıya dizer', async ({ page }) => {
    await page.goto('/urunler/');
    await page.getByRole('button', { name: 'Sırala' }).click();
    await page.getByRole('link', { name: 'Fiyat (Düşükten Yükseğe)' }).click();

    await expect(page).toHaveURL(/sirala=fiyat-artan/);
    const prices = await readPrices(page);
    expect(prices.length).toBeGreaterThan(1);
    expect(prices).toEqual([...prices].sort((a, b) => a - b));
  });

  test('fiyat azalan sıralama ürünleri pahalıdan ucuza dizer', async ({ page }) => {
    await page.goto('/urunler/?sirala=fiyat-azalan');
    const prices = await readPrices(page);
    expect(prices.length).toBeGreaterThan(1);
    expect(prices).toEqual([...prices].sort((a, b) => b - a));
  });

  test('alt fiyat sınırı sadece o fiyatın üstünü gösterir', async ({ page }) => {
    await page.goto('/urunler/?sirala=fiyat-artan');
    const page1 = (await readPrices(page)).sort((a, b) => a - b);
    const threshold = Math.ceil(page1[Math.floor(page1.length / 2)]); // medyan eşik

    await page.locator('aside input[name="min_fiyat"]').fill(String(threshold));
    await page.locator('aside').getByRole('button', { name: 'Uygula' }).click();

    await expect(page).toHaveURL(new RegExp(`min_fiyat=${threshold}`));
    const filtered = await readPrices(page);
    expect(filtered.length).toBeGreaterThan(0);
    for (const p of filtered) expect(p).toBeGreaterThanOrEqual(threshold);
  });

  test('beden filtresi URL ve seçili duruma yansır, Sıfırla temizler', async ({ page }) => {
    await page.goto('/urunler/');
    const total = parseInt((await page.locator('h1 + p').innerText()).trim(), 10);

    const sizeId = await page.locator('aside input[name="beden"]').first().getAttribute('value');
    await page.locator('aside label:has(input[name="beden"])').first().click();
    await page.locator('aside').getByRole('button', { name: 'Uygula' }).click();

    await expect(page).toHaveURL(new RegExp(`beden=${sizeId}`));
    await expect(page.locator(`aside input[name="beden"][value="${sizeId}"]`)).toBeChecked();

    // Filtre uygulanınca sonuç sayısı artmamalı (azalır ya da aynı kalır)
    const filteredTotal = parseInt((await page.locator('h1 + p').innerText()).trim(), 10);
    expect(filteredTotal).toBeLessThanOrEqual(total);

    // Sıfırla → filtre temizlenir ve tüm ürünlere geri dönülür
    await page.locator('aside').getByRole('link', { name: 'Sıfırla' }).click();
    await expect(page).toHaveURL(/\/urunler\/$/);
    await expect(page.locator(`aside input[name="beden"][value="${sizeId}"]`)).not.toBeChecked();
    await expect(page.locator('h1 + p')).toHaveText(`${total} ürün`);
  });
});
