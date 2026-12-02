# Evolution architecture

## Preserved boundaries

```text
Browser / SDK clients
        │  public /v1, SSE
        ▼
Go gateway ─────────────── PostgreSQL
  auth, ownership,              authoritative state,
  assistants/versions,          migrations, runs,
  providers, runs, audit        events, tools, RAG
        │ internal authenticated control plane
        ▼
Python runtime
  execution, directives, provider adapters,
  retrieval, tools, output publication
        │
        ├── model providers (OpenAI-compatible, Ollama)
        ├── tool/plugin endpoints
        └── Qdrant (optional vector store)

Python worker
  durable ingestion, parsing, chunking, embedding, index jobs
```

The gateway remains the authority for public authorization and persistence. The
runtime executes a snapshotted and authorized request. It never derives
authority from model or tool content. The worker does not become an execution
authority.

## Provider control plane (P0)

Provider profiles are stored in `provider_profiles` and
`provider_profile_models` (migration 017). The gateway maintains a monotonic
desired revision in `provider_revision`. A profile contains:

```text
id, name, kind, base_url, secret reference or encrypted secret,
revision, models, per-model capabilities, context window,
max_output_tokens, administrative metadata
```

The desired payload is versioned:

```json
{
  "revision": 7,
  "profiles": [
    {
      "id": "default",
      "name": "Primary",
      "provider": "openai-compatible",
      "base_url": "https://provider.example/v1",
      "api_key_ref": "PROVIDER_API_KEY_PRIMARY",
      "max_output_tokens": 1024,
      "models": [
        {"id": "support-model", "capabilities": ["tool_calling"],
         "context_window": 128000}
      ]
    }
  ]
}
```

The runtime validates every profile, builds every adapter route, and only then
publishes a new immutable `ActiveProvider` snapshot. A run captures that snapshot
before invoking the provider, so an in-flight run is not moved to another
profile. Revisions older than the active revision are ignored. Invalid updates
leave the previous plane untouched.

### Model identifiers

- Qualified: `<profile-id>/<provider-native-model-id>`.
- Unqualified: a bare provider-native ID resolves to the profile with ID
  `default`, preserving `/v1` compatibility.
- A qualified reference is exact. Ambiguous duplicate references are rejected
  during plane validation rather than resolved silently.
- The adapter rewrites the qualified public identifier back to the native model
  ID for the upstream provider.

The public model catalog contains qualified identifiers for every profile plus
default bare aliases. Credentials, base URLs and secret references are not
included in the public catalog.

### Desired versus applied state

The gateway exposes the desired plane only on the authenticated internal route.
The runtime polls it and reports the applied revision. A failed apply is retried;
the prior working plane remains active. Restart recovery reconciles from
PostgreSQL, not from process memory.

## Output publication (P0)

```text
provider stream
      │
      ▼
OutputPublisher ── direct: emit, then validate (non-preventive)
      │            windowed: bounded overlap, validate before release
      │            strict: buffer, validate, release accepted text only
      ▼
after_model directives ── ALLOW / reject / transform
      ▼
response.delta / response.completed (public SSE)
```

Properties:

- Structured output always selects strict publication.
- The host `UAI_OUTPUT_MODE` sets the minimum protection; an assistant cannot
  weaken it. The effective mode is the strictest of host and assistant.
- Mandatory guard errors and timeouts fail closed.
- Exactly one terminal event is produced.
- Direct mode preserves existing streaming semantics but does not claim that
  rejected content was prevented from reaching the client.
- Tool-calling intermediate reasoning, raw tool arguments and intermediate turn
  text are not client-visible output.
- Buffers are bounded by the run output limit; cancellation closes the upstream
  stream.

The `after_model` directive remains the validation authority. The publisher
controls *when* content becomes public; it does not dilute the directive
pipeline's protected fields or mandatory guards.

## Lifecycle and trust

Existing stages are `before_model`, `after_model`, `before_tool` and
`after_tool`, with typed directives and observational hooks. Assistant
configuration cannot remove mandatory host guards. More granular lifecycle
stages, policy categories and a unified execution engine are P1 work.

Trust rules:

- System/application instructions are trusted only at their configured origin.
- User messages, retrieved chunks, tool results and provider output are
  untrusted.
- Model output cannot alter scopes, tool grants, budgets, provider credentials or
  mandatory policy.
- Approvals bind to a run, principal, tool version, arguments and policy; a model
  cannot approve its own effect.

## Deployment

The default remains Docker Compose with PostgreSQL and an optional Qdrant.
Redis, distributed leases and horizontal runtime replicas are not required and
are not implemented. Provider fixtures are independent HTTP services in the E2E
network, so the real Go/Python boundary is exercised rather than mocked.
