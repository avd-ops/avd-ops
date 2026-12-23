# migration-factory (`avd-ops/migration-factory/`)

The open-source method and Layer A/B engine for automating the move from a measured current state (physical PCs, another VDI platform, RDS, an older AVD) to an approved Azure Virtual Desktop target state: who the users are and what they need, which host pools, sizes, app delivery, identity lane and region serve them, the deployable design (the target-state manifest), migration waves, and a before and after check.

> [!WARNING]
> **Personal project. Research only. Not for production. No warranty.**
> MIT License (see repository root [LICENSE](../LICENSE)). Not affiliated with, endorsed by, or supported by the author's employer, Liquidware, ServiceNow, or Microsoft.
>
> **Open-source unification ([ADR 0063](../docs/knowledge/decisions/0063-open-source-near-zero-avd-migration-factory.md)):**
> This engine was open-sourced under MIT and folded into `avd-ops/migration-factory/` as part of the `Adopt -> Bridge -> Gate` direction ([ADR 0056](../docs/knowledge/decisions/0056-ci-policy-reforms-and-staged-repo-consolidation.md), [ADR 0063](../docs/knowledge/decisions/0063-open-source-near-zero-avd-migration-factory.md)) alongside proposed research thesis [`T5`](../docs/thesis/T5-near-zero-avd-migration-factory.md). It builds on Microsoft's free starting points (CAF, WAF SDP, Windows 365 guides, FastTrack/App Assure, Azure Catalyst) and pinned `avd-assess` standards.

## Where it sits

It is an **engine that reads standards**. Every number, threshold, question and outcome it uses comes from the public AVD repos, cited at a pinned commit:

