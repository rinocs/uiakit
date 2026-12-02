# Repository Guidelines

## Project Structure & Module Organization

Universal AI Kit is a Docker-first AI platform. `apps/gateway/` owns the Go public API, authentication, persistence, and SQL migrations; `apps/runtime/` runs Python agents, providers, retrieval, and tools; `apps/worker/` handles ingestion. `apps/console/` contains the SvelteKit admin UI and assets. `packages/` holds shared Python contracts, plugin/FastAPI adapters, TypeScript/Go/PHP SDKs, API contracts, and the chat widget. Component tests live beside their code; cross-platform suites and fixtures live in `tests/`. Use `configs/` for examples, `deploy/` for operations, and `docs/` for architecture and guides.

## Build, Test, and Development Commands

Install dependencies using `CONTRIBUTING.md`; CI toolchain versions are pinned in `.github/workflows/test.yaml`. Run these from the repository root:

- `python3 scripts/bootstrap.py`: generate local secrets and `.env`.
- `docker compose up -d --build --wait`: build and start the core stack.
- `npm --prefix apps/console run dev`: start the console development server.
- `make test`: run component, contract, security, release, and baseline checks.
- `make test-go test-python`: run backend tests, including Go race checks and vet.
- `make build-packages`: build SDK/UI packages and validate Composer metadata.
- `make test-console-browser`: run Playwright browser tests.
- `make e2e`: exercise the Docker fixture stack.
- `make docs`: build documentation with strict MkDocs validation.

## Coding Style & Naming Conventions

Match surrounding code: four spaces in Python/PHP, two in TypeScript, and gofmt formatting in Go. Use Python `snake_case`, TypeScript `camelCase`, and `PascalCase` types/classes. Keep TypeScript strict and PHP declarations typed. No shared formatter/linter configuration is present; package checks enforce types and contracts. Keep public API changes synchronized across `packages/api-contract/`, SDKs, console, and documentation.

## Testing Guidelines

Use pytest (`test_*.py`), Go testing (`*_test.go`), Node test runner for SDK/widget (`*.test.ts`), Vitest for console units, Playwright (`*.spec.ts`) for browser flows, and PHPUnit (`*Test.php`). Run relevant checks first. Add regression coverage for new behavior, authorization, failures, and cancellation where applicable. No numeric coverage threshold is configured. Use isolated fixtures; report skipped optional-service checks.

## Commit & Pull Request Guidelines

History mixes imperative fixes with scoped messages such as `feat(console): ...`; use concise, descriptive subjects. Discuss substantial features in an issue first. Target `main` and follow `.github/pull_request_template.md`: explain the problem, resulting behavior, exact validation results, and compatibility/data impacts. Reference relevant issues. Confirm GPL-3.0-only contribution rights. Never commit secrets or private runtime data; follow `SECURITY.md` for vulnerability reporting.
