# Sandbox Runner and Fleet Kit Specification (`avd-benchmark`)

Status: accepted (2026-12-25, [Decision 0066](knowledge/decisions/0066-avd-benchmark-sandbox-runner-and-fleet-kit.md); red-teamed read-only via internal 3-lens review + independent cross-family review; all findings folded; cross-cloud/EUC expansion boundaries hardened via multi-lab panel review). Extended with accepted sequential `sandbox-run/v1` queue-batch runner ([Decision 0083](knowledge/decisions/0083-sequential-sandbox-queue-batch-runner.md), 2026-12-30; Wave 1b implementation planned in `avd-benchmark`). Extends [avd-benchmark-v2-spec.md](avd-benchmark-v2-spec.md) and aligns with [federalavd-cli-harness-spec.md](federalavd-cli-harness-spec.md), [Decision 0052](knowledge/decisions/0052-prioritize-avd-benchmark-and-align-with-federalavd.md), and [Decision 0053](knowledge/decisions/0053-recenter-on-measurement-benchmarking-and-governed-automation.md).

> **Community research project. Use at your own risk. No warranty.**
>
> Personal project, not for production, as is; not affiliated with, endorsed by, or supported by the author's employer or Microsoft. Third-party product names and trademarks belong to their respective owners and appear for neutral technical identification only. Every cloud run uses priced sandbox batches, an estimate-and-approval gate (`go batch <id> $<total>`), and explicit operator acceptance that Azure provides no universal hard dollar kill switch.

---

## 1. Purpose, Ownership Boundary, and Non-Goals

### 1.1 Purpose

This specification defines the **Sandbox Runner and Fleet Kit** hosted directly inside **`avd-benchmark`**. It unifies the control-plane batch runner (attended local execution and unattended detached Azure Container Instances orchestration) with the in-VNet measurement fleet harness (Windows client driver VM, on-demand Linux mock sidecar VM, guest/VM Application payload staging, and allowlisted in-batch redaction) so `avd-benchmark` can execute repeatable, approval-gated, crash-safe benchmark batches across `commercial`, `usgov`, and air-gapped `Azure/FederalAVD` lab environments.

### 1.2 Ownership Boundary and Supersession

- **Home repository (`avd-benchmark`):** Owns the Wave 1 control-plane runner kit and the Wave 2 in-VNet fleet and staging kit. This supersedes the earlier sandbox batch and detached-container runner in `avd-landing-zone` for all benchmark and lab runs.
- **No new repository ([Decision 0056](knowledge/decisions/0056-ci-policy-reforms-and-staged-repo-consolidation.md)):** All modules, Bicep templates, schemas, and tests land inside `avd-benchmark` (with this design spec in `avd-ops`).
- **Supersession and `lifecycle.json` boundary ([Decision 0066](knowledge/decisions/0066-avd-benchmark-sandbox-runner-and-fleet-kit.md), [Decision 0071](knowledge/decisions/0071-org-repo-lifecycle-and-supersession-enforcement.md), [Decision 0078](knowledge/decisions/0078-reframe-avd-landing-zone-as-ai-assisted-avd-win365-front-door.md)):** `avd-landing-zone` is `active` under Decision 0078 (with legacy root `bicep/` and `site/portal/` frozen pending Wave 1 cleanup). Zero new runner features are added to its legacy batch scripts, which remain blocked by `superseded_paths` enforcement in `lifecycle.json` (Rule B).
- **Zero competing IaC ([Decision 0003](knowledge/decisions/0003-the-family-ends-at-its-contracts.md), [Decision 0053](knowledge/decisions/0053-recenter-on-measurement-benchmarking-and-governed-automation.md)):** `Azure/FederalAVD` remains the default deployer for Azure Virtual Desktop host pools. `avd-benchmark` never embeds `Azure/FederalAVD` templates or modifies upstream files; it attaches strictly via a pinned **`federalavd-handoff/v1`** contract (`ExternalAttach`, pinned upstream schema version recorded in `PINS.json`) and may chain [`scripts/deploy/Invoke-FederalAvdDeploy.ps1`](federalavd-cli-harness-spec.md) as an external step.
- **Thin private companion queue callers ([private-companion-repo.md](private-companion-repo.md)):** Operators with a private companion queue repository keep only queue items, private environment bindings, FinOps ledgers, and workflow triggers there; they invoke the public `avd-benchmark` runner kit at a pinned 40-character commit SHA.
- **Centralize-first CI ([Decision 0046](knowledge/decisions/0046-centralized-script-and-report-guardrails.md)):** Shared PowerShell help-parity, encoding, and workflow hygiene checks are consumed from `avd-ops`'s 40-character SHA-pinned `.github/workflows/reusable-hygiene.yml` rather than duplicated inside `avd-benchmark`.

### 1.3 Scope Boundaries and Clean Interfaces to Existing Specs

This specification covers **how runs are gated, launched, isolated, timed, kept, redacted, and torn down**. It intentionally does **not** duplicate existing workload, telemetry, or statistical specifications:

| Neighboring Spec | What It Owns (Not Duplicated Here) | Interface With This Spec |
| --- | --- | --- |
| [avd-benchmark-v2-spec.md](avd-benchmark-v2-spec.md) | 5-layer dual-ended measurement model, keyed `16x16` luma beacon, DXGI Desktop Duplication FPS, correlation math, validity gates | Wave 2 driver harness launches the beacon/DXGI collector, wires decoupled mTLS clock calibration (§5.2), and emits `euc-benchmark-run/v2` |
| [rpa-workload-spec.md](rpa-workload-spec.md) | `net48` `FixtureApp`, `FlaUI.UIA3` `RpaWorker`, `OpenInputDesktop` focus guards, `SendInput` idle behavior, JSONL step logs | Wave 2 staging installs `manifest.sha256.json`-verified payloads into `%ProgramFiles%\AvdBenchmark\` and executes Start -> Poll -> Collect inside the interactive console session |
| [user-digital-twin-spec.md](user-digital-twin-spec.md) | 3-slot Windows User Digital Twin ([Decision 0060](knowledge/decisions/0060-windows-user-digital-twin-workload-track.md)), MIT-trimmed workload runtime, `timeline.json`, Job Object watchdog | Wave 2 staging packages pre-staged binaries/templates for `standard` and `automated` pools and honors `%SystemDrive%\AvdBmTmp` vs. `%LOCALAPPDATA%` role separation |
| [formal-validation-math-spec.md](formal-validation-math-spec.md) | `exact-hf7`, integer right-censoring, `N = 7` / `8` / `6` paired sign-flip permutation, `stepSuccessRatePct`, `lifecycleAttestation` ([Decision 0059](knowledge/decisions/0059-formal-validation-mathematics-and-reproducibility.md)) | Runner records immutable `batchId`, `lifecycleAttestation`, and `telemetryIntegrity` metadata inside the off-host redacted bundle; `C25 v2` export is gated on `avd-assess` Phase 2 `v2` schema release (`PINS.json`) |
| [federalavd-cli-harness-spec.md](federalavd-cli-harness-spec.md) | `deploy-config/v1`, `deploy-checkpoint/v1`, `written-cost-estimate/v2`, `estimateDigest`, `Invoke-FederalAvdDeploy.ps1` Steps 0–7 ([Decision 0064](knowledge/decisions/0064-federalavd-paste-back-deploy-stepper.md)) | Wave 1 runner keeps `sutEstimateDigest` separate from `batchEstimateDigest` (§4) and optionally chains Step 0–6 deploy and Step 7 teardown around `ExternalAttach` (§3.5) |

### 1.4 Non-Goals

- **No production host pools:** Synthetic load never targets production session hosts ([avd-benchmark-v2-spec.md](avd-benchmark-v2-spec.md) §1.3).
- **No standing database, web server, or always-billing runner:** Control-plane state lives in blob storage and local/ephemeral JSON files; compute runs strictly for the duration of a batch.
- **No ARM Deployment Script ACI wait loops:** Matching [Decision 0055](knowledge/decisions/0055-avd-workbench-single-pane-of-glass.md), the runner never uses ARM Deployment Script ACI containers for TTL waits (they require `allowSharedKeyAccess: true` on their backing storage account and bill continuously while sleeping).
- **No hard-dollar-stop claim:** Azure provides no universal hard dollar kill switch; this kit enforces an **estimate-and-approval gate** plus bounded runtime timeouts and **resource-inventory close checks** (not real-time billing caps).
- **No bundled proprietary software or unlicensed third-party code:** Optional external tools (such as BYO CSV adapters) remain unbundled ([guardrails.md](guardrails.md) §4–§5).
- **No AI/VLM agent loop in the timing path:** Deterministic UI automation and scripted workloads stay decoupled from LLM inference latency.
- **No non-Azure deployment wrappers, cloud reapers, or vendor control-plane orchestration in `avd-benchmark`:** Non-Azure (including AWS EUC) value-add deployment front ends, wrappers, and unattended sandbox teardown reapers are explicitly out of scope for `avd-benchmark`. Unlike `Azure/FederalAVD`, official AWS EUC samples are fragmented across single-purpose repositories (WorkSpaces CloudFormation, AppStream 2.0 Terraform, workshop templates, and standalone lifecycle/DR repos) rather than one canonical upstream deployer, so wrapping them would quietly become owning IaC. Non-AVD external/BYO targets (`windows365`, `citrix-daas`, `omnissa-horizon`, `parallels-ras`, `local`, and any future exploratory AWS WorkSpaces / WorkSpaces Applications attach) remain strictly Phase 5 contract consumers under [avd-benchmark-v2-spec.md](avd-benchmark-v2-spec.md), requiring a written platform capability/attachment contract and zero provisioning code. Any future unattended non-Azure runner/reaper belongs in a separate cloud-specific repository only if a canonical upstream deployer and dedicated maintainer exist.

---

## 2. Two-Tier Execution Architecture (Control Plane vs. In-VNet Fleet)

A headless Linux container cannot act as an interactive Windows RDP client running `SendInput`, DXGI Desktop Duplication, and a keyed visual beacon reader. Therefore, execution splits cleanly into **two tiers**:

```text
+------------------------------------------------------------------------------+
| TIER 1: CONTROL-PLANE RUNNER (Wave 1, headless, ephemeral)                   |
|   Execution modes sharing ONE core engine (Invoke-AvdBenchmarkBatch):        |
|     - Local (attended): maintainer terminal / Cloud Shell / air-gap jumpbox  |
|     - DetachedAci (unattended): digest-pinned ACI (1 vCPU / 2 GB, VNet/PE    |
|       or scoped egress, no public IP, no inbound ports)                      |
|                                                                              |
|   Guard & Recorder Scope (rg-avdbm-guard, two-sub recommended / Policy-      |
|   protected single-sub):                                                     |
|     - id-avdbm-runner (UAMI, zero Automation write roles, zero secrets env)  |
|     - Storage (allowSharedKeyAccess: false, unlocked retention/lifecycle):   |
|         approvals/        (operator write; runner Reader only)               |
|         records/attended/ (operator write; runner DENIED — protects P6)      |
|         records/detached/ (runner ABAC write, NO blobs/delete)               |
|         detached-logs/    (append-blob 5-min scrubbed chunks + heartbeat)    |
|     - aa-avdbm-runs (Layer 3 deadline reaper; armed by LAUNCHER before ACI   |
|       and before Step A chained deploy; immutable RG ID list, NO tag-only)   |
|     - aa-avdbm-guard (Layer 4 ACI stop-only guard, never deletes stdout)     |
+-------------------------------------+----------------------------------------+
                                      | Start -> Poll -> Collect
                                      | (Run Command for standard/poc only;
                                      |  zero secrets in args)
                                      v
