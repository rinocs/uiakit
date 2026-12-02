# Roadmap

Milestones are ordered by technical dependency, not only by priority label.
Every milestone must leave a deployable repository and an executable test gate.

| Milestone | Scope | Status |
|---|---|---|
| 0 — Baseline | Repository inspection, reproduction, architecture and risk assessment | VERIFIED |
| 1 — Stabilization | Multiprovider contract, upgrade tests, secure output publication, provider-profile E2E | VERIFIED |
| 2 — Runtime foundation | Unified execution engine, lifecycle/policy pipeline, provider registry, declarative assistant YAML | IN_PROGRESS (engine, YAML and adapter registry implemented; typed lifecycle pipeline missing) |
| 3 — Durable agents | Checkpoints, pause/resume, approval binding, MCP, skills | NOT_STARTED |
| 4 — Application isolation | Evaluation engine, projects, resource isolation, authorization matrix | IN_PROGRESS (deterministic evaluation library only; projects absent) |
| 5 — Knowledge and context | Hybrid retrieval, reranking, context engine, semantic memory | NOT_STARTED |
| 6 — External integrations | Optional LLMGateway boundary and interoperability tests | NOT_STARTED |
| 7 — Distributed execution | Leases, fencing, recovery, horizontal replicas, optional Redis | NOT_STARTED |
| 8 — Release readiness | Licensing assessment, full regression, upgrade/restore, final acceptance report | IN_PROGRESS (assessment recorded; no release actions) |

## Milestone 1 gates

All of the following executed successfully in this workspace:

```bash
PATH="$PWD/apps/runtime/.venv/bin:$PATH" make test
make build-packages
make test-console-browser
make e2e
make e2e-upgrade
make e2e-two-instances
make e2e-restore
```

Evidence and exact results are in
[implementation-status.md](implementation-status.md) and
[testing-strategy.md](testing-strategy.md).

## Milestone 2 entry conditions

- P0 gate green. **Met.**
- Provider profile integration tests use the real gateway/runtime boundary.
  **Met.**
- Output publication prevents strict-mode leakage and preserves direct
  compatibility. **Met for the implemented paths.**
- No unresolved critical provider or migration regression. **Met.**

Milestone 2 work starts with the unified execution engine and must not bypass
the P0 publication boundary. The unified engine, declarative assistant YAML and
provider adapter registry are implemented. The typed multi-stage lifecycle
pipeline remains open. The registry retains immutable snapshots and the explicit
no-fallback behaviour; new adapter kinds require a registered factory, not an
execution-engine change.

## Deliberate non-goals

- Kubernetes, Kafka, Temporal or mandatory Redis for the default deployment.
- Multi-agent orchestration merely for architectural symmetry.
- Claiming exactly-once external effects.
- Advertising multimodal, semantic memory, MCP or skills before the related
  storage, authorization and validation paths exist.
- Relicensing without explicit owner authorization.
