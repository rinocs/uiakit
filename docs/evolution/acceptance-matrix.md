# Acceptance matrix

P0 acceptance criteria from the evolution brief. “Verified” means an executed
test or inspection command produced evidence; “Gap” means the behaviour is
implemented but the stated test was not written or executed.

## P0-01 — Provider control plane

| Criterion | Status | Evidence |
|---|---|---|
| Two or more profiles coexist | Verified | `TestProviderProfile…` Go tests; E2E `default` + `secondary`; `test_provider_control.py` |
| Assistants use different providers concurrently | Verified | E2E two assistants on two fixture containers, distinct reply labels |
| Duplicate model names unambiguous | Verified | Runtime plane rejects colliding qualified/bare references; qualified `secondary/test` routes to secondary |
| Invalid update preserves prior plane | Verified | All-or-nothing `make_plane_active`; runtime tests cover invalid profile/ref/capability |
| Stale revisions cannot overwrite newer | Verified | Go stale `If-Match` 412; runtime ignores older revisions |
| In-flight runs keep snapshots | Verified by design + unit inspection | Run captures `ActiveProvider`; no mutable swap; `resolve` is snapshot-local |
| Credentials never public | Verified | Public catalog/profile views omit secrets; runtime state redacts; E2E checks no raw keys in profile list |
| Single-provider installs work | Verified | Legacy `ProviderConfig` path and bare IDs; runtime suite + E2E default profile |
| Config survives restarts | Verified | E2E restarted phase reads profiles and replays |
| Internal OpenAPI matches both implementations | Verified | `make test-contracts`, regenerate check |

Remaining gap: an explicit concurrent in-flight swap test that pauses a provider
response, updates profiles, and asserts the old route completes was not added.
The immutable snapshot is unit-inspected, not race-tested.

## P0-02 — Upgrade tests

| Criterion | Status | Evidence |
|---|---|---|
| Tests pass against current catalog | Verified | `make e2e-upgrade` exit 0 |
| Future migrations need no manual assertion edit | Verified | `LATEST_SCHEMA` derived; contract test |
| Legacy provider config migrated | Verified | Migration 017 backfill inspected; E2E upgrade includes profile/config data |
| Assistant model refs remain valid | Verified | `default/<model>` alias validation; E2E |
| Conversation/run data intact | Verified | E2E data preservation and SSE replay |
| Future DB rejected | Verified | `LATEST_SCHEMA + 1` refusal |
| Does not corrupt developer DB | Verified | Disposable Compose volume; cleanup |

## P0-03 — Output publication

| Criterion | Status | Evidence |
|---|---|---|
| Strict rejected content never sent | Verified | `test_strict_rejection_is_not_streamed`, `test_runtime_strict_rejection…` |
| Rejected content not replayable | Verified | Runtime rejection never persists completion; E2E replay of accepted streams |
| Failed validation not in history | Verified | Directive rejection path recorded as failed run; existing history guards |
| Windowed cross-boundary within documented guarantee | Verified | Overlap secret test; documented prefix limitation |
| Structured output validated first | Verified | `test_structured_output_is_validated_before_publication` |
| Direct clients still work | Verified | Existing agent loop tests + E2E |
| Exactly one terminal event | Verified | Agent loop tests assert one completed/failed event |
| Cancellation releases buffers/provider | Partially verified | Existing cancellation closes provider; publisher holds execution-local buffer. No explicit large-buffer cancellation test |
| Mandatory policies cannot be disabled | Verified | Effective-mode strictest; directive registry mandatory guards |

Gaps: explicit guard-timeout, guard-exception, slow-consumer and client-
disconnect publication tests; strict assistant full-stack E2E. These are
recorded, not claimed as passing.

## P0-04 — Provider integration tests

| Criterion | Status | Evidence |
|---|---|---|
| Real gateway/runtime boundary | Verified | Docker E2E, no Go/Python mock |
| Two independent HTTP providers | Verified | `mock-provider`, `mock-provider-b` |
| Routing/correct model | Verified | `secondary/test` reply label |
| Disable/delete restrictions | Partially verified | Go profile tests; E2E creates only |
| Restart/pending recovery | Verified | E2E restarted phase |
| Provider failure isolation | Verified | Existing provider error checks; not a dedicated two-provider outage test |

