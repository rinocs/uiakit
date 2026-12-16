# Admin console

The SvelteKit console in `apps/console` covers the first block of section 16
of the specification: administrative access, assistants/versions, system prompt,
models, directives and actual roles.

## Access

1. Open `/login`.
2. Enter the email and password of a provisioned account, or use an `admin`,
   `operator` or `reader` API key.
3. The console validates the credential through the gateway and creates an opaque
   server-side session.

The key remains in the memory of the SvelteKit process; the cookie contains only a
random ID. The same mechanism keeps user session tokens server-side.

Administrators with `users:read` can open **Utenti**. With `users:write` they can
create an account, change its role, reset its password and deactivate it. To
provision the first administrator, use the bootstrap API key.
See [account APIs and integration keys](auth.md#user-accounts).

## Roles

- `admin`: all console operations.
- `operator`: write assistants/models, without credentials, audit or provider configuration.
- `reader`: read only; edit forms are disabled/hidden.
- `widget`: access denied.

Loads and actions use the server-side client SDK with the session key; not
there is a proxy browser that receives the key. The API remains the final authority: a
missing UI control does not grant scope.

## Available functions

- Dashboard with counts.
- Assistant list and creation.
- Assistant detail: name, model, system prompt, directives and versions.
  Each save creates a new version with `If-Match`; a conflict of
  version is shown without overwriting.
- Public model catalog.
- Provider configuration for admins: provider kind, base URL, max output tokens
  and the model catalog used by assistants. Model discovery queries the provider
  through the runtime. To save a provider key from the console, configure
  `UAI_SECRET_KEY` on the gateway with a base64-encoded 32-byte key. Stored provider
  keys are encrypted by the gateway and only their status appears in the console.
- Credential management for admins: list, create, rotate and revoke. The new
  key is shown once in the action response and never in the URL; role and scopes
  remain validated by the gateway, and the current credential cannot be rotated
  or revoked.
- Audit log for admins with action, run and target filters plus a bounded limit.
- Gateway health and version on the dashboard.

Also available are KB/documents (upload, job, reindex, export, source),
read-only tools, installed plugins, and immutable binding approvals.
Conversations, runs and playgrounds with SSE/cancel/quotes are available in
M5-09; the playground uses a server-side SSE proxy and does not expose the key.
The Conversations page lists accessible conversations by creation time and opens
their message history. Citation links open the cited passage, with a separate
paginated view for browsing the rest of the document.
When a Playground request pauses for approval, its link opens the approval
section of that run. The list is scoped to the run, including older approvals.

## Try a document assistant

Start the [full RAG stack](guide.md#23-start) with a working chat model, embedding
model, worker and Qdrant. Sign in and choose **Crea un assistente dai tuoi documenti**
on the dashboard.

1. Create a knowledge base and upload a document. After text extraction, choose
   **Indicizza documenti** and wait for the index to become active. You can also
   select an existing knowledge base. The console reuses a compatible active
   index and offers to rebuild it when it uses a different embedding model.
2. Name the assistant, select a chat model and optionally edit the prompt. The
   console associates the knowledge base and enables `builtin.rag` at creation.
3. Open the Playground with the new assistant selected. Ask a question the
   document answers and open a citation to see the source passage.

Compose passes the same `EMBEDDING_*` model identity to the console, worker and
runtime. For a manual deployment, set `EMBEDDING_PROVIDER`, `EMBEDDING_MODEL`,
`EMBEDDING_VERSION` and `EMBEDDING_DIMENSION` consistently across all three. The
embedding endpoint and credentials belong to the worker and runtime.

## Deployment

`deploy/docker/console.Dockerfile` builds the Node adapter; the service
`console` in `compose.yaml` uses `UAI_GATEWAY_URL=http://gateway:8080`,
`ORIGIN` (required for SvelteKit CSRF protection) e
`BODY_SIZE_LIMIT=24M` for document uploads up to 20 MiB. Set
`CONSOLE_ORIGIN` to the public URL of the console.

Sessions are in memory: only one instance is supported until M6
introduces a shared store. The container is read-only, non-root and with
`cap_drop:ALL`.

## Test

```bash
make test-console # svelte-check, unit test session, build
make test-console-browser # Playwright (Chromium)
```

The browser tests verify assistant creation/version, absence of the key
in the browser, reader role and rejection of widget tokens.
