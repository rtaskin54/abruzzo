import { test, expect } from '@playwright/test';
import { addFirstProductToCart } from './helpers';

/**
 * Cart persistence. The cart lives in the Django session (cookie-backed) and is
 * exposed to every template via cart.context_processors.cart. So the header
 * badge and the always-included drawer are server-rendered with the current
 * cart on every full page load — it survives navigation and reloads.
 *
 * Note: the drawer is included before <main>, so cart text (title, "Sepetiniz
 * boş") can appear twice on a page; detail-page assertions are scoped to <main>.
 */
test.describe('Sepet kalıcılığı (session)', () => {
  test('sepet sayfalar arasında korunur', async ({ page }) => {
    const title = await addFirstProductToCart(page);

    // Anasayfaya git — sayaç server-render ile dolu gelir
    await page.goto('/');
    await expect(page.locator('#cart-count')).toHaveText('1');

    // Sepet butonu → drawer ürünle birlikte açılır (htmx yok, server-render)
    await page.getByRole('button', { name: 'Sepet', exact: true }).click();
    const drawer = page.locator('aside.panel');
    await expect(drawer).toBeVisible();
    await expect(drawer.getByText(title, { exact: false }).first()).toBeVisible();
    await expect(drawer.getByText('Ara Toplam')).toBeVisible();

    // Bir başka sayfada da sayaç korunur
    await page.goto('/urunler/');
    await expect(page.locator('#cart-count')).toHaveText('1');
  });

  test('sepet sayfa yenilemesinde korunur', async ({ page }) => {
    const title = await addFirstProductToCart(page);

    // domcontentloaded yeterli: sayaç ilk HTML'de server-render gelir
    // ('load' görsel-ağırlıklı PDP'de yavaş tarayıcılarda zaman aşımına uğrayabilir)
    await page.reload({ waitUntil: 'domcontentloaded' });
    await expect(page.locator('#cart-count')).toHaveText('1');

    await page.getByRole('button', { name: 'Sepet', exact: true }).click();
    await expect(
      page.locator('aside.panel').getByText(title, { exact: false }).first(),
    ).toBeVisible();
  });

  test('sepet /sepet/ detay sayfasında listelenir', async ({ page }) => {
    const title = await addFirstProductToCart(page);

    await page.goto('/sepet/');
    const main = page.locator('main');
    await expect(main.locator('h1')).toHaveText('Sepetim');
    await expect(main.getByText(title, { exact: false }).first()).toBeVisible();
    await expect(main.getByText('Sipariş Özeti')).toBeVisible();
    await expect(main.locator('span.tabular-nums').first()).toHaveText('1');
  });

  test('adet değişikliği session üzerinden /sepet/ sayfasına yansır', async ({ page }) => {
    await addFirstProductToCart(page);
    const drawer = page.locator('aside.panel');

    // Drawer'da +1 → htmx ile session güncellenir
    await drawer.getByRole('button', { name: 'Arttır' }).click();
    await expect(drawer.locator('span.tabular-nums').first()).toHaveText('2');

    // Tam sayfa yüklemesinde adet korunur
    await page.goto('/sepet/');
    await expect(page.locator('main span.tabular-nums').first()).toHaveText('2');
    await expect(page.locator('#cart-count')).toHaveText('2');
  });

  test('temiz oturumda sepet boştur', async ({ page }) => {
    await page.goto('/sepet/');
    await expect(page.locator('main').getByText('Sepetiniz boş')).toBeVisible();
    await expect(page.locator('#cart-count')).toBeHidden();
  });
});
