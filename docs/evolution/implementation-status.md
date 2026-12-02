# Implementation status

Status as of 2026-12-02. No Git commit, push, release or package publication was
performed during this work. Existing uncommitted user documentation and example
files were preserved.

## P0-01 — Provider control plane

**Status: VERIFIED**

Implemented:

- `apps/runtime/uai_runtime/provider_control.py`
  - `ProviderPlane`, `ProviderProfile`, `ProviderProfileState`;
  - all-or-nothing `make_plane_active`;
  - immutable `ActiveProvider` snapshots and exact `resolve(model)`;
  - qualified IDs plus default bare aliases;
  - legacy single-config parsing and `make_active`;
  - monotonic revision replacement and reconciliation retry.
- `apps/runtime/uai_runtime/app.py`
  - internal apply accepts both plane and legacy shapes;
  - each run resolves its route from its captured snapshot.
- Gateway integration already present and completed:
  - migration 017 and transactional profile store;
  - profile CRUD, optimistic concurrency, encrypted/environment credentials;
  - desired/applied revision reporting;
  - catalog synchronization spanning profiles;
  - assistant model validation across profiles.
- `apps/gateway/models.go` and `apps/gateway/assistant_store.go` raise the model
  catalog cap from 50 to 1050 and the internal catalog read limit to 4 MiB.

Evidence:

- 14 focused provider-control tests pass.
- Go tests cover profile validation, concurrency, stale revisions, secret
  redaction and catalog limits.
- E2E creates `default` and `secondary` profiles pointing at two independent
  provider containers, runs assistants concurrently, restarts the stack and
  verifies persistence and replay.

Known limits:

- No provider fallback.
- Duplicate qualified references are rejected; no silent disambiguation.
- A fresh installation without a `default` profile has no bare aliases.

## P0-02 — Upgrade test repair

**Status: VERIFIED**

Changed:

- `tests/e2e/check_upgrade.py` derives `LATEST_SCHEMA` from
  `apps/gateway/migrations/*.sql`, upgrades 14→16→17, uses `LATEST_SCHEMA + 1`
  as the unsupported future version, and preserves data/replay checks.
- `tests/contracts/check_migrations.py` verifies contiguous versions, one
  matching `schema_migrations` insert per file, the upgrade fixture floor and
  that historical versions precede the latest.
- `make test-contracts` runs the migration consistency check.

Evidence: `make e2e-upgrade` exit 0 with
`{old_schema:14, pre_provider_schema:16, new_schema:17,
newer_schema_refused:true}` and verified assistant/conversation/run/replay data.
`make e2e-restore` exit 0.

## P0-03 — Validate before publication

**Status: VERIFIED for direct, windowed and strict runtime paths**

Implemented:

- `packages/core/src/uai_core/output.py`: publication modes, effective-mode
  precedence, bounded publisher, transformed-output result, limit errors.
- `BasicAgent` and `ToolCallingAgent` publish through the centralized publisher.
- `UAI_OUTPUT_MODE` host policy; assistant `output_mode` is additive and cannot
  weaken the host.
- Structured output forces strict mode.
- Intermediate agent turn text is not published.
- Model-completion observation is emitted before output acceptance, preserving
  lifecycle ordering without exposing rejected bytes.
- Gateway validates the assistant field; public/internal OpenAPI and TypeScript
  generated types include it.

Evidence:

- Runtime suite at P0 close: 366 passed, 3 skipped; current suite: 386.
- Focused tests cover host precedence, strict rejection, direct non-prevention,
  window overlap, Unicode boundaries, size limits, structured output and
  intermediate confidentiality.
- E2E directive rejection, history guards, replay and terminal-event checks pass.
- `make test` passes the regenerated SDK contract.

Limits:

- Direct mode is not preventive by definition.
- Windowed mode only detects patterns within its retained overlap.
- No dedicated full-stack strict assistant scenario yet; runtime and direct
  directive paths are covered. This is recorded as a test gap, not a pass.

## P0-04 — Provider-profile integration tests

**Status: VERIFIED**

Implemented:

- Second independent fixture `mock-provider-b` with distinguishable output.
- Runtime egress allowlist includes both fixtures.
- E2E profile creation, catalog checks, assistant creation, stream/replay,
  restart persistence, secret redaction and concurrent assistant use.

Evidence: `make e2e` exit 0, including `E2E initial`, `E2E restarted`,
gateway/runtime crash recovery and performance workload. Live Ollama/external
provider tests were not run; fixture results are reported separately.

## P0 release gate

| Command | Result |
|---|---|
| `PATH="$PWD/apps/runtime/.venv/bin:$PATH" make test` | PASS, exit 0 |
| `make build-packages` | PASS, exit 0 |
| `make test-console-browser` | PASS, 27 tests |
| `make e2e` | PASS, exit 0 |
| `make e2e-upgrade` | PASS, exit 0 |
| `make e2e-two-instances` | PASS, exit 0 |
| `make e2e-restore` | PASS, exit 0 |

Bare `make test` without the documented virtualenv path fails at
`python -m pytest` because the system Python has no pytest. This is an
environment setup requirement documented in `CONTRIBUTING.md`, not a product
defect.

