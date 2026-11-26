import type { ProviderModel, ProviderModelList } from '@universal-ai-kit/sdk';
import { clientFor } from './gateway';

export interface ProviderSettings {
  name: string;
  provider: string;
  base_url: string;
  max_output_tokens: number;
  models: ProviderModel[];
}

interface ProviderProfile extends ProviderSettings {
  id: string;
  revision: number;
  managed: boolean;
  secret_configured: boolean;
}

const profilesPath = '/v1/providers';
const profilePath = `${profilesPath}/{id}`;

export function providerProfiles(locals: App.Locals) {
  const client = clientFor(locals.session!.apiKey);
  return {
    async list() {
      const result = await client.request<{ profiles: ProviderProfile[] }>({ method: 'GET', path: profilesPath });
      return result.profiles;
    },
    get(id: string) {
      return client.request<ProviderProfile>({ method: 'GET', path: profilePath }, { pathParams: { id } });
    },
    create(body: ProviderSettings & { id: string }) {
      return client.request<ProviderProfile>({ method: 'POST', path: profilesPath }, { body });
    },
    update(id: string, body: ProviderSettings, ifMatch: string) {
      return client.request<ProviderProfile>(
        { method: 'PUT', path: profilePath, requiresIfMatch: true }, { pathParams: { id }, body, ifMatch },
      );
    },
    remove(id: string) {
      return client.request<void>({ method: 'DELETE', path: profilePath }, { pathParams: { id } });
    },
    setSecret(id: string, body: { source: 'stored'; value: string } | { source: 'env'; ref: string }) {
      return client.request<unknown>({ method: 'PUT', path: `${profilePath}/secret` }, { pathParams: { id }, body });
    },
    clearSecret(id: string) {
      return client.request<unknown>({ method: 'DELETE', path: `${profilePath}/secret` }, { pathParams: { id } });
    },
    discover(id: string) {
      return client.request<ProviderModelList>({ method: 'POST', path: `${profilePath}/models/discovery` }, { pathParams: { id } });
    },
  };
}

export function canManage(locals: App.Locals): boolean {
  const principal = locals.session!.principal;
  return (
    principal.role === 'admin' &&
    principal.scopes.includes('providers:read') &&
    principal.scopes.includes('providers:write')
  );
}

export const PROVIDER_MESSAGES: Record<string, string> = {
  profile_in_use:
    'Questo provider è usato da almeno un assistente: aggiorna quegli assistenti prima di eliminarlo.',
  not_found: 'Provider non trovato.',
  invalid_profile_id: 'Identificativo provider non valido.',
  too_many_profiles: 'Troppi provider configurati.',
  secret_key_unavailable:
    'Imposta UAI_SECRET_KEY nel gateway per salvare le chiavi dalla console.',
  secret_unreadable: 'La chiave non è leggibile: reinseriscila.',
  secret_value_invalid: 'Valore secret non valido.',
  invalid_configuration: 'Configurazione provider non valida.',
  invalid_provider_url: 'Indirizzo del provider non valido.',
  runtime_unavailable: 'Il runtime o il provider non è raggiungibile.',
  model_in_use:
    'Il modello è usato da almeno un assistente. Aggiorna quegli assistenti prima di rimuoverlo.',
  version_conflict: 'La configurazione è cambiata nel frattempo: ricarica la pagina e riprova.',
};

export function providerMessage(error: unknown): string {
  if (error && typeof error === 'object' && 'code' in error) {
    const message = PROVIDER_MESSAGES[String((error as { code: unknown }).code)];
    if (message) return message;
  }
  return 'Errore imprevisto.';
}
