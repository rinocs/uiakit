import { env } from '$env/dynamic/private';
import type { Document, KnowledgeBaseEmbedding, KnowledgeBaseVersion } from '@universal-ai-kit/sdk';

export function deploymentEmbedding(): KnowledgeBaseEmbedding | null {
  const provider = env.EMBEDDING_PROVIDER ?? 'ollama';
  const model = env.EMBEDDING_MODEL ?? 'nomic-embed-text';
  const version = env.EMBEDDING_VERSION ?? model;
  const dimension = Number(env.EMBEDDING_DIMENSION ?? '768');
  if ((provider !== 'ollama' && provider !== 'openai-compatible') || !model.trim() || !version.trim()
    || !Number.isInteger(dimension) || dimension < 1 || dimension > 8192) return null;
  return { provider, model, version, dimension };
}

export function documentIndex(versions: KnowledgeBaseVersion[]) {
  const active = versions.find((version) => version.state === 'active');
  return active?.embedding && active.collection_name && active.chunk_count > 0 ? active : null;
}

export function embeddingMatches(first: KnowledgeBaseEmbedding | undefined, second: KnowledgeBaseEmbedding | null): boolean {
  return Boolean(first && second && first.provider === second.provider && first.model === second.model
    && first.version === second.version && first.dimension === second.dimension);
}

export function hasIndexedDocuments(
  index: Pick<KnowledgeBaseVersion, 'ready_at'> | null,
  documents: Pick<Document, 'ingestion_state' | 'created_at'>[],
): boolean {
  if (!index?.ready_at) return false;
  const readyAt = Date.parse(index.ready_at);
  // A later upload can be parsed while the active collection still only describes older files.
  return documents.some((document) => document.ingestion_state === 'completed' && Date.parse(document.created_at) <= readyAt);
}
