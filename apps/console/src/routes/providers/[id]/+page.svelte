<script lang="ts">
  import { enhance } from '$app/forms';

  let { data, form } = $props();
</script>

<svelte:head>
  <title>{data.profile?.name || data.profile?.id || 'Provider'} · Universal AI Kit</title>
</svelte:head>

<header class="page-head">
  <div>
    <h1>{data.profile?.id || 'Provider'}</h1>
    {#if data.profile?.name}<p class="muted">{data.profile.name}</p>{/if}
  </div>
  <a class="button secondary" href="/providers">Torna ai provider</a>
</header>

{#if data.forbidden}
  <p class="notice" role="alert">Serve il ruolo admin con lo scope <code>providers:read</code>.</p>
{:else if data.error || !data.profile}
  <p class="error" role="alert">{data.error ?? 'Provider non disponibile.'}</p>
{:else}
  {#if form?.error}<p class="error" role="alert">{form.error}</p>{/if}
  {#if data.saved}<p class="notice" role="status">Configurazione provider salvata.</p>{/if}
  <section class="split">
  <div class="panel">
  <h2>Configurazione</h2>
  <form method="POST" action="?/save" use:enhance>
    <label>Nome <input name="name" value={data.profile.name} maxlength="80" required disabled={!data.canManage} /></label>
    <label>Base URL <input name="base_url" type="url" value={data.profile.base_url} required disabled={!data.canManage} /></label>
    <label>Max output tokens <input name="max_output_tokens" type="number" value={data.profile.max_output_tokens} min="1" max="8192" required disabled={!data.canManage} /></label>
    <input type="hidden" name="revision" value={data.profile.revision} />
    <input type="hidden" name="provider" value={data.profile.provider} />
    <input type="hidden" name="models" value={JSON.stringify(data.profile.models)} />
    {#if data.canManage}<button type="submit">Salva provider</button>{/if}
  </form>
  {#if data.profile.provider === 'openai-compatible'}
    <h2>Credenziali</h2>
    <p>{data.profile.secret_configured ? 'Chiave configurata' : 'Chiave non configurata'}</p>
    {#if data.canManage}
      <form method="POST" action="?/saveSecret">
        <label>Chiave API <input type="password" name="value" autocomplete="off" required /></label>
        <button type="submit">Salva chiave</button>
      </form>
      <form method="POST" action="?/saveSecret">
        <label>Variabile d'ambiente <input name="ref" required /></label>
        <button type="submit" class="secondary">Usa variabile d'ambiente</button>
      </form>
      {#if data.profile.secret_configured}
        <form method="POST" action="?/clearSecret">
          <button type="submit" class="danger">Rimuovi chiave</button>
        </form>
      {/if}
    {/if}
  {/if}
  </div>
  <div class="panel">
    <h2>Modelli configurati</h2>
    <ul>
      {#each data.profile.models as model (model.id)}
        <li>
          <code>{model.id}</code>
          {#if data.canManage && data.profile.models.length > 1}
            <form method="POST" action="?/catalog">
              <input type="hidden" name="revision" value={data.profile.revision} />
              <input type="hidden" name="model" value={model.id} />
              <button class="link" name="change" value="remove" aria-label={`Rimuovi ${model.id}`}>Rimuovi</button>
            </form>
          {/if}
        </li>
      {/each}
    </ul>
    {#if data.canManage}
      <form method="POST" action="?/catalog">
        <input type="hidden" name="revision" value={data.profile.revision} />
        <label>Identificativo modello <input name="model" required maxlength="200" /></label>
        <button type="submit" name="change" value="add">Aggiungi modello</button>
      </form>
      <form method="POST" action="?/discover">
        <button type="submit" class="secondary">Scopri modelli dal provider</button>
      </form>
      {#if form?.discovered}
        <h3>Modelli esposti dal provider</h3>
        {#if form.discovered.length}
          <ul>
            {#each form.discovered as model}
              <li>
                <code>{model}</code>
                {#if !data.profile.models.some(({ id }) => id === model)}
                  <form method="POST" action="?/catalog">
                    <input type="hidden" name="revision" value={data.profile.revision} />
                    <input type="hidden" name="model" value={model} />
                    <button class="link" name="change" value="add" aria-label={`Aggiungi ${model}`}>Aggiungi</button>
                  </form>
                {/if}
              </li>
            {/each}
          </ul>
        {:else}
          <p class="muted">Nessun modello esposto dal provider.</p>
        {/if}
      {/if}
    {/if}
  </div>
  </section>
{/if}
