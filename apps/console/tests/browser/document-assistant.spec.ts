import { expect, test } from '@playwright/test';

const entry = 'Crea un assistente dai tuoi documenti';

async function login(page: import('@playwright/test').Page, key: string) {
  await page.goto('/login');
  await page.locator('#apiKey').fill(key);
  await page.getByRole('button', { name: 'Accedi' }).click();
}

test('creates a document assistant and opens the cited source', async ({ page, context }) => {
  await login(page, 'admin-key');
  await page.getByRole('link', { name: entry }).click();
  await page.getByLabel('Nome').fill('Manuali prodotto');
  await page.getByRole('button', { name: 'Crea knowledge base' }).click();
  await expect(page).toHaveURL(/\/knowledge-bases\/[^/?]+\?setup=documents$/);
  const knowledgeBase = new URL(page.url()).pathname.split('/').at(-1);
  await expect(page.getByRole('link', { name: 'Configura assistente' })).toHaveCount(0);

  await page.getByLabel('File', { exact: true }).setInputFiles({
    name: 'manuale.txt', mimeType: 'text/plain', buffer: Buffer.from('Premi Reset per cinque secondi.'),
  });
  await page.getByRole('button', { name: 'Carica e accoda' }).click();
  await expect(page.getByRole('button', { name: 'Indicizza documenti' })).toBeVisible();
  await expect(page.getByRole('link', { name: 'Configura assistente' })).toHaveCount(0);
  await page.getByRole('button', { name: 'Indicizza documenti' }).click();
  await expect(page.getByRole('status')).toContainText('Indicizzazione in corso');
  await page.getByRole('link', { name: 'Configura assistente' }).click();

  await expect(page.getByRole('heading', { name: 'Configura assistente' })).toBeVisible();
  await page.getByLabel('Nome').fill('Assistente manuali');
  await page.getByLabel('Modello').selectOption('test-model');
  await page.getByRole('button', { name: 'Crea assistente' }).click();
  await expect(page.getByLabel('Assistente', { exact: true }).locator('option:checked')).toHaveText(/Assistente manuali/);
  await page.getByRole('button', { name: 'Apri playground' }).click();

  await page.locator('#playground-input').fill('Come si ripristinano le impostazioni?');
  await page.getByRole('button', { name: 'Invia' }).click();
  const source = page.getByRole('link', { name: /Fonte/ }).last();
  await expect(source).toHaveAttribute('href', new RegExp(`/knowledge-bases/${knowledgeBase}/documents/`));
  const [sourcePage] = await Promise.all([context.waitForEvent('page'), source.click()]);
  await expect(sourcePage.getByRole('heading', { name: 'manuale.txt' })).toBeVisible();
  await expect(sourcePage.getByText('Premi Reset per cinque secondi.')).toBeVisible();
  await sourcePage.close();

  await page.reload();
  await expect(page.getByRole('link', { name: /Fonte/ })).toHaveAttribute('href', new RegExp(`/knowledge-bases/${knowledgeBase}/documents/`));
  await page.getByRole('link', { name: 'Cronologia' }).click();
  await expect(page).toHaveURL(/\/conversations\/[^/?]+$/);
  await expect(page.getByRole('link', { name: /Fonte/ })).toHaveAttribute('href', new RegExp(`/knowledge-bases/${knowledgeBase}/documents/`));
  const conversation = new URL(page.url()).pathname;
  await page.getByRole('link', { name: 'Tutte le conversazioni' }).click();
  await expect(page.getByRole('heading', { name: 'Conversazioni' })).toBeVisible();
  const recordedConversation = page.getByRole('link', { name: /Assistente manuali/ });
  await expect(recordedConversation).toHaveAttribute('href', conversation);
  await recordedConversation.click();
  await expect(page.getByRole('link', { name: /Fonte/ })).toBeVisible();
});

test('requires write scopes and rebuilds an incompatible index', async ({ page, context }) => {
  await login(page, 'reader-key');
  await expect(page.getByRole('link', { name: entry })).toHaveCount(0);
  await expect(page.goto('/knowledge-bases?setup=documents').then((response) => response?.status())).resolves.toBe(403);

  await context.clearCookies();
  await login(page, 'admin-key');
  const legacyBase = '00000000-0000-4000-8000-0000000000b2';
  const response = await context.request.post(`/assistants?/create&knowledge_base=${legacyBase}`, {
    form: { name: 'Assistente con indice incompatibile', model: 'test-model' },
  });
  expect(await response.json()).toMatchObject({ type: 'failure', status: 409 });
  await expect(page.goto(`/assistants?knowledge_base=${legacyBase}`).then((response) => response?.status())).resolves.toBe(409);

  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(`/knowledge-bases/${legacyBase}?setup=documents`);
  await expect(page.getByText('L’indice usa un altro modello di embedding.', { exact: false })).toBeVisible();
  await page.getByRole('button', { name: 'Indicizza documenti' }).click();
  await page.getByRole('link', { name: 'Configura assistente' }).click();
  await expect(page.getByRole('heading', { name: 'Configura assistente' })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
});
