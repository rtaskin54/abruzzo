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

/** Register a fresh member (auto-login lands on /hesap/). */
async function registerMember(page: Page): Promise<string> {
  const email = `fav_${Date.now()}_${Math.floor(Math.random() * 1e4)}@example.com`;
  await page.goto('/hesap/kayit/');
  await page.fill('input[name="first_name"]', 'Fav');
  await page.fill('input[name="last_name"]', 'Test');
  await page.fill('input[name="email"]', email);
  await page.fill('input[name="password1"]', 'Str0ngPass!23');
  await page.fill('input[name="password2"]', 'Str0ngPass!23');
  await page.click('button[type="submit"]');
  await expect(page).toHaveURL(/\/hesap\/$/);
  return email;
}

test.describe('Favoriler — üye (DB senkron)', () => {
  test("üye: kalp DB'ye yazar ve sayfa yenilemesinde dolu kalır", async ({ page }) => {
    await registerMember(page);

    await page.goto('/urunler/');
    await page.waitForFunction(() => !!(window as any).Alpine);

    const favBtn = page
      .locator('article.product-card')
      .first()
      .getByRole('button', { name: 'Favorilere ekle' });

    await Promise.all([
      page.waitForResponse((r) => r.url().includes('/favori/toggle/') && r.status() === 200),
      favBtn.click(),
    ]);
    await expect(favBtn).toHaveClass(/is-fav/);
    // members do not use localStorage — DB is the source of truth
    expect(await favIds(page)).toHaveLength(0);

    await page.reload({ waitUntil: 'domcontentloaded' });
    await page.waitForFunction(() => !!(window as any).Alpine);
    await expect(
      page.locator('article.product-card').first().getByRole('button', { name: 'Favorilere ekle' }),
    ).toHaveClass(/is-fav/); // seeded from the DB on load
  });

  test('giriş-anı merge: misafir favorisi hesaba taşınır, localStorage temizlenir', async ({ page }) => {
    // guest adds a favourite (localStorage)
    await page.goto('/urunler/');
    await page.waitForFunction(() => !!(window as any).Alpine);
    const card = page.locator('article.product-card').first();
    const title = (await card.locator('.pt-4 a').first().innerText()).trim();
    await card.getByRole('button', { name: 'Favorilere ekle' }).click();
    expect(await favIds(page)).toHaveLength(1);

    // register → auto-login → store.init() merges guest favs to the DB
    const email = `fav_${Date.now()}_${Math.floor(Math.random() * 1e4)}@example.com`;
    await page.goto('/hesap/kayit/');
    await page.fill('input[name="first_name"]', 'Fav');
    await page.fill('input[name="last_name"]', 'Merge');
    await page.fill('input[name="email"]', email);
    await page.fill('input[name="password1"]', 'Str0ngPass!23');
    await page.fill('input[name="password2"]', 'Str0ngPass!23');
    await Promise.all([
      page.waitForResponse((r) => r.url().includes('/favori/sync/') && r.status() === 200),
      page.click('button[type="submit"]'),
    ]);

    // localStorage cleared after a successful merge (poll: the removeItem runs
    // just after the sync response resolves, so the clear can lag a tick)
    await expect.poll(() => favIds(page)).toHaveLength(0);

    // favourites page (server-rendered from DB) shows the merged product
    await page.goto('/favoriler/');
    await expect(page.locator('#fav-grid article.product-card')).toHaveCount(1);
    await expect(page.locator('#fav-grid')).toContainText(title);
  });
});
