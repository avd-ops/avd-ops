---
status: accepted
date: "2026-12-30"
decision-makers:
  - owner
consulted:
  - internal-red-team
  - external-cold-review
informed:
  - contributors
review: "2027-06-30"
---

# 0083. Sequential sandbox queue-batch runner in avd-benchmark

Run all feasible waiting `sandbox-run/v1` queue groups sequentially in one `avd-benchmark` manifest under one exact upfront `go batch` approval.

## Context and Problem Statement

Two legacy batching seams force operators to rebuild, re-approve, and paste per-group commands repeatedly to drain waiting sandbox runs.

<!-- more -->

In the legacy batch runner shipped in `avd-landing-zone` (`active` under [Decision 0078](0078-reframe-avd-landing-zone-as-ai-assisted-avd-win365-front-door.md), with legacy root `bicep/` and `site/portal/` frozen pending Wave 1 cleanup, and legacy batch scripts blocked by [Decision 0066](0066-avd-benchmark-sandbox-runner-and-fleet-kit.md) `superseded_paths` and [Decision 0071](0071-org-repo-lifecycle-and-supersession-enforcement.md) Rule B in `lifecycle.json`), draining a waiting `sandbox-run/v1` queue hits two friction points:

1. **Per-group execution friction:** Local operator runs print one copy-paste block per group (`G1`, `G2`, ...), even when multiple non-interactive groups can run back-to-back with verified teardown between them.
2. **Artificial `$10` batch slicing:** A fixed `$10` batch cap leaves feasible ready items in a "left out" list, forcing repeated manual build, approve, run, and closeout PR cycles to clear a single queue. In addition, numeric `dependsOn` entries cannot chain waiting items within the same run, and `pricingSource: "manual"` items are grouped with truly interactive or multi-day soak runs.

Meanwhile, `avd-benchmark`'s runner kit (`scripts/runner/`) already consolidates Wave 1 control-plane execution for `benchmark-batch/v1` manifests ([Decision 0066](0066-avd-benchmark-sandbox-runner-and-fleet-kit.md)). How should the family run all feasible waiting `sandbox-run/v1` groups sequentially per invocation while preserving single-use approval, per-group spend and teardown isolation, honest spend framing, and maintenance-mode boundaries?

## Prior Art and Upstream Validation

Checked official workflow orchestrators, Azure managed lab services, and existing family scripts on 2026-12-30 before drafting options.

<!-- more -->

