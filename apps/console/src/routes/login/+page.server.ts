import { fail, redirect } from '@sveltejs/kit';
import { clientFor, gatewayStatus, principalFor } from '$lib/server/gateway';
import { createSession, cookieOptions, SESSION_COOKIE } from '$lib/server/session';

export const actions = {
  default: async ({ request, cookies, url }) => {
    const data = await request.formData();
    if (data.get('method') === 'account') {
      const email = String(data.get('email') ?? '').trim();
      const password = String(data.get('password') ?? '');
      if (!email || !password) return fail(400, { error: 'Inserisci email e password.' });
      let session;
      try {
        const account = await clientFor(null).login({ email, password });
        if (!(Date.parse(account.expires_at) > Date.now())) {
          return fail(503, { error: 'Sessione del gateway non valida.' });
        }
        const principal = await principalFor(account.token);
        session = createSession(account.token, principal, account.expires_at);
      } catch (error) {
        const status = gatewayStatus(error);
        if (status === 429) return fail(429, { error: 'Troppi tentativi. Riprova tra poco.' });
        if (status === 401) return fail(401, { error: 'Email o password non valide.' });
        return fail(503, { error: 'Accesso al gateway non disponibile.' });
      }
      cookies.set(SESSION_COOKIE, session.id, cookieOptions(url, session.expiresAt));
      throw redirect(303, '/');
    }
    const apiKey = String(data.get('apiKey') ?? '').trim();
    if (!apiKey) {
      return fail(400, { error: 'Inserisci una API key.' });
    }
    let principal;
    try {
      principal = await principalFor(apiKey);
    } catch {
      return fail(401, { error: 'Credenziale non valida o gateway non raggiungibile.' });
    }
    if (principal.role === 'widget') {
      return fail(403, { error: 'I token widget non possono accedere alla console.' });
    }
    const session = createSession(apiKey, principal);
    cookies.set(SESSION_COOKIE, session.id, cookieOptions(url));
    throw redirect(303, '/');
  },
};
