import { error, isHttpError } from '@sveltejs/kit';
import { clientFor, gatewayMessage, gatewayStatus } from '$lib/server/gateway';

export const load = async ({ params, locals, url }) => {
  const client = clientFor(locals.session!.apiKey);
  const selectedChunk = url.searchParams.get('chunk') || undefined;
  const offset = selectedChunk ? 0 : Number(url.searchParams.get('offset') || '0');
  const pageSize = 25;
  if (!Number.isSafeInteger(offset) || offset < 0 || offset > 2147483647) {
    throw error(400, 'Pagina non valida.');
  }
  try {
    const [document, chunks] = await Promise.all([
      client.documents.get(params.documentId),
      client.documents.chunks(params.documentId, { chunkId: selectedChunk, offset, limit: selectedChunk ? 1 : pageSize + 1 }),
    ]);
    if (document.knowledge_base_id !== params.id) {
      throw error(404, 'Documento non trovato in questa knowledge base.');
    }
    return {
      document,
      chunks: chunks.slice(0, pageSize),
      selectedChunk,
      previous: offset > 0 ? Math.max(0, offset - pageSize) : null,
      next: chunks.length > pageSize ? offset + pageSize : null,
      knowledgeBaseID: params.id,
    };
  } catch (cause) {
    if (isHttpError(cause)) throw cause;
    throw error(gatewayStatus(cause) ?? 502, gatewayMessage(cause));
  }
};