| Source / Repo | License | Checked / Spec | Verdict | Impact on Design |
| :--- | :--- | :--- | :--- | :--- |
| GitHub Actions `concurrency` and sequential jobs ([docs](https://docs.github.com/actions/writing-workflows/choosing-what-your-workflow-does/control-the-concurrency-of-workflows-and-jobs)) | Proprietary (hosted) | Checked 2026-12-30 | Borrow Pattern | Reuse single concurrency group for CI runs; cannot execute local attended PowerShell 7 manual-priced items or Azure deadline reapers. |
| Azure Deployment Environments / DevTest Labs ([docs](https://learn.microsoft.com/azure/deployment-environments/)) | Proprietary (Azure service) | Checked 2026-12-30 | Exclude | Requires standing control-plane/catalog setup and lacks a single-use `go batch` approval gate or Resource Graph leftover closeout. |
| Terragrunt `run-all` DAG orchestration ([gruntwork-io/terragrunt](https://github.com/gruntwork-io/terragrunt)) | MIT (legacy) / MPL-2.0 (v0.68+) | Checked 2026-12-30 | Borrow Pattern | Reuse topological dependency ordering and skip-dependents-on-failure semantics; HCL-only and lacks PowerShell/Bicep `sandbox-run/v1` and reaper cascade. |
| `avd-landing-zone` legacy batch scripts / `avd-benchmark` runner kit ([avd-ops/avd-benchmark](https://github.com/avd-ops/avd-benchmark)) | MIT | Checked 2026-12-30 | Supersede / Extend | Leave `avd-landing-zone` superseded paths untouched (`lifecycle.json`) and extend `avd-benchmark/scripts/runner/` under [Decision 0066](0066-avd-benchmark-sandbox-runner-and-fleet-kit.md). |

- **Why build:** No active permissive upstream combines `sandbox-run/v1` pricing sidecars, single-use `go batch` approval hashes, topological queue draining across local PowerShell 7 and CI, per-group Azure deadline reapers, and Resource Graph leftover verification.
- **Re-check trigger:** Revisit if GitHub Actions or an official Microsoft lab harness adds local-plus-CI approval-bound spend manifests with automated teardown reapers, or after >30 days with a major runner scope pivot.

## Considered Options

Three hosting and orchestration options were evaluated.

<!-- more -->

- **Option 1 -- Extend superseded `avd-landing-zone` batch scripts:** Violates [Decision 0066](0066-avd-benchmark-sandbox-runner-and-fleet-kit.md) `superseded_paths` and [Decision 0071](0071-org-repo-lifecycle-and-supersession-enforcement.md) Rule B in `lifecycle.json` (`avd-landing-zone` is `active` under [Decision 0078](0078-reframe-avd-landing-zone-as-ai-assisted-avd-win365-front-door.md), with legacy root `bicep/` and `site/portal/` frozen pending Wave 1 cleanup).
- **Option 2 -- Build a private wrapper inside companion queue repositories:** Duplicates orchestration logic across private repositories instead of keeping them thin 40-character SHA-pinned callers ([private-companion-repo.md](../../private-companion-repo.md)).
- **Option 3 -- Add a sequential `sandbox-run/v1` queue-batch runner in `avd-benchmark/scripts/runner/` (chosen):** Consolidates planning, approval, sequential execution, checkpointed resume, and closeout manifest generation inside `avd-benchmark`, with a transitional `-GuardBackend avdbm|avdlz` adapter and zero edits to `avd-landing-zone`.

## Decision Outcome

Chosen option: "Option 3 -- Add a sequential `sandbox-run/v1` queue-batch runner in `avd-benchmark/scripts/runner/` with thin SHA-pinned companion callers".

<!-- more -->

Why: Extending `avd-benchmark/scripts/runner/` eliminates both manual batching seams in one place, respects `lifecycle.json` `superseded_paths` rules on `avd-landing-zone`, keeps private companion queue repositories thin, and preserves every spend, teardown, and approval safety boundary.

1. **Full-queue sequential manifest (`sandbox-queue-batch/v1`):** Pack all feasible ready `sandbox-run/v1` items into one ordered sequential manifest and execute every included group back-to-back in one runner invocation, eliminating both per-group copy-paste and artificial `$10` batch slicing. For CI runs, cap each sequential batch at `maxSessionHours` (default `4` h) and `maxGroups` (default `6`) so hosted job timeouts and GitHub Free private-repo quotas (`2,000` Actions min/mo, `500 MB` artifact storage per [private-companion-repo.md](../../private-companion-repo.md)) do not interrupt a group mid-run. For `DetachedAci`, launch **one ephemeral container group per queued group** (isolated UAMI RBAC, per-group `runnerMaxUsd`, independent `T_kill < D_fire < T_stop < H_planned_ceiling`).
2. **Ownership and supersession boundary:** `avd-benchmark/scripts/runner/` owns the new planner, approver, and runner scripts (`New-`, `Approve-`, `Invoke-AvdSandboxQueueBatch.ps1`) plus canonical public Draft 2020-12 schemas (`sandbox-run.schema.json`, `sandbox-queue-batch.schema.json`, `closeout-manifest.schema.json`). `avd-landing-zone` remains `active` under [Decision 0078](0078-reframe-avd-landing-zone-as-ai-assisted-avd-win365-front-door.md), with its legacy batch scripts untouched under [Decision 0066](0066-avd-benchmark-sandbox-runner-and-fleet-kit.md) `superseded_paths` and [Decision 0071](0071-org-repo-lifecycle-and-supersession-enforcement.md) Rule B. Private companion queue repositories remain thin callers pinned to a 40-character `avd-benchmark` commit SHA.
3. **Caps, canonical ceiling formula, honest spend framing, and single upfront approval:** Remove the `$10` batch cap and default `SessionCap` to `monthlyRemainingUsd` (explicit `-SessionCap` is recommended over defaulting to the full remaining monthly cap), while retaining per-group `RunCap` (`$10` default, overridable via `-RunCap`) and `MonthlyCap` (`T+3d` billing settlement awareness). Define:
   - Canonical worst-case ceiling per group (matching [docs/sandbox-runner-kit-spec.md](../../sandbox-runner-kit-spec.md) `§3.4` and `§4`): `deadlineHours = round(1.5 * groupEstimatedHours, 2)`, `H_planned_ceiling = S (0.25) + deadlineHours + max(1.0, 0.5 * groupEstimatedHours) + 0.5 + 0.083 + 0.75`, and `approvedCeilingUsd = max(hourlyRateUsd) * H_planned_ceiling + sum(fixedCostUsd) + runnerMaxUsd + standingAndMonitoringOverrunUsd` across all required `§4` meters (ACI pull-to-stop, NAT Gateway, Private Endpoints/DNS, ACR, Automation overage beyond 500 free min/mo, standing guard Storage, `0.05 GB/day` Log Analytics `DailyCap` overrun risk, and `preserve-and-alert` disk contingency). Enforce `RunCap` against `approvedCeilingUsd`.
   - `T+3d`-aware remaining cap: `monthlyRemainingUsd = monthlyCapUsd - (settledMonthToDateUsd + unbilledRunStoreReservationsLast72h + inSessionExecutedGroupCeilingsIncludingExit3)`.
   - Over-`RunCap` groups stay excluded with explicit reasons unless `-RunCap` is raised. Require one exact upfront `go batch <id> $<totalCeilingUsd>` bound strictly to `totalCeilingUsd = sum(orderedGroups[].approvedCeilingUsd)` (formatted to two decimal places `$0.00`; keep `estimateUsd` informational; single-quote in PowerShell so `$` is not expanded) and the canonical manifest hash in a single-use, expiring `approval.json`. This remains an **estimate-and-approval gate plus bounded runtime timeouts and Resource Graph/ARM leftover close checks** -- never a real-time hard dollar kill switch. Each group still opens and closes its own isolated spend/inventory run and arms and disarms its own deadline teardown independently.
4. **Execution surfaces, fail-closed `sequentialMode`, and least-privilege CI isolation:** Add an optional `sequentialMode` field on `sandbox-run/v1` (`"auto" | "interactive" | "soak"`), **failing closed to `"interactive"` when omitted** so unmigrated legacy items are never silently auto-run. Local PowerShell 7 (primary per [Decision 0044](0044-local-terminal-for-dev-cloud-shell-for-adopter-ux.md)) drains all feasible `"auto"` groups sequentially, including `pricingSource: "manual"` items (which remain barred from CI/Detached). `"interactive"` and `"soak"` items are skipped by default unless opted in via separate `-IncludeInteractive` or `-IncludeSoak` flags (or `-Items`). GitHub Actions / `DetachedAci` (`ci-unattended`) drains only `unattended: true`, `sequentialMode: "auto"`, and `pricingSource != "manual"` groups sequentially, enforces Wave 1 `P1-P10` gates plus cryptographic `approval.json` (mandatory on GitHub Free private repos lacking Environment required reviewers), rejects `-IncludeInteractive`, `-IncludeSoak`, and non-eligible `-Items` overrides, and refuses `local` manifests. Split GitHub Actions into an execution job (`id-token: write`, `contents: read`, bound to branch/environment federated credentials) and a separate closeout PR job (`contents: write`, `pull-requests: write`, consuming only `closeout-manifest.json`), with per-group env/token reset and ephemeral role revocation between groups. `Invoke-` refuses any CLI flag, surface, or `runnerCommit` mismatching the approved manifest.
5. **Failure handling, exit codes, and inter-group safety gates:**
   - `exit 0` (`all-passed` when every group passes): passed, clean teardown; continue to the next group.
   - `exit 3` (`partial-clean`): deploy/test failed, clean teardown, `0` leftovers, run closed; continue to the next independent group, **transitively** skip all descendants in `dependsOnGroups[]`, and skip unlinked groups sharing `deploymentKey` until clean teardown is independently verified. Overall batch process exits `3` so CI is not green.
   - `exit 4` (`partial-clean` pre-claim abort): `monthlyRemainingUsd` exhausted or `approval.json` / `batchClaim` expired **before** claiming group `k + 1`, with `0` leftovers and prior runs closed.
   - `exit 2` (`halted-dirty`): leftovers detected, teardown failure, unclosed run, deadline hit, failed Azure/OIDC auth refresh, failed prior-group reaper disarm, or missing keep-copy hash; **hard-stop** the entire sequential run immediately.
   - Before claiming group `k + 1`, run: cross-process `targetSandbox` lease lock, dual-backend (`avdbm` + `avdlz`) zero open-run check during cutover, bounded Resource Graph settle wait/retry with authoritative ARM fallback (`Get-AzResourceGroup` / `Get-AzResource`), Entra `avd-bm-test-*` / device and soft-deleted Key Vault / Managed HSM slot checks, `P9` regional SKU availability and Automation `500` free min/mo budget check, same-UTC-day Log Analytics `0.05 GB/day` `DailyCap` tracking, Cost Management throttling backoff, auth refresh (fail -> `exit 2`), `monthlyRemainingUsd` re-check (exhausted -> `exit 4`), and verified prior-group reaper disarm (fail -> `exit 2`).
6. **Topological dependency resolution, grouping, and deterministic ordering:** Group items by `deploymentKey` first using a strictest-value lattice (`unattended = all`, `sequentialMode = soak > interactive > auto`, `pricingSource = manual if any`) and explicit `excludedGroups[]` reason codes; compute multi-item group hold hours as `max(estimatedHours)` (or `sum` when declared sequential intra-group). Resolve numeric `dependsOn` entries against both `queue/done/` (already satisfied) and earlier `"auto"` items included in the same sequential manifest using topological sort (**cycles fail closed by aborting `New-`**; excluded dependencies fail closed so downstream cannot run; `-Items` cannot bypass cycles, unmerged PRs, or unmet `dependsOn`). Retain `owner/repo#N` PR-merged resolution restricted to an explicit owner/org allowlist (matching `P1`) and re-verified before invoke. Break ties deterministically in queue-number order by default; optional `-CheapestFirst` is dependency-aware (prices each candidate plus its unscheduled topological prerequisites before packing under `SessionCap`).
7. **Required transitional guard/run-store adapter (`-GuardBackend avdbm | avdlz`):** Require `-GuardBackend avdbm | avdlz` **explicitly** on both `New-` and `Invoke-` during transition (no implicit default; fail closed if omitted; `Invoke-` enforces `manifest.guardBackend == -GuardBackend` with zero silent downgrade) inside `GuardBackendAdapter.psm1`. Define the objective live-reaper readiness gate for `aa-avdbm-runs` as passing Wave 1 `§8.2` probes `G1`, `G2`, `G4`, and `G5` plus Wave 1b sequential smoke (`G7`) per target cloud profile. Block `avdlz` on `ci-unattended` / `DetachedAci` or chained subscription-scope runs if `§3.3` invariants are absent, and fail closed to `exit 2` whenever `avdlz` cannot prove `0` leftovers, immutable RG ID, or a closed run. Note that the default `BasicRegionalAutomationAccounts` limit is `2` per subscription/region on Pay-as-you-go, Sponsored, MSDN, MPN, and Azure Pass offers (`10` on Enterprise/CSP, `1` on Free trial/Student, quota increases requestable per [Learn](https://learn.microsoft.com/azure/automation/automation-subscription-limits-faq#service-and-subscription-limits)), so `aa-avdbm-runs` + `aa-avdbm-guard` fill both default Pay-as-you-go slots and require an `automationLocation` override, quota increase, or separate subscription during `avdbm` + `avdlz` coexistence.
8. **Checkpointed `-Resume` (`batchClaim`) and consolidated closeout (`closeout-manifest/v1`):** Add `manifestSchema` (`"benchmark-batch/v1" | "sandbox-queue-batch/v1"`) to `approval.json`; first launch transitions single-use `approval.json` into an immutable `batchClaim` (`batchHash` + `nonce`, TTL `>= sum(H_planned_ceiling) + launchGraceHours`) covering only unclosed groups. Re-running with `-Resume` binds to `batchClaim`, verifies `results-<groupId>.json` integrity/provenance against `batchClaim.nonce` and operator-protected storage, checks the Layer 3 reaper mutex, hard-stops (`exit 2`) on `preserve-and-alert` / unverified teardown / missing `redactedArtifactSha256`, never silently re-deploys in-place without a verified empty sandbox, and requires a fresh manifest + `go batch` before exceeding the approved ceiling. Emit `closeout-manifest/v1` (`closeout-manifest.json`) with residual billing fields (`groupActualHours`, `estimatedAccruedUsd`, `leftoverResourceIds[]`, `reaperArmedUntilUtc`) and enforce exact item bijection with `orderedGroups[].items[]`. Gate `queue/items/*.json -> queue/done/*.json` moves on `summaryOutcome != "halted-dirty"` (report-only when `halted-dirty`), `item.outcome == "passed"`, `teardownVerified == true`, non-empty `spendRunId`, and `redactedArtifactSha256` (when `keep` paths exist), emitting hold/disposition markers preventing re-packing of failed or halted items. Enforce `§5.3` allowlist-first redaction plus Markdown/HTML/backtick escaping on single-line, pipe-free, printable-ASCII `resultLine` strings for one consolidated closeout PR (never pushing to `main`; optional draft PR from the separate closeout job).

### Consequences

- Good, because operators clear all feasible ready queue items in one approval and one command instead of repeating build, approve, paste, and closeout loops.
- Good, because per-group spend/inventory isolation, independent deadline teardown, fail-closed `sequentialMode` defaulting, explicit `-GuardBackend`, and hard-stop on dirty state (`exit 2`) prevent one failed run from stranding billed resources or silently executing unmigrated items.
- Good, because explicit `-GuardBackend` avoids blocking adoption on the live-reaper readiness gate while preventing silent downgrade between backends.
- Bad, because one larger `go batch` total increases blast radius of a single approval if `-SessionCap` is not set; operators who want smaller increments must pass `-SessionCap` or `-Items`.
- Bad, because Local PowerShell 7 runs under the operator's broader Azure session credentials (unlike the scoped UAMI and separate CI closeout job in GitHub Actions / `DetachedAci`), so operators must review pinned scripts before executing locally.
- Bad, because maintaining the transitional `avdlz` adapter adds temporary test surface (and requires `automationLocation` or separate-subscription coexistence under `BasicRegionalAutomationAccounts = 2`) until the live-reaper readiness gate passes and the legacy path is retired.
- Bad, because single-run Azure token expiry or Resource Graph indexing lag between consecutive groups requires explicit refresh, retry, and ARM fallback logic in the sequential loop.

## Cutover and Supersession Checklist

Complete these steps across `avd-ops`, `avd-benchmark`, and private companion queue repositories before retiring the legacy adapter.

<!-- more -->

- Leave `avd-landing-zone` legacy batch scripts untouched under `lifecycle.json` `superseded_paths` ([Decision 0066](0066-avd-benchmark-sandbox-runner-and-fleet-kit.md) / [Decision 0071](0071-org-repo-lifecycle-and-supersession-enforcement.md) Rule B; repository remains `active` under [Decision 0078](0078-reframe-avd-landing-zone-as-ai-assisted-avd-win365-front-door.md)).
- Implement canonical public `contracts/sandbox-run.schema.json`, `sandbox-queue-batch/v1`, `closeout-manifest/v1`, required `-GuardBackend avdbm|avdlz`, and offline Pester tests in `avd-benchmark/scripts/runner/`.
- Pin private companion queue repositories to the merged 40-character `avd-benchmark` commit SHA, update `queue/build_queue.py` to accept `sequentialMode` before emitting it, explicitly tag eligible legacy items `sequentialMode: "auto"` (under fail-closed `"interactive"` defaulting), and add a thin consolidated closeout helper respecting `halted-dirty` and move preconditions.
- Pass the objective live-reaper readiness gate for `aa-avdbm-runs` (Wave 1 `§8.2` probes `G1`, `G2`, `G4`, `G5` plus Wave 1b sequential smoke `G7` per target cloud profile), then flip companion callers explicitly from `-GuardBackend avdlz` to `-GuardBackend avdbm` and retire the `avdlz` adapter in a follow-up PR.

## More Information

Companion specifications, concepts, and related architecture decisions.

<!-- more -->

- Companion specification: [docs/sandbox-runner-kit-spec.md](../../sandbox-runner-kit-spec.md) (`§3.6`, `§4`, `§7`, `§8.1`).
- Related concept and repository pages: [Sandbox batches](../concepts/sandbox-batches.md), [avd-benchmark](../repos/avd-benchmark.md), and [private-companion-repo.md](../../private-companion-repo.md).
- Related decisions: [0003](0003-the-family-ends-at-its-contracts.md), [0044](0044-local-terminal-for-dev-cloud-shell-for-adopter-ux.md), [0046](0046-centralized-script-and-report-guardrails.md), [0053](0053-recenter-on-measurement-benchmarking-and-governed-automation.md), [0056](0056-ci-policy-reforms-and-staged-repo-consolidation.md), [0066](0066-avd-benchmark-sandbox-runner-and-fleet-kit.md), [0071](0071-org-repo-lifecycle-and-supersession-enforcement.md), and [0078](0078-reframe-avd-landing-zone-as-ai-assisted-avd-win365-front-door.md).
