import { test, expect } from '@playwright/test';

/**
 * Pagination (PER_PAGE=12). With many products the PLP shows a Önceki/Sonraki
 * nav; navigating changes the active page indicator, the URL ?sayfa= and the
 * rendered products.
 */
test.describe('Sayfalama (/urunler/)', () => {
  test('Sonraki ve Önceki ile sayfalar arasında gezinir', async ({ page }) => {
    await page.goto('/urunler/');

    const nav = page.locator('nav[aria-label="Sayfalama"]');
    await expect(nav).toBeVisible();
    await expect(nav.locator('span.bg-ink')).toHaveText('1');
    await expect(nav.getByRole('link', { name: 'Önceki' })).toHaveCount(0); // 1. sayfada yok

    const titlePage1 = (
      await page.locator('article.product-card .pt-4 a').first().innerText()
    ).trim();

    // Sonraki → 2. sayfa
    await nav.getByRole('link', { name: 'Sonraki' }).click();
    await expect(page).toHaveURL(/sayfa=2/);
    await expect(page.locator('nav[aria-label="Sayfalama"] span.bg-ink')).toHaveText('2');

    const titlePage2 = (
      await page.locator('article.product-card .pt-4 a').first().innerText()
    ).trim();
    expect(titlePage2).not.toBe(titlePage1);

    // Önceki → 1. sayfa
    await page.locator('nav[aria-label="Sayfalama"]').getByRole('link', { name: 'Önceki' }).click();
    await expect(page).toHaveURL(/sayfa=1/);
    await expect(page.locator('nav[aria-label="Sayfalama"] span.bg-ink')).toHaveText('1');
  });
});
