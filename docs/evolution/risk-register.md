# Risk register

Severity reflects impact × likelihood for a self-hosted production deployment.
No risk here is accepted silently; each has an owner action.

| ID | Risk | Severity | Status | Mitigation / next action |
|---|---|---|---|---|
| R-01 | Direct output streaming publishes rejected content before `after_model` validation | High | Open, documented | Default is unchanged for compatibility. Set `UAI_OUTPUT_MODE=strict` where prevention is mandatory; assistant `output_mode` cannot weaken it. Add deployment guidance that direct mode is non-preventive. |
| R-02 | Windowed validation misses a secret whose prefix was already released | Medium | Open, documented | Guarantee is limited to retained overlap; use strict for secret prevention. Document cross-window limitation beside configuration. |
| R-03 | Legacy model ID containing `/` collides with a profile-qualified ID | Medium | Open | Runtime rejects the ambiguous plane instead of choosing silently. Add an explicit E2E/unit test and a documented remediation (rename or use a distinct default alias). |
| R-04 | Fresh install without a `default` profile loses bare model IDs | Low | Documented behaviour | Create a `default` profile for unqualified IDs; migration 017 backfills existing installs. Add setup docs. |
| R-05 | In-flight immutable provider snapshot is unit-inspected but not race-tested under a live profile swap | Medium | Test gap | Add a paused-provider concurrent update test. Do not claim full coverage until then. |
| R-06 | No distributed execution: one gateway/runtime process, no leases or fencing | High for scale, low for default | Accepted P0/P1 scope | Distributed work is milestone 7. Do not advertise horizontal runtime scaling. |
| R-07 | No project isolation or multi-tenancy | High | Open | Milestone 4. Single-tenant deployment only until the authorization matrix passes. |
| R-08 | Tool/agent lifecycle duplicated between `BasicAgent` and `ToolCallingAgent` | Medium | Mitigated | Unified engine implemented; chat/tool suites pass. A parameterized conformance suite remains a gap. |
| R-09 | Untrusted content can influence model output but cannot alter authority fields | Medium | Controlled | Directive pipeline protects scopes/grants/policy; output publisher does not grant authority. Continue adversarial tests. |
| R-10 | Slow-consumer/client-disconnect publication behaviour has no dedicated test | Medium | Test gap | Timeout and exception fail-closed tests now exist; add slow-consumer and disconnect tests. |
| R-11 | Provider credential rotation/decryption failure can leave a pending profile | Low | Handled | Prior working plane stays active; pending revision retries. Operational alerting for stuck `provider_pending` is not implemented. |
| R-12 | No live external provider verification | Medium | Environment limitation | Fixture E2E only. Run opt-in Ollama/OpenAI-compatible tests in an authorized environment; report separately. |
| R-13 | Historical docs claim older test counts and upgrade versions | Low | Open | Evolution docs supersede for P0 status; add banners to historical reports and reconcile provider docs. |
| R-14 | No licensing decision for SDKs | Low legal | Assessment complete | [licensing-assessment.md](licensing-assessment.md) records options and rights checks; no relicensing without owner authorization and legal review. |
| R-15 | Semantic memory absent; evaluation has no hosted, authorized storage | Medium for roadmap | Partially mitigated | Validation rejects semantic memory. Deterministic evaluation library exists but has no project isolation or API; do not use it for private shared datasets yet. |

## Security invariants to preserve

1. The model is never an authorization authority.
2. Retrieved/tool/provider content is untrusted and cannot grant scopes.
3. Mandatory host policy cannot be removed by assistant configuration.
4. Strict publication must not persist rejected public output.
5. Provider credentials never appear in public catalogs, logs or traces.
6. Approval binds to principal, project, run, tool version, arguments and policy.
7. Unknown external effects are never blindly retried once distributed
   execution exists.
