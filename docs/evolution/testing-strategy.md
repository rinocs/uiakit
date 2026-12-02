# Testing strategy and evidence

## Layers

| Layer | Location | Runs |
|---|---|---|
| Unit | `apps/gateway/*_test.go`, `apps/runtime/tests/`, `apps/worker/tests/`, SDK/widget tests | fast, no external services |
| Contract | `tests/contracts/`, OpenAPI/SDK generators, migration catalog check | `make test-contracts` |
| Security | `tests/security/` | `make test-security` |
| Integration/E2E | Docker Compose fixture stack, two provider fixtures, PostgreSQL, Qdrant | `make e2e` |
| Upgrade/restore | disposable PostgreSQL volumes and stack restart | `make e2e-upgrade`, `e2e-restore` |
| Two instances | gateway/runtime restart and reconciliation | `make e2e-two-instances` |
| Browser | Playwright against the console | `make test-console-browser` |
| Release | packaging and release checks | `make test-release`, `make release-dry-run` |

## P0 evidence (executed 2026-12-02)

Environment prerequisites that are easy to miss:

- Runtime tests need the repository virtualenv:
  `PATH="$PWD/apps/runtime/.venv/bin:$PATH"`.
- PHP SDK tests need `composer install` in `packages/sdk-php`.
- Playwright needs `npx --prefix apps/console playwright install chromium`.
- Docker is required for E2E; live model providers are not.

Commands and actual results:

```text
PATH="$PWD/apps/runtime/.venv/bin:$PATH" make test   exit 0
  Go race/vet                                        pass
  runtime pytest                                     386 passed, 3 skipped (current)
  worker                                             10 passed
  contracts/security/release                         pass
  TypeScript SDK                                     17 tests
  FastAPI integration                                39 tests
  console unit                                       7 tests
  PHP SDK                                            20 tests, 257 assertions
make build-packages                                  exit 0
make test-console-browser                            exit 0, 27 passed
make e2e                                             exit 0, all checks passed
make e2e-upgrade                                     exit 0
make e2e-two-instances                               exit 0
make e2e-restore                                     exit 0
```

`make e2e` covered, among others: auth/credentials, integrations, OTel wiring,
version snapshots, directives, builtins, tools, plugins, knowledge bases,
documents/deletion, worker ingestion, RAG, agents, approvals, durable tool
executions, mutating hook metadata, two provider profiles, restart persistence,
plugin isolation, crash recovery and a performance workload.

Live-provider tests were not run. No credential was exposed for CI.

## P1 evidence (executed 2026-12-02)

- Unified engine: `apps/runtime/tests/test_engine.py` verifies mandatory
  `after_model` transformation, strict publication order and failure terminal
  semantics. Existing chat/tool-loop/directive/cancellation suites pass.
- Declarative YAML: `apps/runtime/tests/test_declarative.py` covers
  YAML/JSON canonical equivalence, duplicate keys, aliases, unknown fields,
  credentials, unsafe tags, size limits, strategy/tool consistency, export and
  CLI validation.
- Full runtime suite after P1 slices: 386 passed, 3 skipped.
- `make docs` (system Python with MkDocs installed) exits 0; running it through
  the runtime venv fails because MkDocs is not installed there.

## P1/P2 evidence (executed 2026-12-02)

- Provider adapter registry: 6 focused tests cover custom adapter registration,
  unknown kinds, capability rejection, duplicate/invalid adapters and built-in
  OpenAI/Ollama capability differences.
- Output failure paths: mandatory `after_model` exception and timeout mapped to
  fail-closed `directive_failed`; strict buffering cancellation closes the
  strategy.
- Deterministic evaluation: 5 tests cover strict dataset validation, normalized
  output, schema failures, forbidden content/tools/policy/citations, retrieval
  metrics, sequential execution and report comparison. The library has no API,
  persistence, project isolation or LLM judge; see
  [evaluation.md](evaluation.md).

## Known gaps recorded honestly

- No dedicated strict-assistant full-stack E2E; runtime strict publication and
  directive rejection paths are tested.
- No slow-consumer/client-disconnect publication test.
- No paused-provider concurrent profile-swap test.
- No two-provider outage/failure-isolation scenario beyond existing provider
  error tests.
- Provider disable/delete E2E depth is limited to Go tests.
- No performance baseline comparison before/after P0; only the existing
  workload check ran.
- Evaluation is a library only: no dataset storage, retention, project scoping,
  API, jobs or judge.

These gaps are listed in the acceptance matrix and risk register. They are not
counted as passes.

## Rules for future milestones

1. Write a failing regression test before the fix when behaviour is observable.
2. Run the focused test, then the broader package suite, then the P0 gate.
3. Never disable or skip an existing test to make a suite pass.
4. Report skipped optional-service tests explicitly.
5. Distinguish measured from estimated usage/cost in tests and reports.
6. External effects in tests use safe fixtures unless explicitly authorized.
7. New migrations extend the catalog; update the consistency contract, not
   historical assertions.
8. Any new public field updates OpenAPI, generated SDKs, console types and docs
   in the same change.