## P1-01 — Unified execution engine

**Status: VERIFIED for chat and tool-calling strategies**

Implemented:

- `apps/runtime/uai_runtime/execution.py` owns run lifecycle, budgets,
  cancellation/deadline, model invocation, tool invocation boundaries, output
  validation, publication, usage, telemetry, terminal events and cleanup.
- `ChatStrategy` and `ToolCallingStrategy` live in
  `apps/runtime/uai_runtime/strategies.py`; strategies yield candidate text only
  and cannot emit SSE events or bypass the publisher.
- `BasicAgent` and `ToolCallingAgent` are thin preflight wrappers around the
  engine. Existing public event ordering and tool-loop behavior are preserved.
- `after_model` directives may now transform accepted output; strict mode
  publishes the transformed text. Windowed mode rejects transformations that
  would require rewriting already-released windows.
- Provider and strategy generators are explicitly closed on client disconnect
  and cancellation.

Evidence:

- Runtime suite at P1-01 close: 374 passed, 3 skipped; current suite: 386.
- `apps/runtime/tests/test_engine.py` asserts strict acceptance/transformation,
  a single terminal event and failure normalization.
- Existing chat/tool conformance, directive, cancellation, budget and
  output-publication tests remain green.

Limits:

- Lifecycle stages beyond `before_model`/`after_model` are not implemented.
- Strategies are internal, trusted code; there is no third-party strategy
  loading.
- Workflow and multi-agent strategies are intentionally absent.

## P1-03 — Provider registry

**Status: PARTIAL**

Implemented:

- `apps/runtime/uai_runtime/provider_registry.py` registers adapters by provider
  kind with explicit capabilities and a factory. `provider_control.py` selects
  adapters through the registry; it does not construct concrete providers.
- Built-in registrations: `openai-compatible` (chat, streaming, tool calling,
  structured output) and `ollama` (chat, streaming). Unknown kinds and
  unsupported model capabilities fail before the plane is published.
- Focused tests prove that a new adapter can be registered without changing the
  execution engine and that capability errors remain explicit.

Limits: typed multimodal content blocks, embeddings/reranking operations,
provider fallback, routing policy and adapter conformance fixtures are not
implemented. A new built-in provider still requires a factory function, but not
an execution-engine change.

## P1-04 — Declarative assistant YAML

**Status: VERIFIED for the implemented assistant schema**

Implemented:

- `packages/core/src/uai_core/declarative.py`: `uai/v2alpha1` Assistant
  documents, strict Pydantic schema, safe YAML/JSON parsing, duplicate-key and
  alias rejection, bounded size/depth/nodes, canonical JSON hash, validation
  through the authoritative `AssistantConfig`, export round-trip.
- `packages/core/src/uai_core/cli.py`: `uai validate`, `diff`, `apply`,
  `export`, `schema`.
- `PyYAML==6.0.3` added to runtime requirements.

Evidence: 6 declarative tests pass, including YAML/JSON equivalence, duplicate
keys, aliases, unsafe tags, credentials/unknown fields, strategy/tool
consistency and export; CLI validation exercised in a subprocess.

Limits:

- Schema intentionally omits directives, skills and unsupported execution
  strategies.
- `apply` requires an existing `/v1` API token with `assistants:write`; the CLI
  does not implement server-side dry-run beyond local validation.
- No console editor integration yet.

## P2-01 — Deterministic evaluation library

**Status: PARTIAL**

Implemented in `packages/core/src/uai_core/evaluation.py`: versioned dataset and
case contracts, strict/bounded loading, exact and normalized output checks, JSON
Schema validation, expected/forbidden tool calls, policy decisions, forbidden
content, citation checks, retrieval metrics, a sequential runner and report
comparison. Six focused tests pass; the current runtime suite is 386 passed,
3 skipped.

Limits: no persistence, API, background jobs, project isolation, artifact
retention, LLM judge, cost estimation or console integration. The library never
executes models or tools. See [evaluation.md](evaluation.md).

## P1-02, P1-05 and later

The typed multi-stage lifecycle pipeline, durable full-loop checkpoint/resume,
MCP, skills, projects, hybrid retrieval, semantic memory, LLMGateway integration
and distributed execution are **NOT_STARTED**. Existing approval/durable tool
execution covers narrower flows and is not the full P1-05 checkpoint contract.
Their roadmap status is authoritative; do not infer implementation from the
slices above.

## Licensing assessment

**Status: COMPLETE (assessment only)**

`docs/evolution/licensing-assessment.md` records the current GPL-3.0-only state,
the candidate component matrix, copyright/contributor checks, compatibility and
distribution considerations, SBOM/notice work and a conditional plan. No license
or package metadata was changed. Owner authorization and legal review remain
mandatory.

## Final report

`docs/evolution/final-report.md` summarizes every requested area, the executed
gates, environment caveats and residual risks. It does not mark P1-02, P1-05,
MCP, skills, projects, hybrid retrieval, semantic memory, LLMGateway or
distributed execution as implemented.
