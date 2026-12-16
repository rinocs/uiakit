<script lang="ts">
  let { data, form } = $props();
  const roles = [
    { value: 'reader', label: 'Reader' },
    { value: 'operator', label: 'Operator' },
    { value: 'admin', label: 'Admin' },
  ];
</script>

<svelte:head>
  <title>Utenti · Universal AI Kit</title>
</svelte:head>

<header class="page-head">
  <div>
    <h1>Utenti</h1>
    <p class="muted">Gestisci gli account che accedono alla console con email e password.</p>
  </div>
  {#if data.canWrite}<a class="button secondary" href="#create-user">Nuovo utente</a>{/if}
</header>

{#if form?.error}
  <p class="error" role="alert">{form.error}</p>
{/if}

<div class:split={data.canWrite}>
  <section class="account-list" aria-labelledby="existing-users">
    <h2 id="existing-users">Account</h2>
    {#if data.users.length === 0}<p class="muted">Nessun utente registrato.</p>{/if}
    {#each data.users as user (user.id)}
      <section class="panel" aria-labelledby={'user-' + user.id}>
        <h3 id={'user-' + user.id}>{user.display_name}</h3>
        <p class="muted">{user.email} · {user.role} · {user.active ? 'Attivo' : 'Disattivato'}</p>
        <p class="muted small">Principal <code>{user.id}</code></p>
        {#if data.canWrite}
          <details class="user-settings" open={!!form && 'userId' in form && form.userId === user.id}>
            <summary>Modifica account</summary>
            <form method="POST" action="?/update">
              <input type="hidden" name="id" value={user.id} />
              <div class="form-grid">
                <div>
                  <label for={'name-' + user.id}>Nome</label>
                  <input id={'name-' + user.id} name="display_name" value={user.display_name} maxlength="160" required />
                </div>
                {#if user.id !== data.principal.principal_id}
                  <div>
                    <label for={'role-' + user.id}>Ruolo</label>
                    <select id={'role-' + user.id} name="role">
                      {#each roles as role (role.value)}<option value={role.value} selected={role.value === user.role}>{role.label}</option>{/each}
                    </select>
                  </div>
                  <div>
                    <label for={'active-' + user.id}>Stato</label>
                    <select id={'active-' + user.id} name="active">
                      <option value="true" selected={user.active}>Attivo</option>
                      <option value="false" selected={!user.active}>Disattivato</option>
                    </select>
                  </div>
                {/if}
                <div>
                  <label for={'password-' + user.id}>Reimposta password</label>
                  <input id={'password-' + user.id} name="password" type="password" autocomplete="new-password" minlength="12" maxlength="256" aria-describedby={'reset-' + user.id} />
                  <p class="hint" id={'reset-' + user.id}>Almeno 12 caratteri. Il reset chiude le sessioni attive.</p>
                </div>
              </div>
              <div class="form-footer"><button type="submit">Salva</button></div>
            </form>
          </details>
        {/if}
        {#if user.active && data.principal.scopes.includes('credentials:write')}
          <div class="row-actions"><a href={'/credentials?principal=' + user.id}>Gestisci chiavi API</a></div>
        {/if}
      </section>
    {/each}
  </section>
  {#if data.canWrite}
    <section class="panel" aria-labelledby="create-user">
      <h2 id="create-user">Nuovo utente</h2>
      <form method="POST" action="?/create">
        <div class="form-grid">
          <div><label for="new-name">Nome</label><input id="new-name" name="display_name" maxlength="160" required /></div>
          <div><label for="new-email">Email</label><input id="new-email" name="email" type="email" maxlength="254" required /></div>
          <div>
            <label for="new-role">Ruolo</label>
            <select id="new-role" name="role">
              {#each roles as role (role.value)}<option value={role.value}>{role.label}</option>{/each}
            </select>
          </div>
          <div>
            <label for="new-password">Password</label>
            <input id="new-password" name="password" type="password" autocomplete="new-password" minlength="12" maxlength="256" aria-describedby="password-length" required />
            <p id="password-length" class="hint">Almeno 12 caratteri.</p>
          </div>
        </div>
        <div class="form-footer"><button type="submit">Crea utente</button></div>
      </form>
    </section>
  {/if}
</div>

<style>
  .account-list > .panel + .panel { margin-top: 1rem; }
  .account-list h3 { margin-top: 0; }
  .user-settings { margin-top: 1rem; }
  .user-settings form { margin-top: 0.6rem; }
</style>
