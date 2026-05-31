import { test, expect, Page } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';

/**
 * Accessibility audit with axe-core (WCAG 2.0/2.1 A + AA).
 * chromium-only: the accessibility tree + colour-contrast computation are what
 * matter, and running one engine keeps it fast and deterministic.
 *
 * Each test logs a concise summary of any violations and asserts there are
 * none. Tune the asserted ruleset / disabled rules once we triage real issues.
 */
const WCAG = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'];

async function audit(page: Page, label: string) {
  const { violations } = await new AxeBuilder({ page }).withTags(WCAG).analyze();
  const summary = violations.map((v) => ({
    id: v.id,
    impact: v.impact,
    nodes: v.nodes.length,
    help: v.help,
    sample: v.nodes[0]?.target?.join(' '),
  }));
  console.log(`\n[a11y:${label}] ${violations.length} ihlal`);
  if (summary.length) console.log(JSON.stringify(summary, null, 2));
  return { violations, summary };
}

test.describe('Erişilebilirlik (axe-core, WCAG 2 A/AA)', () => {
  test.skip(({ browserName }) => browserName !== 'chromium', 'a11y yalnızca chromium');

  test('anasayfa', async ({ page }) => {
    await page.goto('/');
    await page.waitForLoadState('networkidle');
    const { violations, summary } = await audit(page, 'home');
    expect(violations.length, JSON.stringify(summary, null, 2)).toBe(0);
  });

  test('ürün listesi (PLP)', async ({ page }) => {
    await page.goto('/urunler/');
    await page.waitForLoadState('networkidle');
    const { violations, summary } = await audit(page, 'plp');
    expect(violations.length, JSON.stringify(summary, null, 2)).toBe(0);
  });

  test('ürün detay (PDP)', async ({ page }) => {
    await page.goto('/urunler/');
    await page.locator('article.product-card a[href*="/urun/"]').first().click();
    await page.waitForURL('**/urun/**');
    await page.waitForFunction(() => !!(window as any).Alpine);
    await page.waitForLoadState('networkidle');
    const { violations, summary } = await audit(page, 'pdp');
    expect(violations.length, JSON.stringify(summary, null, 2)).toBe(0);
  });

  test('sepet (boş)', async ({ page }) => {
    await page.goto('/sepet/');
    await page.waitForLoadState('networkidle');
    const { violations, summary } = await audit(page, 'cart');
    expect(violations.length, JSON.stringify(summary, null, 2)).toBe(0);
  });

  test('Hakkımızda', async ({ page }) => {
    await page.goto('/hakkimizda/');
    await page.waitForLoadState('networkidle');
    const { violations, summary } = await audit(page, 'about');
    expect(violations.length, JSON.stringify(summary, null, 2)).toBe(0);
  });
});
