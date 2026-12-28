---
title: "avd-swarm"
summary: "On top, Desktop DevOps execution: agents across AVD, Windows 365 and Intune that read freely and change nothing until a person approves the plan"
topic: "repos"
status: "verified"
canonical: https://avd-ops.dev/docs/repos/avd-swarm.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/repos/avd-swarm.md
---

# avd-swarm

Unparked under [decision 0053](../decisions/0053-recenter-on-measurement-benchmarking-and-governed-automation.md): governed Desktop DevOps agents across AVD, Windows 365, and Intune with human approval and a kill switch.

Agents that manage Azure Virtual Desktop, Windows 365 Cloud PCs and Microsoft Intune policy-as-code without portal click-ops ([decision 0012](../decisions/0012-desktop-devops-for-avd-win365-and-intune.md)). They read freely and change nothing until a person approves the exact plan.

The repo is the source of truth: [avd-ops/avd-swarm](https://github.com/avd-ops/avd-swarm). This page says where it fits.

## What it does

Specialist Desktop DevOps agents read and propose. Every write is an approved plan behind one kill switch.

- A coordinator hands questions to specialist Desktop DevOps agents: `readiness`, `deploy`, `hosts-and-cloudpcs`, `intune-policy`, `images-and-apps`, `users-and-access` and `cost-and-licensing`.
- Detects Intune Settings Catalog and Windows 365 provisioning policy drift, proposes ring-by-ring policy promotions, and manages session-host and Cloud PC operations.
- Writes go through `C9` plans approved in GitHub Environments, with a `dataLossGuard` on destructive actions and one layered kill switch only the owner resets.
- The write path never runs in the public repo; adopters run it from a private repo synced from a release tag.
- Today only the S1a spike runs. Under [decision 0053](../decisions/0053-recenter-on-measurement-benchmarking-and-governed-automation.md), `avd-swarm` is unparked to implement the L0–L3 earned-autonomy oversight rubric (`docs/thesis/thesis.md` §5) in `gate/avd_gate/` and execute one live `S2` write, auto-revert, and kill-switch drill on a `FederalAVD` lab pool.
- Phase 2 offline SOT citation-integrity pipeline ([`sot-claim-verification-spec.md`](https://github.com/avd-ops/avd-ops/blob/main/docs/sot-claim-verification-spec.md), `avd-swarm#219`): vendors the byte-identical `avd-assess v4.7.0` bundle (`contracts/PINS.json` verified via pure-stdlib `verify_pins()`), replaces hardcoded cloud maps with canonical 3-state `C26` fail-closed write-gates in `gate/avd_gate/evidence.py` (blocking missing `plan.cloud` and `false`/`"unknown"` capabilities), integrates `scripts/claim_check.py` with `verify_sot_claims.py` (`citation_verified` vs. `supported`), enforces verbatim structured merge with immediate deterministic fallback (`0` model retries) plus per-sink escaping (`buddy`, `approval_card`, `log`/`cli`), and validates the closed public export contract (`avd-swarm-sot-export/v1`).
- Unfreeze prerequisites before enabling live writes (`S2`): switching Prompt Shields from default `off`/`observe` (`spikes/s1a/infra/main.bicep`) to `enforce`, requiring digest-pinned container images (no runtime tarball/`pip install` startup path) with an egress allowlist proxy/firewall, confirming the private adopter repo enforces required reviewers on `environment: approve` (GitHub Pro, Team, or Enterprise; use Cloud Shell or ITSM approval on GitHub Free), moving job/plan/switch state out of process memory, and running the live kill-switch drill plus immutable audit sink before assigning write roles.
- Offline `Azure/agentops` CI eval and evidence-pack gates (`scripts/agentops_eval.py`, pure stdlib + PyYAML at `$0` offline): runs `eval run --baseline` against committed baselines (`evals/baselines/latest.json`) to emit `avd-swarm-eval-results/v1` JSON and Markdown PR regression reports, `eval promote-traces` to convert redacted `TranscriptStore` turns into schema-valid regression cases (rejecting emails, GUIDs, IPv4s, and `/subscriptions/` paths), and `doctor --evidence-pack` (`avd-swarm-evidence-pack/v1`) in `.github/workflows/guard.yml` across both `buddy/` and Desktop DevOps agents.

## How it fits

It only knows what the brain cites, and checks live state again before any change.

- Gets estate facts across AVD, Windows 365 and Intune only from [avd-second-brain](avd-second-brain.md), as cited C11 and C12 evidence, and re-reads live state before any change.
- Changes together with avd-second-brain (decision 0003 and [decision 0012](../decisions/0012-desktop-devops-for-avd-win365-and-intune.md)).
- Shares **AVD Assistant**'s 4-stage router, 3 adaptive stances (`brief`, `challenge`, `explain`), locked `light` dry wit, and playbook summaries with [avd-remediate](avd-remediate.md) ([decision 0025](../decisions/0025-unify-remediate-and-swarm-assistants.md), [decision 0073](../decisions/0073-adaptive-avd-assistant-and-rename.md)).
- Houses `remediate/` (ADR 0056 Fold 3, `avd-swarm#228`) behind `governance/protected-paths.yml` (`remediate/**`), keeping read-only `C24` diagnosis strictly separated from gated `C9` execution.
- Under [decision 0055](../decisions/0055-avd-workbench-single-pane-of-glass.md) (PR 4b cutover `2026-12-27`), `buddy/app/{deploy,assess,status}/` hosts one-way commit-pinned Zone A `$0` static sub-routes (`DEPLOY_CSP` with `connect-src 'none'` and `form-action 'none'`, plus 4-font `file://` offline `.zip` bundles) served from header-capable static origins (`avd-ops.app/workbench/{deploy,assess,status}/`, loopback `buddy/server.py`, or SWA Free), with permanent `301` redirects from `/assistant/*`, `/deploy/*`, `/assess/*`, and `/status/*`, while Tier 2 ACA hosts Zone B (`/` + `/api/*`) only and links out to static Zone A.
- Proposed [decision 0075](../decisions/0075-outcome-first-mission-overview-and-swarm-ux-alignment.md) aligns AVD Workbench and `avd-swarm-mcp` around a bounded `mission-overview/v1` contract, read-only `Mission` tab, zero-JS `ui://avd-workbench/mission` MCP App, and draft-only steering while keeping the frozen 11-tool allowlist and [decision 0073](../decisions/0073-adaptive-avd-assistant-and-rename.md) Group B Stage 3 freeze intact.

## Read more in the repo

The repo has the full detail. Start here:

- [README](https://github.com/avd-ops/avd-swarm/blob/main/README.md)
- [Spec](https://github.com/avd-ops/avd-swarm/blob/main/docs/spec.md)
- [Governance](https://github.com/avd-ops/avd-swarm/blob/main/docs/governance.md)
