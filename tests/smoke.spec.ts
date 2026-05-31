import { test, expect } from '@playwright/test';

/**
 * Smoke tests — mirror the route checks in _smoke.py but run in a real browser.
 * Verifies the key public pages return 200 and render.
 */
test.describe('ABRUZZO smoke', () => {
  test('anasayfa yüklenir', async ({ page }) => {
    const res = await page.goto('/');
    expect(res?.status()).toBe(200);
    await expect(page).toHaveTitle(/.+/);
    await expect(page.locator('body')).toBeVisible();
  });

  test('ürün listesi (PLP) yüklenir', async ({ page }) => {
    const res = await page.goto('/urunler/');
    expect(res?.status()).toBe(200);
    await expect(page.locator('body')).toBeVisible();
  });

  test('arama çalışır', async ({ page }) => {
    const res = await page.goto('/arama/?q=elbise');
    expect(res?.status()).toBe(200);
    expect(page.url()).toContain('q=elbise');
  });

  test('sepet sayfası yüklenir', async ({ page }) => {
    const res = await page.goto('/sepet/');
    expect(res?.status()).toBe(200);
    await expect(page.locator('body')).toBeVisible();
  });

  // --- Info sayfaları ---
  for (const [slug, label] of [
    ['iletisim', 'İletişim'],
    ['iade-degisim', 'İade & Değişim'],
    ['kargo-teslimat', 'Kargo & Teslimat'],
    ['sss', 'SSS'],
  ] as const) {
    test(`${label} sayfası yüklenir`, async ({ page }) => {
      const res = await page.goto(`/${slug}/`);
      expect(res?.status()).toBe(200);
      await expect(page.locator('body')).toBeVisible();
    });
  }

  // --- Katalog ---
  test('kategori sayfası yüklenir', async ({ page }) => {
    // Data-independent: derive a real category URL from the nav rather than
    // hardcoding a slug. seed_demo categories (CI) differ from the live DB,
    // where /kategori/ust-giyim/ exists but seed_demo has flat categories.
    await page.goto('/');
    const href = await page.locator('a[href*="/kategori/"]').first().getAttribute('href');
    expect(href, 'navigasyonda en az bir kategori linki bulunmalı').toBeTruthy();
    const res = await page.goto(href!);
    expect(res?.status()).toBe(200);
    await expect(page.locator('body')).toBeVisible();
  });

  test('ürün detay (PDP) sayfası yüklenir', async ({ page }) => {
    await page.goto('/urunler/');
    const firstLink = page.locator('article.product-card a[href*="/urun/"]').first();
    await expect(firstLink).toBeVisible();
    const href = await firstLink.getAttribute('href');
    const res = await page.goto(href!);
    expect(res?.status()).toBe(200);
    await expect(page.locator('h1')).toBeVisible();
  });
});