## P1-01 — Unified execution engine

| Criterion | Status | Evidence |
|---|---|---|
| Text-only and tool-calling behavior compatible | Verified | Existing 368+ runtime tests and E2E agent flows after wrapper refactor |
| Shared lifecycle has one implementation | Verified by inspection | `ExecutionEngine._execute` owns lifecycle; agents are preflight wrappers |
| Public SSE semantics compatible | Verified | Existing event-order and one-terminal-event tests |
| Strategies cannot publish unvalidated output | Verified | Strategies yield text; `test_engine.py` mandatory transformation; strict emits only accepted bytes |
| Mandatory policies consistent across strategies | Verified | Engine calls the same directive pipeline and publisher for both strategies |
| Cancellation/cleanup under provider and tool failure | Verified | Existing cancellation tests; explicit stream close in strategies and engine |
| Conformance suite shared by strategies | Partial | Chat/tool tests exercise shared engine, but no parameterized conformance suite exists |

## P1-04 — Declarative assistant YAML

| Criterion | Status | Evidence |
|---|---|---|
| Valid import/export without semantic loss | Verified | `test_export_round_trip…`; normalized payload equality |
| Invalid configurations rejected actionably | Verified | Schema, duplicate key, alias, size, unsafe tag and strategy/tool tests |
| Existing `/v1/assistants` clients continue | Verified | No gateway schema change; CLI uses existing endpoints |
| Unsupported features fail explicitly | Verified | Unknown fields and unsupported strategies/directives excluded by strict schema |
| YAML and console use same validation/versioning | Partial | CLI validates locally then calls the same gateway API; console editor is not integrated |
| Changes do not mutate run snapshots | Verified by architecture | Assistant version snapshots are unchanged; YAML has no run path |
| Exported configuration excludes secrets | Verified | Schema has no credential fields; export excludes identity only |

## P1-03 — Provider adapter registry

| Criterion | Status | Evidence |
|---|---|---|
| New adapters registered without engine changes | Verified | `test_registry_accepts_custom_adapter`; engine imports no concrete adapter |
| Capability negotiation explicit | Verified | `require()` rejects unsupported capabilities before publication |
| Deterministic provider selection | Verified | Profile-qualified routes from P0-01; registry selects only by configured kind |
| Unsupported capabilities fail explicitly | Verified | `capability_not_supported`, `provider_kind_not_supported` tests |
| Concurrent runs use immutable snapshots | Verified | P0-01 `ActiveProvider` snapshot; no mutable registry state in runs |
| HTTP client cleanup | Verified | Existing provider/transport closure and cancellation tests |
| Reusable adapter conformance suite | Partial | Registry contract tests exist; no shared black-box adapter suite |
| Typed content, embeddings, reranking, fallback | Not started | Deliberately not advertised |

## P2-01 — Deterministic evaluation library

| Criterion | Status | Evidence |
|---|---|---|
| Versioned datasets | Verified | `EvaluationDataset` requires name and integer version; strict loading tests |
| Baseline/candidate comparison | Verified | `evaluate_dataset` + `compare_reports` tests |
| Regressions visible | Verified | Case pass delta and regressions/improvements lists |
| Deterministic evaluation without providers | Verified | Library has no provider/client dependency; 5 tests |
| Model-assisted scores identified as such | Not started | No judge implemented or advertised |
| Evaluation failures usable in CI | Partial | JSON-safe report objects exist; no CLI/CI command |
| No real mutating tools by default | Verified | Runner only consumes observations; never executes tools |
| Project isolation and retention | Not started | No persistence or API |

## P0 release gate

| Gate | Status |
|---|---|
| `make test` (documented venv PATH) | Verified, exit 0 |
| `make build-packages` | Verified, exit 0 |
| `make test-console-browser` | Verified, 27 passed |
| `make e2e` | Verified, exit 0 |
| `make e2e-upgrade` | Verified, exit 0 |
| `make e2e-two-instances` | Verified, exit 0 |
| `make e2e-restore` | Verified, exit 0 |

Live-provider interoperability (Ollama or an external OpenAI-compatible
service) was not executed and is not claimed.
