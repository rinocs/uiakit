# Universal AI Kit 0.1.0 — release candidate

Date: 2026-10-26. This is a local, unpublished release candidate.

## Unreleased working-tree changes (after the 0.1.0 RC)

These changes are not part of the published 0.1.0 artifacts. No commit, push,
package publication, image publication or license change was made.

- Provider control plane: multiple named provider profiles, qualified
  `profile/model` routes, atomic desired/applied replacement, monotonic
  revisions, encrypted/environment credentials, catalog synchronization and a
  provider adapter registry. Legacy single-provider configuration remains
  accepted.
- Output publication: bounded direct/windowed/strict modes, mandatory
  `after_model` validation, strict transformation, fail-closed guard
  timeout/exception handling and no publication of intermediate agent text.
- Runtime: unified execution engine for chat and tool-calling strategies;
  strategies yield candidate text and cannot publish SSE directly.
- Configuration: strict `uai/v2alpha1` assistant YAML/JSON with safe parsing,
  canonical hashes and `uai validate|diff|apply|export|schema`.
- Evaluation: deterministic, versioned dataset/result library with schema,
  tool, policy, citation and retrieval metrics. No hosted evaluation service.
- Migrations/upgrades: 14→16→17 fixture, future-schema refusal and migration
  catalog consistency test. No released migration was edited.
- Documentation: `docs/evolution/` assessment, architecture, roadmap, status,
  acceptance, risks, compatibility, testing, evaluation, licensing and final
  report.

Known limits remain: no project isolation, MCP, skills, semantic memory,
hybrid retrieval, LLMGateway integration, distributed execution, LLM judge or
full durable checkpoint engine. Direct output mode is not preventive.

Validation performed in this working tree: `make test` exit 0 (runtime 386
passed, 3 skipped), `make build-packages` exit 0, `make e2e` exit 0,
`make test-console-browser` 27 passed, `make docs` exit 0. P0 upgrade,
two-instance and restore gates passed before the later P1/P2 library changes;
their migrations and deployment paths were unchanged.

## What it includes

- Go gateway, Python runtime, ingestion worker and SvelteKit console.
- Chat/SSE with persistence, idempotent replay, erase and recovery.
- Versioned assistants, built-in directives, trusted/isolated plugins, HTTP tools
  with approvals and audits.
- Knowledge base, upload, parsing, chunking, embedding, Qdrant, RAG and citations
  verifiable with page/offset.
- Secret file/rotation, rate limit bounded, egress allowlist, CORS widget,
  retention/deletion, backup/restore, OpenTelemetry and security matrix.
- TypeScript, Go and PHP SDK, Web Component widgets, Laravel integration.
- Capacity/recovery baseline and deployment, upgrade and rollback runbooks.

## Gate

All required gates are green: `make test`, `make build-packages`,
`make e2e`, `make e2e-upgrade`, `make e2e-two-instances`, `make e2e-restore`,
browser 13/13, security matrix, dry-run release. The detail and residual limits
They are in [docs/acceptance-report.md](acceptance-report.md).

## Artifacts

The local bundle in `release/` contains:

- `manifest.json` and `SHA256SUMS`;
- `sbom.cdx.json` (CycloneDX 1.5) and `THIRD_PARTY_NOTICES.md`;
- SDK/plugin packages (`packages/`);
- gateway/runtime/worker/console/isolated-plugin images in tar (`images/`) with
  `images.json` (tag, image ID, hash);
- release notes and acceptance report.

Image/tag: `0.1.0`. Registry publishing, npm/Composer and deployment
public are not executed by this release.

## Upgrades and rollbacks

See [docs/upgrades.md](upgrades.md). Migrations are forward-only; a
database with schema newer than the binary is rejected. Rollback with scheme
non-reversible requires `deploy/restore.sh --reset-target`, explicitly
destructive, after a verified backup.

## Known limitations

- A gateway + a database runtime; no HA/cluster.
- Rate limiter per process, not distributed.
- Ollama/S3/Qdrant opt-in real tests skipped with no endpoint (3 skips declared).
- Model weights and external licenses not included in the software SBOM.
- The release candidate is not signed by a registry; the origin of the
  artifacts is provisioned in the GitHub pipeline.

## Local verification

```bash
make test
make build-packages
make e2e
make e2e-upgrade
make e2e-two-instances
make e2e-restore
make test-console-browser
make release-dry-run
```