| It reads | From | For |
|---|---|---|
| Methods, gold standards, baseline profile, intake (C19), fact register (C15), delivery gaps | [avd-assess](https://github.com/avd-ops/avd-assess) | What good looks like and why |
| Current-state facts (C11), assessment report (C21), native AVD Insights usage (C27) | [avd-current-state](https://github.com/avd-ops/avd-current-state) | What is there now |
| Target-state manifest and approval (C14), forensic facts (C12), sizing evidence (C4), run records (C17), seed rules and catalog | `avd-ops/brain/` (formerly `avd-second-brain`, ADR 0056) | What it writes, and the public priors |
| Capabilities file and manifest reader | [avd-landing-zone](https://github.com/avd-ops/avd-landing-zone) | What the cloud-native target can deploy |
| Measured usage (`avd-measured-usage/v1`) | Any producer that writes the published format | How people actually work |

It writes the manifest, wave plans, sizing evidence, and forensic facts, and nothing else in Layer A. It never talks to a measurement product, never holds a user or machine name in Layer A, never changes Azure directly, and never writes a standard of its own.

## End-to-End Pipeline (PowerShell 7.4+ & Python 3.12+)

Requires PowerShell `7.4+` and Python `3.12+` (`pip install pyyaml jsonschema`).

### PowerShell Entry Points (Matching `avd-landing-zone` & `avd-current-state`)

```powershell
# Run the full pipeline (or a single stage via -Stage Join|Gate|Analyze|Design|Waves|Approve|Bind|Verify)
./Invoke-AvdMigrationFactory.ps1 `
  -Stage All `
  -SyntheticSize hybrid-rds-vdi `
  -EngagementPath ./run/engagement `
  -VaultPath ./run/vault `
  -OutputPath ./run/bound `
  -Affinity enforce -Bandwidth enforce -Capacity enforce -StampReady enforce
```

### Step-by-Step Python CLI Pipeline

```bash
# 0. Verify all pinned upstream standards & schemas match SHA-256 hashes
PYTHONPATH=src python3 -m avdmf.cli check-pins

# 1. (Optional) Generate a deterministic synthetic engagement + local vault
#    Available sizes: small-rds | hybrid-rds-vdi | enterprise-scale
PYTHONPATH=src python3 -m avdmf.cli generate-synthetic \
  --size hybrid-rds-vdi \
  --engagement ./run/engagement \
  --vault ./run/vault

# 2. JOIN: validate and join C11, C19, C21, and measured-usage/v1
PYTHONPATH=src python3 -m avdmf.cli join --engagement ./run/engagement

# 3. GATE: evaluate 7 readiness categories & telemetry confidence tier
PYTHONPATH=src python3 -m avdmf.cli gate --engagement ./run/engagement

# 4. ANALYZE: map cohorts to personas, peak concurrency, right-sizing & app disposition
PYTHONPATH=src python3 -m avdmf.cli analyze --engagement ./run/engagement

# 5. SHARD & DESIGN: shard across stamps/shares and emit C14 target-state-manifest.json
PYTHONPATH=src python3 -m avdmf.cli design --engagement ./run/engagement

# 6. WAVES: run the 4-factor Wave Solver (enforce | warn | off per constraint)
PYTHONPATH=src python3 -m avdmf.cli waves \
  --engagement ./run/engagement \
  --affinity enforce \
  --bandwidth enforce \
  --capacity enforce \
  --stamp-ready enforce

# 7. APPROVE: record human sign-off on the exact SHA-256 of manifest.json
PYTHONPATH=src python3 -m avdmf.cli approve \
  --engagement ./run/engagement \
  --reviewer "lead-architect" \
  --decision approved

# 8. BIND (Layer B): combine approved Layer A artifacts with local vault to emit
#    stamp-<NN>.bicepparam, LZA parameters, wave-<NN>-*.ps1 scripts,
#    Wave Runbook Packages (runbooks/<wave-id>/), and C17 run records
PYTHONPATH=src python3 -m avdmf.cli bind \
  --engagement ./run/engagement \
  --vault ./run/vault \
  --output ./run/bound

# 8b. RUNBOOKS (optional standalone Layer B): render Wave Runbook Packages only
#     (MOP, CAB change package JSON/MD, rollout comms, hypercare/BAU handoff)
#     from ../templates/migration-runbooks/ without emitting Bicep parameters
PYTHONPATH=src python3 -m avdmf.cli runbooks \
  --engagement ./run/engagement \
  --vault ./run/vault \
  --output ./run/bound

# 9. VERIFY: compare pre-migration and post-cutover telemetry, emit C4 sizing evidence
#    and C12 forensic facts, dynamically recalibrate sizing if drift > 15%, and gate Wave N+1
PYTHONPATH=src python3 -m avdmf.cli verify \
  --engagement ./run/engagement \
  --wave 0

# 10. (Optional) SHARED C29 EXPORT: strip high-entropy quasi-identifiers, rotate
#     estate/engagement hashes with a fresh salt, and enforce cohort k-anonymity
PYTHONPATH=src python3 -m avdmf.cli export-shared-waves \
  --engagement ./run/engagement \
  --out ./run/shared-waves.json \
  --min-cohort-k 3 \
  --min-users 10
```

## Read-Only PowerShell Collectors (`scripts/collectors/`)

All collectors require PowerShell `7.4+`, never modify source estates, and hash identifiers with a local salt into `vault.json` so exported `source-inventory.json` is immediately Layer A safe:

- `scripts/collectors/Export-MulticloudSourceInventory.ps1` — Normalizes AWS WorkSpaces, AppStream 2.0, GCP VDI, VMware vSphere (RVTools), Hyper-V, and physical PC inventories into `avd-source-inventory/v1`.
- `scripts/collectors/Export-RdsSourceInventory.ps1` — Queries Windows Server RDS Session Broker / Host telemetry to emit `avd-source-inventory/v1`.
- `scripts/collectors/Export-VdiSourceInventory.ps1` — Transforms exports from third-party VDI brokers into `avd-source-inventory/v1`.
- *(Note: `Export-AvdInsightsUsage.ps1` lives in `avd-ops/avd-current-state`.)*

## Documentation & Architecture

- Design specification: [docs/spec.md](docs/spec.md)
- Repository history (superseded by ADR 0063): [docs/decisions/0001-own-repo-built-to-open.md](docs/decisions/0001-own-repo-built-to-open.md)
- Why personas come from avd-assess: [docs/decisions/0002-personas-from-avd-assess.md](docs/decisions/0002-personas-from-avd-assess.md)
- End-to-end automation, multi-stamp sharding and configurable waves: [docs/decisions/0003-end-to-end-migration-and-multi-stamp.md](docs/decisions/0003-end-to-end-migration-and-multi-stamp.md)
- Lessons learned: [docs/lessons/README.md](docs/lessons/README.md)
- Rules for contributors and agents: [../CLAUDE.md](../CLAUDE.md)
