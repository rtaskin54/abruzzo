import { test, expect, Page } from '@playwright/test';

/**
 * Favourites ($store.fav, localStorage-backed under "abruzzo_fav").
 * Toggling the card heart updates the store, the header badge and persists
 * across reloads; the favourites page hydrates from the stored ids.
 */
const favIds = (page: Page) =>
  page.evaluate(() => JSON.parse(localStorage.getItem('abruzzo_fav') || '[]'));

test.describe('Favoriler ($store.fav)', () => {
  test('kart kalbi favoriye ekler, localStorage ve header rozetine yansır', async ({ page }) => {
    await page.goto('/urunler/');
    await page.waitForFunction(() => !!(window as any).Alpine);

    const badge = page.locator('a[aria-label="Favoriler"] span');
    await expect(badge).toBeHidden(); // count 0 → gizli
    expect(await favIds(page)).toHaveLength(0);

    const favBtn = page
      .locator('article.product-card')
      .first()
      .getByRole('button', { name: 'Favorilere ekle' });

    await favBtn.click();
    await expect(favBtn).toHaveClass(/is-fav/);
    await expect(badge).toHaveText('1');
    expect(await favIds(page)).toHaveLength(1);

    // tekrar tıkla → çıkar
    await favBtn.click();
    await expect(favBtn).not.toHaveClass(/is-fav/);
    await expect(badge).toBeHidden();
    expect(await favIds(page)).toHaveLength(0);
  });

  test('favori durumu sayfa yenilemesinde korunur', async ({ page }) => {
    await page.goto('/urunler/');
    await page.waitForFunction(() => !!(window as any).Alpine);

    await page
      .locator('article.product-card')
      .first()
      .getByRole('button', { name: 'Favorilere ekle' })
      .click();
    expect(await favIds(page)).toHaveLength(1);

    await page.reload({ waitUntil: 'domcontentloaded' });
    await page.waitForFunction(() => !!(window as any).Alpine);

    await expect(
      page.locator('article.product-card').first().getByRole('button', { name: 'Favorilere ekle' }),
    ).toHaveClass(/is-fav/);
    await expect(page.locator('a[aria-label="Favoriler"] span')).toHaveText('1');
  });

  test('favoriler sayfası eklenen ürünü listeler', async ({ page }) => {
    await page.goto('/urunler/');
    await page.waitForFunction(() => !!(window as any).Alpine);

    const card = page.locator('article.product-card').first();
    const title = (await card.locator('.pt-4 a').first().innerText()).trim();
    await card.getByRole('button', { name: 'Favorilere ekle' }).click();

    await page.goto('/favoriler/');
    await page.waitForFunction(() => !!(window as any).Alpine);

    await expect(page.locator('#fav-grid article.product-card')).toHaveCount(1);
    await expect(page.locator('#fav-grid')).toContainText(title);
  });

  test('favori yokken boş durum görünür', async ({ page }) => {
    await page.goto('/favoriler/');
    await page.waitForFunction(() => !!(window as any).Alpine);
    await expect(page.getByText('Henüz favoriniz yok')).toBeVisible();
  });
});
