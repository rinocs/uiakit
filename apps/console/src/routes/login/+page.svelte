<script lang="ts">
  let { form } = $props();
</script>

<svelte:head>
  <title>Accesso · Universal AI Kit</title>
</svelte:head>

<section class="auth-card">
  <h1>Accedi</h1>
  <form method="POST" aria-label="Accesso con email e password">
    <input type="hidden" name="method" value="account" />
    <label for="email">Email</label>
    <input id="email" name="email" type="email" autocomplete="username" required />
    <label for="password">Password</label>
    <input id="password" name="password" type="password" autocomplete="current-password" required />
    <button type="submit">Entra con il tuo account</button>
  </form>
  <form method="POST" aria-label="Accesso con chiave API">
    <label for="apiKey">API key</label>
    <input
      id="apiKey"
      name="apiKey"
      type="password"
      autocomplete="current-password"
      required
    />
    <button type="submit" class="secondary">Accedi con chiave API</button>
  </form>
  {#if form?.error}
    <p class="error" role="alert">{form.error}</p>
  {/if}
</section>
