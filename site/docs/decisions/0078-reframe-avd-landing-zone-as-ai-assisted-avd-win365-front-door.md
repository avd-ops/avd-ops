---
title: "0078. Reframe avd-landing-zone as the AI-assisted AVD and Windows 365 landing-zone front door"
summary: ""
topic: "decisions"
status: "accepted"
canonical: https://avd-ops.dev/docs/decisions/0078-reframe-avd-landing-zone-as-ai-assisted-avd-win365-front-door.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/decisions/0078-reframe-avd-landing-zone-as-ai-assisted-avd-win365-front-door.md
---

# 0078. Reframe avd-landing-zone as the AI-assisted AVD and Windows 365 landing-zone front door

Promote `avd-landing-zone` back to `active` as the CLI, agent, and MCP orchestration front door over `Azure/missionlz`, `Azure/FederalAVD`, and `planes/` (including Windows 365).

## Context and Problem Statement

Deployment orchestration is split between `avd-ops` CLI harnesses and a maintenance-mode `avd-landing-zone` holding `planes/` overlays and legacy root Bicep.

Since [Decision 0053](0053-recenter-on-measurement-benchmarking-and-governed-automation.md) placed `avd-landing-zone` in maintenance mode, `avd-ops` accumulated two Tier-tested upstream deployment harnesses (`Invoke-FederalAvdDeploy.ps1` under [Decision 0064](0064-federalavd-paste-back-deploy-stepper.md) and `Invoke-MissionLzDeploy.ps1` under [Decision 0077](0077-missionlz-platform-landing-zone-and-c37-chaining.md)), a unified workload/placement contract including `win365-handoff/v1` ([Decision 0074 — Unified Workload Assessment](0074-unified-workload-assessment-rightsizing-cost-modeling-and-placement.md)), and a queued subordinated stdio MCP server ([Decision 0072](0072-enhance-avd-design-engine-front-door.md) Wave 3). Meanwhile, `avd-landing-zone` still hosts the non-Azure control-plane overlays (`planes/entra`, `planes/intune` including Windows 365, `planes/m365`, `planes/security` L1 containment per [Decision 0047](0047-defensible-avd-architecture-and-preauthorized-l1-containment.md), `planes/platform` per [Decision 0040](0040-serverless-avd-alz-alert-paging.md), `planes/power-platform`, and optional minimal `planes/networking` ANC-mini) alongside competing root `bicep/main.bicep` and a legacy `site/portal/`. How should `avd-ops` reunify complete, AI-assisted AVD and Windows 365 landing-zone deployment without reviving competing enterprise IaC, duplicating the browser UI, or breaking `avd-benchmark`'s runner ownership?

## Considered Options

Four options were weighed for reframing `avd-landing-zone`, upstream composition, AI assistance, and repository lifecycle.

- **Option 1 — Orchestration front door over upstream deployers + `planes/` + read-only agent skills & subordinated stdio MCP (chosen):** Promote `avd-landing-zone` to `active` (6-repo core), compose pinned `Azure/missionlz` + `Azure/FederalAVD` + `planes/` (including Graph-driven Windows 365) via digest-pinned contracts, cut an annotated protected tag and remove competing root `bicep/main.bicep`, retire `site/portal/` to a static `no-referrer` link-only notice pointing to `avd-ops.app/workbench/deploy/`, migrate CLI harnesses behind Wave 2 prerequisite and live-proof gates, and keep ADR 0066 `superseded_paths` enforced.
- **Option 2 — Keep `avd-landing-zone` in maintenance and fold `planes/` + Win365 into `avd-ops`:** Preserves the 5-repo core from [Decision 0056](0056-ci-policy-reforms-and-staged-repo-consolidation.md), but overloads the front-door docs/site/reusable-CI repo with active PowerShell/Graph/MCP deployment code and abandons a dedicated repository name operators expect for landing-zone deployments.
- **Option 3 — Hybrid dual-engine deployer keeping root `bicep/main.bicep` active alongside `MissionLZ` + `FederalAVD`:** Preserves the legacy cloud-native lab template in HEAD, but duplicates AVM/PSRule CI maintenance and confuses humans and AI agents choosing between two competing AVD deployers.
- **Option 4 — Embed an LLM chat wizard or autonomous deployer inside the browser portal:** Violates [Decision 0064](0064-federalavd-paste-back-deploy-stepper.md) (`connect-src 'none'`, zero browser tokens) and [Decision 0062](0062-deterministic-design-interrogation-engine.md) (deterministic core over untrusted LLM translation).

