import { expect, test } from '@playwright/test';

async function login(page: import('@playwright/test').Page, key: string) {
  await page.goto('/login');
  await page.locator('#apiKey').fill(key);
  await page.getByRole('button', { name: 'Accedi' }).click();
}

test('admin configures a provider and makes its model available in the assistant catalog', async ({ page }) => {
  await login(page, 'admin-key');
  await page.goto('/provider');
  await expect(page.getByRole('row', { name: /default/ })).toBeVisible();
  await page.getByLabel('Identificativo', { exact: true }).fill('support');
  await page.getByLabel('Nome', { exact: true }).fill('Supporto');
  await page.getByLabel('Base URL').fill('http://provider.local/v1');
  await page.getByLabel(/Max output tokens/).fill('2048');
  await page.getByLabel('Identificativo modello').fill('new-model');
  await page.getByRole('button', { name: 'Aggiungi modello' }).click();
  await expect(page.getByText('new-model', { exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'Crea provider' }).click();

  await expect(page.getByRole('heading', { name: 'support', exact: true })).toBeVisible();
  await page.getByLabel('Chiave API').fill('test-provider-secret');
  await page.getByRole('button', { name: 'Salva chiave' }).click();
  await expect(page.getByText('Chiave configurata', { exact: true })).toBeVisible();
  expect(await page.content()).not.toContain('test-provider-secret');
  await page.getByRole('button', { name: 'Scopri modelli dal provider' }).click();
  await expect(page.getByText('extra-model', { exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'Aggiungi extra-model' }).click();
  await expect(page.getByRole('button', { name: 'Rimuovi extra-model' })).toBeVisible();

  await page.getByLabel('Base URL').fill('http://provider.local/v2');
  await page.getByRole('button', { name: 'Salva provider' }).click();
  await expect(page.getByText('Configurazione provider salvata.')).toBeVisible();
  await expect(page.getByLabel('Base URL')).toHaveValue('http://provider.local/v2');

  await page.goto('/assistants');
  await expect(page.getByLabel('Modello').locator('option[value="support/extra-model"]')).toHaveCount(1);
});

test('readers cannot manage providers', async ({ page, context }) => {
  await login(page, 'reader-key');
  await page.goto('/provider');
  await expect(page.getByRole('alert')).toContainText('Serve il ruolo admin');
  await expect(page.getByRole('button', { name: 'Crea provider' })).toHaveCount(0);
  const response = await context.request.post('/providers?/create', { form: { id: 'forbidden' } });
  expect(await response.json()).toMatchObject({ type: 'failure', status: 403 });
});
