---
title: "Run a bounded RSI loop on a lab estate"
summary: "Connect avd-current-state, avd-remediate, an estate vault, and avd-swarm into a human-gated recursive self-improvement loop"
topic: "getting-started"
status: "plan"
canonical: https://avd-ops.dev/docs/getting-started/bounded-rsi-loop.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/getting-started/bounded-rsi-loop.md
---

# Run a bounded RSI loop on a lab estate

Use a private companion repo and estate vault to measure your lab AVD estate, approve Ring 0 improvements, verify outcomes, and harvest generalized lessons.

> [!WARNING]
> **Deprecated reference (Decision 0053 §4).** [Decision 0030](../decisions/0030-bounded-rsi-loop.md) (`bounded-rsi-loop`) remains **deprecated** under accepted [decision 0053](../decisions/0053-recenter-on-measurement-benchmarking-and-governed-automation.md). This walkthrough is retained for historical reference while `C35` pre/post-change fitness scoring remains active as a hook in `avd-remediate` and `avd-swarm`.

Everything here is a personal research project: not for production, provided as is, and not affiliated with the author's employer or Microsoft. Follow [decision 0030](../decisions/0030-bounded-rsi-loop.md) and the [C35 fitness contract](../concepts/rsi-fitness-contract.md) in a dedicated throwaway lab subscription.

## 1. Sense and ingest a baseline ($0)

Collect read-only `C11`/`C21` facts with `avd-current-state` and ingest them into your private estate vault to establish your `preFitness` baseline.

Make sure your private companion repo (`~/avd-private/vault`) is initialized per the [estate vault walkthrough](estate-vault.md).

```powershell
if (-not (Test-Path ~/avd-current-state/.git)) { git clone https://github.com/avd-ops/avd-current-state.git ~/avd-current-state }
if (-not (Test-Path ~/avd-second-brain/.git)) { git clone https://github.com/avd-ops/avd-second-brain.git ~/avd-second-brain }
Set-Location ~/avd-second-brain; git checkout -q main; git pull -q --ff-only
./vault/avd_second_brain.ps1 -BrainPath ~/avd-private/vault -PackagePath ~/avd-current-state/output
```

## 2. Diagnose and draft a Ring 0 delta ($0)

Launch `avd-remediate` locally against your vault to correlate host probes and export a single-variable Ring 0 `C24` or `avd-swarm` `C9` plan with a rollback snapshot.

In Azure Cloud Shell, open **Web preview** on port `8787` after starting the server, as described in [remediate-and-swarm](remediate-and-swarm.md).

```powershell
if (-not (Test-Path ~/avd-remediate/.git)) { git clone https://github.com/avd-ops/avd-remediate.git ~/avd-remediate }
Set-Location ~/avd-remediate; git checkout -q main; git pull -q --ff-only
node ./scripts/server.mjs --vault ~/avd-private/vault --port 8787
```

## 3. Approve via Change-Gate and verify post-change fitness

Approve and run the `C9` plan on Ring 0 only, then re-run `avd-current-state` and `avd-remediate` probes to record `postFitness`.

Gate execution via interactive CLI confirmation, your ITSM / Power Platform Change-Gate, or an optional GitHub Environment. Never run `avd-swarm` write actions from a public repo. If `postFitness` shows `regressed`, apply the pre-attached rollback plan and keep the failure record in your private vault so `avd-swarm` does not repeat the same change.

## 4. Harvest generalized lessons back to `avd-second-brain` ($0)

Run `Get-VaultHarvest.ps1` to surface anonymized patterns from your vault and submit verified improvements to `avd-ops` or `avd-second-brain` via a `kb-feedback` issue.

`Get-VaultHarvest.ps1` writes nothing and flags lines that resemble tenant-specific data so you can scrub them before opening a PR.

```powershell
if (-not (Test-Path ~/avd-second-brain/.git)) { git clone https://github.com/avd-ops/avd-second-brain.git ~/avd-second-brain }
Set-Location ~/avd-second-brain; git checkout -q main; git pull -q --ff-only
./scripts/Get-VaultHarvest.ps1 -VaultPath ~/avd-private/vault
```
