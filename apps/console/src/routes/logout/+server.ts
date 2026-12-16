import { redirect } from '@sveltejs/kit';
import { clientFor } from '$lib/server/gateway';
import { destroySession, SESSION_COOKIE } from '$lib/server/session';

export const POST = async ({ cookies, locals, url }) => {
  if (locals.session?.userSession) {
    await clientFor(locals.session.apiKey).logout().catch(() => undefined);
  }
  destroySession(cookies.get(SESSION_COOKIE));
  cookies.delete(SESSION_COOKIE, { path: '/', secure: url.protocol === 'https:' });
  throw redirect(303, '/login');
};
