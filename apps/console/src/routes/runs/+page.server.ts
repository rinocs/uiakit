import { clientFor, gatewayMessage } from '$lib/server/gateway';

export const load = async ({ locals, url }) => {
  const conversation = url.searchParams.get('conversation');
  const before = url.searchParams.get('before');
  const pageSize = 50;
  try {
    const runs = await clientFor(locals.session!.apiKey).agentRuns.list({
      conversationId: conversation ?? undefined,
      before: before ?? undefined,
      limit: pageSize + 1,
    });
    const last = runs[pageSize - 1];
    const next = last && runs.length > pageSize
      ? `${last.created_at},${last.id}`
      : null;
    return { runs: runs.slice(0, pageSize), conversation, before, next, error: null };
  } catch (error) {
    return { runs: [], conversation, before, next: null, error: gatewayMessage(error) };
  }
};
