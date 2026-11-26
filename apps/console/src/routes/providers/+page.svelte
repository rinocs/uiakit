<script lang="ts">
  import { enhance } from '$app/forms';

  let { data, form } = $props();
  let models = $state<string[]>([]);
  let modelInput = $state('');

  function addModel() {
    const id = modelInput.trim();
    if (id && !models.includes(id)) models = [...models, id];
    modelInput = '';
  }
</script>

<h1>Provider</h1>
{#if data.forbidden}
  <p role="alert">Serve il ruolo admin con gli scope providers:read e providers:write.</p>
{:else if data.error}
  <p role="alert">{data.error}</p>
{:else}
  <table>
    <thead><tr><th>id</th><th>nome</th></tr></thead>
    <tbody>
      {#each data.profiles as p}
        <tr><td>{p.id}</td><td>{p.name || 'Provider del deployment'}</td><td>
          {#if p.managed}<a href={`/providers/${p.id}`}>Apri</a>{/if}
        </td></tr>
      {/each}
    </tbody>
  </table>

  {#if data.canManage}
  <h2>Crea provider</h2>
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
    <label>Identificativo modello <input bind:value={modelInput} /></label>
    <button type="button" onclick={addModel}>Aggiungi modello</button>
    {#each models as id (id)}
      <div><code>{id}</code> <button type="button" aria-label={`Rimuovi ${id}`} onclick={() => models = models.filter((model) => model !== id)}>Rimuovi</button></div>
    {/each}
    <input type="hidden" name="models" value={JSON.stringify(models.map((id) => ({ id, capabilities: [], context_window: null })))} />
    <button type="submit">Crea provider</button>
  </form>
  {#if form?.error}<p role="alert">{form.error}</p>{/if}
  {/if}
{/if}
