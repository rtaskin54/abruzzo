import { test, expect } from '@playwright/test';
import { addFirstProductToCart } from './helpers';

/**
 * Item removal (htmx POST /sepet/sil/).
 * The "Kaldır" button removes the line; #cart-contents swaps to the empty
 * state and the OOB #cart-count badge hides.
 */
test.describe('Sepetten ürün çıkarma (/sepet/sil/)', () => {
  test('Kaldır butonu ürünü siler ve boş durum görünür', async ({ page }) => {
    await addFirstProductToCart(page);
    const drawer = page.locator('aside.panel');

    // Ürün ve özet alanı başta var
    await expect(drawer.getByText('Ara Toplam')).toBeVisible();

    await drawer.getByRole('button', { name: 'Kaldır' }).click();

    // Boş duruma düşer
    await expect(drawer.getByText('Sepetiniz boş')).toBeVisible();
    await expect(drawer.getByText('Ara Toplam')).toBeHidden();
    await expect(page.locator('#cart-count')).toBeHidden();
  });
});
