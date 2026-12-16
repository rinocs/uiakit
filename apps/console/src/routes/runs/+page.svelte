<script lang="ts">
  import OverflowRegion from '$lib/OverflowRegion.svelte';
  let { data } = $props();

  function runsUrl(before?: string) {
    const query = new URLSearchParams();
    if (data.conversation) query.set('conversation', data.conversation);
    if (before) query.set('before', before);
    return query.size ? `/runs?${query}` : '/runs';
  }
</script>

<svelte:head>
  <title>Run · Universal AI Kit</title>
</svelte:head>

<header class="page-head">
  <div>
    <h1>Run</h1>
    {#if data.conversation}
      <p class="muted small">Filtrati per conversazione <code>{data.conversation}</code></p>
    {/if}
  </div>
  {#if data.conversation}
    <a class="button secondary" href={`/conversations/${data.conversation}`}>Cronologia</a>
  {/if}
</header>

{#if data.error}
  <p class="error" role="alert">{data.error}</p>
{:else if data.runs.length === 0}
  <p class="empty">Nessun run visibile.</p>
{:else}
  <OverflowRegion label="Elenco dei run">
    <table>
      <thead>
        <tr><th>Stato</th><th>Modello</th><th>Conversazione</th><th>Creato</th></tr>
      </thead>
      <tbody>
        {#each data.runs as run (run.id)}
          <tr>
            <td>
              <a href={`/runs/${run.id}`}>
                <span class:ok={run.status === 'completed'} class:bad={run.status === 'failed'} class:attention={run.status === 'waiting_approval'} class="badge">
                  {run.status}
                </span>
              </a>
            </td>
            <td>{run.model}</td>
            <td><a href={`/conversations/${run.conversation_id}`}><code>{run.conversation_id.slice(0, 8)}…</code></a></td>
            <td>{new Date(run.created_at).toLocaleString('it-IT')}</td>
          </tr>
        {/each}
      </tbody>
    </table>
  </OverflowRegion>
{/if}
{#if data.before || data.next}
  <nav class="head-actions" aria-label="Pagine dei run">
    {#if data.before}<a class="button secondary" href={runsUrl()}>Run più recenti</a>{/if}
    {#if data.next}<a class="button secondary" href={runsUrl(data.next)}>Run precedenti</a>{/if}
  </nav>
{/if}
