---
title: "Stand up avd-remediate and avd-swarm in a lab"
summary: "Launch the avd-remediate local troubleshooting portal against an estate vault, and run the spend-guarded avd-swarm S1a spike in a dedicated lab"
topic: "getting-started"
status: "unverified"
canonical: https://avd-ops.dev/docs/getting-started/remediate-and-swarm.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/getting-started/remediate-and-swarm.md
---

# Stand up avd-remediate and avd-swarm in a lab

Run `avd-remediate` locally at `$0` for guided diagnosis and human-approved fix plans, and try `avd-swarm`'s spend-guarded S1a spike in a throwaway lab subscription.

Both tools are **unparked** for thin-loop lab validation under [decision 0053](../decisions/0053-recenter-on-measurement-benchmarking-and-governed-automation.md) (amending [decision 0034](../decisions/0034-consolidate-control-planes-and-park-layers.md)). They remain experimental; never run them against a production tenant. For `avd-swarm`, the write path only runs from a private adopter repo ([avd-swarm README](https://github.com/avd-ops/avd-swarm#readme)). For the unified browser UI path across Tiers 0, 1, and 2, follow [Adopt AVD Workbench (.app)](workbench-adopter-onboarding.md).

## 1. Launch `avd-remediate` against your estate vault ($0)

Start the local portal server pointed at your private estate vault to correlate `C11` facts, `C21` assessments, and `C24` remediation plans.

In Azure Cloud Shell, use **Web preview** on port `8787` after starting the server. You can also open `site/portal/index.html` directly as a static portal with no backend.

```powershell
if (-not (Test-Path ~/avd-remediate/.git)) { git clone https://github.com/avd-ops/avd-remediate.git ~/avd-remediate }
Set-Location ~/avd-remediate; git checkout -q main; git pull -q --ff-only
node ./scripts/server.mjs --vault ~/avd-private/vault --port 8787
```

## 2. Export a human-approved remediation plan ($0)

Inside the `avd-remediate` portal, correlate read-only probes with your vault context and choose one of three human-gated outputs:

- **Path A:** Copyable PowerShell or Bash fix block with preflight, rollback, and verification output.
- **Path B:** Deployment-agnostic `C24` (`avd-remediation-plan/v1`) target adapters (`GenericAvd`, `FederalAvd`, `AvdSwarm`, `LandingZone`).
- **Path C:** An `avd-swarm` plan handoff package for interactive, ITSM/Power Platform, or optional GitHub Environment approval.

## 3. Run the `avd-swarm` S1a spike in a lab (spend-guarded)

Test `avd-swarm`'s read-only agent spike in a dedicated lab subscription; `Invoke-Spike.ps1` prices the run first and refuses to deploy if it exceeds the run or monthly cap.

Read the [S1a spike runbook](https://github.com/avd-ops/avd-swarm/blob/main/spikes/s1a/README.md) for prerequisites and teardown verification before running.

```powershell
if (-not (Test-Path ~/avd-swarm/.git)) { git clone https://github.com/avd-ops/avd-swarm.git ~/avd-swarm }
Set-Location ~/avd-swarm; git checkout -q main; git pull -q --ff-only
& ~/avd-swarm/spikes/s1a/Invoke-Spike.ps1 -Provider Anthropic
```

## 4. Schedule diagnostic runbooks (zero-Actions or optional private workflow)

Adopters run `avd-swarm`'s read-only diagnostic runbooks (`runbooks/<agent>/<name>.md`) on a schedule without depending on GitHub Actions billing or minutes, or optionally via a private workflow.

Run scheduled diagnostics via **Azure Automation**, **Azure Container Apps Jobs**, or local `cron` / Task Scheduler using your private companion repo, or optionally copy `templates/workflows/runbooks.yml` into your private repo with a read-only runner identity and kill switch ([avd-swarm runbooks](https://github.com/avd-ops/avd-swarm/blob/main/runbooks/README.md)).