### Prior Art and Upstream Validation

Checked official vendor orgs, community tools, and Microsoft Learn on `2026-12-28` for unified AVD + Windows 365 landing-zone orchestration and MCP-assisted deployment.

| Source / Repo | License | Freshness / Spec | Verdict | Impact on Design |
| :--- | :--- | :--- | :--- | :--- |
| `Azure/missionlz` (`31545b31`, post-`v2.0.0`) | MIT | `2026-10-30` (`v2.0.0` `09652133`: `2026-10-20`) | Adopt | Platform/Hub LZ layer chained via `C37` ([0077](0077-missionlz-platform-landing-zone-and-c37-chaining.md)) |
| `Azure/FederalAVD` (`83fd7b29`) | MIT | Tier 4 `2026-12-26` | Adopt | Default Azure AVD spoke deployer via `deploy-config/v2` + `federalavd-handoff/v1` |
| `microsoft/Windows365-PSScripts` | MIT | `2026-11-18` | Reference / Interop | Individual Graph samples; no multi-plane orchestration, C37/ANC wiring, or spend gates |
| `microsoft/Microsoft365DSC` | MIT | Active | Borrow Pattern / Optional Interop | Broad DSC engine, heavy Windows footprint (not Cloud Shell portable, no spend-gated orchestration) |
| `almenscorner/IntuneCD` | MIT | Active | Borrow Pattern / Optional Interop | Python backup/restore/diff pattern for Intune/W365 JSON; lacks Hub/AVD composition or MCP contracts |
| `microsoft/WindowsCloudAcademy` | MIT | `2026-12-04` | Reference | Hands-on workshop labs, not a governed landing-zone orchestrator |
| `Azure/WindowsAppKiosk` | MIT | `2026-09-02` | Reference | Thin-client kiosk helper, outside landing-zone orchestration scope |

No active permissive upstream composes `Azure/missionlz`, `Azure/FederalAVD`, and Entra/Intune/Windows 365/M365/Security overlays behind schema-validated contracts, zero-credential subordinated MCP, and spend-gated teardown.

## Decision Outcome

Adopt Option 1: promote `avd-landing-zone` back to `active` as the read-only-agent, MCP-assisted orchestration front door over pinned upstream deployers and `planes/` via contracts.

Why: Reunifying CLI harnesses, `planes/`, Windows 365 Graph provisioning, read-only agent skills, and the subordinated stdio MCP inside `avd-landing-zone` gives operators and AI tools one unambiguous landing-zone front door while keeping `avd-ops` focused on docs, KB, hosted web UI, reusable CI, and dated retail pricing snapshots.

