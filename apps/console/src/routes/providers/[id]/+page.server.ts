import { error, fail, redirect } from '@sveltejs/kit';
import type { ProviderModel } from '@universal-ai-kit/sdk';
import { gatewayStatus } from '$lib/server/gateway';
import { canManage, providerMessage, providerProfiles } from '$lib/server/provider-access';
import type { Actions, PageServerLoad } from './$types';

export const load: PageServerLoad = async ({ locals, params, url }) => {
  const canRead = locals.session!.principal.role === 'admin' && locals.session!.principal.scopes.includes('providers:read');
  if (!canRead) return { profile: null, canManage: false, forbidden: true, error: null, saved: false };
  try {
    const profile = await providerProfiles(locals).get(params.id);
    return { profile, canManage: canManage(locals), forbidden: false, error: null, saved: url.searchParams.get('saved') === '1' };
  } catch (e) {
    if (gatewayStatus(e) === 404) error(404, 'Provider non trovato.');
    return { profile: null, canManage: false, forbidden: false, error: providerMessage(e), saved: false };
  }
};

export const actions: Actions = {
  save: async ({ request, locals, params }) => {
    if (!canManage(locals)) return fail(403, { error: 'Permessi insufficienti.' });
    const data = await request.formData();
    const name = String(data.get('name') ?? '').trim();
    const provider = String(data.get('provider') ?? '');
    const baseUrl = String(data.get('base_url') ?? '').trim();
    const maxOutputTokens = Number(data.get('max_output_tokens'));
    let models: ProviderModel[];
    try {
      models = JSON.parse(String(data.get('models') ?? '[]'));
    } catch {
      return fail(422, { error: 'Catalogo dei modelli non valido.' });
    }
    const ifMatch = JSON.stringify(String(data.get('revision') ?? '0'));
    try {
      await providerProfiles(locals).update(params.id, { name, provider, base_url: baseUrl, max_output_tokens: maxOutputTokens, models }, ifMatch);
    } catch (e) {
      return fail(gatewayStatus(e) ?? 502, { error: providerMessage(e) });
    }
    throw redirect(303, `/providers/${params.id}?saved=1`);
  },
  saveSecret: async ({ request, locals, params }) => {
    if (!canManage(locals)) return fail(403, { error: 'Permessi insufficienti.' });
    const data = await request.formData();
    const value = String(data.get('value') ?? '').trim();
    const ref = String(data.get('ref') ?? '').trim();
    try {
      if (value) {
        await providerProfiles(locals).setSecret(params.id, { source: 'stored', value });
      } else if (ref) {
        await providerProfiles(locals).setSecret(params.id, { source: 'env', ref });
      } else {
        return fail(422, { error: 'Inserisci una chiave oppure una variabile d\'ambiente.' });
      }
    } catch (e) {
      return fail(gatewayStatus(e) ?? 502, { error: providerMessage(e) });
    }
    throw redirect(303, `/providers/${params.id}?saved=secret`);
  },
  clearSecret: async ({ request, locals, params }) => {
    if (!canManage(locals)) return fail(403, { error: 'Permessi insufficienti.' });
    try {
      await providerProfiles(locals).clearSecret(params.id);
    } catch (e) {
      return fail(gatewayStatus(e) ?? 502, { error: providerMessage(e) });
    }
    throw redirect(303, `/providers/${params.id}?saved=secret`);
  },
  discover: async ({ locals, params }) => {
    if (!canManage(locals)) return fail(403, { error: 'Permessi insufficienti.' });
    try {
      const { models } = await providerProfiles(locals).discover(params.id);
      return { discovered: models };
    } catch (cause) {
      return fail(gatewayStatus(cause) ?? 502, { error: providerMessage(cause) });
    }
  },
  catalog: async ({ request, locals, params }) => {
    if (!canManage(locals)) return fail(403, { error: 'Permessi insufficienti.' });
    const data = await request.formData();
    const model = String(data.get('model') ?? '').trim();
    const change = data.get('change');
    if (!model || (change !== 'add' && change !== 'remove')) return fail(422, { error: 'Seleziona un modello.' });
    try {
      const providers = providerProfiles(locals);
      const { name, provider, base_url, max_output_tokens, models } = await providers.get(params.id);
      const present = models.some(({ id }) => id === model);
      if (change === 'add' && present) return fail(409, { error: 'Il modello è già nel catalogo.' });
      if (change === 'remove' && (!present || models.length === 1)) {
        return fail(422, { error: 'Il profilo deve conservare almeno un modello.' });
      }
      const updated = change === 'add'
        ? [...models, { id: model, capabilities: [], context_window: null }]
        : models.filter(({ id }) => id !== model);
      const ifMatch = JSON.stringify(String(data.get('revision') ?? '0'));
      await providers.update(params.id, { name, provider, base_url, max_output_tokens, models: updated }, ifMatch);
    } catch (cause) {
      return fail(gatewayStatus(cause) ?? 502, { error: providerMessage(cause) });
    }
    redirect(303, `/providers/${params.id}?saved=1`);
  },
};
