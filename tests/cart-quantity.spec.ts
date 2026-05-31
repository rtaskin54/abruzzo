import { test, expect } from '@playwright/test';
import { addFirstProductToCart } from './helpers';

/**
 * Quantity update (htmx POST /sepet/guncelle/).
 * The drawer's +/− buttons re-render #cart-contents and the OOB #cart-count.
 * Note: cart length = total quantity, so the badge tracks the qty count.
 */
test.describe('Sepet adet güncelleme (/sepet/guncelle/)', () => {
  test('arttır ve azalt miktarı ve sayacı günceller', async ({ page }) => {
    await addFirstProductToCart(page);
    const drawer = page.locator('aside.panel');
    const qty = drawer.locator('span.tabular-nums').first();

    await expect(qty).toHaveText('1');
    await expect(page.locator('#cart-count')).toHaveText('1');

    // Arttır (+) → 2
    await drawer.getByRole('button', { name: 'Arttır' }).click();
    await expect(qty).toHaveText('2');
    await expect(page.locator('#cart-count')).toHaveText('2');

    // Azalt (−) → 1
    await drawer.getByRole('button', { name: 'Azalt' }).click();
    await expect(qty).toHaveText('1');
    await expect(page.locator('#cart-count')).toHaveText('1');
  });

  test('miktar 1 iken azaltınca ürün sepetten çıkar', async ({ page }) => {
    await addFirstProductToCart(page);
    const drawer = page.locator('aside.panel');
    await expect(drawer.locator('span.tabular-nums').first()).toHaveText('1');

    // 1 → 0 : set_quantity(0) ürünü kaldırır → boş durum
    await drawer.getByRole('button', { name: 'Azalt' }).click();

    await expect(drawer.getByText('Sepetiniz boş')).toBeVisible();
    await expect(page.locator('#cart-count')).toBeHidden();
  });
});
