<script lang="ts">
  import type { Citation } from '@universal-ai-kit/sdk';

  let { citations }: { citations?: Citation[] } = $props();
</script>

{#if citations?.length}
  <ul class="citations" aria-label="Citazioni">
    {#each citations as citation (citation.citation_id)}
      <li>
        <a
          href={`/knowledge-bases/${citation.knowledge_base_id}/documents/${citation.document_id}?chunk=${citation.chunk_id}`}
          target="_blank"
          rel="noopener noreferrer"
        >
          Fonte {citation.document_id.slice(0, 8)}{citation.page ? `, p. ${citation.page}` : ''}
        </a>
      </li>
    {/each}
  </ul>
{/if}
