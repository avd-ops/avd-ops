---
status: proposed
date: 2026-12-20
decision-makers: [owner]
---

# 0048. Near-zero JIT cyber recovery desktops with unified three-pattern architecture

Adopt one Cold Foundation and two pool archetypes—shipping Pattern B (`jit-ephemeral`) as v1 alongside Patterns A and C—for near-zero cyber recovery desktops.

## Context and Problem Statement

Cyber recovery and clean-room desktops need near-zero peacetime cost, zero standing attacker blast radius, and fast activation across both incident-response and business-continuity phases.

<!-- more -->

Always-on warm standby clean rooms burn compute, Firewall, NAT, and managed-disk meters 24/7 while giving attackers a peacetime target to rot or compromise. Conversely, relying only on stopped managed-disk `Start VM on Connect` pools keeps persistent OS disks billing around the clock, cannot burn down to zero disk residue, and hits the pooled 5-minute start throttle under surge load. How should `avd-ops` standardize a near-zero Just-in-Time (JIT) cyber recovery desktop architecture that ships ephemeral zero-idle v1 first without forcing re-architecture to support stopped-pool or hybrid pilot-burst topologies?

## Considered Options

Three options were weighed.

<!-- more -->

- **Always-on warm standby clean room (AVD + Azure Firewall + AD DS or Entra Domain Services):** Minimizes recovery boot latency, but violates near-zero idle cost guardrails ([decision 0026](0026-github-free-limits-and-near-zero-azure-hosting.md)), expands the peacetime attack surface, and creates ongoing patching and drift toil.
- **Single-pattern managed-disk `Start VM on Connect` pool only:** Uses native AVD power management with zero custom activation code, but leaves 24/7 managed OS disk charges at scale (`S10`/`E10`/`P10`), cannot guarantee zero-residue ephemeral burn-down, and throttles pooled cold starts to one VM per five minutes.
- **Unified Cold Foundation plus two composable compute pool archetypes (`0048`):** Separates a `denyWriteAndDelete`-locked Layer 1 Cold Foundation (shared AVD Workspace only, isolated VNet, default-deny NSGs, split WORM storage `stcriac`/`stcrreceipts`, locked Azure Compute Gallery image, capped Log Analytics, Azure Budget) from independent Layer 2 compute stacks—`ephemeral-burst` (`stack-cr-compute`, Pattern B v1 default, with ephemeral NAT Gateway) and `stopped-managed` (`stack-cr-compute-pilot`, Pattern A)—plus optional `stack-cr-files`, combining both compute stacks under one Workspace for Pattern C (`pilot-burst`) across two selectable isolation tiers (Tier 1 same-tenant isolated subscription; Tier 2 separate recovery Entra tenant).

## Decision Outcome

Chosen option: "Unified Cold Foundation plus two composable compute pool archetypes (`0048`)".

<!-- more -->

Why: One shared Cold Foundation eliminates fixed-cost floors and prod dependencies (zero DCs, zero prod VNet peering, zero always-on Azure Firewall or NAT Gateway in cold state) while allowing adopters to select the right cost/latency/forensics trade-off per pool without rebuilding templates. AVD cannot mix deallocatable managed disks and non-deallocatable ephemeral OS disks inside a single Automated Host Pool (Session Host Configuration), so modeling `ephemeral-burst` and `stopped-managed` as distinct pool archetypes under one Workspace cleanly unlocks all three patterns:

1. **Pattern B (`jit-ephemeral`, v1 default):** `stack-cr-compute` (`ephemeral-burst`)—Automated Host Pool (SHC) with Temp-Disk v5 Ephemeral OS Disks (`$0` managed disk), Dynamic Autoscaling (`Minimum percentage of active hosts = 100%`, `minHostPoolSize = 0`), and a two-phase ephemeral NAT Gateway (`defaultOutboundAccess = false`) on dedicated subnet `snet-avd-ephem` in `commercial` (`AzureCloud`), with a `C26`-bound two-phase direct Ephemeral VM fallback for `usgov` (`AzureUSGovernment` / GCC High, [decision 0013](0013-azure-us-government-and-gcc-high-support.md), `standing: guarded`).
2. **Pattern A (`stopped-pool`):** `stack-cr-compute-pilot` (`stopped-managed`)—managed-disk host pool with `Start VM on Connect` and Power Management Autoscale (`MinActive = 0%`), plus optional Personal Hibernate for stateful incident-response workstations that do not use FSLogix or App Attach.
3. **Pattern C (`pilot-burst`):** Both compute stacks attached independently under the shared Layer 1 Workspace—`ir-pilot` (`stopped-managed`, 1–2 stopped IR hosts for under-90-second entry) paired with `recovery-burst` (`ephemeral-burst`, `0 -> N` ephemeral clean-room desktops for business continuity)—with zero edits to `foundation.bicep`.

### Isolation Tiers, Hardening, and Repo Lane Ownership