+------------------------------------------------------------------------------+
| TIER 2: IN-VNET MEASUREMENT FLEET (Wave 2, inside avd-bm-batch-*, single AZ) |
|                                                                              |
|   +-----------------------+  VNet-local Shortpath  +----------------------+  |
|   | Windows Driver VM     |<---------------------->| Target SUT Host Pool |  |
|   | (infra/driver-vm/)    |                        | (Azure/FederalAVD    |  |
|   | - 1 session per VM    |                        |  via ExternalAttach) |  |
|   | - Winlogon+LSA logon  |                        | - standard: script   |  |
|   | - Start/Poll/Collect  |                        | - automated: VM App  |  |
|   | - PerfMon self-guard  |                        |   + MI mTLS enroll   |  |
|   +-----------+-----------+                        | - Clock responder    |  |
|               |                                    +-----------+----------+  |
|               +-------- mTLS + NSG allowlist ------------------+             |
|               v                                                              |
|   +-----------------------------------------------------------------------+  |
|   | On-Demand Linux Mock Sidecar VM (infra/sidecar-vm/)                   |  |
|   | - Deployed ONLY when scenario declares requiresSidecar: true          |  |
|   | - Stdlib Python 3 + OpenSSL mTLS mock web/file (+ cross-check clock)  |  |
|   | - customData (<64 KiB) or Storage PE bootstrap (offline-verified)     |  |
|   +-----------------------------------------------------------------------+  |
|                                                                              |
|   Off-host egress gate: allowlisted, fail-closed IN-BATCH redaction first    |
+------------------------------------------------------------------------------+
```

| Tier | Mode / Role | Where It Runs | When Used |
| --- | --- | --- | --- |
| **Tier 1** | `Local` (attended) | Maintainer workstation (`pwsh 7+`, [Decision 0044](knowledge/decisions/0044-local-terminal-for-dev-cloud-shell-for-adopter-ux.md)), Azure Cloud Shell ([Decision 0006](knowledge/decisions/0006-run-anywhere.md)), or air-gapped jumpbox | Default for first canary runs, quick adopter pilots, debugging after a failure hold, and air-gapped networks without ACI |
| **Tier 1** | `DetachedAci` (unattended) | Ephemeral ACI container group (`1 vCPU / 2 GB`, restart policy `Never`, no public IP, no inbound ports, explicit egress/VNet profile §3.1) | Multi-hour confirmatory runs (`N = 7`/`8` paired trials, Ramp-to-Knee) after a bounded `Local` attended canary passes at the exact pinned code/script hashes and `$0` gate `P1–P10` passes |
| **Tier 2** | Driver VM fleet (`infra/driver-vm/`) | Single-AZ Windows VMs inside `avd-bm-batch-*` (`C32`-validated SKU, `sessionsPerDriverVm = 1`, capped by `maxDriverVms`) | "Glass" client end generating deterministic input, capturing DXGI FPS + beacon `t_glass`, and guarding against driver saturation |
| **Tier 2** | Mock sidecar VM (`infra/sidecar-vm/`) | Single-AZ small Linux VM inside `avd-bm-batch-*` (optional, `requiresSidecar: true`) | Isolated mock HTTP/file target (and optional secondary clock cross-check) under `defaultOutboundAccess: false` |
| **Tier 2** | SUT host pool | External `Azure/FederalAVD` lab pool attached via `federalavd-handoff/v1` (or chained via `Invoke-FederalAvdDeploy.ps1`) | System under test; hosts primary mTLS clock-calibration responder (§5.2), zero permanent golden-image install, clean uninstall on teardown |

---

## 3. Wave 1: Control-Plane Runner Kit

### 3.1 Dual-Mode CLI, Batch Engine, and ACI Networking

All entry points run on **PowerShell 7+ (`pwsh`)** using standard `Az.*` modules (`Az.Accounts`, `Az.Resources`, `Az.Storage`, `Az.ContainerInstance`, `Az.Automation`, `Az.ResourceGraph`, `Az.Compute`, `Az.Network`, `Az.OperationalInsights`, `Az.KeyVault`) with zero external TUI, JSON-Schema, or pricing binaries required at runtime. Every `.ps1` entry point is validated via `avd-ops`'s SHA-pinned `.github/workflows/reusable-hygiene.yml` (`Check-PsHelpParity.ps1`, [Decision 0046](knowledge/decisions/0046-centralized-script-and-report-guardrails.md)).

| Command (`scripts/runner/`) | Purpose | Modes |
| --- | --- | --- |
| `New-AvdBenchmarkBatch.ps1` | Builds a `benchmark-batch/v1` manifest, computes complete fleet/runner meters (§4), keeps `sutEstimateDigest` separate from `batchEstimateDigest`, includes per-group `runnerMaxUsd` when `executionMode: "detached-aci"`, and fails closed on unknown meters | Offline / Opt-in `-LivePricing` |
| `Approve-AvdBenchmarkBatch.ps1` | Authenticates the operator, verifies exact phrase `go batch <id> $<total>` (rejects bare `go`), checks `totalCeilingUsd <= approvedUsd`, creates an **append-only, single-use, expiring** `approval.json` bound to operator object ID, `batchHash`, `batchEstimateDigest`, currency/precision, and expiry (rejects replay), and writes it to `rg-avdbm-guard/approvals` (or local run dir in `Local` offline-guard mode) | Local (operator sign-in) |
| `Test-AvdDetachedGate.ps1` | Runs the 10 zero-spend pre-flight checks (`P1–P10`, §3.2) under operator sign-in and writes redacted `gate-<batch>-<group>.json` (24-hour TTL) to `approvals` | Local (`$0` reads/dry-runs) |
| `Start-AvdDetachedRun.ps1` | Re-validates fresh live health/quotas/caps (`P9`), **pre-arms Layer 3 (`aa-avdbm-runs`) and Layer 4 (`aa-avdbm-guard`) under operator sign-in** (before ACI creation and before Step A chained deploy), creates `rg-avdbm-runner-<batch>-<group>` + ACI container group (zero secrets in env), and waits up to `S = 15 min` for the initial `t=0` heartbeat | Local launcher |
| `Invoke-AvdBenchmarkBatch.ps1` | Shared core batch engine called directly in `Local` mode or by `scripts/runner/entrypoint.sh` inside `DetachedAci` (`-RequireUnattended`). Performs claim-once conditional write, incremental stage RG registration, optional `Invoke-FederalAvdDeploy.ps1` chaining, Start -> Poll -> Collect, resource-inventory close check, redacted SHA-256 keep-copy verification, and ordered teardown | `Local` & `DetachedAci` |
| `Complete-AvdDetachedRun.ps1` | Reads back `runner-<group>.manifest.json`, verifies **`outcome == 'passed'`** (never trusting container exit code `0` alone) and SHA-256 of chunked scrubbed Storage logs, treats ACI stdout strictly as best-effort diagnostics (redacting before saving off-host), closes inventory tracking if terminated early, deletes `rg-avdbm-runner-*` only after log copy verification (or records preserve-and-alert exception), disarms Layer 3/4 schedules, revokes ephemeral per-batch role assignments, prompts/tracks Entra `avd-bm-test-*` cleanup, and writes `hold-<item>.json` on failure | Local closeout |
| `Clear-AvdDetachedHold.ps1` | Clears an open `hold-<item>.json` only after verifying a newer passing `Local` attended canary (or probe-specific pass record for fault-injection probes like `G2`) at the exact pinned code/script hashes | Local (operator sign-in) |

**Untrusted-JSON parsing and canonicalization discipline:** Following [federalavd-cli-harness-spec.md](federalavd-cli-harness-spec.md) §2, every JSON input — `benchmark-batch/v1`, `federalavd-handoff/v1`, `approval.json`, `gate-*.json`, `hold-*.json`, **`runner-<group>.manifest.json`**, **`heartbeat.json`**, live pricing payloads, and all Wave 1b artifacts (`sandbox-run/v1`, `sandbox-queue-batch/v1`, `closeout-manifest/v1`, pricing sidecars, `results-<groupId>.json`, `batch-summary.json`) — is read via a single-handle bounded `FileStream` (`<= 512 KiB`, strict UTF-8), parsed solely with `System.Text.Json.JsonDocument` (`MaxDepth = 12`, comments and trailing commas disallowed), and rejected on:
- Case-insensitive duplicate property names (ASCII ordinal-ignore-case, plus rejecting non-ASCII keys so Unicode confusables cannot collide).
- Reserved PowerShell/prototype keys (`__proto__`, `constructor`, `prototype`, `psobject`, `psbase`, `psadapted`, `psextended`, `pstypenames`).
- C0/C1 control characters and ANSI escapes.
- Validation against the explicitly supported Draft 2020-12 subset (`type`, `const`, `enum`, `required`, `properties`, `propertyNames`, `items`, `uniqueItems`, `minItems`, `maxItems`, `maxProperties`, `maxLength`, `minimum`, `exclusiveMinimum`, `maximum`, `pattern` with `CultureInvariant` + `100 ms` timeout, `additionalProperties`, `not`, `$defs`, local `$ref`, `allOf`/`if`/`then`; unsupported keywords fail closed at schema load time).
- **Canonical serialization for digests (`batchHash`, `batchEstimateDigest`):** UTF-8 (no BOM), lexicographically sorted object keys (ordinal), zero insignificant whitespace, invariant decimal formatting (`0.00` for USD totals; single-quote `go batch <id> '$<total>'` in PowerShell so `$` is not expanded; trailing zeros preserved only as defined by schema), and **explicitly excluding self-referential/derived fields** (`batchHash`, `batchEstimateDigest`, `approval`, `signature`). Cross-language Node/PowerShell golden vectors verify byte-for-byte identity.
- Post-parse validation of all ARM IDs, paths (no traversal, ADS, reserved device names, or reparse points), URLs, enums, and splatted command arguments (never `Invoke-Expression`).

**Detached ACI image pinning and network placement:**

- **Default public image (Commercial):** Purpose-built minimal image OR Microsoft's public Azure Cloud Shell container image pinned by SHA-256 digest (for example, `mcr.microsoft.com/azure-cloudshell@sha256:a122d973c1730fb65b5e6075ed5b3921eb2075067a445a1d45347fa2d3fbda62`—refresh digest and verify startup/provenance at release time; ACI bills from the start of the first image pull per [Microsoft Learn ACI FAQ](https://learn.microsoft.com/azure/container-instances/container-instances-faq#when-does-the-meter-start-running), so pull time counts inside startup cap `S`).
- **Lean fallback image:** Microsoft's public Azure PowerShell image pinned by digest (for example, `mcr.microsoft.com/azure-powershell:17.1.0-ubuntu-24.04@sha256:47f0592fc50d74552c8ca01d38c55f5aadd8b59ae023aeae876472ea58de18f2`), with SHA-256-verified tool installs in the entrypoint.
- **US Gov / Air-gapped override:** `-ContainerImageOverride <acr-login-server>/<repo>@sha256:<digest>` referencing a private Azure Container Registry mirror (tag-only references rejected fail-closed). Verify image signature/provenance (not just digest) before release pinning.
- **ACI VNet, DNS, and egress profile (explicit — "no public IP" alone is not isolation):**
  - **Public-MCR / Azure-API mode (Commercial default):** Container group runs with no public IP and no inbound ports inside a dedicated delegated ACI subnet (`Microsoft.ContainerInstance/containerGroups`) with NSG outbound rules allowing HTTPS `443` only to required Azure service tags (`AzureActiveDirectory`, `AzureResourceManager`, `Storage.<region>`, `AzureContainerRegistry.<region>` when using ACR, and `github.com` only if cloning pinned source) plus **priced** NAT Gateway or scoped outbound path, and Private Endpoint + Private DNS Zone (`privatelink.blob.<suffix>`) to `rg-avdbm-guard` Storage (or Storage Service Endpoint if `publicNetworkAccess` is restricted to selected VNets). When resolving Private DNS Zones or custom VNet DNS, specify explicit `dnsConfig` (`nameServers`) on the container group ARM/YAML definition (not available in portal; Azure appends `168.63.129.16` to `/etc/resolv.conf`, so prefer glibc-based Ubuntu images over musl-libc/Alpine per [Microsoft Learn ACI custom DNS](https://learn.microsoft.com/azure/container-instances/container-instances-custom-dns)).
  - **Private-ACR / Air-gapped mode (`usgov` / `ussec` / `usnat`):** Dedicated ACI subnet with explicit `dnsConfig` (`nameServers`) plus Private Endpoints + Private DNS Zones for ACR (`privatelink.azurecr.*`), Storage, and ARM endpoints; `AcrPull` assigned to `id-avdbm-runner` on the mirror ACR; zero internet egress. All NAT Gateway, Private Endpoint, Private DNS, and ACR storage/transfer meters are priced in §4.

### 3.2 Eligibility and Free `$0` Pre-Flight Gate (`P1–P10`)

Before any `DetachedAci` container group is created, `Test-AvdDetachedGate.ps1` runs 10 zero-spend checks and writes `gate-<batch>-<group>.json`. The gate **never** writes an approval and expires after **24 hours** (or immediately if `batchHash` changes). Any failed detached run writes `hold-<item>.json`, forcing the next run of that item back to `Local` attended mode.

| # | Check | Pass Criteria | Cost |
| --- | --- | --- | --- |
| **P1** | Batch, schema, and trusted source | `approval.json` is unexpired, unused, operator-attributed, and matches `batchHash` + `batchEstimateDigest`; `benchmark-batch/v1` pins `runnerCommit` (40-char SHA) and `containerImageDigest` (`@sha256:`); group is `unattended`; target sub != guard sub in two-sub mode; every referenced public repo belongs to an explicit owner/org allowlist | `$0` |
| **P2** | CI green at pinned SHAs | **Every** completed check run on pinned commits (`runnerCommit` and chained source SHAs) — or the full explicit required-checks set — has `conclusion` in `success \| skipped`, with **zero** failed, cancelled, timed-out, or pending checks. `-AirGapOfflineChecks` is restricted strictly to `ussec` / `usnat` cloud profiles with explicit attestation | `$0` |
| **P3** | Step syntax and path confinement | `bash -n` (and `shellcheck` when present) on shell scripts; PowerShell AST parser + help-parity check (matching `avd-ops` `reusable-hygiene.yml`); all referenced paths resolve inside the pinned checkout root (no traversal or reparse points) | `$0` |
| **P4** | Template compilation | `bicep build` / `bicep build-params` succeeds for `infra/guard/`, `infra/driver-vm/`, and (when `requiresSidecar: true`) `infra/sidecar-vm/` | `$0` |
| **P5** | Read-only what-if / contract check | ARM `What-If` (or `Test-AvdBenchmarkProfile` + pinned `federalavd-handoff/v1` dry-run for `ExternalAttach`) completes without errors and matches declared resource types | `$0` |
| **P6** | Prior attended canary pass | For standard items: a recorded `Local` attended run in **`records/attended/`** (operator-written, runner-denied) at the **exact pinned `source@sha` and canonical code/script SHA-256 hashes** — normalized independent of `executionMode` and trial count (`N = 7`/`8`) so a bounded **1-session / 1-pair canary** unlocks multi-hour `DetachedAci` without paying twice — passed (`exitCode == 0`, `outcome == 'passed'`), **newer than its last failure**. Intentional fault-injection probes (such as `G2`) use explicit probe-specific pass manifests instead of `exitCode == 0` | `$0` |
| **P7** | No active failure hold | Zero open `hold-<item>.json` records in `approvals` for any item in the group | `$0` |
| **P8** | Guard & runner RBAC/Policy isolation | Verifies topology contract (§3.3): two-sub (`guardSubscriptionId != targetSubscriptionId`, zero control-plane roles for `id-avdbm-runner` in guard sub) **or** single-sub (`CanNotDelete` lock + unlocked lifecycle retention on `rg-avdbm-guard`, RG-scoped UAMI for `ExternalAttach`, omitting SUT Run Command role on `automated` pools; **fails closed** under `-AllowSingleSubSubscriptionScope` unless Azure Policy `Deny` protects `rg-avdbm-guard` Automation, Storage, and RBAC settings + scoped ABAC conditions pass) | `$0` |
| **P9** | Live health, quotas, settlement lag, & caps | Health check clean, Entra AU / `avd-bm-test-*` residue clean, zero open/leftover runs, monthly cap & run cap pass **accounting for 72h `T+3d` settlement lag**, `maxDriverVms` cap checked, `Get-AzComputeResourceSku` zonal availability/restriction checks pass (critical for `NV4ads_V710_v5`/`NV6ads_A10_v5` and `usgov`), plus per-VM-family vCPU, ACI, Managed Disk, NIC, Public IP, and Managed HSM soft-delete slot quotas. **Re-checked fresh at launch in `Start-AvdDetachedRun.ps1`** | `$0` |
| **P10** | Detached runner & fleet cost covered | Every group in `benchmark-batch/v1` contains `runnerMaxUsd` computed from `H_planned_ceiling` (§3.4) for that group's region, summed into batch `writtenCostEstimate` (`totalCeilingUsd`) with zero unknown/unpriced meters, covered by `go batch <id> $<total>` | `$0` |

### 3.3 Guard and Recorder Infrastructure (`infra/guard/`) and Security Isolation

The standing guard and run-recorder scope (`rg-avdbm-guard`) contains:

- **`id-avdbm-runner`**: User-assigned managed identity (UAMI) attached to the ACI container group (`DetachedAci`). Treated explicitly as a **bearer capability for all code executing inside the container** — never holds Microsoft Graph write permissions, never holds Automation write roles, and receives per-batch RG role assignments removed at closeout.
- **Guard & recorder Storage account**: `allowSharedKeyAccess: false`, `publicNetworkAccess` restricted (Private Endpoint / selected VNets). **Locked WORM immutability policies are prohibited in lab storage** to prevent permanent un-deletable billing; use **unlocked time-based retention** or blob versioning + **lifecycle auto-deletion rules** tracked in the operator's standing-cost ledger. Containers:
  - `approvals` (holds `approval.json`, `gate-*.json`, `hold-*.json`; **operator write; runner `Storage Blob Data Reader` only**).
  - `records/attended/` (holds `Local` attended pass records read by `P6`; **operator write; runner explicitly denied** to prevent `P6` spoofing).
  - `records/detached/` (holds `DetachedAci` outputs & redacted manifests; runner holds ABAC-scoped `Storage Blob Data Contributor` **without `blobs/delete`** and scoped strictly to the active `<batchId>/<groupId>` prefix).
  - `detached-logs/` (append-blob container for 5-minute scrubbed log chunks and `heartbeat.json`; runner has write-only/append without delete).
- **`aa-avdbm-runs`**: Automation Account (`Basic` SKU; shares the subscription's 500 free job minutes/month per [Microsoft Learn Automation Troubleshoot](https://learn.microsoft.com/azure/automation/troubleshoot/runbooks#scenario-runbook-job-fails-because-allocated-quota-was-exceeded)) hosting Layer 3 deadline teardown (`Invoke-AvdBenchmarkDeadline.ps1`). Armed strictly by operator-authenticated `Start-AvdDetachedRun.ps1` (never by the runner). Its SystemAssigned MI holds:
  - `Storage Blob Data Contributor` **without `blobs/delete`** on `records/detached/` (writes redacted deadline manifest).
  - Custom deadline-teardown role scoped to launcher-registered immutable RG IDs (`avd-bm-batch-*` and opted-in `avdops-lab-run` RGs in chained mode): `resourceGroups/read|delete`, `virtualMachines/read|deallocate/action`, plus — **only** when chained `FederalAVD` teardown is opted in — least-privilege permissions for harness-owned locks, Backup/RSV unregister, ANF volume/pool delete, `Resource Policy Contributor` (scoped to verified IDs), and verified `isLab` Key Vault/Managed HSM purge.
- **`aa-avdbm-guard`**: Automation Account (`Basic` SKU) hosting Layer 4 stop-only ACI guard (`Invoke-AvdBenchmarkGuardStop.ps1`). Its SystemAssigned MI holds **only** `Microsoft.ContainerInstance/containerGroups/read` and `.../stop/action` (never `delete`, keeping stdout available as best-effort diagnostics).

#### Two-Subscription Hardened Mode vs. Single-Subscription Adopter Default

| Dimension | Two-Subscription Hardened Mode (Recommended; Default for Chained `DetachedAci`) | Single-Subscription Adopter Default (`ExternalAttach` Only Unless Policy-Protected) |
| --- | --- | --- |
| **Placement of `rg-avdbm-guard`** | Separate non-batchable subscription (`<guard-subscription-id> != <target-subscription-id>`), cross-sub UAMI attachment `[verify in cloud for US Gov]` | Same subscription as target lab (`<target-subscription-id>`), tagged `standing=true` with a **`CanNotDelete` resource lock** (blocks `DELETE` only, not `PUT`/`PATCH` per [Microsoft Learn Locks](https://learn.microsoft.com/azure/azure-resource-manager/management/lock-resources)), unlocked retention + lifecycle rules |
| **Runner RBAC — `ExternalAttach`** | Pre-created `avd-bm-batch-*` RG: `id-avdbm-runner` scoped **strictly at `avd-bm-batch-*` RG scope** (+ read-only on target SUT RG; Run Command role **omitted** for `automated` pools). **Zero control-plane roles** in `<guard-subscription-id>` | Same minimal RG-scoped runner access on `avd-bm-batch-*` + target SUT RG (**zero subscription-wide `Contributor`**, zero Automation write roles, zero `rg-avdbm-guard` write roles) |
| **Runner RBAC — Chained sub-scope `FederalAVD` inside `DetachedAci`** | Preferred mode: runner holds `Contributor` + ABAC-conditioned `RBAC Administrator` **only** in `<target-subscription-id>`, never in `<guard-subscription-id>` | **Blocked by default.** Requires **both** explicit `-AllowSingleSubSubscriptionScope` **and** an Azure Policy **`Deny` assignment** (unmodifiable by runner) blocking `PUT`/`PATCH`/`DELETE` on `rg-avdbm-guard` Automation, Storage (`allowSharedKeyAccess`, immutability), and RBAC (`P8` fails closed otherwise). Even then, prefer two-sub mode |
| **ABAC Role-Assignment Conditions (`RBAC Administrator`)** | Conditions MUST constrain **all four dimensions** — not just `PrincipalId != self`: (1) **assignee**: pre-approved `PrincipalType` + allowlist/prefix (blocking assignment to arbitrary newly created UAMIs/VM MIs), (2) **role definition**: exact GUIDs in `contracts/runner-assignable-roles.json`, (3) **scope**: `avd-bm-batch-*` / opted-in lab RGs only (excluding `rg-avdbm-guard` and non-lab RGs), (4) **actions**: exact `add`/`remove` conditions per Microsoft Learn format | Same 4-dimension ABAC condition. Prefer pre-created role assignments over runtime `RBAC Administrator` whenever templates allow |

#### Threat Model Summary

| Protected | Not Protected / Residual Risk |
| --- | --- |
| `approvals/`, `records/attended/` (runner Reader/Denied); `records/detached/` deletion (`blobs/delete` omitted); `aa-avdbm-runs` & `aa-avdbm-guard` schedules in two-sub mode (or Azure Policy `Deny` single-sub mode) | Inside `avd-bm-batch-*` (or `<target-subscription-id>` in chained mode), a compromised runner can consume resources up to Layer 3/4 timeout trigger |
| Unreviewed hostile code mitigated by P1 allowlist, P6 canary pass in operator-only `records/attended/`, digest + provenance pinning, and single-use operator-bound `approval.json` | Container code holds full `id-avdbm-runner` UAMI token; zero secrets in env does not defend against compromised code executing inside the container |
| `aa-avdbm-guard` stops without deleting container group | ACI stdout is best-effort diagnostics only (subject to truncation/provider limits); durable logs rely on 5-min chunked Storage shipping |
| Zero secrets in Run Command arguments or env vars; private keys in `SYSTEM`-only `%ProgramData%\AvdBenchmark\Secrets` | Compromised operator workstation running `Local` or `Approve-AvdBenchmarkBatch.ps1` bypasses all client-side controls |

### 3.4 4-Layer Runtime and Crash-TTL Guardrails

Every timestamp anchors at **L**, the moment the launcher starts the run (creates the ACI container group, or starts `Invoke-AvdBenchmarkBatch.ps1` in `Local` mode). All terms use **hours** consistently: `deadlineHours = round(1.5 * estimatedHours, 2)`, `teardownBudgetHours = max(1.0, 0.5 * estimatedHours)`, `sigkillGraceHours = 5 / 60` (`0.083 h`), and `schedulerJitterHours = 0.25`:

```text
S                  = 0.25 h                                                    startup cap (pull, sign-in, clone, heartbeat)
T_kill             = L + S + deadlineHours + teardownBudgetHours + 0.5         Layer 2 (entrypoint TERM; SIGKILL +0.083 h)
D_fire             = T_kill + sigkillGraceHours + schedulerJitterHours         Layer 3 (aa-avdbm-runs; strictly AFTER Layer 2!)
T_stop             = D_fire + schedulerJitterHours                             Layer 4 (aa-avdbm-guard ACI stop trigger)
H_planned_ceiling  = (T_stop - L) + schedulerJitterHours                       planned timeout ceiling (NOT an outage SLA)
```

*Note: `H_planned_ceiling` is a **planned timeout ceiling**, not a provider-enforced SLA — Azure API outages, throttling, or Automation delays can extend runtime beyond `T_stop`. Price a conservative contingency margin on top of `H_planned_ceiling`.*

| Layer | Armed By | Acts At | Action |
| --- | --- | --- | --- |
| **1. Internal deadline** | Batch engine (`Invoke-AvdBenchmarkBatch.ps1`) | `L + S + deadlineHours` | Halts new test trials, runs allowlisted in-batch redaction + keep-copy export, tears down, closes inventory check |
| **2. Entrypoint `timeout`** | `scripts/runner/entrypoint.sh` (`DetachedAci` only) | `T_kill` | Sends `SIGTERM`, waits `5 min` (`0.083 h`), then `SIGKILL`; uploads final scrubbed log chunk + manifest (`outcome` set accurately; **never** claims `passed` on kill); exits `0` solely to avoid ACI restart loops |
| **3. Deadline teardown** | **Launcher (`Start-AvdDetachedRun.ps1`), BEFORE ACI creation and BEFORE Step A chained deploy** (`aa-avdbm-runs`) | `D_fire` | Deallocates compute immediately; exports **redacted** keep-copy (`redactedArtifactSha256`, **never raw bytes**). Deletes launcher-registered immutable RG IDs **only if redacted keep-copy SHA-256 is verified**; if export is unreachable, **preserves source RG (compute deallocated) and alerts operator** under the bounded-cost exception policy |
| **4. Guard stop** | **Launcher, BEFORE ACI group exists** (`aa-avdbm-guard`) | `T_stop` | Calls ACI `stop` with bounded retries on `409 ContainerGroupTransitioning` / `Failed`. **Never deletes the container group** |

- **Fail-closed launch:** If either Layer 3 or Layer 4 cannot be armed, `Start-AvdDetachedRun.ps1` creates nothing and exits non-zero.
- **Last-copy guarantee (honest exception policy, [never-delete-the-last-copy.md](never-delete-the-last-copy.md), [never-leave-the-meter-running.md](never-leave-the-meter-running.md)):** Compute VMs are deallocated immediately on deadline to stop hourly compute burn, while storage/RGs holding the **only** copy of redacted results are deleted **only after** destination SHA-256 read-back succeeds. If storage/network/DNS outage blocks export, the reaper leaves the RG in a `preserve-and-alert` state (recording standing disk/storage burn) for operator recovery.
- **Hardened `entrypoint.sh` checks (before claiming work):**
  - Hardened `git` flags (`GIT_CONFIG_NOSYSTEM=1`, `GIT_CONFIG_GLOBAL=/dev/null`, `GIT_TERMINAL_PROMPT=0`, `core.hooksPath=/dev/null`, `core.symlinks=false`, `submodule.recurse=false`, `fetch.recurseSubmodules=false`, `protocol.allow=never`, `protocol.https.allow=always`, `http.sslVerify=true`), `origin` regex check, `HEAD == runnerCommit`, and blob-hash verification.
  - Runtime verification of `approval.json` (`batchHash`, `batchEstimateDigest`, expiry) and every `steps[]` SHA-256 hash against checked-out files.
  - Non-mutating negative tamper probes: verify `approvals/` write denied, `records/attended/` read/write denied, `blobs/delete` denied, and run a non-mutating `Microsoft.Authorization/permissions` check confirming no self-assignment or unrestricted role-assignment permission on `rg-avdbm-guard`.
  - Successful `t=0` scrubbed heartbeat upload to `detached-logs/` before claiming the group.

### 3.5 Multi-Step `Azure/FederalAVD` Chaining and Teardown Ordering

`avd-benchmark` keeps a strict contract boundary with `Azure/FederalAVD` while allowing one approved batch to orchestrate the full lab lifecycle:

1. **Attach-only (`ExternalAttach`, default):** Supplies an existing pinned `federalavd-handoff/v1` JSON (from `Invoke-FederalAvdDeploy.ps1` Step 6, `/deploy/` export, or `avd-current-state` `C11` facts). The runner creates `avd-bm-batch-*` (driver VM, optional sidecar VM, NSGs, batch Entra AU / `avd-bm-test-*` users), runs trials, uninstalls guest payloads, and tears down **only `avd-bm-batch-*`** — **never** deleting or deallocating external SUTs.
2. **Chained Deploy + Benchmark + Teardown (optional multi-step batch):** Declares `lifecycleChain.deploy` referencing a pinned `avd-ops` release SHA (`scripts/deploy/Invoke-FederalAvdDeploy.ps1`) and a validated `deploy-config/v1` file:
   - **Pre-arm (BEFORE Step A):** Operator-authenticated launcher arms Layer 3 (`aa-avdbm-runs`) for the batch + `labRunId` **before** Step A starts, preventing a crash mid-deploy from stranding ANF, Managed HSM, or GPU SUT RGs. Each deployment stage records its exact created RG resource IDs incrementally into `deploy-checkpoint.json` (Layer 3 binds to **immutable RG IDs + deployment-op provenance**, never mutable `avdops-lab-run` tags alone).
   - **Step A (Deploy SUT):** Runs `Invoke-FederalAvdDeploy.ps1 -ConfigFile <cfg> -Unattended -ApproveEstimate <sutUsd> -ApproveEstimateDigest <sutEstimateDigest> -GoBatchRef "<phrase>"` using the dedicated **`sutEstimateDigest`** (§4).
   - **Step B (Verify & Attach):** Consumes emitted `federalavd-handoff/v1` and registers the immutable `createdResourceGroups[]` IDs with the pre-armed Layer 3 scope.
   - **Step C (Benchmark):** Executes Wave 2 `avd-benchmark` trials inside `avd-bm-batch-*`.
   - **Step D (**strict reverse teardown order**):**
     1. Run allowlisted in-batch redaction (§5.3) and verify off-host **`redactedArtifactSha256`** keep-copy **while compute is running**.
     2. Uninstall guest payloads on target SUTs (`-Action Uninstall` on `standard` / `poc`; VM App version removal verified per §5.3 on `automated`).
     3. Deallocate SUT compute inside chained Step 7.4 (**keeping the Log Analytics workspace alive**), wait up to bounded `ingestionFlushTimeout` (`15 min`), execute parameterized KQL collection (`WVDConnections`, `WVDConnectionNetworkData`, `WVDConnectionGraphicsDataPreview`, `WVDAgentHealthStatus`, `WVDErrors`, `_LogOperation`/`Usage`), **run allowlisted redaction on KQL outputs**, and verify the redacted KQL keep-copy SHA-256 **before** LA deletion.
     4. Delete `avd-bm-batch-*` (driver VM, optional sidecar VM, NSGs, batch Key Vault purge).
     5. Complete chained teardown via `Invoke-FederalAvdDeploy.ps1 -Teardown -Resume <checkpoint> -TenantId <tenant-id> -ApprovedSubscriptions <sub-ids> -Execute -DiscardLastCopy -Unattended` (Step 7.5–7.7: harness-owned locks, Backup/RSV unregister, ANF, KV/HSM active delete + purge, LA delete, Policy/RBAC, unblocked lab RGs).
     6. Run post-teardown resource-inventory check (§4), remove ephemeral per-batch role assignments, and log/prompt operator Entra `avd-bm-test-*` AU cleanup. **Exit `2` on any unexpected leftover resource.**

### 3.6 Sequential Multi-Group Queue Execution (`sandbox-run/v1` Queue-Batch Runner)

Accepted in [Decision 0083](knowledge/decisions/0083-sequential-sandbox-queue-batch-runner.md) (Wave 1b implementation planned in `avd-benchmark`) to remove per-group manual copy-paste and artificial `$10` batch slicing when draining waiting `sandbox-run/v1` queues from a thin SHA-pinned private companion queue repository:

- **CLI surface (sharing `AvdBenchmarkRunner.psm1`):**
  - `New-AvdSandboxQueueBatch.ps1`: Scans ready `sandbox-run/v1` items and pricing sidecars, groups items sharing a `deploymentKey`, resolves dependencies topologically (cycles fail closed by aborting), enforces caps and required `-GuardBackend`, and writes one immutable `sandbox-queue-batch/v1` manifest plus Markdown summary.
  - `Approve-AvdSandboxQueueBatch.ps1`: Recomputes canonical manifest hash and `batchEstimateDigest`, requires one exact upfront `go batch <id> $<totalCeilingUsd>` phrase formatted to two decimal places (rejecting bare `go`; single-quote in PowerShell so `$` is not expanded), and emits a single-use, expiring `approval.json` carrying `manifestSchema: "sandbox-queue-batch/v1"`.
  - `Invoke-AvdSandboxQueueBatch.ps1`: Refuses any CLI flag, `-GuardBackend`, `executionSurface`, or `runnerCommit` mismatching the approved manifest (refuses `local` manifests on CI), transitions `approval.json` into an immutable `batchClaim`, executes every included group back-to-back in one invocation, persists per-group checkpoints (`results-<groupId>.json`) and batch ledgers (`batch-summary.json`, `batch-summary.md`), supports `-Resume`, and emits `closeout-manifest.json` (`closeout-manifest/v1`).
- **Full-queue packing, canonical ceiling, and spend caps:** Removes the `$10` batch cap. `SessionCap` defaults to `monthlyRemainingUsd` (explicit `-SessionCap` is recommended over defaulting to the full remaining monthly cap), while retaining per-group `RunCap` (`$10` default, overridable via `-RunCap`) and `MonthlyCap` (`T+3d` billing settlement awareness). Computes worst-case group ceiling using `§3.4` (`deadlineHours = round(1.5 * groupEstimatedHours, 2)`, `H_planned_ceiling = S (0.25) + deadlineHours + max(1.0, 0.5 * groupEstimatedHours) + 0.5 + 0.083 + 0.75`, `approvedCeilingUsd = max(hourlyRateUsd) * H_planned_ceiling + sum(fixedCostUsd) + runnerMaxUsd + standingAndMonitoringOverrunUsd` across all `§4` meters). Enforces `RunCap` against `approvedCeilingUsd`; binds `go batch` to `totalCeilingUsd = sum(orderedGroups[].approvedCeilingUsd)` (keeping `estimateUsd` informational). Defines `monthlyRemainingUsd = monthlyCapUsd - (settledMonthToDateUsd + unbilledRunStoreReservationsLast72h + inSessionExecutedGroupCeilingsIncludingExit3)`. Over-`RunCap` groups stay excluded with explicit reasons unless `-RunCap` is raised. For CI runs, enforces `maxSessionHours` (default `4` h) and `maxGroups` (default `6`) split boundaries respecting GitHub Free private-repo limits (`2,000` Actions min/mo, `500 MB` artifact storage per [private-companion-repo.md](private-companion-repo.md)). For `DetachedAci`, runs **one ephemeral container group per queued group** (isolated UAMI RBAC, per-group `runnerMaxUsd`, independent `T_kill < D_fire < T_stop < H_planned_ceiling`).
- **Feasibility metadata (`sequentialMode`), execution surfaces, and CI isolation:** Adds an optional `sequentialMode` field (`"auto" | "interactive" | "soak"`) to `sandbox-run/v1`; **omitted fails closed to `"interactive"`** so unmigrated legacy items are never silently auto-run.
  - **Local `pwsh 7` (primary, [Decision 0044](knowledge/decisions/0044-local-terminal-for-dev-cloud-shell-for-adopter-ux.md)):** Drains all feasible `"auto"` groups sequentially, including `pricingSource: "manual"` items (barred from CI/Detached). Skips `"interactive"` and `"soak"` items by default unless opted in via separate `-IncludeInteractive` or `-IncludeSoak` flags (or `-Items`). Runs under the operator's broader local session credentials.
  - **GitHub Actions / `DetachedAci` (`ci-unattended`):** Drains only `unattended: true`, `sequentialMode: "auto"`, and `pricingSource != "manual"` groups sequentially under Wave 1 `P1-P10` gates and cryptographic `approval.json` (mandatory on GitHub Free private repos lacking Environment required reviewers). Rejects `-IncludeInteractive`, `-IncludeSoak`, and non-eligible `-Items` overrides, and refuses `local` manifests. Splits GitHub Actions into an execution job (`id-token: write`, `contents: read`, branch/environment federated credential) and a separate closeout PR job (`contents: write`, `pull-requests: write`, consuming only `closeout-manifest.json`), with per-group env/token reset and ephemeral role revocation between groups.
- **Grouping, dependency resolution, and deterministic ordering:** Groups items by `deploymentKey` first using a strictest-value lattice (`unattended = all`, `sequentialMode = soak > interactive > auto`, `pricingSource = manual if any`) and explicit `excludedGroups[]` reason codes; multi-item group hold hours = `max(estimatedHours)` (or `sum` when declared sequential intra-group). Resolves numeric `dependsOn` entries against both `queue/done/` (already satisfied) and earlier `"auto"` items included in the same manifest using topological sort (**cycles fail closed by aborting `New-`**; excluded dependencies fail closed; `-Items` cannot bypass cycles, unmerged PRs, or unmet `dependsOn`). Retains `owner/repo#N` PR-merged resolution restricted to an explicit owner/org allowlist (matching `P1`) and re-verified before invoke. Breaks ties in queue-number order by default; optional `-CheapestFirst` is dependency-aware (prices candidate plus unscheduled topological prerequisites before packing under `SessionCap`).
- **Exit codes and inter-group safety gates:**
  - `exit 0` (`all-passed` when every group passes, clean teardown): continue to the next group.
  - `exit 3` (`partial-clean`; deploy/test failed, clean teardown, `0` leftovers, run closed): continue to the next independent group, **transitively** skip all descendants in `dependsOnGroups[]`, and skip unlinked groups sharing `deploymentKey` until clean teardown is independently verified. Overall batch process exits `3` so CI is not green.
  - `exit 4` (`partial-clean` pre-claim abort): `monthlyRemainingUsd` exhausted or `approval.json` / `batchClaim` expired **before** claiming group `k + 1` (`0` leftovers, prior runs closed).
  - `exit 2` (`halted-dirty`; leftovers detected, teardown failure, unclosed run, deadline hit, auth refresh failure, prior-group reaper disarm failure, or missing keep-copy hash): **hard-stop** the entire sequential run immediately.
  - Before claiming group `k + 1`: acquire/hold cross-process `targetSandbox` lease lock, check zero open runs across **both** backends (`avdbm` + `avdlz`) during cutover, run bounded Resource Graph settle wait/retry with authoritative ARM fallback (`Get-AzResourceGroup` / `Get-AzResource`), check Entra `avd-bm-test-*` / device residue and soft-deleted Key Vault / Managed HSM slots, verify `P9` SKU availability and Automation `500` free min/mo budget, track same-UTC-day Log Analytics `0.05 GB/day` `DailyCap` consumption for reused workspaces, apply Cost Management throttling backoff, refresh Azure/OIDC sign-in (fail -> `exit 2`), re-check `monthlyRemainingUsd` (exhausted -> `exit 4`), and confirm prior-group reaper disarm (fail -> `exit 2`).
