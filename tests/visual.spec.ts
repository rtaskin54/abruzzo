import { test, expect, Page } from '@playwright/test';

/**
 * Visual regression — chromium baselines only.
 *
 * Font rendering is OS/engine-specific, so baselines are committed for chromium
 * and the other projects skip. Targets are data-independent UI (header, footer,
 * the static "Hakkımızda" page) so baselines don't churn as the catalogue is
 * enriched. Animations are disabled by toHaveScreenshot automatically.
 *
 * Update baselines after an intentional UI change:
 *   npm run test:update-snapshots
 *   (= npx playwright test visual.spec.ts --project=chromium --update-snapshots)
 *
 * Note: regenerate baselines on the same OS that runs them. For CI (Linux) use
 * the official mcr.microsoft.com/playwright Docker image so pixels match.
 */
async function ready(page: Page) {
  await page.waitForLoadState('networkidle');
  await page.evaluate(() => document.fonts.ready.then(() => true));
}

test.describe('Görsel regresyon', () => {
  test.skip(({ browserName }) => browserName !== 'chromium', 'Baseline yalnızca chromium');

  test('header görünümü', async ({ page }) => {
    await page.goto('/');
    await ready(page);
    await expect(page.locator('header')).toHaveScreenshot('header.png', {
      maxDiffPixelRatio: 0.02,
    });
  });

  test('footer görünümü', async ({ page }) => {
    await page.goto('/');
    await ready(page);
    await page.locator('footer').scrollIntoViewIfNeeded();
    await expect(page.locator('footer')).toHaveScreenshot('footer.png', {
      maxDiffPixelRatio: 0.02,
    });
  });

  test('Hakkımızda sayfası görünümü', async ({ page }) => {
    await page.goto('/hakkimizda/');
    await ready(page);
    await expect(page).toHaveScreenshot('about.png', {
      fullPage: true,
      maxDiffPixelRatio: 0.02,
    });
  });
});