1. **Six-repo active core, Option A freeze, and clear ownership:** Promote `avd-landing-zone` from `maintenance` to `active` in `lifecycle.json` (`lifecycle_adr: "0078"`), joining `avd-ops`, `avd-current-state`, `avd-assess`, `avd-benchmark`, and `avd-swarm`. Freeze legacy root `bicep/` and `site/portal/` pending Wave 1 deletion (Wave 1 rollback reverts `lifecycle` to `maintenance` in the same commit if the tag is restored). Keep `avd-hcl` archived and `avd-liquidware` dormant. `avd-assess` owns canonical schemas (including `avd-pricing-catalog/v1`); `avd-ops` owns dated snapshot bytes. Compose pinned `Azure/missionlz` (`C37`) and `Azure/FederalAVD` (`deploy-config/v2` + `federalavd-handoff/v1`) with zero cross-repo runtime coupling ([Decision 0003](0003-the-family-ends-at-its-contracts.md)).
2. **Read-only agents & zero-subprocess stdio MCP over a deterministic core:** Ship read-only repo-native skills/prompts (CI-checked against executing `Invoke-*`, `az deployment`, `Connect-MgGraph`, or `planes/`) and relocate the queued [Decision 0072](0072-enhance-avd-design-engine-front-door.md) Wave 3 subordinated stdio MCP into `avd-landing-zone` (retiring `avd-ops`'s queued entry in the same Wave 3 release, apply flag default OFF). Ban **all** subprocess/shell/network imports in MCP via AST/import-allowlist tests, validate inputs and outputs against Draft 2020-12 schemas, disclose cloud-backed host-client egress, and require interactive human `go batch <id> $<total> <estimate-sha256>` spend approval bound to `written-cost-estimate/v2`.
3. **Complete AVD and Windows 365 readiness (v1) with fail-closed cloud pins:** Enforce three mutually exclusive fail-closed profiles (`commercial`, dual-pin `w365-gcc`, strict `usgov-gcch`) and a `networkOwner` mutex (`missionlz | brownfield | anc-mini | microsoft-hosted`; `planes/networking/` allowed only for `anc-mini`). Pin delegated least-privilege Graph scopes (`Invoke-MgGraphRequest`, zero app-only secrets), default `planes/entra/` Conditional Access to Report-Only with break-glass exclusion, keep `planes/security/` out of skills/MCP behind a separate human runbook, verify Intune assignment filters before policy assignment, require restore-point ID or interactive Cloud PC ID re-typing for `-DiscardLastCopy`, and apply pre-apply spend/teardown gates on mutating `planes/` paths. W365 Reserve in Gov and all Secret/Top Secret rows fail closed with `"not publicly documented — verify with Microsoft account team"`.
4. **Wave 2 prerequisite fixes & parity-gated harness migration:** Before deleting any CLI harness from `avd-ops/scripts/deploy/`, fix verified `MissionLzDeploy.psm1` defects (fail-closed teardown M.2–M.6/M.8 + post-M.8 residual sweep + Defender M.1 resets; omitted `deploy-contract.json` meters, `trafficAnalytics:PerGB10Min`, LA cap/overrun scaling, `pausedStandingMonthlyUsd`; `-LivePricing` or expanded regions + MLZ snapshot SHA-256 lockfile + fail-closed quota/SKU checks). Migrate the 5 CLI harnesses and 8 Pester suites/fixtures into `avd-landing-zone`, update all 6 `avd-ops` callers, and pass Pester v5, `PSScriptAnalyzer`, `federalavd-cli-harness-spec.md §5/§7` security parity, SHA-256 baselines, and **both** MissionLZ Core and FederalAVD `hostpoolPoc` live smoke proofs (`"0 leftovers"` incl. soft-deleted KV/HSM/disks). `avd-ops` retains site build, snapshot, drift, and pricing scripts.
5. **Single hosted browser UI & unambiguous HEAD:** Keep `https://avd-ops.app/workbench/deploy/` as the sole hosted browser deployment UI (preserving [Decision 0055](0055-avd-workbench-single-pane-of-glass.md) PR 4b `301` redirects). Cut an annotated, protected ADR 0029 SemVer tag on `avd-landing-zone`, remove competing root `bicep/main.bicep` and `bicep/modules/` (plus duplicate AVM/PSRule CI) from HEAD, retain non-competing `planes/` Bicep, and replace `site/portal/` with a static link-only notice (`<meta name="referrer" content="no-referrer">`, zero query/hash forwarding).
6. **Preserve ADR 0066 `superseded_paths` as a CI stop-sign on an `active` repo:** Keep `superseded_adr: "0066"`, `superseded_by`, and `superseded_paths` (adding `scripts/deploy/*Sandbox*.ps1`, `scripts/runner/**`, and `infra/guard/**`) on `avd-landing-zone` in `lifecycle.json`. Because `scripts/ops/check_hygiene.py` (`check_lifecycle()`, `# Rule B:`) runs before checking `if state in ("maintenance", "dormant"):`, Rule B remains active as a deterministic CI stop-sign backed by `master` branch protection and owner-only merges; Wave 0 locks this in `scripts/ops/test_hygiene.py`.

### Consequences

- Good, because humans and AI agents get one unambiguous front door combining `Azure/missionlz`, `Azure/FederalAVD`, shared `planes/`, Windows 365 Graph provisioning, and subordinated stdio MCP without competing IaC.
- Good, because `avd-ops` returns to docs, KB, hosted web UI, reusable CI, and dated retail pricing snapshots while fixing MissionLZ teardown/cost gaps before harness removal.
- Good, because cutting an annotated protected tag and removing legacy root Bicep drops duplicate AVM/PSRule CI overhead while preserving full git history.
- Bad, because promoting `avd-landing-zone` to `active` widens the active core from five to six repositories and adds one cross-repo harness migration wave (mitigated by strict Wave 2 prerequisite and live-proof gates).
- Bad, because `avd-landing-zone` must consume `avd-pricing-catalog/v1` and upstream snapshots by pinned SHA-256 contract rather than sharing runtime imports with `avd-ops`.

## More Information

Companion technical specification, amended decisions, and unchanged family invariants.

- Companion specification: [docs/avd-landing-zone-reframe-spec.md](https://github.com/avd-ops/avd-ops/blob/main/docs/avd-landing-zone-reframe-spec.md).
- **Amends:** [0053](0053-recenter-on-measurement-benchmarking-and-governed-automation.md) (promotes `avd-landing-zone` from `maintenance` to `active` as orchestration front door; keeps `Azure/FederalAVD` as default AVD spoke deployer and `avd-hcl` archived), [0056](0056-ci-policy-reforms-and-staged-repo-consolidation.md) (5-repo -> 6-repo active core), [0064](0064-federalavd-paste-back-deploy-stepper.md) (CLI harness home moves from `avd-ops` to `avd-landing-zone` in Wave 2; `/workbench/deploy/` remains hosted browser UI), [0071](0071-org-repo-lifecycle-and-supersession-enforcement.md) (`avd-landing-zone` -> `active` while Rule B keeps enforcing `superseded_paths`), [0072](0072-enhance-avd-design-engine-front-door.md) (Wave 3 subordinated stdio MCP lands in `avd-landing-zone`), and [0077](0077-missionlz-platform-landing-zone-and-c37-chaining.md) (`Invoke-MissionLzDeploy.ps1` moves to `avd-landing-zone` in Wave 2).
- **Unchanged invariants:** [0003](0003-the-family-ends-at-its-contracts.md) (contract-only boundaries), [0012](0012-desktop-devops-for-avd-win365-and-intune.md) (assignment filters, zero license purchase), [0013](0013-azure-us-government-and-gcc-high-support.md) (US Gov fail-closed cloud pinning), [0040](0040-serverless-avd-alz-alert-paging.md), [0044](0044-local-terminal-for-dev-cloud-shell-for-adopter-ux.md), [0046](0046-centralized-script-and-report-guardrails.md), [0047](0047-defensible-avd-architecture-and-preauthorized-l1-containment.md), [0051](0051-federalavd-alignment-chaining-and-universal-documentation.md), [0055](0055-avd-workbench-single-pane-of-glass.md) (PR 4b `301` redirects; *Workbench* W365 stays post-v1 while `avd-landing-zone` v1 delivers CLI/Graph W365), [0062](0062-deterministic-design-interrogation-engine.md), [0066](0066-avd-benchmark-sandbox-runner-and-fleet-kit.md) (`superseded_paths`), [0069](0069-avd-azure-local-and-hybrid-family-support.md), and [0074 — Unified Workload Assessment](0074-unified-workload-assessment-rightsizing-cost-modeling-and-placement.md) (`avd-pricing-catalog/v1` and `win365-handoff/v1`).
- **Amended by:** [Decision 0084](0084-consolidate-org-to-three-active-repos-and-archive-vault.md) (moves `avd-landing-zone` into `avd-toolkit` under `deploy/` on `main`, keeping `avd-landing-zone` as an archived 1-page stub).
- **Status:** `accepted` (`2026-12-28`; internal 3-lens red-team and cold external review folded in; Wave 0 governance flip active).
