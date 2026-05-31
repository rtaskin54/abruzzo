import { Page, expect } from '@playwright/test';

/**
 * E2E helper: PLP → first product PDP → select a valid variant → "Sepete Ekle".
 * Mirrors a real user: clicks the first colour swatch (if any) and the first
 * in-stock size (if any), then submits the htmx add form. Leaves the cart
 * drawer open and returns the product title shown on the PDP.
 */
export async function addFirstProductToCart(page: Page): Promise<string> {
  await page.goto('/urunler/');
  await page.locator('article.product-card a[href*="/urun/"]').first().click();
  await page.waitForURL('**/urun/**');
  await page.waitForFunction(() => !!(window as any).Alpine);

  const title = (await page.locator('h1').first().innerText()).trim();

  const colorSwatches = page.locator('button[type="button"].rounded-full');
  if (await colorSwatches.count() > 0) {
    await colorSwatches.first().click();
  }

  const sizeButtons = page.locator('button.min-w-\\[48px\\]');
  if (await sizeButtons.count() > 0) {
    await page.locator('button.min-w-\\[48px\\]:not([disabled])').first().click();
  }

  const addButton = page.locator('form[hx-post*="ekle"] button[type="submit"]');
  await expect(addButton).toBeEnabled();
  await addButton.click();

  await expect(page.locator('aside.panel')).toBeVisible();
  return title;
}
