# ADR 0014: Output publication modes

- Status: Accepted
- Date: 2026-12-02
- Supersedes: none; extends ADR 0004

## Context

`BasicAgent` and `ToolCallingAgent` streamed provider deltas to clients before
`after_model` directives validated the complete output. A rejected response
could therefore be read by the client, even though the run ended in failure.
Tool-calling loops also streamed intermediate turn text, which could expose
private reasoning or raw tool arguments.

Direct streaming is valuable for latency and is part of the existing `/v1`
contract. Making validation preventive for every deployment would be a breaking
behaviour change and would require buffering large outputs in all installations.

## Decision

All agent output passes through one `OutputPublisher` with three modes:

- **direct** — publish deltas immediately, then validate. This preserves
  compatibility and explicitly does not claim preventive validation.
- **windowed** — hold a bounded window with configurable overlap, validate each
  window before releasing all but the overlap. It detects patterns within its
  retained overlap but cannot retract a prefix already released.
- **strict** — buffer the complete publishable output, run validation and
  transformation, and publish only the accepted text. Rejected content is never
  emitted as a delta, persisted as accepted output, or replayed.

The host sets a minimum with `UAI_OUTPUT_MODE`. An assistant's `output_mode` is
additive; the effective mode is the strictest of host and assistant. Structured
output always selects strict.

The `after_model` directive pipeline remains the validation authority. The
publisher only controls when content becomes public. Mandatory guard errors and
timeouts fail closed. The publisher enforces the run output limit and propagates
cancellation to the provider stream.

Intermediate tool-loop turn text is never public output. Only the final
user-visible answer is published. Exactly one terminal event is emitted.

## Consequences

- Existing direct clients keep their streaming behaviour and latency.
- Deployments needing preventive content control configure strict mode.
- Strict mode delays first token until validation completes and consumes memory
  up to the configured output limit.
- Windowed mode is a bounded compromise with a documented limitation.
- A rejected strict output transitions the run to failure and must not persist
  an accepted assistant message.

## Alternatives considered

- Always strict: rejects the existing streaming contract and increases
  latency/memory for all users.
- Validate only after the stream: cannot prevent disclosure; rejected as a
  security default.
- Client-side validation: not authoritative; the server must enforce policy.
