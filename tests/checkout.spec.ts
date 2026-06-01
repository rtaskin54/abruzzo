import { test, expect } from '@playwright/test';

// Membership-gated checkout, end to end. Data-independent: creates its own
// user and relies on at least one in-stock product existing in the seed/db.
test.describe('Checkout (üyelik → adres → sipariş)', () => {
  test('kayıt → adres ekle → sepete ekle → ödeme → onay', async ({ page }) => {
    const email = `e2e_${Date.now()}@example.com`;
    const pw = 'Str0ngPass!23';

    // register (auto-login)
    await page.goto('/hesap/kayit/');
    await page.fill('input[name="first_name"]', 'E2E');
    await page.fill('input[name="last_name"]', 'Checkout');
    await page.fill('input[name="email"]', email);
    await page.fill('input[name="password1"]', pw);
    await page.fill('input[name="password2"]', pw);
    await page.click('button[type="submit"]');
    await expect(page).toHaveURL(/\/hesap\/$/);

    // add an address
    await page.goto('/hesap/adres/ekle/');
    await page.fill('input[name="title"]', 'Ev');
    await page.fill('input[name="full_name"]', 'E2E Checkout');
    await page.fill('input[name="phone"]', '5550001122');
    await page.fill('input[name="line1"]', 'Test Caddesi 1');
    await page.fill('input[name="district"]', 'Kadıköy');
    await page.fill('input[name="city"]', 'İstanbul');
    await page.click('button[type="submit"]');
    await expect(page).toHaveURL(/\/hesap\/adreslerim\/$/);

    // pick the first product and add an in-stock variant to the cart
    await page.goto('/');
    const productHref = await page.locator('a[href*="/urun/"]').first().getAttribute('href');
    await page.goto(productHref!);
    const variantInput = page.locator('[name="variant_id"]').first();
    await variantInput.waitFor();
    await page.locator('button:has-text("Sepete Ekle"), button[type="submit"]:has-text("Sepete")').first().click();

    // go to checkout
    await page.goto('/sepet/odeme/');
    await expect(page.locator('h1')).toContainText('Ödeme');
    // address radio is preselected (default); choose havale and submit
    await page.locator('input[name="payment_method"][value="havale"]').check();
    await page.click('button[type="submit"]:has-text("Siparişi Tamamla")');

    // confirmation
    await expect(page).toHaveURL(/\/siparis\/tamam\//);
    await expect(page.locator('h1')).toContainText('Siparişiniz Alındı');
    await expect(page.locator('body')).toContainText('IBAN');
  });

  test('giriş kapısı: ödeme sayfası girişe yönlendirir', async ({ page }) => {
    await page.goto('/sepet/odeme/');
    await expect(page).toHaveURL(/\/hesap\/giris\/\?next=/);
  });
});
