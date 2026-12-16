import { randomBytes } from 'node:crypto';

export interface SessionPrincipal {
  principal_id: string;
  role: string;
  scopes: string[];
}

export interface Session {
  id: string;
  apiKey: string;
  principal: SessionPrincipal;
  expiresAt: number;
  userSession?: boolean;
}

export const SESSION_COOKIE = 'uai_console_session';
export const SESSION_TTL_MS = 8 * 60 * 60 * 1000;

const sessions = new Map<string, Session>();

export function createSession(apiKey: string, principal: SessionPrincipal, userExpiresAt?: string): Session {
  const defaultExpiry = Date.now() + SESSION_TTL_MS;
  const session: Session = {
    id: randomBytes(32).toString('hex'),
    apiKey,
    principal,
    expiresAt: userExpiresAt ? Math.min(Date.parse(userExpiresAt), defaultExpiry) : defaultExpiry,
    userSession: userExpiresAt !== undefined,
  };
  sessions.set(session.id, session);
  return session;
}

export function getSession(id: string | undefined): Session | undefined {
  if (!id) return undefined;
  const session = sessions.get(id);
  if (!session) return undefined;
  if (session.expiresAt <= Date.now()) {
    sessions.delete(id);
    return undefined;
  }
  return session;
}

export function destroySession(id: string | undefined): void {
  if (id) sessions.delete(id);
}

export function cookieOptions(url: URL, expiresAt = Date.now() + SESSION_TTL_MS) {
  return {
    path: '/',
    httpOnly: true,
    sameSite: 'lax' as const,
    secure: url.protocol === 'https:',
    maxAge: Math.max(0, Math.ceil((expiresAt - Date.now()) / 1000)),
  };
}

/** Test-only isolation. */
export function resetSessionsForTests(): void {
  sessions.clear();
}
