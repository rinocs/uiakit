<script lang="ts">
  import { enhance } from '$app/forms';
  import OverflowRegion from '$lib/OverflowRegion.svelte';

  let { data, form } = $props();
  let models = $state<string[]>([]);
  let modelInput = $state('');

  function addModel() {
    const id = modelInput.trim();
    if (id && !models.includes(id)) models = [...models, id];
    modelInput = '';
  }
</script>

<svelte:head><title>Provider · Universal AI Kit</title></svelte:head>

<header class="page-head">
  <h1>Provider</h1>
</header>

{#if data.forbidden}
  <p class="notice" role="alert">Serve il ruolo admin con lo scope <code>providers:read</code>.</p>
{:else if data.error}
  <p class="error" role="alert">{data.error}</p>
{:else}
  <div class:split={data.canManage}>
    <section aria-labelledby="provider-list">
      <h2 id="provider-list">Provider configurati</h2>
      {#if data.profiles.length}
        <OverflowRegion label="Elenco dei provider">
          <table>
            <thead>
              <tr><th scope="col">Identificativo</th><th scope="col">Nome</th><th scope="col">Azioni</th></tr>
            </thead>
            <tbody>
              {#each data.profiles as p (p.id)}
                <tr>
                  <td><code>{p.id}</code></td>
                  <td>{p.name || 'Provider del deployment'}</td>
                  <td>
                    {#if p.managed}
                      <a href={`/providers/${p.id}`} aria-label={`Configura ${p.name || p.id}`}>Configura</a>
                    {:else}
                      <span class="muted">Gestito dal deployment</span>
                    {/if}
                  </td>
                </tr>
              {/each}
            </tbody>
          </table>
        </OverflowRegion>
      {:else}
        <p class="empty">Nessun provider configurato.</p>
      {/if}
    </section>

    {#if data.canManage}
      <section class="panel" aria-labelledby="new-provider">
        <h2 id="new-provider">Nuovo provider</h2>
        {#if form?.error}<p class="error" role="alert">{form.error}</p>{/if}
        <form method="POST" action="?/create" use:enhance>
          <label>Identificativo <input name="id" required maxlength="32" /></label>
          <label>Nome <input name="name" required maxlength="80" /></label>
          <label>Tipo provider
            <select name="provider">
              <option value="openai-compatible">OpenAI compatibile</option>
              <option value="ollama">Ollama</option>
            </select>
          </label>
          <label>Base URL <input name="base_url" type="url" required /></label>
          <label>Max output tokens · 1–8192 <input name="max_output_tokens" type="number" min="1" max="8192" value="1024" required /></label>
          <fieldset>
            <legend>Modelli</legend>
            <label>
              Identificativo modello
              <input bind:value={modelInput} maxlength="200" onkeydown={(event) => {
                if (event.key === 'Enter' && !event.isComposing) {
                  event.preventDefault();
                  addModel();
                }
              }} />
            </label>
            <button type="button" class="secondary" onclick={addModel} disabled={!modelInput.trim() || models.includes(modelInput.trim())}>Aggiungi modello</button>
            {#each models as id (id)}
              <div class="row-actions">
                <code>{id}</code>
                <button type="button" class="link danger" aria-label={`Rimuovi ${id}`} onclick={() => models = models.filter((model) => model !== id)}>Rimuovi</button>
              </div>
            {/each}
          </fieldset>
          <input type="hidden" name="models" value={JSON.stringify(models.map((id) => ({ id, capabilities: [], context_window: null })))} />
          <div class="form-footer"><button type="submit" disabled={!models.length}>Crea provider</button></div>
        </form>
      </section>
    {/if}
  </div>
{/if}
