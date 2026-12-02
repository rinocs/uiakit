# Final acceptance report

Date: 2026-12-02. This report covers the working tree, not a published release.
No commit, push, package publication, image publication, license change or
production deployment was performed.

The authoritative evidence for each milestone is
[implementation-status.md](implementation-status.md); this page is the
area-by-area summary requested by the programme brief.

## Status summary

| Area | Status | Evidence | Main limitation |
|---|---|---|---|
| Provider contract | VERIFIED | Two profiles, qualified routes, atomic plane, revisions, redaction; Go/runtime tests; E2E | No fallback; ambiguous collisions rejected |
| Upgrade compatibility | VERIFIED | `make e2e-upgrade` 14→16→17, future refusal and data preservation; migration contract test | Not rerun after the later P1/P2 library changes; migrations unchanged |
| Output security | VERIFIED for runtime paths | Direct/windowed/strict publisher, strict rejection, timeout/exception, transformation, cancellation; 386 runtime tests | Direct mode is not preventive; no strict-assistant full-stack E2E, slow-consumer/disconnect tests |
| Provider E2E | VERIFIED | Docker stack with two independent HTTP fixtures, restart/replay | No live Ollama/external provider run |
| Unified runtime | VERIFIED | `ExecutionEngine`, `ChatStrategy`, `ToolCallingStrategy`; existing and new tests; `make e2e` | No parameterized third-party conformance suite |
| Lifecycle pipeline | NOT_STARTED | Existing `before_model`/`after_model` directives only | Typed stages, middleware/guards/hooks and mandatory ordering absent |
| Provider registry | PARTIAL | Adapter registry with capability negotiation and OpenAI/Ollama factories; focused tests | No typed content, embeddings/reranking operations, fallback or original adapter conformance suite |
| YAML configuration | VERIFIED | Strict `uai/v2alpha1`, safe parser, hash, CLI validate/diff/apply/export; 6 tests | No console editor; directives/skills/unsupported strategies rejected |
| Durable execution | PARTIAL | Existing approvals, durable tool journal, restart/recovery E2E | No full checkpoint state machine, generic pause/resume, effect reconciliation |
| MCP and skills | NOT_STARTED | — | No MCP client or skill package loader |
| Hybrid RAG | NOT_STARTED | Existing dense Qdrant retrieval preserved | No sparse/RRF/reranker configuration |
| Context and memory | PARTIAL | Conversation memory, bounded working memory, existing trust protections | No context engine, semantic/episodic memory or summarization |
| Project isolation | NOT_STARTED | — | Single-tenant only; do not advertise multi-tenancy |
| Evaluation | PARTIAL | Deterministic versioned dataset library, metrics and comparison; 5 tests | No API, persistence, projects, jobs, judge or CLI/CI command |
| LLMGateway integration | NOT_STARTED | — | No boundary or fixture tests |
| Distributed execution | NOT_STARTED | — | No leases, fencing, replicas, outbox or distributed cancellation |
| Licensing assessment | COMPLETE (assessment only) | [licensing-assessment.md](licensing-assessment.md) | Requires owner authorization and legal review; nothing relicensed |

## Executed gates

These results were observed in this workspace. Commands that were not run after a
change are not claimed as current evidence for that change.

| Command | Result | Notes |
|---|---|---|
| `PATH="$PWD/apps/runtime/.venv/bin:$PATH" make test` | exit 0 | Runtime 386 passed, 3 skipped; Go race/vet, worker 10, TS 17, FastAPI 39, console 7, PHP 20/257, contracts/security/release pass |
| `make build-packages` | exit 0 | SDK/console builds and metadata |
| `make test-console-browser` | 27 passed | Last run before the P1/P2 library changes; console code unchanged |
| `make e2e` | exit 0 | Ran again after the provider registry and evaluation library; all fixture checks and performance workload passed |
| `make e2e-upgrade` | exit 0 | Last run after the P0 migration repair; migration 017 unchanged since |
| `make e2e-two-instances` | exit 0 | Last run in the P0 gate |
| `make e2e-restore` | exit 0 | Last run in the P0 gate |
| `make docs` | exit 0 | MkDocs warnings list pre-existing unlisted `docs/superpowers` pages only |

Environment prerequisites: runtime tests need the repository virtualenv on
`PATH`; PHP tests need `composer install`; Playwright needs its Chromium
download; Docker is required for E2E. The bare system Python lacks pytest and
MkDocs, which is an environment issue rather than a product result.

## Security posture

Implemented and tested boundaries:

- The model is never an authorization authority; directives protect scopes,
  grants, policy and tool authority.
- Assistant configuration cannot weaken the host output mode; structured output
  forces strict publication.
- Strict rejection never becomes a public delta or a completed assistant
  response; tool-loop intermediate text is not published.
- Provider credentials are encrypted or environment-backed and redacted from
  catalogs, state views, errors and logs tested by the provider suites.
- Provider-plane replacement is atomic; invalid or stale updates preserve the
  working plane.
- Tool execution remains server-authorized, bounded and approval-aware.

Not claimed:

- Direct output mode does not prevent rejected text from being streamed; use
  strict mode where prevention is mandatory.
- Windowed mode cannot detect a pattern whose prefix was already released.
- Prompt-injection classifiers are not a complete defense; authorization
  boundaries remain authoritative.
- No multi-tenant isolation, MCP egress isolation, distributed lease fencing or
  semantic-memory poisoning defenses exist because those features are absent.

## Compatibility

- Existing `/v1` assistant, conversation, run, SSE and replay contracts remain
  in use; `output_mode` is additive with a direct default.
- Existing single-provider configurations still work through the legacy shape;
  multiple profiles add qualified `profile/model` references and default bare
  aliases.
- Assistant versions remain immutable snapshots; YAML uses the existing version
  API.
- New database migration work is forward-only. No released migration was edited.
- Generated TypeScript types were regenerated for `output_mode`; the SDK contract
  check passes.
- GPL-3.0-only remains in force; the licensing assessment is not a change.

## Remaining risks

The ranked register is [risk-register.md](risk-register.md). Highest-impact open
items: no project isolation, no distributed leases/fencing, direct mode is
non-preventive, and most P2/P3 capabilities are not implemented. The repository
must not be described as a complete implementation of the full programme brief.

## Recommended next work

1. Typed lifecycle/policy stages with shared conformance tests (finish M2).
2. Guard publication against slow consumers/disconnects and add a strict
   assistant full-stack E2E.
3. Durable checkpoints and generic pause/resume before MCP or long-running
   agents.
4. Project isolation and its authorization matrix before hosted evaluation,
   shared memory or multi-tenant deployment.
5. Evaluation API/persistence and CI command after project isolation.
6. Retrieval, memory, LLMGateway and distributed milestones in roadmap order.
