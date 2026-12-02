# FastAPI Tutor Example Implementation Plan

> **For agentic workers:** Use superpowers:executing-plans to implement this plan inline.

**Goal:** Deliver a small runnable app with its own Universal AI Kit agent.

**Architecture:** Complete `examples/fastapi/` using the existing authenticated app,
widget session router, and shared chat widget. Provision a dedicated Italian tutor
through the public assistant API; leave runtime execution and streaming to the kit.

**Tech Stack:** Existing FastAPI, httpx, Python, HTML/CSS, and shared Web Component.

**Spec:** User request: a small example app using Universal AI Kit with its own agent.
The default example is an Italian tutor with conversation memory and bounded output.

## Global Constraints

- No new services or dependencies; preserve gateway authorization and token binding.
- Keep credentials server-side and require explicit model and demo credentials.
- Preserve existing example environment variables and entry point.
- Do not modify `AGENTS.md` or publish/deploy the application.

## Review Focus

- Missing configuration must fail before creating an assistant.
- Gateway failures must not disclose credentials or upstream bodies.
- Setup returns a valid assistant UUID and never silently creates a fallback agent.
- Login and exact-origin checks remain required for widget sessions.
- The page handles connection failure and works on mobile without new UI dependencies.

## Task 1: Complete the tutor example

**Files:** Create `examples/fastapi/setup_agent.py`, `examples/fastapi/README.md`,
`examples/fastapi/static/style.css`, and `packages/fastapi/tests/test_example.py`;
update the existing static page, bootstrap module, and `docs/fastapi.md`.

- [x] Write focused setup tests using httpx MockTransport; observe missing implementation fail.
- [x] Implement `create_agent(client: httpx.Client, model: str) -> str` and CLI `main() -> int`.
- [x] Add the Italian tutor page using the existing widget and its theme tokens.
- [x] Document installation, model selection, one-time provisioning, gateway origin, and launch.
- [x] Run the FastAPI package suite, rebuild SDK/widget assets, and exercise the page in a browser.
- [x] Check the diff, record verification results, and leave changes ready for review.

## Verification

- FastAPI package: 39 tests passed with `PYTHONPATH=packages/fastapi/src`.
- TypeScript SDK and widget: both `npm run build` commands passed.
- Chromium with simulated gateway: login, Origin enforcement, assistant binding,
  limited browser credentials, SSE response, reconnect, desktop/mobile overflow,
  and no serious/critical accessibility violations or browser exceptions.
- UI detector and `git diff --check`: clean.
- Independent focused code review: no material issues found.
- MkDocs strict build unavailable: MkDocs is not installed in the local environment.
- No live model/provider call or deployment performed.
