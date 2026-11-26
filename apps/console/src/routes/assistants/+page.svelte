<script lang="ts">
  import { documentPrompt, documentSetup } from '$lib/document-assistant';

  let { data, form } = $props();
</script>

<svelte:head>
  <title>Assistenti · Universal AI Kit</title>
</svelte:head>

<header class="page-head">
  <div>
    <h1>{data.knowledgeBase ? 'Configura assistente' : 'Assistenti'}</h1>
    {#if data.knowledgeBase}
      <p class="page-context">Passaggio 2 di 3 · Assistente</p>
      <p class="muted">Fonti da <strong>{data.knowledgeBase.name}</strong></p>
    {/if}
  </div>
  {#if data.knowledgeBase}
    <a class="button secondary" href={`/knowledge-bases/${data.knowledgeBase.id}?${documentSetup}`}>Torna alle fonti</a>
  {/if}
</header>

{#if data.error}
  <p class="error" role="alert">{data.error}</p>
{/if}

<section class:split={!data.knowledgeBase}>
  {#if !data.knowledgeBase}
  <div>
    <h2>Elenco</h2>
    {#if data.assistants.length === 0}
      <p class="empty">Nessun assistente configurato.</p>
    {:else}
      <ul class="list">
        {#each data.assistants as assistant}
          <li>
            <a href={`/assistants/${assistant.id}`}>
              <strong>{assistant.name}</strong>
              <span class="muted">{assistant.model} · v{assistant.version}</span>
            </a>
          </li>
        {/each}
      </ul>
    {/if}
  </div>
  {/if}

  {#if data.principal.role !== 'reader'}
    <div class="panel">
      {#if !data.knowledgeBase}
        <h2>Nuovo assistente</h2>
        <p class="muted">Salva una nuova versione con il modello e le direttive scelte.</p>
      {/if}
      <form method="POST" action={data.knowledgeBase ? `?/create&knowledge_base=${data.knowledgeBase.id}` : '?/create'}>
        <label for="name">Nome</label>
        <input id="name" name="name" maxlength="200" required value={form?.values?.name ?? ''} />

        <label for="model">Modello</label>
        <select id="model" name="model" required>
          {#each data.models as model}
            <option value={model.id} selected={model.id === form?.values?.model}>{model.id} · {model.provider}</option>
          {/each}
        </select>
        {#if data.knowledgeBase && data.models.length === 0}
          <p class="notice">Serve un modello chat per continuare.
            {#if data.principal.scopes.includes('providers:write')}
              <a href="/providers">Configura un provider</a>, poi torna a questa pagina.
            {:else}
              Chiedi a un amministratore di configurarlo.
            {/if}
          </p>
        {/if}

        <label for="system_prompt">System prompt</label>
        <textarea id="system_prompt" name="system_prompt" rows="6" maxlength="16000">{form?.values?.system_prompt ?? (data.knowledgeBase ? documentPrompt : '')}</textarea>

        {#if !data.knowledgeBase}
        <label for="directives">Direttive</label>
        <input
          id="directives"
          name="directives"
          placeholder="rag, safety"
          value={form?.values?.directives ?? ''}
        />
        <p class="hint">Nomi separati da virgola; il runtime valida registro e dipendenze.</p>
        {/if}

        <button type="submit" disabled={Boolean(data.knowledgeBase && data.models.length === 0)}>Crea assistente</button>
        {#if form?.error}
          <p class="error" role="alert">{form.error}</p>
        {/if}
      </form>
    </div>
  {:else}
    <div class="panel">
      <h2>Accesso in sola lettura</h2>
      <p class="muted">Il ruolo reader non può creare o modificare assistenti.</p>
    </div>
  {/if}
</section>
