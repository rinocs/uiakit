import { error, fail, redirect } from '@sveltejs/kit';
import type { UserAccount, UserUpdate } from '@universal-ai-kit/sdk';
import { clientFor, gatewayMessage, gatewayStatus } from '$lib/server/gateway';
import type { Actions, PageServerLoad } from './$types';

function roleOf(value: FormDataEntryValue | null): UserAccount['role'] | undefined {
  if (value === 'reader' || value === 'operator' || value === 'admin') return value;
}

function canWrite(locals: App.Locals): boolean {
  return locals.session?.principal.scopes.includes('users:write') ?? false;
}

function accountError(cause: unknown, conflict: string, userId?: string) {
  const status = gatewayStatus(cause) ?? 503;
  return fail(status, { error: status === 409 ? conflict : gatewayMessage(cause), userId });
}

export const load: PageServerLoad = async ({ locals, setHeaders }) => {
  const session = locals.session!;
  if (!session.principal.scopes.includes('users:read')) error(403, 'Accesso agli utenti riservato agli amministratori.');
  setHeaders({ 'cache-control': 'no-store' });
  try {
    const users = await clientFor(session.apiKey).users.list();
    return { users, canWrite: canWrite(locals), principal: session.principal };
  } catch (cause) {
    error(gatewayStatus(cause) ?? 503, gatewayMessage(cause));
  }
};

export const actions: Actions = {
  create: async ({ request, locals }) => {
    if (!canWrite(locals)) return fail(403, { error: 'Accesso riservato agli amministratori.' });
    const data = await request.formData();
    const role = roleOf(data.get('role'));
    if (!role) return fail(422, { error: 'Seleziona un ruolo valido.' });
    try {
      await clientFor(locals.session!.apiKey).users.create({
        email: String(data.get('email') ?? ''),
        display_name: String(data.get('display_name') ?? ''),
        password: String(data.get('password') ?? ''),
        role,
      });
    } catch (cause) {
      return accountError(cause, 'Un account usa già questa email.');
    }
    redirect(303, '/users');
  },
  update: async ({ request, locals }) => {
    if (!canWrite(locals)) return fail(403, { error: 'Accesso riservato agli amministratori.' });
    const data = await request.formData();
    const role = roleOf(data.get('role'));
    const active = data.get('active');
    const userId = String(data.get('id') ?? '');
    const password = String(data.get('password') ?? '');
    const update: UserUpdate = { display_name: String(data.get('display_name') ?? '') };
    if (role) update.role = role;
    if (active === 'true' || active === 'false') update.active = active === 'true';
    if (password) update.password = password;
    try {
      await clientFor(locals.session!.apiKey).users.update(userId, update);
    } catch (cause) {
      return accountError(cause, 'Non puoi modificare il ruolo o disattivare il tuo account.', userId);
    }
    redirect(303, '/users');
  },
};
