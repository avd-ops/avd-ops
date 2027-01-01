---
title: "Lab walkthrough: empty subscription to validated landing zone"
summary: "Take an empty lab subscription to a validated Azure Virtual Desktop landing zone using avd-toolkit/deploy/ and avd-inspect from Cloud Shell"
topic: "getting-started"
status: "verified"
canonical: https://avd-ops.dev/docs/getting-started/lab-walkthrough.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/getting-started/lab-walkthrough.md
---

# Lab walkthrough: empty subscription to validated landing zone

Go from an empty lab subscription to a deployed Azure Virtual Desktop landing zone, validate it with `avd-inspect`, archive raw evidence privately, and tear down cleanly.

This walkthrough connects [avd-toolkit (`deploy/` and `standards/`)](../repos/avd-toolkit.md) and [avd-inspect](../repos/avd-inspect.md) in self-contained Azure Cloud Shell (PowerShell) steps ([working from Cloud Shell](cloud-shell.md), [deploy lesson 0015](https://github.com/avd-ops/avd-toolkit/blob/main/deploy/build/lessons/0015-cloud-shell-ergonomics.md)). It requires zero standing Azure run store and zero GitHub Actions OIDC ([decision 0026](../decisions/0026-github-free-limits-and-near-zero-azure-hosting.md), [decision 0032](../decisions/0032-decouple-adopter-operations-from-github-actions.md)). If your network blocks GitHub, follow [Use avd-ops without GitHub access (Phase 1)](offline-delivery.md) instead of cloning directly from `github.com`.

## 0. Create a private companion repo and print the replication checklist ($0)

Initialize your private companion repo (with `-PublicSafe` so history stays safe to open source) and print `make replicate`.

- **Cost:** $0. Raw outputs (`runs/raw/`, `-TeardownLogs Keep` exports, local `C17` run folder, and proposed drift baseline) stay gitignored on local disk (or in a separate forever-private archive repo via `-RawArchiveRepo`), while `runs/redacted/` and pinned manifests stay open-source-safe from commit 1 for a leak check and move to public under `avd-ops` ([your private companion repo](https://github.com/avd-ops/avd-ops/blob/main/docs/private-companion-repo.md)).
- **Details:** Run `make replicate` locally or paste the block below in Cloud Shell (`Invoke-AvdReplication.ps1`). Pass `-Planes azure` when skipping Microsoft Graph read consent, or `-Planes azure,entra` after `Connect-AvdLandingZone.ps1`. Replication pins `avd-inspect` and `avd-toolkit` tags (`deploy/v*`, `standards/v*`) cleanly.

```powershell
if (-not (Test-Path ~/avd-ops/.git)) { git clone https://github.com/avd-ops/avd-ops.git ~/avd-ops }
Set-Location ~/avd-ops; git checkout -q main; git pull -q --ff-only
./scripts/ops/Initialize-AvdPrivateRepo.ps1 -RepoName avd-private -PublicSafe
./scripts/ops/Invoke-AvdReplication.ps1 -SubscriptionName "my-lab-sub" -Location centralus -Planes azure -PrivateRepo "owner/avd-private"
```

## 1. Preflight, 2x vCPU headroom, groups, and Key Vault recovery ($0)

Verify 2x regional vCPU quota headroom (for rotation and recovery), look up or create `AVD Users` and `AVD Admins`, recover any soft-deleted Key Vault, and validate pre-deployment state.

- **Cost:** $0 (read-only checks against ARM, Microsoft Graph, and Azure Retail Prices; `-Local` writes `C17` run state locally with no standing Azure run store).
- **Details:** [avd-toolkit deploy guide](https://github.com/avd-ops/avd-toolkit/blob/main/deploy/docs/deploy.md) and [cost estimates decision 0010](https://github.com/avd-ops/avd-toolkit/blob/main/deploy/build/decisions/0010-cost-estimates.md).

```powershell
if (-not (Test-Path ~/avd-toolkit/.git)) { git clone https://github.com/avd-ops/avd-toolkit.git ~/avd-toolkit }
Set-Location ~/avd-toolkit; git checkout -q main; git pull -q --ff-only
Set-Location ./deploy
./scripts/ops/Connect-AvdLandingZone.ps1
./scripts/ops/Test-AvdLandingZoneReadiness.ps1 -PreDeployment -Location centralus -UsersGroup 'AVD Users' -AdminsGroup 'AVD Admins' -SessionHostCount 2 -Fix -AddMeToGroups
```

```powershell
if (-not (Test-Path ~/avd-inspect/.git)) { git clone https://github.com/avd-ops/avd-inspect.git ~/avd-inspect }
Set-Location ~/avd-inspect; git checkout -q main; git pull -q --ff-only
./avd_deployment_validator.ps1 -Mode PreDeployment -SubscriptionName "my-lab-sub" -Location centralus -SessionHostCount 2 -SessionHostVmSize Standard_E4as_v5 -OutputPath ~/avd-private/runs/raw
```

## 2. Deploy the dev landing zone (~$0.35 to $0.60/hour while running)

Estimate cost and deploy an approved `deploy-config.json` into your isolated target subscription using `Invoke-FederalAvdDeploy.ps1` or the [hosted deploy stepper](https://avd-ops.app/deploy/).

- **Cost:** Billed by the hour for the session host VM, Premium Azure Files profile share, Log Analytics ingestion, and private endpoints while running; always verify `-EstimateOnly` and teardown deadlines first ([auto-shutdown decision 0011](https://github.com/avd-ops/avd-toolkit/blob/main/deploy/build/decisions/0011-auto-shutdown.md)).
- **Details:** [avd-toolkit deploy README](https://github.com/avd-ops/avd-toolkit/blob/main/deploy/README.md) and [ADR 0078](../decisions/0078-reframe-avd-landing-zone-as-ai-assisted-avd-win365-front-door.md).

```powershell
if (-not (Test-Path ~/avd-toolkit/.git)) { git clone https://github.com/avd-ops/avd-toolkit.git ~/avd-toolkit }
Set-Location ~/avd-toolkit; git checkout -q main; git pull -q --ff-only
Set-Location ./deploy
pwsh -NoLogo -File ./scripts/deploy/Invoke-FederalAvdDeploy.ps1 -ConfigFile ~/avd-private/deploy-config.json -EstimateOnly
```

## 3. Post-deployment setup and readiness check ($0 extra)

Configure the FSLogix storage Kerberos app, harden the share ACL, and verify session host registration and agent health.

- **Cost:** $0 beyond the running deployment. Pass `-SkipTenant` if you do not have Entra admin roles for Conditional Access / storage app consent.
- **Details:** [avd-toolkit deploy operations guide](https://github.com/avd-ops/avd-toolkit/blob/main/deploy/docs/operations.md).

```powershell
if (-not (Test-Path ~/avd-toolkit/.git)) { git clone https://github.com/avd-ops/avd-toolkit.git ~/avd-toolkit }
Set-Location ~/avd-toolkit; git checkout -q main; git pull -q --ff-only
Set-Location ./deploy
./scripts/ops/Connect-AvdLandingZone.ps1
./scripts/ops/Test-AvdLandingZoneReadiness.ps1 -NamePrefix avdlz -Environment dev -Fix -AllowHostStart
```

## 4. Collect, assess (`C21`), propose drift baseline, and validate ($0)

Scope the collector with `-SubscriptionNames` and explicit `-Planes` so sibling subscriptions or unconsented tenant planes never alter `C21` scores, then propose a drift baseline.

- **Cost:** $0 (read-only queries through Azure Resource Graph, ARM GET, and explicitly consented Microsoft Graph GET).
- **Details:** [avd-inspect README](https://github.com/avd-ops/avd-inspect/blob/main/README.md) and [assessment portal](https://avd-ops.app/assess/).

```powershell
if (-not (Test-Path ~/avd-inspect/.git)) { git clone https://github.com/avd-ops/avd-inspect.git ~/avd-inspect }
Set-Location ~/avd-inspect; git checkout -q main; git pull -q --ff-only
./avd_current_state_collector.ps1 -SubscriptionNames "my-lab-sub" -Planes azure -OutputPath ~/avd-private/runs/raw
./avd_deployment_validator.ps1 -Mode PostDeployment -SubscriptionName "my-lab-sub" -Planes azure -OutputPath ~/avd-private/runs/raw
./avd_current_state_facts.ps1 -PackagePath ~/avd-private/runs/raw -KeyPath ~/avd-private/vault/.brain/facts.key -NewKey -OutputPath ~/avd-private/runs/redacted -Assess
./avd_current_state_drift.ps1 -ProposeBaseline -OutputPath ~/avd-private/config
```

Validate any redacted `C11` or `C25` summary offline with `avd-toolkit/standards/scripts/check_evidence.py` before opening a public submission PR or issue.

```powershell
if (-not (Test-Path ~/avd-toolkit/.git)) { git clone https://github.com/avd-ops/avd-toolkit.git ~/avd-toolkit }
Set-Location ~/avd-toolkit; git checkout -q main; git pull -q --ff-only
Set-Location ./standards
python3 ./scripts/check_evidence.py ~/avd-private/runs/redacted/submission.json
```

## 5. Tear down the lab, archive locally (`-TeardownLogs Keep`), and leak-check before open sourcing

Export diagnostics locally, delete every billable resource, and leak-check redacted outputs before making the repo public on `avd-ops`.

- **Cost:** Stops all compute, storage, and networking meters once deletion completes.
- **Safety:** Export logs first (`Stop-AvdRunRecorder.ps1 -Local -BeforeCleanup`) so `-TeardownLogs Keep` evidence survives cleanup locally (pass `-CopyTo github -PrivateRepo "owner/avd-private-raw"` only to a separate forever-private archive repo—never onto a replication repo you intend to flip public; see [never delete the last copy](https://github.com/avd-ops/avd-ops/blob/main/docs/never-delete-the-last-copy.md), [never leave the meter running](https://github.com/avd-ops/avd-ops/blob/main/docs/never-leave-the-meter-running.md)).

```powershell
if (-not (Test-Path ~/avd-toolkit/.git)) { git clone https://github.com/avd-ops/avd-toolkit.git ~/avd-toolkit }
Set-Location ~/avd-toolkit; git checkout -q main; git pull -q --ff-only
Set-Location ./deploy
./scripts/ops/Stop-AvdRunRecorder.ps1 -Local -BeforeCleanup -NamePrefix avdlz -Environment dev
./scripts/ops/Remove-AvdDemo.ps1 -NamePrefix avdlz -Environment dev -IncludeLandingZone -DiscardLastCopy -Force
./scripts/ops/Stop-AvdRunRecorder.ps1 -Local -Status torn-down
git -C ~/avd-private add runs/redacted/ && git -C ~/avd-private commit -m "Record H1.4 redacted replication summary"
gitleaks detect --source ~/avd-private
```
