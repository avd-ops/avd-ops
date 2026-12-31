---
title: "AVD Migration Playbook"
summary: "Run an open-source, Microsoft-aligned AVD migration using CAF/WAF/Windows 365 guidance, migration-factory, and Wave Runbook Packages"
topic: "getting-started"
status: "partial"
canonical: https://avd-ops.dev/docs/getting-started/migration-playbook.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/getting-started/migration-playbook.md
---

# AVD Migration Playbook

Plan, gate, communicate, cut over, and verify an Azure Virtual Desktop migration using free Microsoft starting points, `avd-ops/migration-factory/`, and zero-PII Wave Runbook Packages.

This playbook implements the **Adopt -> Bridge -> Gate** pattern accepted in [decision 0063](../decisions/0063-open-source-near-zero-avd-migration-factory.md). It unifies Microsoft's free prose guidance with the open `avd-ops` toolkit so organizations do not have to buy a commercial migration platform just to connect discovery, wave readiness, change approvals, cutover runbooks, and verification.

> [!NOTE]
> Community research project, not for production, provided as is; not affiliated with the author's employer or Microsoft. Test every wave workflow offline or in a dedicated lab subscription first.

## 1. Zero-reinvention baseline (Adopt -> Bridge -> Gate)

Adopt Microsoft's free guidance as-is, bridge human-led workflows with composable templates, and gate only the seven AVD-specific failure modes Microsoft leaves open.

- **Adopt free Microsoft starting points:** Normative pins live in [avd-toolkit (`standards/`)](../repos/avd-toolkit.md) (`caf-migration-roadmap`, `caf-migration-execution`, `caf-assess-cloud-risks`, `waf-safe-deployments`, `vdi-get-started-readiness`, `win365-planning-guide`, `win365-operations-guide`, `fasttrack-win365-app-assure`, and `azure-catalyst-overview`).
- **Scope boundary:** FastTrack explicitly excludes Azure Virtual Desktop onboarding, and Azure Catalyst (formerly Azure Migrate) focuses on servers, databases, and web apps.
- **Bridge with existing tools:** Send communications through M365/Teams/Email, track RAID in Azure DevOps, GitHub Issues, or Jira using CAF risk fields, and route approvals through the [5+2 ITSM Change-Gate adapter](../concepts/itsm-change-gate-adapter.md).
- **Gate the seven AVD gaps:** `avd-toolkit/standards/gaps/migration-delivery.md` defines the seven deterministic rules implemented in `migration-factory/`: app-readiness backward scheduling with an explicit unclassified-app default, three-state capacity tracking (`quota-granted` -> `capacity-validated` -> `capacity-consumed`), step-function dual-run FinOps sensitivity, auditable expiring waivers, first-target-write Point of No Return (PONR), partial-wave carry-over with zombie dual-access revocation, and `C30` drift-vs-prediction separation.

## 2. End-to-end delivery flow across `avd-ops`

Every migration stage reuses an existing `avd-ops`, `avd-inspect`, or `avd-toolkit` component or contract from discovery through BAU handoff.

