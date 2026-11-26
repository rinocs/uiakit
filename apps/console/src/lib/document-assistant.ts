export const documentSetup = 'setup=documents';
export const documentPrompt = 'Rispondi usando i documenti forniti e cita le fonti. Se i documenti non contengono la risposta, dillo chiaramente.';

export function canSetUpDocumentAssistant(principal: { scopes: string[] } | null): boolean {
  return principal !== null && [
    'assistants:read', 'assistants:write', 'models:read',
    'knowledge-bases:read', 'knowledge-bases:write', 'documents:read', 'documents:write',
    'conversations:write', 'messages:read', 'messages:write',
  ].every((scope) => principal.scopes.includes(scope));
}
