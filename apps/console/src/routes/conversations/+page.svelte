<script lang="ts">
  let { data } = $props();
  let canReadMessages = $derived(data.principal.scopes.includes('messages:read'));
</script>

<svelte:head><title>Conversazioni · Universal AI Kit</title></svelte:head>

<header class="page-head">
  <h1>Conversazioni</h1>
  {#if data.principal.scopes.includes('conversations:write') && data.principal.scopes.includes('messages:write')}
    <a class="button" href="/playground">Nuova conversazione</a>
  {/if}
</header>

{#if data.conversations.length === 0}
  <p class="empty">Nessuna conversazione in questa pagina.</p>
{:else}
  <ul class="list">
    {#each data.conversations as conversation (conversation.id)}
      <li>
        {#snippet summary()}
          <strong>{conversation.assistant_name}</strong>
          <span class="muted small">
            <time datetime={conversation.created_at}>{new Date(conversation.created_at).toLocaleString('it-IT')}</time>
            · <code>{conversation.id.slice(0, 8)}</code>
          </span>
        {/snippet}
        {#if canReadMessages}
          <a href={`/conversations/${conversation.id}`}>{@render summary()}</a>
        {:else}
          {@render summary()}
        {/if}
      </li>
    {/each}
  </ul>
{/if}

{#if data.before || data.next}
  <nav class="head-actions" aria-label="Pagine delle conversazioni">
    {#if data.before}<a class="button secondary" href="/conversations">Conversazioni più recenti</a>{/if}
    {#if data.next}<a class="button secondary" href={`/conversations?${new URLSearchParams({ before: data.next })}`}>Conversazioni precedenti</a>{/if}
  </nav>
{/if}