| Stage | Primary tool / contract | Output |
|---|---|---|
| 1. Discovery & baseline | [avd-inspect](../repos/avd-inspect.md) (`C11`, `C21`, `C27`) and read-only collectors | Pseudonymous source inventory and measured usage |
| 2. Standards & gaps | [avd-toolkit (`standards/`)](../repos/avd-toolkit.md) (`C15`, `C19`, `gaps/migration-delivery.md`) | Pinned readiness rules, persona baselines, and delivery gaps |
| 3. Design & wave planning | [`migration-factory/`](https://github.com/avd-ops/avd-ops/tree/main/migration-factory) (`C14`, `avd-wave-plan/v1`) | Sharded target-state manifest, cost estimates, and wave schedule |
| 4. Human approval | `avdmf approve` + [ITSM Change-Gate adapter](../concepts/itsm-change-gate-adapter.md) | SHA-256 checksummed `manifest.approval.json` and CAB ticket reference |
| 5. Layer B binding & runbooks | `avdmf bind` / `avdmf runbooks` + [`templates/migration-runbooks/`](https://github.com/avd-ops/avd-ops/tree/main/templates/migration-runbooks) | `.bicepparam` files, wave PowerShell scripts, and Wave Runbook Packages |
| 6. Client pre-check & host proof | [linecheck](../repos/avd-linecheck.md) and [benchmark](migrate-and-benchmark.md) (`C25`) | Self-service RTT/jitter check and lab benchmark evidence |
| 7. Target deployment | `Azure/FederalAVD` (default) or [avd-toolkit (`deploy/`)](../repos/avd-toolkit.md) | Approved target AVD stamps |
| 8. Post-wave parity & BAU exit | `avdmf verify` (`C30`, `C4`, `C12`) + `hypercare-bau-handoff.md` | Drift-vs-prediction verdict and service-owner BAU sign-off |

## 3. Wave Runbook Package (four standard artifacts)

Each wave renders a portable four-part **Wave Runbook Package** locally into `<output>/runbooks/<wave-id>/` from [`templates/migration-runbooks/`](https://github.com/avd-ops/avd-ops/tree/main/templates/migration-runbooks).

1. **Cutover Runbook (MOP) — `wave-mop.md`:** Machine-checked preconditions (manifest SHA-256, `capacity-validated` recheck, app readiness, expiring waivers), Prestage -> Cutover -> smoke-test checklist, **first-target-write PONR** policy, stop conditions, and rollback script reference.
2. **CAB Change Package — `cab-change-package.md` + `cab-change-package.json`:** Human summary paired with one canonical zero-PII JSON evidence packet (`avd-cab-change-package/v1`) aligned with the [5+2 ITSM Change-Gate adapter](../concepts/itsm-change-gate-adapter.md).
3. **Rollout Communications Templates — `rollout-communications.md`:** Microsoft's Windows 365 three-phase communications cadence (`Kickoff T-21d`, `Pilot T-7d`, `Onboarding T-2d/Day-0`), `T+3d` stabilization check-in, plus deferral and rollback notices carrying the `$0` [avd-linecheck](../repos/avd-linecheck.md) link.
4. **Hypercare and BAU Handoff — `hypercare-bau-handoff.md`:** Named daily ops owners (minimum two), Day-1 service-desk cheat sheet, `C30` infrastructure parity summary, partial-wave straggler carry-over and dual-access revocation checks, and distinct service-owner BAU acceptance sign-off.

You can copy the templates manually for a `$0` zero-tooling engagement or render them automatically via Layer B (`avdmf bind` or `avdmf runbooks`).

## 4. Try the offline synthetic pipeline (`$0`)

Run the full Layer A/B pipeline locally with Python 3.12+ (`pyyaml`, `jsonschema`) and synthetic data before connecting any real estate exports.

```powershell
if (-not (Test-Path ~/avd-ops/.git)) { git clone https://github.com/avd-ops/avd-ops.git ~/avd-ops }
Set-Location ~/avd-ops; git checkout -q main; git pull -q --ff-only
Set-Location ~/avd-ops/migration-factory
$env:PYTHONPATH = "src"

python3 -m avdmf.cli check-pins
python3 -m avdmf.cli generate-synthetic --size hybrid-rds-vdi --engagement ./run/engagement --vault ./run/vault
python3 -m avdmf.cli join --engagement ./run/engagement
python3 -m avdmf.cli gate --engagement ./run/engagement
python3 -m avdmf.cli analyze --engagement ./run/engagement
python3 -m avdmf.cli design --engagement ./run/engagement
python3 -m avdmf.cli waves --engagement ./run/engagement
python3 -m avdmf.cli approve --engagement ./run/engagement --reviewer "lead-architect" --decision approved
python3 -m avdmf.cli bind --engagement ./run/engagement --vault ./run/vault --output ./run/bound
python3 -m avdmf.cli verify --engagement ./run/engagement --wave 0
```

To regenerate only the Wave Runbook Packages without emitting `.bicepparam` files, run `python3 -m avdmf.cli runbooks --engagement ./run/engagement --vault ./run/vault --output ./run/bound` (or `./Invoke-AvdMigrationFactory.ps1 -Stage Runbooks`).

## 5. Layer A vs. Layer B privacy boundary

Keep all identifiers, credentials, emails, and operational contacts out of Layer A and out of `cab-change-package.json`.

- **Layer A (pseudonymous):** `manifest.json`, `wave-plan.json`, `verify-report.json`, and `cab-change-package.json` carry salted hashes and role labels only. `avdmf` runs a fail-closed redaction guard before emitting `cab-change-package.json`.
- **Layer B (local operator workspace):** `vault.json`, `.bicepparam` files, rendered `wave-*.ps1` scripts, and operational Markdown runbooks (`rollout-communications.md`, `hypercare-bau-handoff.md`) stay local to your private workspace or ITSM system.
- **No production auto-cutover:** Production-mutating cutover cmdlets remain deferred behind lab-validated harnesses; this playbook emits reviewed runbooks and read-only preflight checks first.
- **Open research:** Calibration and re-identification resistance tests are tracked under proposed thesis `T5` ([`docs/thesis/T5-near-zero-avd-migration-factory.md`](https://github.com/avd-ops/avd-ops/blob/main/docs/thesis/T5-near-zero-avd-migration-factory.md)).

## 6. Composable migration scenarios and graduated `C28`

`avd-toolkit/standards/` graduates the expanded `C28` (`avd-source-inventory/v1`) schema and adds a composable `avd-assess-migration-scenarios/v1` catalog pinned in `migration-factory/`.

- **Graduated `C28` (`avd-source-inventory/v1`):** `migration-factory/` pins `contracts/schemas/source-inventory.schema.json` directly (covering `avd-classic`, `avd-managed`, `avd-brokered`, `windows-365`, `aws-workspaces`, `aws-appstream`, `gcp-vdi`, `vsphere-rvtools`, `hyper-v`, `physical-pc`, and `multi-tenant-avd`, plus cloud SMB/S3/`cloudpc-local` profile formats and optional sovereignty/latency/shift metadata).
- **Composable scenario catalog (`avd-assess-migration-scenarios/v1`):** Instead of enumerating thousands of flat combinations, `migration-scenarios.yaml` models migrations across **9 orthogonal axes**, **12 flat deterministic rules (arity 1..3)** with positive/negative fixtures, and **10 `seed`-maturity starter archetypes** covering physical PCs, brokered AVD, managed overlays, bidirectional AVD and Windows 365, tenant-to-tenant, Commercial to US Government, other-cloud VDI, on-premises RDS/VDI, and native to vendor-managed or brokered deployments.
- **Aligned profile transition paths:** `avd-toolkit/standards/gaps/migration-readiness.md` and `C29` (`avd-wave-plan/v1`) both document and accept all five paths (`path-1-fresh-kfm` through `path-5-cloudpc-intune-reset`), alongside live-pinned Microsoft Learn references (`avd-move-resources`, `win365-migration-api`, `avd-app-attach-partners`, and `azure-sub-tenant-transfer`).
- **Fail-open expansion:** New scenario combinations expand additively through axis values, rules, archetypes, and optional `extensions` without changing `C28`/`C29` required fields.
