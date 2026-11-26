import { error, fail, redirect } from '@sveltejs/kit';
import type { AssistantInput } from '@universal-ai-kit/sdk';
import { canSetUpDocumentAssistant, documentPrompt, documentSetup } from '$lib/document-assistant';
import { deploymentEmbedding, documentIndex, embeddingMatches, hasIndexedDocuments } from '$lib/server/document-index';
import { clientFor, gatewayMessage, gatewayStatus } from '$lib/server/gateway';

const directivePattern = /^[a-z][a-z0-9_.-]{0,99}$/;

function directivesFrom(value: FormDataEntryValue | null): string[] | null {
  const names = String(value ?? '')
    .split(/[,\s]+/)
    .map((name) => name.trim())
    .filter(Boolean);
  if (names.length > 64) return null;
  if (names.some((name) => !directivePattern.test(name))) return null;
  return [...new Set(names)];
}

async function indexedKnowledgeBase(client: ReturnType<typeof clientFor>, id: string) {
  const [knowledgeBase, versions, documents] = await Promise.all([
    client.knowledgeBases.get(id),
    client.knowledgeBases.versions(id),
    client.documents.list(id),
  ]);
  const index = documentIndex(versions);
  return embeddingMatches(index?.embedding, deploymentEmbedding()) && hasIndexedDocuments(index, documents)
    ? knowledgeBase : null;
}

export const load = async ({ locals, url }) => {
  const client = clientFor(locals.session!.apiKey);
  const knowledgeBaseId = url.searchParams.get('knowledge_base');
  let knowledgeBase = null;
  if (knowledgeBaseId) {
    if (!canSetUpDocumentAssistant(locals.session!.principal)) {
      error(403, 'Permessi insufficienti per configurare un assistente con documenti.');
    }
    try {
      knowledgeBase = await indexedKnowledgeBase(client, knowledgeBaseId);
    } catch (cause) {
      error(gatewayStatus(cause) ?? 502, gatewayMessage(cause));
    }
    if (!knowledgeBase) error(409, 'Indicizza i documenti prima di configurare l’assistente.');
  }
  try {
    const [assistants, models] = await Promise.all([
      knowledgeBase ? [] : client.assistants.list(),
      client.models.list(),
    ]);
    return { assistants, models, knowledgeBase, principal: locals.session!.principal, error: null };
  } catch (error) {
    return {
      assistants: [],
      models: [],
      knowledgeBase,
      principal: locals.session!.principal,
      error: gatewayMessage(error),
    };
  }
};

export const actions = {
  create: async ({ request, locals, url }) => {
    const knowledgeBaseId = url.searchParams.get('knowledge_base');
    if (knowledgeBaseId && !canSetUpDocumentAssistant(locals.session!.principal)) {
      error(403, 'Permessi insufficienti per configurare un assistente con documenti.');
    }
    const data = await request.formData();
    const values = {
      name: String(data.get('name') ?? '').trim(),
      model: String(data.get('model') ?? '').trim(),
      system_prompt: String(data.get('system_prompt') ?? (knowledgeBaseId ? documentPrompt : '')),
      directives: String(data.get('directives') ?? ''),
    };
    const directives = knowledgeBaseId ? ['builtin.rag'] : directivesFrom(data.get('directives'));
    if (!values.name || values.name.length > 200 || !values.model || directives === null) {
      return fail(422, { error: 'Nome, modello o direttive non validi.', values });
    }
    const input: AssistantInput = {
      name: values.name,
      model: values.model,
      system_prompt: values.system_prompt,
      directives,
    };
    const client = clientFor(locals.session!.apiKey);
    try {
      if (knowledgeBaseId) {
        if (!(await indexedKnowledgeBase(client, knowledgeBaseId))) {
          return fail(409, { error: 'Indicizza i documenti prima di configurare l’assistente.', values });
        }
        input.knowledge_base_ids = [knowledgeBaseId];
      }
      const assistant = await client.assistants.create(input);
      if (knowledgeBaseId) {
        redirect(303, `/playground?assistant=${assistant.id}&${documentSetup}`);
      }
      throw redirect(303, `/assistants/${assistant.id}`);
    } catch (error) {
      if (isRedirect(error)) throw error;
      return fail(statusOf(error), { error: gatewayMessage(error), values });
    }
  },
};

function statusOf(error: unknown): number {
  const status = error && typeof error === 'object' && 'status' in error
    ? Number(error.status)
    : 0;
  return status >= 400 && status < 600 ? status : 400;
}

function isRedirect(error: unknown): boolean {
  return Boolean(
    error &&
      typeof error === 'object' &&
      'status' in error &&
      'location' in error,
  );
}
