import AxeBuilder from '@axe-core/playwright';
import { expect, test } from '@playwright/test';

async function seriousViolations(page: import('@playwright/test').Page) {
  const results = await new AxeBuilder({ page }).analyze();
  return results.violations.filter((violation) =>
    ['serious', 'critical'].includes(violation.impact ?? ''),
  );
}

async function login(page: import('@playwright/test').Page) {
  await page.goto('/login');
  await page.locator('#apiKey').fill('admin-key');
  await page.getByRole('button', { name: 'Accedi' }).click();
}

test('console pages have no serious accessibility violations and hardened browser headers', async ({ page }) => {
  const pageErrors: string[] = [];
  page.on('pageerror', (error) => pageErrors.push(error.message));

  const loginResponse = await page.goto('/login');
  expect(loginResponse?.headers()['x-frame-options']).toBe('DENY');
  expect(loginResponse?.headers()['x-content-type-options']).toBe('nosniff');
  const csp = loginResponse?.headers()['content-security-policy'] ?? '';
  expect(csp).toMatch(/script-src 'self' 'sha256-/);
  expect(csp).not.toMatch(/script-src 'self' 'unsafe-inline'/);

  expect(await seriousViolations(page)).toEqual([]);
  await login(page);
  await expect(page.getByRole('heading', { name: 'Dashboard' })).toBeVisible();
  expect(await seriousViolations(page)).toEqual([]);

  await page.getByRole('link', { name: 'Conversazioni', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Conversazioni', level: 1 })).toBeVisible();
  expect(await seriousViolations(page)).toEqual([]);

  await page.getByRole('link', { name: 'Assistenti', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Assistenti' })).toBeVisible();
  expect(await seriousViolations(page)).toEqual([]);

  await page.getByRole('link', { name: 'Credenziali', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Credenziali', exact: true, level: 1 })).toBeVisible();
  expect(await seriousViolations(page)).toEqual([]);

  await page.getByRole('link', { name: 'Registro audit', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Audit', level: 1 })).toBeVisible();
  expect(await seriousViolations(page)).toEqual([]);

  await page.getByRole('link', { name: 'Provider', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Provider', exact: true, level: 1 })).toBeVisible();
  expect(await seriousViolations(page)).toEqual([]);

  const exposed = await page.evaluate(() => ({
    html: document.documentElement.outerHTML,
    local: JSON.stringify(localStorage),
    session: JSON.stringify(sessionStorage),
    cookies: document.cookie,
  }));
  expect(JSON.stringify(exposed)).not.toContain('admin-key');
  expect(pageErrors).toEqual([]);
});

test('native login works without an injected Origin header', async ({ browser }, testInfo) => {
  // A new context deliberately omits the shared extraHTTPHeaders. The browser
  // must generate Origin itself, as it does for a real console user.
  const context = await browser.newContext({ baseURL: testInfo.project.use.baseURL });
  try {
    const page = await context.newPage();
    const response = await page.goto('/login');
    expect(response?.headers()['referrer-policy']).toBe('same-origin');
    await login(page);
    await expect(page.getByRole('heading', { name: 'Dashboard', exact: true })).toBeVisible();
    for (const origin of ['http://untrusted.example', 'null']) {
      const rejected = await context.request.post('/login', {
        headers: { Origin: origin }, form: { apiKey: 'invalid-csrf-probe' },
      });
      expect(rejected.status()).toBe(403);
      expect(await rejected.text()).toContain('Cross-site POST');
    }
  } finally {
    await context.close();
  }
});

test('mobile navigation remains reachable and closes on selection or Escape', async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 800 });
  await login(page);
  const menu = page.getByRole('button', { name: 'Menu', exact: true });
  const navigation = page.getByRole('navigation', { name: 'Sezioni della console' });
  await expect(menu).toHaveAttribute('aria-expanded', 'false');
  await expect(navigation).toHaveCount(0);

  await menu.focus();
  await page.keyboard.press('Enter');
  await expect(navigation).toBeVisible();
  await navigation.getByRole('link', { name: 'Modelli', exact: true }).focus();
  await page.keyboard.press('Escape');
  await expect(menu).toBeFocused();
  await expect(menu).toHaveAttribute('aria-expanded', 'false');

  await menu.click();
  await navigation.getByRole('link', { name: 'Modelli', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Modelli', level: 1 })).toBeVisible();
  await expect(menu).toHaveAttribute('aria-expanded', 'false');
  await menu.click();
  await expect(navigation.getByRole('link', { name: 'Modelli', exact: true })).toHaveAttribute('aria-current', 'page');
});

test('wide tables and approval details scroll within the mobile viewport', async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 800 });
  await login(page);
  await page.goto('/models');
  const tableRegion = page.getByRole('region', { name: 'Catalogo dei modelli' });
  await expect(tableRegion).toHaveAttribute('tabindex', '0');
  await tableRegion.focus();
  await page.keyboard.press('ArrowRight');
  await expect.poll(() => tableRegion.evaluate((element) => element.scrollLeft)).toBeGreaterThan(0);

  await page.goto('/approvals/00000000-0000-4000-8000-0000000000e1');
  await expect(page.getByRole('heading', { name: 'example.write', level: 1 })).toBeVisible();
  await expect(page.getByRole('region', { name: 'Snapshot della policy' })).toHaveAttribute('tabindex', '0');
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(360);
  expect(await seriousViolations(page)).toEqual([]);
});
