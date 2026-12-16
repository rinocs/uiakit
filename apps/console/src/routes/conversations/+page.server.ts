import { error } from '@sveltejs/kit';
import { clientFor, gatewayMessage, gatewayStatus } from '$lib/server/gateway';

export const load = async ({ locals, url }) => {
  const { apiKey, principal } = locals.session!;
  const before = url.searchParams.get('before');
  const pageSize = 50;
  try {
    const conversations = await clientFor(apiKey).conversations.list({ before: before ?? undefined, limit: pageSize + 1 });
    const last = conversations[pageSize - 1];
    const next = last && conversations.length > pageSize ? `${last.created_at},${last.id}` : null;
    return { conversations: conversations.slice(0, pageSize), before, next, principal };
  } catch (cause) {
    throw error(gatewayStatus(cause) ?? 502, gatewayMessage(cause));
  }
};
