# Baseline assessment

Assessment of the checked-out repository at the start of the evolution
programme, after reproducing the issues from the initial review. The actual
code was treated as authoritative.

## Method

- Read `AGENTS.md`, `README.md`, `PROJECT_SPEC.md`, `SECURITY.md`,
  `CONTRIBUTING.md`, `RELEASE_NOTES.md`, ADRs, plans and status reports.
- Inspected the public and internal OpenAPI contracts, SDK contracts,
  migrations 001–017 and the gateway/runtime/worker boundaries.
- Traced provider configuration, run lifecycle, directives/hooks, output
  publication, approvals, durable tools, RAG and authorization.
- Ran the baseline suites before changing code. See
  [testing-strategy.md](testing-strategy.md).
- Reproduced each P0 issue with a focused test or by reading both sides of the
  Go/Python contract.

## Verified defects

| Defect | Evidence | Resolution |
|---|---|---|
| Gateway and runtime provider contracts disagreed | Gateway posted a multi-profile `providerRuntimePlane`; runtime `ProviderConfig` had `extra=forbid` and returned 422. The runtime kept one provider and resolved only bare model IDs. | Runtime now accepts a versioned profile plane atomically and keeps the legacy single-provider shape. Profiles coexist; qualified `profile/model` and default bare aliases resolve explicitly. |
| Upgrade test hard-coded schema 16 | `tests/e2e/check_upgrade.py` applied through 14, asserted 16, then inserted version 17 as a fictitious future schema. Migration 017 already existed, so the assertion and insert failed. | Latest schema is derived from the migration catalog. The test upgrades 14→16→17, refuses `latest+1`, and a contract test keeps catalog, fixtures and assertions consistent. |
| Output was published before validation | `BasicAgent` and `ToolCallingAgent` yielded `response.delta` immediately, then ran `after_model` directives. Rejected content had already reached the client. Tool loops also streamed intermediate turn text. | Added centralized publication modes. Strict mode buffers and validates before any public event; direct mode is explicitly non-preventive; windowed mode is bounded and documented. Intermediate tool-loop text is never public output. |

## Suspected issues requiring reproduction

| Issue | Status | Notes |
|---|---|---|
| Slash-containing legacy model IDs can collide with a profile-qualified ID | Open | The runtime rejects the duplicate configuration instead of silently choosing. Existing installations without such a collision are compatible. This fail-safe behaviour must be documented and covered by an integration test before adding provider fallback. |
| A fresh installation with no `default` profile loses the bare model aliases once another profile is created | Open, by design | Legacy installations are backfilled to `default`; new installations should create a `default` profile when unqualified IDs are required. E2E creates `default` and `secondary` profiles to pin the intended behaviour. |
| Model-assisted evaluation and semantic memory are absent | Not a defect | Configuration validation explicitly rejects semantic memory and skills until the supporting controls exist. |

## Architectural limitations

- One gateway process and one runtime process are still the supported core
  deployment. There are no distributed leases, fencing tokens or shared
  cancellation.
- Provider fallback is not implemented. Selection is explicit and
  deterministic; no silent cross-provider retry exists.
- Output publication is centralized in the runtime agents, but agent lifecycle
  is still duplicated between `BasicAgent` and `ToolCallingAgent`. The unified
  execution engine is P1 work.
- Direct streaming cannot retract rejected content. It remains the default for
  backward compatibility; deployments that require prevention must set
  `UAI_OUTPUT_MODE=strict` and/or use strict assistant configurations.
- Windowed validation cannot prevent a pattern whose prefix was already
  released. Its guarantee is limited to the retained overlap.
- Provider discovery is bounded but not a full capability-negotiation registry.
- No project hierarchy or enforced project isolation exists yet. Ownership is
  per principal.
- There is no semantic or episodic memory, MCP client, skills package,
  declarative assistant YAML, evaluation engine, hybrid retrieval/reranking or
  distributed execution.

## Security concerns

- Retrieved documents, tool arguments/results, MCP responses and model output
  remain untrusted. Existing directive guards protect authority fields; no
  model output can grant scopes.
- Provider credentials are decrypted only into the internal control-plane
  payload. Public catalog and profile responses omit credential values.
- The output pipeline fails closed for mandatory guard errors. Direct mode
  deliberately claims no preventive content guarantee and must be documented as
  such.
- Stored event metadata is redacted; lifecycle observations contain counts, not
  prompts or output.
- Cross-project isolation is not yet available, so multi-tenant deployment is
  not advertised.

## Documentation inconsistencies found

- `docs/assistants-models.md` described a single active provider.
- `docs/acceptance-report.md` and parts of `docs/progress.md` describe the
  historical 14→15 upgrade and older test counts. They remain historical
  records; current evolution evidence is in this directory.
- The internal OpenAPI contract did not include the assistant `output_mode`
  field until the runtime and gateway changes were made.
- Some older milestone status pages say “complete” without distinguishing
  implemented from verified. This programme uses the explicit vocabulary in
  [README.md](README.md).

## Functionality that must be preserved

- Public `/v1` behaviour, SSE event names/order and idempotent replay.
- Assistant rehydration from immutable version snapshots.
- Bare model IDs for legacy assistants, backed by the `default` profile after
  migration 017.
- Durable tool execution, approvals and effect journal semantics.
- Retrieval provenance, citations and index-version filters.
- Existing credentials, ownership, audit and secret-redaction behaviour.
- Single-instance Docker Compose deployment without mandatory Redis.
