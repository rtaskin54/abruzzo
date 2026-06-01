import { test, expect } from '@playwright/test';

test.describe('Hesap (kayıt / giriş / kapı)', () => {
  test('kayıt → otomatik giriş → Hesabım → çıkış', async ({ page }) => {
    const email = `e2e_${Date.now()}@example.com`;
    const pw = 'Str0ngPass!23';

    await page.goto('/hesap/kayit/');
    await page.fill('input[name="first_name"]', 'E2E');
    await page.fill('input[name="last_name"]', 'Test');
    await page.fill('input[name="email"]', email);
    await page.fill('input[name="password1"]', pw);
    await page.fill('input[name="password2"]', pw);
    await page.click('button[type="submit"]');

    // auto-login redirects to /hesap/
    await expect(page).toHaveURL(/\/hesap\/$/);
    await expect(page.locator('body')).toContainText('E2E');

    // logout (POST form on the dashboard — scope to <main> so we don't match
    // the hidden mobile-menu logout form, which also posts to /hesap/cikis/)
    await page.click('main form[action="/hesap/cikis/"] button[type="submit"]');
    await expect(page).toHaveURL(/\/$/);
  });

  test('giriş kapısı: korumalı sayfa girişe yönlendirir', async ({ page }) => {
    await page.goto('/hesap/');
    await expect(page).toHaveURL(/\/hesap\/giris\/\?next=/);
  });

  test('giriş yanlış şifrede başarısız', async ({ page }) => {
    await page.goto('/hesap/giris/');
    await page.fill('input[name="username"]', 'yok@example.com');
    await page.fill('input[name="password"]', 'yanlis123');
    await page.click('button[type="submit"]');
    await expect(page).toHaveURL(/\/hesap\/giris\//);
  });
});
