import { test, expect } from '@playwright/test';

/**
 * Mobile filter drawer. Below the lg breakpoint the desktop filter sidebar is
 * hidden and a "Filtrele" button opens an off-canvas drawer (x-show="filters").
 */
test.use({ viewport: { width: 390, height: 844 } });

test.describe('Mobil filtre drawer (/urunler/)', () => {
  test('Filtrele açar, Kapat kapatır', async ({ page }) => {
    await page.goto('/urunler/');
    await page.waitForFunction(() => !!(window as any).Alpine);

    // Filtre drawer paneli tek "div.panel" (sepet aside.panel, menü nav.panel)
    const panel = page.locator('div.panel');

    await expect(panel).toBeHidden(); // başta kapalı

    await page.getByRole('button', { name: 'Filtrele' }).click();
    await expect(panel).toBeVisible();
    await expect(panel.getByText('Beden')).toBeVisible(); // filtre içeriği yüklü
    await expect(panel.getByRole('button', { name: 'Uygula' })).toBeVisible();

    await panel.getByRole('button', { name: 'Kapat' }).click();
    await expect(panel).toBeHidden();
  });
});
