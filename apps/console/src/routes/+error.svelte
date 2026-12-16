<script lang="ts">
  import { page } from '$app/stores';
</script>

<svelte:head>
  <title>{$page.status} · Universal AI Kit</title>
</svelte:head>

<header class="page-head">
  <div>
    <h1>{$page.error?.message || 'Impossibile aprire la pagina'}</h1>
    <p class="muted">Errore {$page.status}</p>
  </div>
  <a class="button secondary" href="/">Torna alla dashboard</a>
</header>
