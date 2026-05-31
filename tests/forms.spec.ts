import { test, expect } from '@playwright/test';

/**
 * E2E form testleri — iletişim formu, e-bülten aboneliği ve PDP sepete ekleme.
 *
 * Django unit testleri sunucu-taraf iş mantığını (validation kuralları, mesaj
 * metinleri) kapsar. Bu testler gerçek tarayıcıda kapsanamayan kısmı doğrular:
 *   - HTMX gönderim → kısmi şablon swap'i (başarı geri bildirimi),
 *   - HTML5 native validation (required / type=email) gönderimi engelliyor mu,
 *   - Alpine ile sürülen sepete-ekle butonunun seçim durumuna göre davranışı.
 *
 * Not: Formlardaki inputlar `required` + `type="email"` olduğundan, boş/geçersiz
 * veriyle "gönder"e basıldığında tarayıcı POST'u hiç başlatmaz; bu yüzden burada
 * sunucu hata metni (ör. "girin") DEĞİL, native geçersizlik durumu doğrulanır.
 */

// #contact-form ve #newsletter aynı sayfada iki ayrı "E-posta adresiniz" alanı
// içerdiğinden, seçiciler daima ilgili form köküne scope edilir.

test.describe('İletişim formu', () => {
  test('geçerli form gönderilince başarı mesajı (HTMX swap) görünür', async ({ page }) => {
    await page.goto('/iletisim/');
    const form = page.locator('#contact-form');
    await form.locator('[name="name"]').fill('Test Kullanıcı');
    await form.locator('[name="email"]').fill('test@ornek.com');
    await form.locator('[name="message"]').fill('Bu bir test mesajıdır.');
    await form.getByRole('button', { name: 'Gönder' }).click();

    // hx-swap="outerHTML" → #contact-form başarı durumuyla değişir
    await expect(page.locator('#contact-form')).toContainText('Mesajınız alındı');
  });

  test('boş form gönderilemez (native validation engeller)', async ({ page }) => {
    await page.goto('/iletisim/');
    const form = page.locator('#contact-form');
    await form.getByRole('button', { name: 'Gönder' }).click();

    // Tarayıcı required alanları boş olduğu için gönderimi durdurur:
    // başarı durumu render edilmez, form yerinde kalır.
    const nameValid = await form
      .locator('[name="name"]')
      .evaluate((el) => (el as HTMLInputElement).validity.valid);
    expect(nameValid).toBe(false);
    await expect(form).toContainText('Gönder');
    await expect(form).not.toContainText('Mesajınız alındı');
  });
});

test.describe('E-bülten formu', () => {
  test('geçerli e-posta ile abone olunur (HTMX swap)', async ({ page }) => {
    await page.goto('/');
    const nl = page.locator('#newsletter').first();
    await nl.locator('[name="email"]').fill('bulten-test@ornek.com');
    await nl.getByRole('button', { name: 'Kayıt' }).click();

    await expect(page.locator('#newsletter').first()).toContainText('Teşekkürler');
  });

  test('geçersiz e-posta gönderilemez (native validation engeller)', async ({ page }) => {
    await page.goto('/');
    const nl = page.locator('#newsletter').first();
    await nl.locator('[name="email"]').fill('gecersiz-eposta');
    await nl.getByRole('button', { name: 'Kayıt' }).click();

    const emailValid = await nl
      .locator('[name="email"]')
      .evaluate((el) => (el as HTMLInputElement).validity.valid);
    expect(emailValid).toBe(false);
    await expect(nl).not.toContainText('Teşekkürler');
  });
});

test.describe('PDP sepete ekleme', () => {
  test('seçim yapılınca ürün sepete eklenir, sepet rozeti güncellenir', async ({ page }) => {
    await page.goto('/urunler/');
    await page.locator('article.product-card a[href*="/urun/"]').first().click();
    await page.waitForURL('**/urun/**');

    // Alpine PDP bileşeni init olana dek bekle (x-if şablonları render edilmiş olur)
    await page.waitForFunction(() => {
      const el = document.querySelector('[x-data^="pdp"]');
      return !!(el && (el as any)._x_dataStack);
    });

    const addBtn = page.locator('form[hx-post*="/sepet/ekle"] button[type="submit"]');
    await expect(addBtn).toBeVisible();

    // Seçim gerektiren (çok varyantlı) üründe buton başlangıçta pasiftir
    const initialLabel = (await addBtn.textContent())?.trim();
    if (initialLabel !== 'Sepete Ekle') {
      await expect(addBtn).toBeDisabled();
    }

    // Renk seçenekleri varsa ilkini seç
    const colors = page.locator('button[style*="background"]');
    if (await colors.count()) await colors.first().click();
    // Stokta beden varsa ilk uygun olanı seç (tükenmişler disabled)
    const sizes = page.locator('button[class*="min-w-"]:not([disabled])');
    if (await sizes.count()) await sizes.first().click();

    // Artık eklenebilir: buton aktif ve etiketi "Sepete Ekle"
    await expect(addBtn).toHaveText('Sepete Ekle');
    await expect(addBtn).toBeEnabled();
    await addBtn.click();

    // OOB swap header sepet rozetini günceller
    await expect(page.locator('#cart-count')).toHaveText('1');
  });
});
