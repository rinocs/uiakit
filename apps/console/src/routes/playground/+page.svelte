<script lang="ts">
  import { documentSetup } from '$lib/document-assistant';
  import PlaygroundChat from './PlaygroundChat.svelte';

  let { data, form } = $props();
</script>

<svelte:head>
  <title>Playground · Universal AI Kit</title>
</svelte:head>

<header class="page-head">
  <div>
    <h1>Playground</h1>
    {#if data.setup}
      <p class="page-context">Passaggio 3 di 3 · Prova l’assistente</p>
    {/if}
    {#if data.conversationId}
      <p class="muted small">Conversazione <code>{data.conversationId}</code></p>
    {/if}
  </div>
  <div class="head-actions">
    {#if data.principal.scopes.includes('conversations:read')}
      <a class="button secondary" href="/conversations">Conversazioni</a>
    {/if}
    {#if data.conversationId}
      <a class="button secondary" href={`/conversations/${data.conversationId}`}>Cronologia</a>
      <a class="button secondary" href={`/runs?conversation=${data.conversationId}`}>Run</a>
    {/if}
  </div>
</header>

{#if form?.error}
  <p class="error" role="alert">{form.error}</p>
{/if}
{#if data.conversationError}
  <p class="error" role="alert">{data.conversationError}</p>
{/if}

{#if !data.conversationId}
  <section class="panel">
    <h2>Nuova conversazione</h2>
    {#if data.assistants.length === 0}
      <p class="empty">Nessun assistente disponibile.</p>
    {:else}
      <form method="POST" action={data.setup ? `?/create&${documentSetup}` : '?/create'}>
        <label for="assistant_id">Assistente</label>
        <select id="assistant_id" name="assistant_id" required>
          {#each data.assistants as assistant (assistant.id)}
            <option value={assistant.id} selected={assistant.id === data.selectedAssistantId}>{assistant.name} · {assistant.model}</option>
          {/each}
        </select>
        <button type="submit">Apri playground</button>
      </form>
    {/if}
  </section>
{:else}
  {#if data.setup && data.messages.length === 0}
    <p class="notice">Fai una domanda a cui risponde uno dei documenti caricati. Apri la fonte sotto la risposta per leggere il passaggio citato.</p>
  {/if}
  {#key data.conversationId}
    <PlaygroundChat conversationId={data.conversationId} initialMessages={data.messages} />
  {/key}
{/if}
