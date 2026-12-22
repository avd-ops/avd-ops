---
title: "Lab walkthrough: empty subscription to validated landing zone"
summary: "Take an empty lab subscription to a deployed Azure Virtual Desktop landing zone, validate it with avd-current-state, and run the clean-room replication checklist from Cloud Shell"
topic: "getting-started"
status: "verified"
canonical: https://avd-ops.dev/docs/getting-started/lab-walkthrough.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/getting-started/lab-walkthrough.md
---

# Lab walkthrough: empty subscription to validated landing zone

Go from an empty lab subscription to a deployed Azure Virtual Desktop landing zone, validate it with `avd-current-state`, archive raw evidence in your private companion repo, and tear down cleanly.

This walkthrough connects [avd-landing-zone](../repos/avd-landing-zone.md), [avd-current-state](../repos/avd-current-state.md), and [avd-assess](../repos/avd-assess.md) in self-contained Azure Cloud Shell (PowerShell) steps ([working from Cloud Shell](cloud-shell.md), [landing zone lesson 0015](https://github.com/avd-ops/avd-landing-zone/blob/master/build/lessons/0015-cloud-shell-ergonomics.md)). It requires zero standing Azure run store and zero GitHub Actions OIDC ([decision 0026](../decisions/0026-github-free-limits-and-near-zero-azure-hosting.md), [decision 0032](../decisions/0032-decouple-adopter-operations-from-github-actions.md)).

## 0. Create a private companion repo and print the replication checklist ($0)

Initialize your private companion repo (with `-PublicSafe` so history stays safe to open source) and print `make replicate`.

- **Cost:** $0. Raw outputs (`runs/raw/`, `-TeardownLogs Keep` exports, local `C17` run folder, and proposed drift baseline) stay gitignored on local disk (or in a separate forever-private archive repo via `-RawArchiveRepo`), while `runs/redacted/` and pinned manifests stay open-source-safe from commit 1 for a leak check and move to public under `avd-ops` ([your private companion repo](https://github.com/avd-ops/avd-ops/blob/main/docs/private-companion-repo.md)).
- **Details:** Run `make replicate` locally or paste the block below in Cloud Shell (`Invoke-AvdReplication.ps1`). Pass `-Planes azure` when skipping Microsoft Graph read consent, or `-Planes azure,entra` after `Connect-AvdLandingZone.ps1`. Replication pins immutable release tags `v1.1.0` (`avd-current-state`), `v4.3.0` (`avd-assess`), and `v0.2.0` (`avd-hcl` for `A2`), while keeping `avd-landing-zone` on `master` until live verification completes (`-LandingZoneRef` overrides when ready).

```powershell
if (-not (Test-Path ~/avd-ops/.git)) { git clone https://github.com/avd-ops/avd-ops.git ~/avd-ops }
Set-Location ~/avd-ops; git checkout -q main; git pull -q --ff-only
./scripts/ops/Initialize-AvdPrivateRepo.ps1 -RepoName avd-private -PublicSafe
./scripts/ops/Invoke-AvdReplication.ps1 -SubscriptionName "my-lab-sub" -Location centralus -Planes azure -PrivateRepo "owner/avd-private"
```

## 1. Preflight, 2x vCPU headroom, groups, and Key Vault recovery ($0)

Verify 2x regional vCPU quota headroom (for rotation and recovery), look up or create `AVD Users` and `AVD Admins`, recover any soft-deleted Key Vault, and start a local `C17` run folder.

- **Cost:** $0 (read-only checks against ARM, Microsoft Graph, and Azure Retail Prices; `-Local` writes `C17` run state locally with no standing Azure run store).
- **Details:** [avd-landing-zone deployment guide](https://github.com/avd-ops/avd-landing-zone/blob/master/docs/deploy.md) and [cost estimates decision 0010](https://github.com/avd-ops/avd-landing-zone/blob/master/build/decisions/0010-cost-estimates.md).

```powershell
if (-not (Test-Path ~/avd-landing-zone/.git)) { git clone https://github.com/avd-ops/avd-landing-zone.git ~/avd-landing-zone }
Set-Location ~/avd-landing-zone; git checkout -q master; git pull -q --ff-only
./scripts/ops/Start-AvdRunRecorder.ps1 -Local -ParameterFile parameters/dev.bicepparam -Location centralus
./scripts/ops/Connect-AvdLandingZone.ps1
./scripts/ops/Test-AvdLandingZoneReadiness.ps1 -PreDeployment -ParameterFile parameters/dev.bicepparam -Location centralus -UsersGroup 'AVD Users' -AdminsGroup 'AVD Admins' -SessionHostCount 2 -Fix -AddMeToGroups
```

```powershell
if (-not (Test-Path ~/avd-current-state/.git)) { git clone https://github.com/avd-ops/avd-current-state.git ~/avd-current-state }
Set-Location ~/avd-current-state; git checkout -q main; git pull -q --ff-only
git fetch --tags --force -q origin; git checkout -q v1.1.0
./avd_deployment_validator.ps1 -Mode PreDeployment -SubscriptionName "my-lab-sub" -Location centralus -SessionHostCount 2 -SessionHostVmSize Standard_E4as_v5 -OutputPath ~/avd-private/runs/raw
```

## 2. Deploy the dev landing zone (~$0.35 to $0.60/hour while running)

Deploy the `dev` parameter file into your isolated target subscription with daily auto-shutdown enabled by default.

- **Cost:** Billed by the hour for the session host VM, Premium Azure Files profile share, Log Analytics ingestion, and private endpoints while running; `parameters/dev.bicepparam` schedules daily host shutdown at 20:00 ([auto-shutdown decision 0011](https://github.com/avd-ops/avd-landing-zone/blob/master/build/decisions/0011-auto-shutdown.md)).
- **Details:** [avd-landing-zone README](https://github.com/avd-ops/avd-landing-zone/blob/master/README.md) and [five control planes decision 0034](../decisions/0034-consolidate-control-planes-and-park-layers.md).

```powershell
if (-not (Test-Path ~/avd-landing-zone/.git)) { git clone https://github.com/avd-ops/avd-landing-zone.git ~/avd-landing-zone }
Set-Location ~/avd-landing-zone; git checkout -q master; git pull -q --ff-only
bash ./scripts/deploy/deploy.sh -p parameters/dev.bicepparam -l centralus --users-group "AVD Users" --admins-group "AVD Admins"
```

## 3. Post-deployment setup and readiness check ($0 extra)

Configure the FSLogix storage Kerberos app, harden the share ACL, and verify session host registration and agent health.

- **Cost:** $0 beyond the running deployment. Pass `-SkipTenant` if you do not have Entra admin roles for Conditional Access / storage app consent.
- **Details:** [avd-landing-zone operations guide](https://github.com/avd-ops/avd-landing-zone/blob/master/docs/operations.md).

```powershell
if (-not (Test-Path ~/avd-landing-zone/.git)) { git clone https://github.com/avd-ops/avd-landing-zone.git ~/avd-landing-zone }
Set-Location ~/avd-landing-zone; git checkout -q master; git pull -q --ff-only
./scripts/ops/Connect-AvdLandingZone.ps1
./scripts/ops/Test-AvdLandingZoneReadiness.ps1 -NamePrefix avdlz -Environment dev -Fix -AllowHostStart
```

## 4. Collect, assess (`C21`), propose drift baseline, and validate ($0)

Scope the collector with `-SubscriptionNames` and explicit `-Planes` so sibling subscriptions or unconsented tenant planes never alter `C21` scores, then propose a drift baseline.

- **Cost:** $0 (read-only queries through Azure Resource Graph, ARM GET, and explicitly consented Microsoft Graph GET).
- **Details:** [avd-current-state README](https://github.com/avd-ops/avd-current-state/blob/main/README.md) and [assessment portal](https://avd-ops.github.io/avd-current-state/portal/).

```powershell
if (-not (Test-Path ~/avd-current-state/.git)) { git clone https://github.com/avd-ops/avd-current-state.git ~/avd-current-state }
Set-Location ~/avd-current-state; git checkout -q main; git pull -q --ff-only
git fetch --tags --force -q origin; git checkout -q v1.1.0
./avd_current_state_collector.ps1 -SubscriptionNames "my-lab-sub" -Planes azure -OutputPath ~/avd-private/runs/raw
./avd_deployment_validator.ps1 -Mode PostDeployment -SubscriptionName "my-lab-sub" -Planes azure -OutputPath ~/avd-private/runs/raw
./avd_current_state_facts.ps1 -PackagePath ~/avd-private/runs/raw -KeyPath ~/avd-private/vault/.brain/facts.key -NewKey -OutputPath ~/avd-private/runs/redacted -Assess
./avd_current_state_drift.ps1 -ProposeBaseline -OutputPath ~/avd-private/config
```

Validate any redacted `C11` or `C25` summary offline with `avd-assess/scripts/check_evidence.py` before opening a public submission PR or issue.

```powershell
if (-not (Test-Path ~/avd-assess/.git)) { git clone https://github.com/avd-ops/avd-assess.git ~/avd-assess }
Set-Location ~/avd-assess; git checkout -q main; git pull -q --ff-only
git fetch --tags --force -q origin; git checkout -q v4.3.0
python3 ./scripts/check_evidence.py ~/avd-private/runs/redacted/submission.json
```

## 5. Tear down the lab, archive locally (`-TeardownLogs Keep`), and leak-check before open sourcing

Export diagnostics locally, delete every billable resource, and leak-check redacted outputs before making the repo public on `avd-ops`.

- **Cost:** Stops all compute, storage, and networking meters once deletion completes.
- **Safety:** Export logs first (`Stop-AvdRunRecorder.ps1 -Local -BeforeCleanup`) so `-TeardownLogs Keep` evidence survives cleanup locally (pass `-CopyTo github -PrivateRepo "owner/avd-private-raw"` only to a separate forever-private archive repo—never onto a replication repo you intend to flip public; see [never delete the last copy](https://github.com/avd-ops/avd-ops/blob/main/docs/never-delete-the-last-copy.md), [never leave the meter running](https://github.com/avd-ops/avd-ops/blob/main/docs/never-leave-the-meter-running.md)).

```powershell
if (-not (Test-Path ~/avd-landing-zone/.git)) { git clone https://github.com/avd-ops/avd-landing-zone.git ~/avd-landing-zone }
Set-Location ~/avd-landing-zone; git checkout -q master; git pull -q --ff-only
./scripts/ops/Stop-AvdRunRecorder.ps1 -Local -BeforeCleanup -NamePrefix avdlz -Environment dev
./scripts/ops/Remove-AvdDemo.ps1 -NamePrefix avdlz -Environment dev -IncludeLandingZone -DiscardLastCopy -Force
./scripts/ops/Stop-AvdRunRecorder.ps1 -Local -Status torn-down
git -C ~/avd-private add runs/redacted/ && git -C ~/avd-private commit -m "Record H1.4 redacted replication summary"
gitleaks detect --source ~/avd-private
```
