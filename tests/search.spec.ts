import { test, expect } from '@playwright/test';

/**
 * Search (/arama/?q=...). Verifies a matching query returns product cards and
 * reflects the term in the heading, and that a nonsense query shows the empty
 * state. The matching term is derived from a live product title so the test
 * stays valid as catalogue data changes.
 */
test.describe('Arama (/arama/)', () => {
  test('eşleşen sorgu sonuç döndürür', async ({ page }) => {
    // PLP'deki ilk ürünün başlığından gerçek bir arama terimi al
    await page.goto('/urunler/');
    const firstTitle = (
      await page.locator('article.product-card .pt-4 a').first().innerText()
    ).trim();
    const term = firstTitle.split(/\s+/)[0];

    await page.goto(`/arama/?q=${encodeURIComponent(term)}`);

    // Başlık sorguyu yansıtır: "<term>" için sonuçlar
    await expect(page.locator('h1')).toContainText(`"${term}"`);
    // En az bir ürün kartı döner
    await expect(page.locator('article.product-card').first()).toBeVisible();
    // Boş-durum mesajı görünmez
    await expect(page.getByText('Sonuç bulunamadı')).toHaveCount(0);
  });

  test('eşleşmeyen sorgu boş sonuç gösterir', async ({ page }) => {
    await page.goto('/arama/?q=zzqxwv123');

    await expect(page.getByText('Sonuç bulunamadı')).toBeVisible();
    await expect(page.locator('article.product-card')).toHaveCount(0);
    await expect(page.locator('h1')).toContainText('zzqxwv123');
  });
});