- **Tier 1 (Same-tenant, isolated subscription):** Supported for DR, endpoint outbreaks, and malware triage where Entra ID remains trusted *after* DART Isolation and App-Plane containment checks (including 90-minute deactivation holds for any exposed service principals, since bearer tokens outlive secret rotation for ~60 minutes and CAE can be bypassed by omitting `cp1`); runs via ephemeral Cloud Shell (`Guardrail 6`; scripts are idempotent/resumable because of Cloud Shell's 20-minute inactivity timeout per [decision 0044](0044-local-terminal-for-dev-cloud-shell-for-adopter-ux.md), with long attended runs defaulting to local `pwsh 7`) or local `pwsh 7`, prohibits prod CI/CD and OIDC push credentials across **all** clean-room scopes (`rg-cr-foundation`, `rg-cr-compute*`, `rg-cr-files`, `rg-cr-imagebuild`, `stcriac`/`stcrreceipts` data planes), and uses an explicit (non-dynamic) Entra Administrative Unit (AU) excluding **at least two cloud-only FIDO2 break-glass operator accounts** under documented change control.
- **Tier 2 (Separate recovery Entra ID tenant and subscription):** Required for true ransomware clean rooms—zero prod VNet peering, zero AD trust, zero shared service principals or CI push paths (preventing cross-tenant blast radius from 60-minute SP bearer tokens), **at least two cloud-only FIDO2 break-glass operator accounts** under change control (outside responder AU), pre-staged disabled cloud-only responder accounts inside the responder AU, **SSPR disabled for all administrators** (enabled for standard users), **admin-only application consent**, zero SPs holding `Key Vault Administrator` / `Key Vault Secrets User` at Tenant Root or clean-room scopes, immutable Recovery Services Vault backups for any restored Tier 0 assets, **net-new-only Entra Connect / AD FS reconnect**, and offline-staged key verification of read-only `stcriac` artifacts (aligning with [decision 0019](0019-multi-subscription-multi-tenant-lab-topology.md) and [DART agentic containment and recovery](../concepts/dart-agentic-containment-recovery.md)).
- **Proposed `Guardrail 6` exception (Tier 2 out-of-band hardware FIDO2):** Tier 1 and general adopter workflows remain browser/ephemeral Cloud Shell–first (`No storage account required`). Pending acceptance of this decision (`status: proposed`), Tier 2 ransomware clean-room activation receives a scoped `Guardrail 6` exception permitting local `pwsh 7` ([decision 0044](0044-local-terminal-for-dev-cloud-shell-for-adopter-ux.md)) when out-of-band hardware FIDO2 keys and offline-staged signing keys cannot rely on a browser Cloud Shell session.
- **Lock `excludedPrincipals`, dedicated subnets, cross-stack wiring, burn-down, and cost guardrails:** `stack-cr-foundation` isolates `snet-avd-ephem`, `snet-avd-pilot`, and `snet-cr-pe` inside a `10.x.0.0/22` placeholder VNet, disables Storage Shared Key (`allowSharedKeyAccess: false`), uses `--deny-settings-mode denyWriteAndDelete --deny-settings-apply-to-child-scopes` with `excludedPrincipals` (max `5`; Entra groups if `>5`) instead of global `excludedActions`, retains 1 cold `Standard_LRS` `acg-cr` image version under [decision 0042](0042-native-first-iac-park-avd-hcl-opentofu-port.md)'s capped opt-in retention, and pairs deny settings with an Azure Policy blocking subnet NSG detachment. Neither compute Bicep template declares Layer 1 subnets or Workspace; activation runs **two-phase** (Phase 1 NAT + PIPs + control plane → attach NAT to `snet-avd-ephem` → Phase 2 VMs/extensions or SHC provisioning), runs additive/subtractive `Update-AzWvdWorkspace`, grants Host Pool MI `Reader` on `acg-cr` + subnet-join on `snet-avd-ephem`/`snet-avd-pilot`, and documents that non-dynamic AU device enrollment requires tenant-scoped `AdministrativeUnit.ReadWrite.All` / `Privileged Role Administrator` (clean in Tier 2; attended time-bound PIM in Tier 1). `skuFallbackList` defaults to three 4-vCPU Temp-Disk v5 SKUs for **activation-time** preflight/retry (SHC binds one `vmSize` natively). Burn-down uses bounded, batched log exports, requires an external export/vaulted backup (not same-account share snapshots) or `-DiscardLastCopy` for `stack-cr-files`, detaches NAT only from `snet-avd-ephem`, resets `logAnalyticsDailyCapGb = 0.5`, enforces **`AU membership AND verified run ownership (receipt/autoscale journal id + deviceId) AND authoritative ARM absence`** before deleting Entra devices (unrecorded crash-window orphans require attended reconciliation), pairs the `$10` cold budget with a per-incident `rg-cr-compute` budget, and gates **all** spend-bearing stacks/runs behind planned-duration `maxEstimatedSpendUsd` and `go batch <id> $<total>` (with deterministic scripts only — no LLM in the write path per [decision 0043](0043-foundry-is-an-optional-host-for-avd-swarm-agents.md) and opt-in alignment with [decision 0047](0047-defensible-avd-architecture-and-preauthorized-l1-containment.md)).
- **Repo lane ownership:** `avd-ops` owns this decision and the architecture/implementation specification; `avd-landing-zone` owns the future Bicep Deployment Stacks and four single-`.ps1` PowerShell 7 scripts callable from both PowerShell and Bash ([decision 0006](0006-run-anywhere.md), `platforms.json`, no `.sh` twins) under `planes/cyber-recovery/` (staying native-first with AIB-first image builds per [decision 0042](0042-native-first-iac-park-avd-hcl-opentofu-port.md)); `avd-current-state` and `avd-assess` own future readiness/drift collection, `C26` snapshots, and rubric rules; `avd-hcl` remains parked under [decision 0042](0042-native-first-iac-park-avd-hcl-opentofu-port.md) *(amending [decision 0034](0034-consolidate-control-planes-and-park-layers.md), which kept `avd-hcl` active)*. Cross-repo script, encoding, help, and report checks stay centralized in `avd-ops` (`Guardrail 8`, [decision 0046](0046-centralized-script-and-report-guardrails.md)).

### Consequences

- Good, because Pattern B (`jit-ephemeral`) keeps peacetime compute, OS disk, and NAT Gateway spend at `$0` (populated Layer 1 Azure infra `<= $10/mo`), guarantees zero local OS residue on burn-down, and leaves Layer 1 untouched when adding Pattern A or Pattern C.
- Good, because offline-staged key verification of read-only `stcriac` artifacts eliminates runtime dependencies on production ServiceNow, production Entra PIM, or production CI runners without circular bootstrap risk.
- Good, because bounded-timeout batched exports prevent a single unreachable host or archive outage from stranding non-deallocatable Ephemeral VMs, and explicit AU-scoped `Cloud Device Administrator` (without `User Administrator` or unattended Intune deletion) protects Tier 1 production.
- Bad, because Pattern B cold start takes roughly 3–6 minutes from `0` to `Available`, v1 Layer 1 is single-region (3 Temp-Disk 4-vCPU v5 families across AZs; multi-region failover requires a second-region Layer 1 expansion), and clean-room readiness requires a monthly `go batch`-gated canary drill.
- Bad, because Tier 2 separate-tenant deployments require separate AVD licensing entitlements billed outside the `<= $10/mo` Azure infrastructure cold floor—Microsoft 365 / Windows licenses in a production tenant do not confer AVD rights in a recovery tenant, Per-User Access Pricing is strictly restricted to external commercial purposes, Windows Server PAYG compute alone does not replace per-user RDS CALs/SA or SALs, and Conditional Access/PIM compensating controls require **Entra ID P1** (included in Option 1, licensed separately for Options 2/3 per [decision 0019](0019-multi-subscription-multi-tenant-lab-topology.md)).
- Bad, because Dynamic Autoscaling is unavailable in Azure US Government, so `usgov` deployments must use the `C26`-bound direct Ephemeral VM path (`@secure()` token + `protectedSettings`, explicit direct-VM burn-down, `itar-cui` hardening profile + FIPS/TLS 1.2+ mandatory per [decision 0013](0013-azure-us-government-and-gcc-high-support.md)) verified offline at `standing: guarded`.

## More Information

Technical specification and related governance decisions.

<!-- more -->

- Full architecture, v1 Bicep/script implementation design, licensing matrix, and six proving checks (updated with Rounds 1–2 red-team fixes, Round 3 cross-family outside review verified against Microsoft Learn on 2026-12-20, and cross-ADR consistency audit): [Near-zero JIT cyber recovery desktops specification](../concepts/cyber-recovery-jit-desktops-spec.md).
- Sovereign cloud baseline (Azure US Government / GCC High): [decision 0013](0013-azure-us-government-and-gcc-high-support.md).
- Multi-subscription and multi-tenant isolation topology: [decision 0019](0019-multi-subscription-multi-tenant-lab-topology.md).
- Near-zero Azure hosting guardrail: [decision 0026](0026-github-free-limits-and-near-zero-azure-hosting.md).
- Consolidated control planes and parked layers: [decision 0034](0034-consolidate-control-planes-and-park-layers.md).
- Serverless alert paging baseline (companion `$0–$2/mo` ops pattern): [decision 0040](0040-serverless-avd-alz-alert-paging.md).
- Native-first IaC and parked `avd-hcl`: [decision 0042](0042-native-first-iac-park-avd-hcl-opentofu-port.md).
- No LLM in the write path: [decision 0043](0043-foundry-is-an-optional-host-for-avd-swarm-agents.md).
- Centralized script, encoding, help, and report guardrails: [decision 0046](0046-centralized-script-and-report-guardrails.md).
- Deterministic L1 single-host containment against AOFs: [decision 0047](0047-defensible-avd-architecture-and-preauthorized-l1-containment.md).
- DART agentic containment and recovery alignment (`4582026`): [DART agentic containment and recovery](../concepts/dart-agentic-containment-recovery.md).
