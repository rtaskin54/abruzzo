import { test, expect, type Page } from '@playwright/test';

/**
 * Temel satın alma akışı (#42): ana sayfa → kategori → ürün detayı → sepete ekle →
 * giriş → Havale ile ödeme → sipariş onayı.
 *
 * Veri: webServer'ın tohumladığı demo kataloğu (seed_if_empty). Alıcı her koşuda
 * giriş sayfasından "Üye ol" ile yeni bir e-postayla kaydolur ve adresini ödeme
 * adımında ekler; bu yüzden spec önceden var olan bir kullanıcıya ya da belirli bir
 * ürüne bağlı değildir. Görseller R2'de olduğundan yerelde yüklenmez; onlara bakılmaz.
 */

const password = 'E2e-Sifre-2026!';

function uniqueEmail(projectName: string) {
  return `e2e-${projectName}-${Date.now()}-${Math.floor(Math.random() * 1e6)}@example.com`;
}

async function chooseFirstAvailableSize(page: Page) {
  // Bedensiz Ürün'de beden bölümü yoktur; bedenli üründe stokta olan ilk beden seçilir.
  const sizes = page.locator('input[name="variant_id"][type="radio"]:not([disabled])');
  if (await sizes.count()) {
    // Radyo sr-only; görünür kutu onu saran <label>'dır.
    await sizes.first().locator('xpath=..').click();
  }
}

test('Alıcı ana sayfadan Havale ile sipariş verir', async ({ page }, testInfo) => {
  // Ana sayfa
  await page.goto('/');
  await expect(page).toHaveTitle(/Abruzzo/);

  // Kategori (şerit masaüstünde ve mobilde görünür; "Yeni" dışındaki ilk kategori)
  const strip = page.getByRole('navigation', { name: 'Kategoriler' });
  const category = strip.getByRole('link').filter({ hasNotText: 'Yeni' }).first();
  // textContent, not innerText: the strip upper-cases labels with CSS.
  const categoryName = ((await category.textContent()) ?? '').trim();
  await category.click();
  await expect(page.getByRole('heading', { level: 1 })).toHaveText(categoryName);

  // Ürün detayı
  const firstCard = page.locator('main article').first();
  const productTitle = ((await firstCard.getByRole('heading', { level: 3 }).textContent()) ?? '').trim();
  await firstCard.getByRole('link').first().click();
  await expect(page.getByRole('heading', { level: 1 })).toHaveText(productTitle);

  // Sepete ekle (HTMX: bildirim + başlıktaki sayaç)
  await chooseFirstAvailableSize(page);
  await page.getByRole('button', { name: 'Sepete ekle' }).click();
  await expect(page.locator('#toast')).toContainText('Sepete eklendi');
  await expect(page.locator('#cart-count')).toHaveText('1');

  // Sepet → ödeme: misafir giriş sayfasına yönlenir
  await page.goto('/sepet/');
  await expect(page.getByRole('main')).toContainText(productTitle);
  await page.getByRole('link', { name: 'Ödemeye geç' }).click();
  await expect(page.getByRole('heading', { name: 'Giriş yap' })).toBeVisible();

  // Giriş sayfasından üye olunur; next ile ödemeye dönülür
  await page.getByRole('main').getByRole('link', { name: 'Üye ol' }).click();
  await page.getByLabel('Ad', { exact: true }).fill('Deneme');
  await page.getByLabel('Soyad').fill('Alıcı');
  await page.getByLabel('E-posta').fill(uniqueEmail(testInfo.project.name));
  await page.getByLabel('Şifre', { exact: true }).fill(password);
  await page.getByLabel('Şifre (tekrar)').fill(password);
  await page.getByRole('main').getByRole('button', { name: 'Üye ol' }).click();

  // Adresi olmayan Alıcı ödeme öncesi adres ekler
  await page.getByLabel('Adres başlığı').fill('Ev');
  await page.getByLabel('Ad Soyad').fill('Deneme Alıcı');
  await page.getByLabel('Telefon').fill('05551234567');
  await page.getByLabel('Adres', { exact: true }).fill('Örnek Mah. Deneme Sok. No: 1');
  await page.getByLabel('İlçe').fill('Kadıköy');
  await page.getByLabel('İl', { exact: true }).fill('İstanbul');
  await page.getByRole('button', { name: 'Kaydet' }).click();

  // Ödeme: Havale görünen etiketiyle seçilir (seçenek sırasına bağlı değil)
  await expect(page.getByRole('heading', { name: 'Ödeme' })).toBeVisible();
  await page.getByRole('radio', { name: /^Havale \/ EFT/ }).check();
  await page.getByRole('button', { name: 'Siparişi onayla' }).click();

  // Sipariş onayı
  await expect(page).toHaveURL(/\/siparis\/tamam\//);
  await expect(page.getByRole('heading', { name: 'Siparişiniz alındı' })).toBeVisible();
  const main = page.getByRole('main');
  await expect(main).toContainText('Havale / EFT');
  await expect(main).toContainText(productTitle);
  await expect(main).toContainText('IBAN');
  await expect(page.locator('#cart-count')).toBeHidden();
});
