---
title: "Sandbox batches"
summary: "How test runs that cost money are queued, priced, approved once at an exact total, run one after another, and torn down with evidence"
topic: "concepts"
status: "verified"
canonical: https://avd-ops.dev/docs/concepts/sandbox-batches.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/concepts/sandbox-batches.md
---

# Sandbox batches

Paid test runs go in batches: priced first, approved once at the exact total, torn down with proof.

Some changes can only be proven by deploying them: a landing zone round trip, a recovery test, a
teardown that must leave nothing behind. Those runs cost money and use shared resource names, so
the family runs them as **batches**, never one at a time on a whim. This page describes the method.
The repo that runs a test owns its steps, and the rules it builds on are the family's
[two spend decisions](../getting-started/cloud-shell.md).

The legacy scripts ship with avd-landing-zone and run from Cloud Shell alone: the
[operator guide](https://github.com/avd-ops/avd-landing-zone/blob/master/docs/sandbox-runs.md) and
[decision 0020](https://github.com/avd-ops/avd-landing-zone/blob/master/build/decisions/0020-sandbox-runs-in-the-package.md).
For benchmark and `Azure/FederalAVD` lab runs, those legacy scripts are superseded by
[avd-benchmark](../repos/avd-benchmark.md)'s two-tier Sandbox Runner and Fleet Kit
([decision 0066](../decisions/0066-avd-benchmark-sandbox-runner-and-fleet-kit.md)), enforced via the org lifecycle registry ([decision 0071](../decisions/0071-org-repo-lifecycle-and-supersession-enforcement.md)).
Accepted [decision 0083](../decisions/0083-sequential-sandbox-queue-batch-runner.md) (pending `avd-benchmark` Wave 1b implementation) extends `avd-benchmark`'s runner kit to pack and execute all feasible waiting `sandbox-run/v1` groups sequentially in one invocation under one exact upfront `go batch` approval.

## The shape

Plan the validation pass, queue items, build a batch, approve it once at its exact total, run its groups in order, keep
what must survive, tear down, and leave evidence.

## 0. Plan the validation run (before queueing)

Plan every live validation pass once before writing a queue item: verify isolation, live SKU quota, proving checks, worst-case deadline cost, and teardown fallback.

Use one pre-queue planning pass whenever a change needs live Azure proof so cost, isolation, and exit criteria stay explicit before any resource is deployed:

1. **Run class and tenant isolation:** Classify the run as zero-spend (read-only or free checks with no infra provisioning), control-plane smoke (no VMs), minimal AVD lab, or multi-plane. Treat a subscription as a management and billing boundary, never a tenant isolation boundary -- any test mutating Entra ID or Tenant Root RBAC requires a dedicated sandbox tenant (or stays read-only with synthetic IDs).
2. **Reuse and live quota/pricing grounding:** Check active reusable deployments first (never piggyback parked items), then query live regional vCPU quota and retail pricing meters instead of assuming popular VM SKUs have headroom.
3. **Proving contract and runtime matrix:** Pin an immutable source commit or release tag, name the exact [avd-assess](../repos/avd-assess.md) claims or contracts to verify, pair positive checks with negative safety guards (zero leak findings, `-DiscardLastCopy` refusal, synthetic ID redaction), and scope the runtime matrix explicitly (local PowerShell 7 default, adding Windows PowerShell 5.1 or Cloud Shell only when adopter parity is in scope).
4. **Worst-case deadline ceiling and prerequisites:** Price the approval ceiling against the full planned timeout ceiling (`H_planned_ceiling` in [sandbox-runner-kit-spec.md](https://github.com/avd-ops/avd-ops/blob/main/docs/sandbox-runner-kit-spec.md) `§3.4`: `deadlineHours = round(1.5 x hours, 2)` plus teardown, kill-grace, and scheduler-jitter headroom, plus fixed, runner, and overrun meters) rather than expected runtime, and label prerequisite licensing or alert stacks (`Included`, `Free`, `Metered`, `Conditional`, or `Paid-only`).
5. **SOC deconfliction and teardown fallback:** Notify security operators before broad read-only enumerators run (treat canary tags as metadata, not an enforceable third-party boundary), and prepare a synchronous Azure CLI teardown fallback alongside script teardown so missing local modules never delay stopping billed meters.

| Field | What to pin before queueing |
|---|---|
| Run class and isolation | `zero-spend`, `control-plane-smoke`, `minimal-avd-lab`, or dedicated sandbox tenant |
| Source and target | Pinned `owner/repo@<commit>` (or tag) and exact `avd-assess` claims or contracts (`C11`, `C17`, `C21`, `C25`, `C34`) |
| Reuse and live grounding | Active deployment key (or standalone), live regional SKU quota, and retail meter read date |
| Proving checks and runtimes | Positive assertions, negative safety guards, and required shell runtimes |
| Cost ceiling and entitlements | Worst-case deadline total plus `Included` / `Free` / `Metered` / `Conditional` / `Paid-only` prerequisites |
| Teardown and closeout targets | Script + Azure CLI fallback, leftover check, redacted evidence promotion, and settled-cost follow-up |

## 1. Queue an item

Write each test down before anything runs: what it deploys, for how long, and what it must keep.

Each item is one test, written down before anything runs:

- **Source**, pinned to a commit, so what was approved is what runs.
- **Deployment key**: which deployment it needs. Items with the same key can share one deployment.
- **Attended or unattended.** An attended item needs a person in Cloud Shell or local PowerShell 7,
  for example for a device code or a typed confirmation. An unattended item runs in CI with a
  federated identity (no stored secrets).
- **Sequential mode (`sequentialMode`, optional, accepted in [decision 0083](../decisions/0083-sequential-sandbox-queue-batch-runner.md)).** Pending `avd-benchmark` Wave 1b implementation, separates manual-priced scripts (`pricingSource: "manual"`) from truly interactive prompts or multi-day soak runs: `auto`, `interactive` (fail-closed default when omitted), or `soak`. Under decision 0083 (planned Wave 1b), local PowerShell 7 runs eligible `auto` items sequentially (including manual-priced items); CI/Detached runs only `unattended: true`, `sequentialMode: "auto"`, and `pricingSource != "manual"`.
- **Rate and hours**: the hourly cost of what it deploys, and how long it holds it.
- **Keep**: the paths whose output must survive teardown.
- **Depends on**: items or merges that must land first.

## 2. Build a batch

A builder groups the tests that can share a deployment, prices them, and checks the caps.

A builder reads the ready items and:

- groups items that can share one deployment, so one deploy serves several tests;
- under accepted [decision 0083](../decisions/0083-sequential-sandbox-queue-batch-runner.md) (planned Wave 1b), resolves numeric `dependsOn` entries against both completed items (`queue/done/`) and earlier `auto` items in the same sequential manifest (topological sort; cycles fail closed), breaking ties in queue-number order (or dependency-aware cheapest-first when opted in);
- prices each group at its worst-case planned ceiling (`approvedCeilingUsd` covering `H_planned_ceiling`, fixed, runner, and overrun meters in [sandbox-runner-kit-spec.md](https://github.com/avd-ops/avd-ops/blob/main/docs/sandbox-runner-kit-spec.md) `§3.4` and `§4`; `estimateUsd` stays informational). Under decision 0083 (planned Wave 1b), packs all feasible ready groups into one sequential manifest bounded by per-group `RunCap` (`$10` default, enforced on `approvedCeilingUsd`) and `SessionCap` (defaulting to `T+3d`-aware `monthlyRemainingUsd`; explicit `-SessionCap` recommended) instead of slicing at `$10`, checking settled month-to-date spend plus unbilled last-72h run-store reservations before anyone is asked;
- writes the batch as one file with a stable hash.

## 3. Approve once, at the exact total

A person types `go batch <id> $<total>`, exactly. A bare "go" is not an approval.

- One approval covers one batch at its printed total. The phrase is `go batch <id> $<total>`, and
  it has to match exactly. A bare "go" is not an approval.
- The approval is bound to the batch file's hash. Any change to the batch (an item, a pin, a
  price) voids it, and the batch is built and approved again.
- A model or an agent can build and price a batch, but only a person approves one.

## 4. Run groups one after another

Groups that share resource names run in order, with teardown evidence between them.

- Under accepted [decision 0083](../decisions/0083-sequential-sandbox-queue-batch-runner.md) (planned Wave 1b), one runner invocation drains all approved groups sequentially in topological order, with verified Resource Graph and authoritative ARM teardown evidence between them. Otherwise the second deploy collides with the first one's leftovers.
- Planned Wave 1b exit codes: `exit 0` (passed, clean teardown) continues; `exit 3` (deploy/test failed, clean teardown, zero leftovers, run closed) continues to the next independent group and transitively skips descendants whose `dependsOn` includes the failed item; `exit 4` (clean pre-claim abort on cap exhaustion or expired approval, zero leftovers) stops cleanly; `exit 2` or any dirty state (leftovers, teardown error, unclosed run, deadline hit, auth refresh failure, reaper disarm failure, or missing keep-copy hash) hard-stops the entire sequential run immediately.
- Between consecutive groups (planned Wave 1b), the runner verifies zero open or leftover runs via bounded Resource Graph settle retries backed by authoritative ARM checks, refreshes Azure/OIDC sign-in when needed, re-checks `T+3d`-aware remaining monthly cap, and arms and disarms each group's deadline teardown independently (requiring an explicit `-GuardBackend avdbm|avdlz` flag with no implicit default until `aa-avdbm-runs` passes the live-reaper readiness gate; see
  [brain decision 0026](https://github.com/avd-ops/avd-second-brain/blob/main/docs/knowledge/decisions/0026-runs-check-and-clean-before-they-spend.md)).
- Under decision 0083 (planned Wave 1b), per-group checkpoints bound to `batchClaim` let operators re-run the same command with `-Resume` to skip cleanly closed groups, hard-stop on dirty or unverified state, and continue without silently re-deploying in-place.

## 5. Keep, then tear down

What must survive is copied out and checked, then everything is torn down.

- Before any teardown, every Keep path is archived to a run store outside the deployment, read back
  and hash-checked. A group that keeps private output refuses to run without a run store
  ([never delete the last copy](https://github.com/avd-ops/avd-second-brain/blob/main/docs/knowledge/decisions/0016-never-delete-the-last-copy.md)).
- Teardown removes everything the group deployed, then checks that nothing is left billing
  ([never leave the meter running](https://github.com/avd-ops/avd-second-brain/blob/main/docs/knowledge/decisions/0017-never-leave-the-meter-running.md)).

## 6. Evidence

Each group leaves a record: the estimate, the actual cost, what ran, what was kept and the teardown result.

Each group leaves a record: estimate, actual cost once it settles, what ran at which commit, what
was kept and where, and the teardown result. The landing zone's
[run recorder spec](https://github.com/avd-ops/avd-landing-zone/blob/master/build/specs/run-recorder-spec.md)
defines the run record (contract C17). For sequential queue-batch runs (accepted [decision 0083](../decisions/0083-sequential-sandbox-queue-batch-runner.md), pending Wave 1b implementation), the runner will also emit a machine-readable `closeout-manifest/v1` file carrying `groupActualHours`, `estimatedAccruedUsd`, and residual dirty-state fields so a thin closeout helper can move verified passed items to `queue/done/` with single-line, pipe-free, redacted ASCII result summaries (blocking moves whenever `summaryOutcome` is `halted-dirty`) and open one consolidated closeout PR (never pushing to `main`).

## What real runs taught

Four things the first real runs got wrong, and what changed.

- **A runner identity needs more than Contributor.** The landing zone assigns Azure Policy, so an
  unattended runner also needs a role that can write policy assignments.
- **Teardown must clean Entra too.** Session hosts leave device objects behind. A runner that can't
  delete them makes the next deploy fail with "hostname already used"
  ([landing zone lesson 0029](https://github.com/avd-ops/avd-landing-zone/blob/master/build/lessons/0029-device-cleanup-rerun.md)).
- **Two writers to the same record race.** A batch built while another runs must not overwrite its
  results: rebase and retry before writing.
- **Cloud Shell can't grant admin consent with `az`.** The managed sign-in is refused. Use a Graph
  app role assignment instead.
