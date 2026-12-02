# Evolution programme

This section is the durable record for the production-readiness evolution of
Universal AI Kit. It complements, and does not replace, the canonical
architecture, API, security and operations documentation.

The programme is incremental. A capability is only marked **VERIFIED** when the
implementation, contracts, tests, documentation and migration behaviour have been
checked in this workspace. Anything not executed is recorded as **BLOCKED** or
**NOT_STARTED**, never as passing.

## Documents

| Document | Purpose |
|---|---|
| [baseline-assessment.md](baseline-assessment.md) | Verified defects, suspected issues, architectural limits, missing capabilities and preserved functionality |
| [architecture.md](architecture.md) | The current Go/Python architecture and the P0 security and provider decisions |
| [roadmap.md](roadmap.md) | Milestone order, dependencies and current status |
| [implementation-status.md](implementation-status.md) | Task-by-task status and evidence |
| [acceptance-matrix.md](acceptance-matrix.md) | P0 acceptance criteria and their evidence |
| [risk-register.md](risk-register.md) | Open risks, severity and mitigation |
| [compatibility-policy.md](compatibility-policy.md) | `/v1`, model identifiers, persistence and SSE compatibility rules |
| [testing-strategy.md](testing-strategy.md) | Test layers, commands and actual results |
| [declarative-config.md](declarative-config.md) | Versioned assistant YAML, CLI and validation limits |
| [evaluation.md](evaluation.md) | Deterministic versioned evaluation contracts and metrics |
| [licensing-assessment.md](licensing-assessment.md) | SPDX/license options and approval plan; not legal advice |
| [final-report.md](final-report.md) | Area-by-area status, executed gates, limitations and next work |

## Status vocabulary

- **NOT_STARTED** — no implementation.
- **IN_PROGRESS** — implementation or verification under way.
- **IMPLEMENTED** — code and focused tests exist; broader verification may remain.
- **VERIFIED** — acceptance criteria and required gates have been executed.
- **BLOCKED** — cannot proceed because a prerequisite or environment capability is missing.

## Evidence snapshot

Evidence date: 2026-12-02. Reference checkout: `54c9d654af0e39223a726900bcef29d267cd58bb`
plus the working-tree changes recorded in [implementation-status.md](implementation-status.md).
Docker, PostgreSQL 17, Chromium/Playwright, Go, Python, Node, PHP and Composer
were available locally.

P0 stabilization is **VERIFIED**. The unified execution engine, declarative
assistant YAML and provider adapter registry are implemented. Typed lifecycle
stages, durable checkpoints, projects, retrieval/memory upgrades and distributed
execution are not started. The deterministic evaluation library is implemented
without a hosted service or project isolation.
