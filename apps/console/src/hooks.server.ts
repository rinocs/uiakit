import type { Handle } from '@sveltejs/kit';
import { redirect } from '@sveltejs/kit';
import { gatewayStatus, principalFor } from '$lib/server/gateway';
import { destroySession, getSession, SESSION_COOKIE } from '$lib/server/session';

export const handle: Handle = async ({ event, resolve }) => {
  let session = getSession(event.cookies.get(SESSION_COOKIE));
  if (session?.userSession) {
    try {
      session.principal = await principalFor(session.apiKey);
    } catch (error) {
      if (gatewayStatus(error) === 401) {
        destroySession(session.id);
        event.cookies.delete(SESSION_COOKIE, { path: '/', secure: event.url.protocol === 'https:' });
        session = undefined;
      }
    }
  }
  if (session) event.locals.session = session;

  const path = event.url.pathname;
  if (!session && path !== '/login') {
    throw redirect(303, '/login');
  }
  if (session && path === '/login') {
    throw redirect(303, '/');
  }

  const response = await resolve(event);
  response.headers.set('X-Frame-Options', 'DENY');
  response.headers.set('X-Content-Type-Options', 'nosniff');
  // Keep native form Origin headers on HTTP LAN deployments while withholding
  // referrer details from other origins. A no-referrer policy produces Origin: null.
  response.headers.set('Referrer-Policy', 'same-origin');
  response.headers.set('Permissions-Policy', 'camera=(), microphone=(), geolocation=()');
  return response;
};
