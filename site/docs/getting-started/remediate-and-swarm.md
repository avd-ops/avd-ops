---
title: "Stand up remediate and Workbench in a lab"
summary: "Launch avd-toolkit/workbench/remediate locally against an estate vault, and run the spend-guarded S1a spike in a dedicated lab"
topic: "getting-started"
status: "unverified"
canonical: https://avd-ops.dev/docs/getting-started/remediate-and-swarm.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/getting-started/remediate-and-swarm.md
---

# Stand up remediate and Workbench in a lab

Run `avd-toolkit/workbench/remediate/` locally at `$0` for guided diagnosis and human-approved fix plans, and try the spend-guarded S1a spike in a throwaway lab subscription.

Per [decision 0056](../decisions/0056-ci-policy-reforms-and-staged-repo-consolidation.md) (Fold 3) and [decision 0084](../decisions/0084-consolidate-org-to-three-active-repos-and-archive-vault.md), `avd-remediate` and `avd-swarm` now live under `avd-toolkit/workbench/` while keeping read-only `C24` diagnosis separated from gated `C9` execution (see [avd-toolkit](../repos/avd-toolkit.md)). Never run these against a production tenant; write actions only run from a private adopter repo ([workbench README](https://github.com/avd-ops/avd-toolkit/blob/main/workbench/README.md)). For the browser UI path across Tiers 0, 1, and 2, follow [Adopt AVD Workbench (.app)](workbench-adopter-onboarding.md) and the [AI-ready AVD toolkit](ai-ready-toolkit.md).

## 1. Launch `remediate` against your estate vault ($0)

Start the local portal server from `avd-toolkit/workbench/remediate/` pointed at your private estate vault to correlate `C11` facts, `C21` assessments, and `C24` remediation plans.

In Azure Cloud Shell, use **Web preview** on port `8787` after starting the server. The consolidated static portal lives at `portals/remediate/index.html` inside `avd-toolkit` (and [AVD Workbench](https://workbench.avd-ops.app/)).

```powershell
if (-not (Test-Path ~/avd-toolkit/.git)) { git clone https://github.com/avd-ops/avd-toolkit.git ~/avd-toolkit }
Set-Location ~/avd-toolkit; git checkout -q main; git pull -q --ff-only
Set-Location ./workbench
node ./remediate/scripts/server.mjs --vault ~/avd-private/vault --port 8787
```

## 2. Export a human-approved remediation plan ($0)

Inside the `portals/remediate/index.html` portal, correlate read-only probes with your vault context and choose one of three human-gated outputs:

- **Path A:** Copyable PowerShell or Bash fix block with preflight, rollback, and verification output.
- **Path B:** Deployment-agnostic `C24` (`avd-remediation-plan/v1`) target adapters (`GenericAvd`, `FederalAvd`, `AvdSwarm`, `LandingZone`).
- **Path C:** An `avd-toolkit/workbench/` plan handoff package for interactive, ITSM/Power Platform, or optional GitHub Environment approval.

## 3. Run the `workbench/` S1a spike in a lab (spend-guarded)

Test the read-only agent spike in a dedicated lab subscription; `Invoke-Spike.ps1` prices the run first and refuses to deploy if it exceeds the run or monthly cap.

Read the [S1a spike runbook](https://github.com/avd-ops/avd-toolkit/blob/main/workbench/spikes/s1a/README.md) for prerequisites and teardown verification before running.

```powershell
if (-not (Test-Path ~/avd-toolkit/.git)) { git clone https://github.com/avd-ops/avd-toolkit.git ~/avd-toolkit }
Set-Location ~/avd-toolkit; git checkout -q main; git pull -q --ff-only
Set-Location ./workbench
& ~/avd-toolkit/workbench/spikes/s1a/Invoke-Spike.ps1 -Provider Anthropic
```

## 4. Schedule diagnostic runbooks (zero-Actions or optional private workflow)

Adopters run `avd-toolkit/workbench/` read-only diagnostic runbooks (`runbooks/<agent>/<name>.md`) on any schedule without depending on GitHub Actions minutes or billing.

Run scheduled diagnostics via **Azure Automation**, **Azure Container Apps Jobs**, or local `cron` / Task Scheduler using your private companion repo, or optionally copy `workbench/templates/workflows/runbooks.yml` into your private repo with a read-only runner identity and kill switch ([workbench runbooks](https://github.com/avd-ops/avd-toolkit/blob/main/workbench/runbooks/README.md)).