- **Required transitional guard/run-store adapter (`-GuardBackend avdbm | avdlz`):** Requires `-GuardBackend avdbm | avdlz` **explicitly** on both `New-` and `Invoke-` during transition (no implicit default; fail closed if omitted; `Invoke-` enforces `manifest.guardBackend == -GuardBackend` with zero silent downgrade) via `GuardBackendAdapter.psm1`. Cutover readiness for `aa-avdbm-runs` requires passing Wave 1 `§8.2` probes `G1`, `G2`, `G4`, and `G5` plus Wave 1b sequential smoke `G7` per target cloud profile. Blocks `avdlz` on `ci-unattended` / `DetachedAci` or chained subscription-scope runs if `§3.3` invariants are absent, and fails closed to `exit 2` whenever `avdlz` cannot prove `0` leftovers, immutable RG ID, or a closed run. Default `BasicRegionalAutomationAccounts` limit is `2` per subscription/region on Pay-as-you-go, Sponsored, MSDN, MPN, and Azure Pass offers (`10` on Enterprise/CSP, `1` on Free trial/Student; quota increases requestable per [Learn](https://learn.microsoft.com/azure/automation/automation-subscription-limits-faq#service-and-subscription-limits)), so `aa-avdbm-runs` + `aa-avdbm-guard` fill both default Pay-as-you-go slots and require an `automationLocation` override, quota increase, or separate subscription during `avdbm` + `avdlz` coexistence.
- **Checkpointed `-Resume` (`batchClaim`) and consolidated closeout:** First launch transitions single-use `approval.json` (`manifestSchema`) to an immutable `batchClaim` (`batchHash` + `nonce`, TTL `>= sum(H_planned_ceiling) + launchGraceHours`) covering only unclosed groups. Re-running with `-Resume` binds to `batchClaim`, verifies `results-<groupId>.json` integrity/provenance against `batchClaim.nonce` and operator-protected storage, checks Layer 3 reaper mutex, hard-stops (`exit 2`) on `preserve-and-alert` / unverified teardown / missing `redactedArtifactSha256`, never silently re-deploys in-place without verified empty sandbox, and requires a fresh manifest + `go batch` before exceeding the approved ceiling. Emits `closeout-manifest.json` (`closeout-manifest/v1`) with residual fields (`groupActualHours`, `estimatedAccruedUsd`, `leftoverResourceIds[]`, `reaperArmedUntilUtc`) and item bijection with `orderedGroups[].items[]`. Companion closeout helpers move `queue/items/*.json -> queue/done/*.json` **only** when `summaryOutcome != "halted-dirty"` (report-only when `halted-dirty`), `item.outcome == "passed"`, `teardownVerified == true`, non-empty `spendRunId`, and `redactedArtifactSha256` (when `keep` paths exist), emitting hold/disposition markers so failed/halted items are not re-packed. Enforces `§5.3` allowlist-first redaction plus Markdown/HTML/backtick escaping on single-line, pipe-free, printable-ASCII `resultLine` strings (never pushing to `main`; optional draft PR from the separate closeout job).

---

## 4. Contracts: `benchmark-batch/v1`, Digest Split, and Cost Model

### Honest Framing of Spend Controls

- **Estimate-and-approval gate (not a hard dollar cap):** `writtenCostEstimate`, `batchEstimateDigest`, and `go batch <id> $<total>` bind an operator's explicit approval to a priced estimate — Azure does not offer a universal hard dollar kill switch, and Billing/Budgets lag up to `T+3d` (`72h`).
- **Two distinct digests (never conflated):**
  - **`sutEstimateDigest`** (computed by `Invoke-FederalAvdDeploy.ps1` strictly over `deploy-config/v1 + written-cost-estimate/v2`): passed to `Invoke-FederalAvdDeploy.ps1 -ApproveEstimateDigest` in chained Step A.
  - **`batchEstimateDigest`** (computed over canonical `benchmark-batch/v1` excluding derived digest/approval fields): bound inside `approval.json` covering **all** fleet, runner, standing, and SUT meters below.
- **Zero-binary built-in pricing:** Uses a pinned Azure Retail Prices snapshot bundled in `avd-benchmark` (opt-in `-LivePricing` for Commercial meters; US Gov / air-gapped use snapshot or explicit operator overrides). **Unknown or unsupported meters fail closed** (never silently treated as `$0`). Private companion queue repos may attach optional `externalPricingSidecar` (e.g., Infracost/HCL) strictly as **additive audit metadata**.

### Required Complete Meter Inventory (`benchmark-batch/v1`)

| Category | Meters Required in `batchWrittenCostEstimate` |
| --- | --- |
| **Driver VM Fleet** | Compute hours (`sessionsPerDriverVm = 1`, capped by `maxDriverVms`, `D4s_v5` / `NV4ads_V710_v5` / `NV6ads_A10_v5`), OS disks, accelerated networking/egress |
| **Mock Sidecar VM** | Small Linux VM compute hours + OS disk when `requiresSidecar: true` |
| **Control-Plane Runner (`DetachedAci`)** | Per-group `runnerMaxUsd` (1 vCPU / 2 GB × `H_planned_ceiling`, pulling from start of image pull per [ACI FAQ](https://learn.microsoft.com/azure/container-instances/container-instances-faq#when-does-the-meter-start-running)) |
| **Networking & Registry** | NAT Gateway hourly + GB processed, Private Endpoints (Storage, ACR, Key Vault), Private DNS Zones, private ACR storage + pull transfer when `DetachedAci` uses VNet/PE/ACR |
| **Automation & Standing Guard** | Azure Automation overage minutes beyond subscription's 500 free min/mo (whole-minute rounding incl. Layer 4 retries; `usgov` pricing verified before use), `rg-avdbm-guard` standing Storage capacity/transactions/versions |
| **Monitoring & `FederalAVD` Overrun** | Chained `sutWrittenCostEstimate` (incl. `0.05 GB/day` LA cap overrun risk — size LA `DailyCap` above worst-case trial ingestion or explicitly price overruns/reused-workspace ingestion), `D_fire` overrun buffer, and `preserve-and-alert` standing-disk contingency |

### `benchmark-batch/v1` Key Fields (Target: `contracts/benchmark-batch.schema.json`)

Draft 2020-12 schema with `additionalProperties: false` on every object:

| Field | Type / Constraint | Purpose |
| --- | --- | --- |
| `schema` | `const: "benchmark-batch/v1"` | Versioned contract identifier |
| `batchId` | `string` (`bYYYYMMDD-HHMM`) | Immutable batch identifier mapped to `avd-bm-batch-*` and tags |
| `executionMode` | `"local" \| "detached-aci"` | Control-plane execution mode |
| `guardTopology` | `"single-sub" \| "two-sub"` | Guard/recorder placement mode (§3.3) |
| `allowSingleSubSubscriptionScope` | `boolean` (default `false`) | Requires Azure Policy `Deny` on `rg-avdbm-guard` in `P8` when `true` |
| `cloudProfile` | `"commercial" \| "usgov" \| "ussec" \| "usnat"` | Loads explicit endpoint profile (§6) |
| `maxDriverVms` | `integer >= 1` | Hard cap on horizontal Driver VM fan-out |
| `runnerCommit` | 40-char lowercase hex SHA | Exact pinned `avd-benchmark` commit |
| `containerImageDigest` | `string` (required if `detached-aci`, must contain `@sha256:`) | Digest-pinned public or private ACR image |
| `guardSubscriptionId` / `targetSubscriptionId` | GUID (or placeholder in templates) | Standing guard vs. target lab subscription |
| `lifecycleChain` | optional `{ deployConfigDigest, sutEstimateDigest, avdOpsCommit, labRunId, optInLabRgTeardown }` | Optional multi-step `Invoke-FederalAvdDeploy.ps1` wrapper (§3.5) |
| `groups[]` | `{ groupId, executionClass, region, estimatedHours, runnerMaxUsd, codeHashes, trialParams, steps[] }` | Separates `codeHashes` (for `P6` canary reuse) from `trialParams` (`N = 7`/`8`, Ramp-to-Knee) |
| `writtenCostEstimate` | Complete batch estimate (all meter categories above) | Authoritative USD ceiling for the entire batch |
| `batchEstimateDigest` | 64-char lowercase hex SHA-256 | Canonical digest of `benchmark-batch/v1` (excluding derived digest/approval fields) |
| `approval` (separate file `approval.json`) | `{ manifestSchema, operatorObjectId, goBatchRef, approvedUsd, currency, batchHash, batchEstimateDigest, issuedAtUtc, expiresAtUtc, nonce }` | Append-only, single-use, operator-attributed approval record (`manifestSchema` is `"benchmark-batch/v1" \| "sandbox-queue-batch/v1"`; transitions to `batchClaim` on launch for sequential queues) |
| `externalPricingSidecar` | optional `{ tool, digest, estimatedUsd, currency }` | Additive audit metadata from private companion queue repos |

**Post-teardown resource-inventory check (formerly "spend close"):** `Invoke-AvdBenchmarkBatch.ps1` captures a pre-run Azure Resource Graph snapshot and diffs post-teardown inventory. Because Resource Graph tracks inventory (not accrued charges) and indexing can lag, a clean diff sets `inventoryOutcome: "clean"` — **not** zero-cost proof. Delayed charges reconcile separately after the `T+3d` billing settlement window. Any leftover billable resource sets `inventoryOutcome: "leftovers"` and exits `2`.

**Automated closeout hygiene:** `rg-avdbm-runner-*` receives a post-verification cleanup reminder/scheduled check once `Complete-AvdDetachedRun.ps1` confirms durable Storage log verification; AU-scoped `avd-bm-test-*` Entra cleanup is surfaced on closeout as a tracked checklist item (and checked in `P9` before the next batch).

### `sandbox-queue-batch/v1` and `closeout-manifest/v1` Key Fields

Distinct from `benchmark-batch/v1` and `sutEstimateDigest`, these Draft 2020-12 contracts (`additionalProperties: false` on every object) govern sequential `sandbox-run/v1` queue draining (§3.6, [Decision 0083](knowledge/decisions/0083-sequential-sandbox-queue-batch-runner.md), planned Wave 1b):

| Contract / Field | Type / Constraint | Purpose |
| --- | --- | --- |
| `sandbox-queue-batch/v1` | `schema` const | Versioned sequential queue-batch manifest identifier |
| `batchId` | `string` (`^b[0-9]{8}-[0-9]{6}-[0-9a-f]{4}$`, UTC) | Immutable unique batch ID (`bYYYYMMDD-HHMMSS-<4hex>`); collisions rejected in `approvals/` and run store |
| `targetSandbox` | `string` (`^[a-z0-9][a-z0-9-]{1,38}[a-z0-9]$`, `maxLength: 40`) | Target sandbox identifier enforced before every group |
| `executionSurface` | `"local" \| "ci-unattended"` | Enforces `manual`-priced, `unattended`, and CI refusal rules (`local` manifests refused on CI) |
| `guardBackend` | `"avdbm" \| "avdlz"` | Explicit required run-store and deadline reaper backend (must match CLI `-GuardBackend`; zero silent downgrade) |
| `cloudProfile` / `guardTopology` | `"commercial" \| "usgov" \| "ussec" \| "usnat"` / `"single-sub" \| "two-sub"` | Loads explicit endpoint profile (`§6`) and guard placement contract (`§3.3`) |
| `tenantId` / `guardSubscriptionId` / `targetSubscriptionId` | GUID (or placeholder in templates) | Explicit Azure identity and subscription binding verified before launch and each group |
| `runnerCommit` / `containerImageDigest` | 40-char lowercase hex SHA / `@sha256:` digest (required for `ci-unattended` / `DetachedAci`) | Exact pinned `avd-benchmark` commit and runner image digest |
| `maxSessionHours` / `maxGroups` | `number > 0` (CI default `4`) / `integer >= 1` (CI default `6`) | Split boundaries preventing hosted runner timeouts and respecting private-repo Actions quotas |
| `caps` | `{ runCapUsd, sessionCapUsd, monthlyCapUsd, settledMonthToDateUsd, unbilledLast72hUsd, monthlyRemainingUsd }` | Per-group, session, and `T+3d`-aware monthly ceilings (explicit `-SessionCap` recommended) |
| `orderedGroups[]` | `{ groupId (^G[0-9]{1,4}$), items[] ({ number, source, codeHashes, estimatedHours }), deploymentKey, region, unattended, sequentialMode, pricingSource, dependsOnItems[], dependsOnGroups[], groupEstimatedHours, deadlineHours, plannedCeilingHours, estimateUsd, runnerMaxUsd, approvedCeilingUsd }` | Topologically sorted sequential groups with strictest-value lattice and explicit failure-skip edges |
| `excludedGroups[]` | `{ groupId, items[], approvedCeilingUsd, reasons[] }` | Groups held out (over `RunCap`, `interactive`/`soak`, unmerged PR, excluded dependency, or cap); cycles abort `New-` |
| `totalEstimateUsd` / `totalCeilingUsd` | `number >= 0` (`0.00` canonical USD) | Informational sum of estimates vs. authoritative worst-case ceiling bound to `go batch <id> $<totalCeilingUsd>` |
| `batchEstimateDigest` / `batchHash` | 64-char lowercase hex SHA-256 | Canonical digest of priced manifest inputs and full manifest (excluding derived hash/approval fields) |
| `closeout-manifest/v1` | `schema` const | Machine-readable output for one consolidated closeout PR (exact item bijection with `orderedGroups[].items[]`) |
| `completedAtUtc` / `summaryOutcome` | ISO-8601 UTC / `"all-passed" \| "partial-clean" \| "halted-dirty"` | Overall batch closeout state (report-only when `halted-dirty`; blocks `queue/done/` moves) |
| `leftoverResourceIds[]` / `reaperArmedUntilUtc` | `string[]` / ISO-8601 UTC (or `null`) | Populated on `halted-dirty` to preserve residual billing-meter state at closeout |
| `items[]` | `{ number (int >= 1), groupId (^G[0-9]{1,4}$), outcome ("passed" \| "failed-clean" \| "skipped-dependency" \| "skipped-cap" \| "halted-dirty" \| "not-run"), exitCode, spendRunId (path-safe), recordRef (storage path, no SAS), groupActualHours, estimatedAccruedUsd, approvedCeilingUsd, teardownVerified, redactedArtifactSha256, resultLine }` | Per-item closeout record; `groupActualHours` avoids double-counting; `resultLine` is `<= 240` chars, printable ASCII, `§5.3` redacted, and pipe/backtick/HTML/Markdown-link free |

---

## 5. Wave 2: In-VNet Fleet and Staging Kit

### 5.1 Driver VM Fleet Harness (`infra/driver-vm/`)

Extends `avd-benchmark`'s existing hardened `infra/driver-vm/main.bicep` (`TrustedLaunch`/`ConfidentialVM`, `encryptionAtHost`, accelerated networking, optional CMK, single-AZ pin, Compute Gallery image ID, SystemAssigned MI) with a complete bootstrap and orchestration harness:

- **SKU & concurrency invariant:** Sized exclusively from `C32`-validated SKUs (`Standard_D4s_v5` for CPU decode; `Standard_NV4ads_V710_v5` / `Standard_NV6ads_A10_v5` for hardware video decode). `sessionsPerDriverVm` is strictly **`1`** per interactive console desktop session; total fleet size is bounded by `maxDriverVms`.
- **Windows auto-logon mechanism & ACL lifecycle:** Uses a disposable, least-privilege **local** account (`bmdriver`, zero network/domain reuse). Configures `HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Winlogon` (`AutoAdminLogon = "1"`, `DefaultUserName = "bmdriver"`, `AutoLogonCount` bounded to batch reboot limit) paired with `LsaStorePrivateData` storing the `DefaultPassword` LSA secret (never passed in Run Command scripts/arguments, fetched from batch Key Vault via MI). *Explicit threat note:* local `SYSTEM` and `Administrators` can read LSA secrets; security relies on ephemeral single-batch disposal and destroying the driver RG at teardown.
- **Scratch directory ACLs:** `%SystemDrive%\AvdBmTmp` root is owned by `SYSTEM` / `Administrators` with strict per-SID child directories (`FILE_FLAG_OPEN_REPARSE_POINT`, refusing symlinks/junctions/reparse points before any `SYSTEM` write or teardown purge).
- **Scheduled-task Start -> Poll -> Collect:** Short Azure VM Run Command calls register a scheduled task running inside the driver VM's interactive console session (`SessionId` verified, `OpenInputDesktop == "Default"`). The task launches the RDP client (`msrdc` / configured client), invokes the scenario driver (`avd-benchmark-v2-spec.md` beacon/DXGI reader and/or `rpa-workload-spec.md` / `user-digital-twin-spec.md`), writes progress JSONL to `%SystemDrive%\AvdBmTmp`, and terminates cleanly via Job Object (`JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`).
- **PerfMon driver self-saturation guard:** Continuously samples driver CPU, GPU video decode, `\Memory\Available MBytes`, and NIC egress against SKU caps; writes `driverSaturated: true` (auto-invalidating the run per [avd-benchmark-v2-spec.md](avd-benchmark-v2-spec.md)) if any threshold is breached for `>= 30 s`.

### 5.2 Clock Calibration, On-Demand Linux Mock Sidecar VM (`infra/sidecar-vm/`), and mTLS Enrollment

- **Decoupled clock calibration (fixes `requiresSidecar: false` gap):** Consistent with [avd-benchmark-v2-spec.md](avd-benchmark-v2-spec.md) §4.1, the **primary mTLS clock-calibration responder runs on the SUT** so drift-rate (`<= 6.0 ms/min` / `<= 100 ppm`) and half-RTT uncertainty (`<= +-15 ms`) gates remain measurable and falsifiable **even when `requiresSidecar: false`**. When `requiresSidecar: true`, the sidecar hosts an optional secondary clock endpoint so Driver -> Sidecar and SUT -> Sidecar skew can be cross-checked with combined error bounds.
- **Sidecar OS & zero-dependency runtime:** Small Linux VM (Ubuntu LTS or Azure Linux) deployed **only** when `requiresSidecar: true`, in the same single AZ inside `avd-bm-batch-*`, running a zero-dependency Python 3 stdlib + OpenSSL mTLS responder (`scripts/sidecar/mock_responder.py`).
- **Offline `cloud-init` bootstrap & subnet egress proof:** Payloads stay inside **inline `customData` (`< 64 KiB` compressed/encoded)** or stage from a batch-scoped **Storage Private Endpoint / Service Endpoint** inside `avd-bm-batch-*`, verified by SHA-256 at boot. Zero `apt`/`yum`/internet downloads occur. Subnet NSG + route table disable default outbound (`defaultOutboundAccess: false`) with explicit outbound allowlist verified by a negative external-reachability test at boot.
- **mTLS CA and enrollment protocol (including `automated` pools):**
  - Each batch creates a short-lived ephemeral **per-batch root CA** inside the batch Key Vault (private CA key never exported to VMs; short batch-scoped leaf TTL covering `H_planned_ceiling`).
  - Each host generates its **own private key locally** inside `SYSTEM`-only CNG/keystore (`%ProgramData%\AvdBenchmark\Secrets`, Windows) or `root:root` `0600` `/etc/avdbm/secrets/` (Linux) and submits a CSR via **Managed Identity** over a batch **Private Endpoint** to the enrollment endpoint/Key Vault issuer (never a shared per-run nonce, never passed via Run Command args).
  - Role-distinct certificate EKUs/SANs (`driver`, `sut`, `sidecar`) prevent cross-role impersonation; NSG rules allow sidecar ports strictly from batch driver and SUT private IPs (`10.x`).
  - For **`automated` host pools** (no Run Command allowed), enrollment runs inside a policy-compliant bootstrap package — Azure Compute Gallery VM Application or `sessionHostConfigurations` `customConfigurationScriptUrl` / `imageInfo` **`[verify in cloud]`** — using the session host's Managed Identity over the VNet Private Endpoint (zero baked-in secrets).

### 5.3 SUT Staging (`standard` vs. `automated` Pools) and Allowlisted In-Batch Redaction

| Target Pool Type (`federalavd-handoff/v1`) | Staging Mechanism | Teardown / Removal |
| --- | --- | --- |
| **`standard` / `poc` host pools** | Verified offline bundle (`packaging/federalavd/New-AvdBenchmarkOfflineBundle.ps1` + `manifest.sha256.json`) staged to `%ProgramFiles%\AvdBenchmark\` (`Administrators`-only write ACL, open-then-hash-then-run, batch-scoped WDAC rules) via `Install-AvdBenchmarkGuest.ps1`; per-SID scratch in `%SystemDrive%\AvdBmTmp` | Purge & verify empty `%SystemDrive%\AvdBmTmp` before compute stops; run `Install-AvdBenchmarkGuest.ps1 -Action Uninstall` |
| **`automated` host pools (Session Host Configuration, Commercial only)** | Out-of-band VM lifecycle mutation and non-policy Run Commands are **prohibited** (no SUT Run Command role assigned). Payloads + MI mTLS enrollment script package via versioned, policy-compliant **Azure Compute Gallery VM Applications** (or `sessionHostConfigurations` `customConfigurationScriptUrl` / `imageInfo`, **`[verify in cloud]`**) built from `packaging/federalavd/` | Unassign/remove batch VM Application version or recycle ephemeral lab session hosts — **verified by live acceptance test** proving payload removal (§8.3) |

**Allowlisted, fail-closed in-batch redaction & `C25 v2` export:**

1. **Allowlist-first export:** Only explicitly allowlisted JSON schemas and text/JSONL file types leave `avd-bm-batch-*`. Unknown file types and **screenshots are dropped by default** (never exported unless explicitly approved). Nested/compressed archives are unpacked and scanned recursively; **any scanner crash or parse error blocks export fail-closed**.
2. **Contract-aligned scrubbing patterns:** Matches `avd-ops`'s `deploy-contract.json` `azureDnsSuffixes` (`windows.net`, `azure.net`, `usgovcloudapi.net`, `microsoft.scloud`, `eaglex.ic.gov`, `wvd.microsoft.com`, `wvd.azure.us`, `azurecr.io`, `azurewebsites.net`, `azurewebsites.us`, `database.windows.net`, `servicebus.windows.net`, `cloudapp.azure.com`, `cloudapp.usgovcloudapi.net`, `*.onmicrosoft.com`, `*.onmicrosoft.us`), plus PEM private key headers, Bearer **and non-Bearer** JWTs (`eyJ...`), SAS tokens (`sig=`, `se=`, `sv=`), `AccountKey=` / connection strings, UPNs/emails, IPv4/IPv6, GUIDs, Windows SIDs, hostnames, UNC/FSLogix paths, and local user paths (`<drive>:\Users\<user>`, `<home-dir>`).
3. **All egress paths covered:** Fail-closed redaction runs identically over **Step D.1 guest bundles**, **Step D.3 KQL outputs** (`WVDConnections`, `WVDConnectionNetworkData`, `WVDErrors`, etc.), and **`Complete-AvdDetachedRun.ps1` ACI stdout fallback diagnostics** before writing to `records/detached/` or local output directories.
4. **Clear artifact naming:** Off-host verification uses **`redactedArtifactSha256`** — raw unredacted bytes stay strictly inside `avd-bm-batch-*` and are destroyed on teardown.
5. **Sink gating:** Redacted bundles emit `euc-benchmark-run/v2` carrying `batchId`, `telemetryIntegrity`, and `lifecycleAttestation`; `C25 v2` (`avd-benchmark-result/v2`) export is gated on `avd-assess` Phase 2 `v2` schema release (`PINS.json`) aligned with [Decision 0059](knowledge/decisions/0059-formal-validation-mathematics-and-reproducibility.md) (`stepSuccessRatePct`, `N = 7`/`8`/`6` paired sign-flip).

---

## 6. Cloud Matrix and Air-Gapped Environment Profiles

Every sovereign-cloud capability not yet proven by a live passing test in that cloud/region is marked **`[verify in cloud]`**. Each capability requires recording its API version, documented limitations, and a reproducible falsifier test before moving to `Supported`.

| Capability | `commercial` | `usgov` (`AzureUSGovernment`) | `ussec` / `usnat` (Air-Gapped Profiles) |
| --- | --- | --- | --- |
| Concrete environment profile | Built-in `AzureCloud` | Built-in `AzureUSGovernment` | Required local JSON profile (`armEndpoint`, `storageSuffix`, `keyVaultSuffix`, `mcrMirror`, `authAuthority`, `graphEndpoint`) — **fails closed** on missing fields or unknown service |
| `Local` attended runner (`pwsh 7+`) | Supported | Supported | Supported on disconnected jumpbox with offline bundle |
| `DetachedAci` runner | Digest-pinned public MCR image + scoped VNet/PE | Private ACR mirror recommended; MCR reachability `[verify in cloud]` | Requires private ACR mirror + Private Endpoints `[verify in cloud]` |
| Two-sub cross-sub UAMI attachment to ACI | Verified live (2026-12-27, `centralus`, delegated VNet subnet with private IP, `avd-benchmark@9a75cbd`); re-verify per release | `[verify in cloud]` | `[verify in cloud]` |
| Automation `Basic` 500 free job min/mo | Verified ([Learn](https://learn.microsoft.com/azure/automation/troubleshoot/runbooks#scenario-runbook-job-fails-because-allocated-quota-was-exceeded)); overage priced. Live Commercial `BasicRegionalAutomationAccounts` default is `2` per subscription/region on Pay-as-you-go, Sponsored, MSDN, MPN, and Azure Pass offers (`10` on Enterprise/CSP, `1` on Free trial/Student; quota increases requestable per [Learn](https://learn.microsoft.com/azure/automation/automation-subscription-limits-faq#service-and-subscription-limits); `api-version=2024-10-23`; override via `automationLocation` in `infra/guard/main.bicep` when default region is full, including during `avdbm` + `avdlz` cutover coexistence where `aa-avdbm-runs` + `aa-avdbm-guard` fill both default Pay-as-you-go slots) and `PowerShell72` runbooks publish via ARM REST `PUT` (`2023-11-01` `publishContentLink.uri`) | `[verify in cloud]` | `[verify in cloud]` (use local scheduled reaper fallback if unavailable) |
| Azure RBAC 4-dimension ABAC conditions | Verified live (2026-12-27, `centralus`, `avd-benchmark@8c061f3`): runner-impersonated ACI positive control (`201`) + 4x `403 AuthorizationFailed` negative probes (unapproved principal, disallowed `Owner` role, self-assignment via unquoted `ForAnyOfAllValues:GuidNotEquals`, and guard RG mutation) + `0` forbidden guard RG actions | `[verify in cloud]` | `[verify in cloud]` |
| Storage `allowSharedKeyAccess: false` + append blob / unlocked retention | Verified live (2026-12-27, `centralus`, unlocked 30d retention / 90d lifecycle, Private Endpoint; [Learn WORM](https://learn.microsoft.com/azure/storage/blobs/immutable-storage-overview#recommended-blob-types)). ABAC `noBlobDeleteCondition` must match `blobs/delete` only (ARM rejects actions outside `Storage Blob Data Contributor`'s 5 `dataActions`) | `[verify in cloud]` | `[verify in cloud]` |
| Retail Prices | Snapshot + opt-in `-LivePricing` | Snapshot / override (`-LivePricing` Commercial-only) | Operator override / snapshot (`source: "override"`) |
| `infra/sidecar-vm/` (`customData` / PE + stdlib Python 3) | Verified live (2026-12-28, `centralus`, `avd-benchmark@3a73b4d`, `Standard_B2s` Ubuntu 24.04 LTS): `customData` offline stdlib Python 3/OpenSSL `mock_responder.py` under `defaultOutboundAccess: false`, Private Endpoint Key Vault non-exportable EC P-256 CA + CNG machine-key mTLS enrollment, public-KV/no-cert/bad-cert/traversal-`400` rejections, and primary/sidecar mTLS clock calibration | `[verify in cloud]` | `[verify in cloud]` (zero internet/`apt` dependency) |
| `automated` pool VM App staging | Commercial only per pinned `Azure/FederalAVD` contract `[verify removal]` | Not applicable (`standard` / `poc` only) | Not applicable (`standard` / `poc` only) |

---

## 7. Target Repository Layout in `avd-benchmark` and Delivery Waves

No files are moved into `avd-ops`; the target implementation lands inside `avd-benchmark`:

```text
avd-benchmark/
  .github/workflows/
    hygiene.yml                          # Calls SHA-pinned avd-ops reusable-hygiene.yml (ADR 0046)
  contracts/
    benchmark-batch.schema.json          # Wave 1: benchmark-batch/v1 (Draft 2020-12)
    sandbox-run.schema.json              # Wave 1b: canonical public sandbox-run/v1 (Draft 2020-12)
    sandbox-queue-batch.schema.json      # Wave 1b: sandbox-queue-batch/v1 (Draft 2020-12)
    closeout-manifest.schema.json        # Wave 1b: closeout-manifest/v1 (Draft 2020-12)
    runner-assignable-roles.json         # Wave 1: ABAC allowlisted role defs + assignee rules
    approval.schema.json                 # Wave 1: single-use operator-bound approval.json
  infra/
    guard/
      main.bicep                         # Wave 1: rg-avdbm-guard + unlocked retention + Policy Deny
      runner-target.bicep                # Wave 1: RG-scoped vs 4-dim ABAC sub-scope RBAC
      modules/
        rg-role-assignment.bicep         # Wave 1: RG-scoped role assignment module (emits nested $schema)
        rg-policy-assignment.bicep       # Wave 1: RG-scoped policy assignment module (emits nested $schema)
    driver-vm/
      main.bicep                         # Wave 2: extend existing hardened template
      driver-bootstrap.ps1               # Wave 2: Winlogon+LSA bmdriver + scheduled-task harness
    sidecar-vm/
      main.bicep                         # Wave 2: on-demand Linux VM + NSG + PE/customData
      cloud-init.yaml                    # Wave 2: offline python3/openssl bootstrap
      mock_responder.py                  # Wave 2: stdlib Python 3 + mTLS mock/clock
  scripts/
    runner/
      AvdBenchmarkRunner.psm1            # Wave 1: shared JSON, canonical digest, pricing, redaction
      New-AvdBenchmarkBatch.ps1          # Wave 1
      Approve-AvdBenchmarkBatch.ps1      # Wave 1
      Test-AvdDetachedGate.ps1           # Wave 1: P1-P10 ($0)
      Start-AvdDetachedRun.ps1           # Wave 1: pre-arms Layer 3 + Layer 4 before ACI / Step A
      Invoke-AvdBenchmarkBatch.ps1       # Wave 1: dual-mode core engine + FederalAVD chain
      Complete-AvdDetachedRun.ps1        # Wave 1: manifest outcome check + closeout
      Clear-AvdDetachedHold.ps1          # Wave 1: canary / probe-specific hold clearance
      GuardBackendAdapter.psm1           # Wave 1b: avdbm | avdlz run-store and reaper adapter
      New-AvdSandboxQueueBatch.ps1       # Wave 1b: sequential sandbox-run/v1 planner
      Approve-AvdSandboxQueueBatch.ps1   # Wave 1b: single-use go batch approval
      Invoke-AvdSandboxQueueBatch.ps1    # Wave 1b: sequential runner, -Resume, closeout emitter
      entrypoint.sh                      # Wave 1: hardened git + runtime SHA + non-mutating probes
      automation/
        Invoke-AvdBenchmarkDeadline.ps1  # Wave 1: Layer 3 preserve-and-alert reaper
        Invoke-AvdBenchmarkGuardStop.ps1 # Wave 1: Layer 4 stop-only guard
  packaging/
    federalavd/                          # Wave 2: automated VM App + MI mTLS enrollment
  tests/
    AvdBenchmarkRunner.Tests.ps1         # Wave 1 offline Pester suite
    AvdSandboxQueueBatch.Tests.ps1       # Wave 1b offline Pester suite (DAG, caps, resume, adapter)
    SidecarAndDriver.Tests.ps1           # Wave 2 offline Pester + Python unittest suite
```

### Delivery Sequence

1. **Wave 1 (`$0` offline build):** Schemas, `AvdBenchmarkRunner.psm1`, dual-mode batch scripts, hardened `entrypoint.sh`, `infra/guard/` Bicep (with Policy `Deny` for single-sub), Layer 3/4 runbooks, `Invoke-FederalAvdDeploy.ps1` chaining wrapper, `reusable-hygiene.yml` wiring, and offline Pester tests.
2. **Wave 1b (`$0` offline build, accepted [Decision 0083](knowledge/decisions/0083-sequential-sandbox-queue-batch-runner.md)):** Canonical `sandbox-run/v1`, `sandbox-queue-batch/v1`, and `closeout-manifest/v1` Draft 2020-12 schemas, `GuardBackendAdapter.psm1` (`avdbm | avdlz`), `New-`/`Approve-`/`Invoke-AvdSandboxQueueBatch.ps1`, topological DAG planner, `batchClaim`/checkpointed `-Resume`, and `AvdSandboxQueueBatch.Tests.ps1`.
3. **Wave 1 (live acceptance, approval-gated with `go batch`):** Execute G1–G3 plus combined fault-injection probes (§8.2).
4. **Wave 2 (`$0` offline build):** `infra/driver-vm/` bootstrap harness, `infra/sidecar-vm/` Bicep + `customData` + `mock_responder.py` unit tests, mTLS CA/enrollment scripts, automated-pool VM App packager, and allowlisted in-batch redactor wired to `euc-benchmark-run/v2` (and `C25 v2` gated on `avd-assess` `PINS.json`).
5. **Wave 2 (Phase 3 pre-flight, approval-gated with `go batch`):** Execute the 8-item pre-flight gate from [avd-benchmark-v2-spec.md](avd-benchmark-v2-spec.md) §8 over `Azure/FederalAVD` `ExternalAttach`.

---

## 8. Verification and Live Acceptance Plan

### 8.1 Offline Verification (`$0`, Required Before Any Live Run)

- Draft 2020-12 schema validation across `benchmark-batch/v1`, `approval.schema.json`, and pinned `federalavd-handoff/v1` (positive + negative vectors, Unicode/duplicate/reserved keys, canonical digest cross-language Node/PowerShell golden vectors, `additionalProperties: false`).
- `avd-ops` SHA-pinned `reusable-hygiene.yml` (`Check-PsHelpParity.ps1` + encoding/hygiene) and `bicep build` across all `infra/**` templates.
- `bash -n` / `shellcheck` on `scripts/runner/entrypoint.sh`; Python `unittest` for `mock_responder.py` (mTLS handshake, wrong/missing cert rejected, role EKU mismatch rejected, clock JSON response, zero external imports).
- Pester matrix covering: `P1–P10` fail-closed paths (incl. `P2` cancelled/failed checks, `P6` `records/attended/` separation, `G2` probe-specific pass criteria, `P8` single-sub Policy `Deny` requirement), `sutEstimateDigest` vs. `batchEstimateDigest` separation, single-use `approval.json` replay rejection, `T_kill < D_fire < T_stop < H_planned_ceiling` hour-unit cascade, `409` retries in Layer 4, Layer 3 preserve-and-alert when export fails, reverse teardown order (keep-copy verified **before** LA/SUT deletion; mandatory `-TenantId`/`-ApprovedSubscriptions` on Step D.5), allowlisted redactor canary secrets across encodings/nested archives/KQL/ACI stdout fallback, and scanner-crash fail-closed block.
- Wave 1b sequential queue-batch Pester matrix (`AvdSandboxQueueBatch.Tests.ps1`): `sandbox-run/v1`, `sandbox-queue-batch/v1`, and `closeout-manifest/v1` Draft 2020-12 validation (`additionalProperties: false`, path-safe IDs, `batchId` uniqueness), canonical `totalCeilingUsd` binding + PowerShell single-quote safety, fail-closed `sequentialMode` default (`"interactive"`), separate `-IncludeInteractive`/`-IncludeSoak` and CI refusal of overrides/`manual`-priced/`local` manifests, required explicit `-GuardBackend avdbm|avdlz` with zero silent downgrade and `avdlz` parity blocks, `approval.json` (`manifestSchema`) -> `batchClaim` transition + `-Resume` integrity and reaper mutex checks, `RunCap` (on `approvedCeilingUsd`), `T+3d`-aware `monthlyRemainingUsd`, `maxSessionHours`/`maxGroups`, cycle abort (never in `excludedGroups[]`), group-first lattice + dependency-aware `-CheapestFirst`, `owner/repo#N` allowlist, `exit 0` continue / clean `exit 3` transitive `dependsOnGroups[]` + unlinked shared-key skip / clean pre-claim `exit 4` / dirty `exit 2` (incl. auth refresh and disarm failures), invoke-time flag/`runnerCommit` mismatch refusal, bounded ARG retry + ARM fallback + dual-backend open-run checks, and `closeout-manifest/v1` item bijection + `halted-dirty` move block + `§5.3` `resultLine` redaction/escaping.

### 8.2 Wave 1 Live Acceptance Probes (Requires Explicit `go batch`)

1. **Normal detached probe (G1):** Verifies image pull within `S = 15 min`, 5-min scrubbed heartbeat uploads, all negative probes denied (`approvals/` write, `records/attended/` access, `blobs/delete`, non-mutating self/alternate-principal RBAC checks), `runner-<group>.manifest.json` `outcome == 'passed'` + SHA-256 read-back match, clean resource-inventory close, and zero leftover resources.
2. **Hang & Layer 4 guard-stop probe (G2, probe-specific pass manifest):** Simulates hung runner (`SIGSTOP`), verifies Layer 2 `T_kill` -> Layer 3 `D_fire` -> Layer 4 `T_stop` cascade ordering, container stop (without deletion), scrubbed log chunk verification + best-effort stdout capture, `hold-<item>.json` blocking `P7`, and `Clear-AvdDetachedHold.ps1`.
3. **Single-sub adopter probe (G3):** Runs `ExternalAttach` in a single subscription with `CanNotDelete` lock + Policy `Deny` on `rg-avdbm-guard` and RG-scoped `id-avdbm-runner`; verifies `PUT`/`PATCH`/`DELETE` denied on `rg-avdbm-guard` and zero creation outside `avd-bm-batch-*`.
4. **Combined fault-injection probes (G4–G6):**
   - **G4 (Partial Step A crash before checkpoint):** Kills chained runner mid-Step A; proves pre-armed Layer 3 discovers/deallocates/cleans created RGs.
   - **G5 (Export-down reaper test):** Blocks Storage egress during Layer 3 trigger; proves compute deallocates **and** source RG is preserved with operator alert (not silently destroyed).
   - **G6 (Alternate-principal delegation attempt):** Verifies ABAC blocks assigning an allowlisted role to a newly created secondary UAMI/VM MI.
5. **Wave 1b sequential queue smoke (G7):** Minimal 2-group sequential run proving cross-process `targetSandbox` lock, bounded Resource Graph retry + ARM fallback, Entra/soft-delete residue checks, inter-group token refresh, independent deadline arm/disarm, and dual-backend cutover check before companion callers flip from `-GuardBackend avdlz` to `-GuardBackend avdbm`.

### 8.3 Wave 2 Live Acceptance (Requires Explicit `go batch`)

1. **`infra/sidecar-vm/` & clock-calibration proof:** Confirms `customData`/PE `cloud-init` succeeds under `defaultOutboundAccess: false` (negative egress check passes), mTLS rejects unauthenticated/wrong-role certs, and SUT primary clock calibration works both when `requiresSidecar: false` and with sidecar cross-check when `true`. *(Verified live 2026-12-28, `centralus`, `avd-benchmark@3a73b4d`, `Standard_D4as_v6` + `Standard_B2s`: `publicKvBlocked`, `kvPrivateEndpointOk`, `CngMachineKey` enrollment, `sidecarHealthOk`/`sidecarClockOk`/`sidecarMockCrudOk`/`sidecarTraversal400`/`sidecarNoCertReject`/`sidecarBadCertReject`, `clockPrimaryValid`/`clockSidecarValid`, `egressIsolationVerified`.)*
2. **`infra/driver-vm/` Start -> Poll -> Collect:** Confirms `Winlogon` + LSA `bmdriver` auto-logon survives reboot, `OpenInputDesktop == "Default"` passes, console session isolation (`sessionsPerDriverVm = 1`), `%SystemDrive%\AvdBmTmp` reparse refusal, and driver saturation guard. *(Verified live 2026-12-28, `centralus`, `avd-benchmark@3a73b4d`, `Standard_D4as_v6` Win11 24H2 Pro: `driverNonAdmin`, `autoLogonDwordOk`, `noWinlogonPassword`, `bundleManifestVerified`, `interactiveConsoleOk`, `killOnJobCloseOk`, `reparseTrapRefused`, `saturationCheckOk`, `cngKeysPurged`, `driverCleanupOk`, zero-leak redaction pass.)*
3. **`automated` pool VM App + MI mTLS proof (Commercial):** Confirms MI-backed mTLS enrollment works with zero Run Command, and removing/unassigning the VM Application cleanly removes benchmark payloads.
4. **Chained `FederalAVD` `ExternalAttach` + clean teardown:** Confirms pre-armed Layer 3 -> `Invoke-FederalAvdDeploy.ps1` -> `federalavd-handoff/v1` -> guest install -> allowlisted in-batch redaction -> `redactedArtifactSha256` -> guest `-Action Uninstall` -> SUT deallocate + 15-min flush + redacted KQL SHA-256 -> `avd-bm-batch-*` delete -> Step 7.5–7.7 teardown finishes with `inventoryOutcome: "clean"` (`exitCode == 0`).

---

## 9. Open Questions and Deferred Follow-Ups

1. **`C25 v2` `profile.id` enum expansion:** Add `gpu-remoting-ux` and `knowledge-worker-multiapp` to `C25 v2` in `avd-assess` once the Phase 2 `v2` schema lands (`PINS.json`).
2. **Sovereign-cloud verification:** Execute targeted checks and record API versions/falsifiers for every `[verify in cloud]` cell in §6 before advertising `DetachedAci` support in `usgov` or air-gapped clouds.
3. **Azure Container Apps Jobs (Phase 2):** Scheduled read-only drift/health jobs on Container Apps Jobs remain deferred from v1.
4. **Non-AVD Phase 5 BYO adapters & cross-cloud expansion gates:** External/BYO runner adapters for `windows365`, `citrix-daas`, `omnissa-horizon`, `parallels-ras`, `local`, and any future exploratory AWS WorkSpaces / WorkSpaces Applications attach remain deferred to Phase 5 of [avd-benchmark-v2-spec.md](avd-benchmark-v2-spec.md) behind four hard gates:
   - *(a) Live AVD baseline & independent replication:* Completed live AVD Wave 1–2 proof runs passing `verify_math.py`, plus at least one independent-operator replication (`replicated` is reserved strictly for independent operators, never maintainer self-reruns).
   - *(b) Feasibility spike & capability contract first:* A time-boxed, zero-provisioning-code feasibility spike must produce a written platform capability and attachment contract (native client automation feasibility, guest privilege boundary, telemetry map, and blind spots) before any new platform ID ships.
   - *(c) Two-protocol sensitivity check & flip premise:* Run an injected-degradation check (latency/loss) on two protocols before cross-platform claims; sensitivity is necessary, not sufficient for cross-protocol equivalence, so cross-platform claims remain scoped end-to-end bundle estimands under recorded covariates. *Flip premise:* if the driver harness cannot reliably drive non-RDP native clients (WorkSpaces, DCV, HDX, Blast), cross-platform dual-ended claims remain deferred.
   - *(d) Wrapper & graduation thresholds:* Do not add non-Azure deployment wrappers or unattended cloud reapers inside `avd-benchmark` without a canonical upstream deployer and named maintainer, and do not rename the org or graduate to a neutral EUC/VDI umbrella until `>= 2` platforms have independently replicated data and `>= 1` non-maintainer owner (with documented Sigstore OIDC repository-subject continuity per [Decision 0056](knowledge/decisions/0056-ci-policy-reforms-and-staged-repo-consolidation.md)).
5. **`automated` pool staging format (`[verify in cloud]`):** Confirm Azure Compute Gallery VM Application vs. `sessionHostConfigurations` `customConfigurationScriptUrl` / `imageInfo` mechanics and exact install/uninstall command metadata once `avd-benchmark`'s first compiled release bundle (including `RpaWorker.exe` / `FixtureApp.exe`) is published.
