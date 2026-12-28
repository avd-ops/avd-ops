# Windows User Digital Twin Specification

Status: accepted (2026-12-22, [Decision 0060](knowledge/decisions/0060-windows-user-digital-twin-workload-track.md)).

> [!NOTE]
> Personal community research project, not for production, provided "as is" with no warranty, and not affiliated with the author's employer or Microsoft. Third-party product names appear for neutral technical identification only ([Decision 0036](knowledge/decisions/0036-relax-vendor-and-greenfield-stance-for-research.md)).

**Sequencing and governance status:** Broad Digital Twin integration ([digital-twin-spec.md](digital-twin-spec.md), [Decision 0031](knowledge/decisions/0031-digital-twin-architecture.md)) remains `status: deprecated` and parked under [Decision 0034](knowledge/decisions/0034-consolidate-control-planes-and-park-layers.md) (retained in [Decision 0053](knowledge/decisions/0053-recenter-on-measurement-benchmarking-and-governed-automation.md) §4) and requires a new MADR before unfreezing Tier A State Twin or Admin Twin integration. Under [Decision 0060](knowledge/decisions/0060-windows-user-digital-twin-workload-track.md), the **Windows User Digital Twin** runs independently as an active `avd-benchmark` v2 workload track ([Decision 0052](knowledge/decisions/0052-prioritize-avd-benchmark-and-align-with-federalavd.md), [Decision 0053](knowledge/decisions/0053-recenter-on-measurement-benchmarking-and-governed-automation.md)). All live cloud runs remain gated by mandatory spend approval (`-SandboxBatchApproval "go batch <id> $<total>"`) under [never leave the meter running](never-leave-the-meter-running.md).

Related specifications and conventions: [digital-twin-spec.md](digital-twin-spec.md), [avd-benchmark-v2-spec.md](avd-benchmark-v2-spec.md), [rpa-workload-spec.md](rpa-workload-spec.md), [cua-executor-spec.md](cua-executor-spec.md), [formal-validation-math-spec.md](formal-validation-math-spec.md), [Decision 0059](knowledge/decisions/0059-formal-validation-mathematics-and-reproducibility.md), [T7 (proposed)](thesis/T7-empirical-performance-and-rightsizing.md), [build-or-adopt.md](build-or-adopt.md), [family-roles.md](family-roles.md), and [never-leave-the-meter-running.md](never-leave-the-meter-running.md).

---

## 1. Purpose, Scope, and Repo Boundaries

This specification defines the **Windows User Digital Twin** architecture as a **Tier B Ephemeral Execution Twin** workload component owned by `avd-benchmark` (never by `avd-current-state`, `avd-landing-zone`, or `avd-assess`). Dependencies follow [family-roles.md](family-roles.md) strictly downward:

- **`avd-benchmark`:** Owns standalone execution-twin packaging, offline configuration schemas, guest supervisor wrappers, persona timelines, and `C25` (`avd-benchmark-result/v2`) redaction and emission.
- **`avd-assess`:** Owns versioned benchmark profiles, experience gates, public `C25` corpus records, and pinned upstream references (no execution tools).
- **`avd-current-state`:** Remains strictly read-only passive telemetry; never launches synthetic users or twin agents.
- **`avd-landing-zone` / `Azure/FederalAVD`:** Provision ephemeral or non-production lab host pools via contract handoffs (`federalavd-handoff/v1` / `SandboxBatch`) with zero runtime dependency on user-twin tooling.

### Core Architectural Rule

**No single monolith, and never LLM-per-step for multi-session load.** Driving 10–50 concurrent Windows sessions with vision- or LLM-in-the-loop tool calls fails on token cost, introduces stochastic model latency that pollutes `User Input Delay per Session`, and violates egress boundaries in air-gapped clouds (`ussec`, `usnat`). Load generation stays deterministic and offline; optional AI-assisted execution is isolated strictly to recovery or single-session qualitative smoke tests.

### Alignment with Existing Specifications

- **[rpa-workload-spec.md](rpa-workload-spec.md):** Keeps the minimal `FlaUI` `net48` Win32/WPF fixture worker as the lightweight deterministic micro-UI timing baseline.
- **[avd-benchmark-v2-spec.md](avd-benchmark-v2-spec.md):** Provides dual-ended glass/guest/control-plane correlation, the VNet-local mock sidecar VM, `euc-benchmark-run/v2`, and four-cloud `Azure/FederalAVD` `ExternalAttach` (`commercial`, `usgov`, `ussec`, `usnat`).
- **[cua-executor-spec.md](cua-executor-spec.md):** Governs `avd-swarm` `external-executor` isolation and defines the parked `microsoft/UFO` (`UFO²`) wrapper hardening caveats reused by Track 3 below.

---

## 2. Three-Slot Role Split, Bookends, and Build-or-Adopt Matrix

Per [build-or-adopt.md](build-or-adopt.md), every candidate license below was checked directly in the repository's license file rather than relying on README badges or package listings. Adopted releases must be pinned by commit or release tag and verified by SHA-256 before lab staging. No single open-source repository covers all VDI/AVD synthetic-user roles, so the twin uses **three distinct runtime slots plus two bookends**:

### Runtime Slots

| Slot | Role | Selected / Candidate Tool | License (file-verified) | Key Fit & Boundary |
|---|---|---|---|---|
| **Slot 1 (Primary)** | Multi-session load & FSLogix soak twin | [`cmu-sei/GHOSTS`](https://github.com/cmu-sei/GHOSTS) (`Ghosts.Client.Universal`, pinned at `5f630d87` / `v9.9.2`) | MIT (`LICENSE.md`) | Standalone offline mode only (zero PostgreSQL, Docker, or API server). Ships 38+ handlers (`Word`, `Excel`, `PowerPoint`, `BrowserEdge`, `PowerShell`, `Clicks`, `Print`, `Wmi`, etc.) and explicit Windows `SessionId` isolation. **Skip `Ghosts.Client.Lite`**: its README documents that it avoids launching real browsers or Office applications and generates only lightweight HTTP/file noise, which does not exercise desktop responsiveness or FSLogix profile storage realistically. |
| **Slot 2 (Optional Track 2)** | Record-once deterministic LOB workflow replay | [`mediar-ai/terminator`](https://github.com/mediar-ai/terminator) vs. [`OpenAdaptAI/OpenAdapt`](https://github.com/OpenAdaptAI/OpenAdapt) vs. minimal [`FlaUI/FlaUI`](https://github.com/FlaUI/FlaUI) worker | MIT (`LICENSE` / `LICENSE.txt`) | **\$0 repeat runs** (AI invoked only on recovery, never per step during replay). `terminator` (Rust/TS/MCP) records human workflows into deterministic YAML via `terminator-workflow-recorder` and replays at CPU speed. `OpenAdapt` (Python) adds effect verification and signed proof receipts with a heavier Python guest footprint. `FlaUI` (pure `.NET` UIA3, already adopted in [rpa-workload-spec.md](rpa-workload-spec.md)) is the minimal air-gap-safe fallback with zero AI or cloud dependencies. |
| **Slot 3 (Optional Track 3)** | Single-session "Canary User" UX smoke test | [`microsoft/UFO`](https://github.com/microsoft/UFO) (`UFO²`, `v3.0.10`) | MIT (`LICENSE`) | Qualitative post-image, WDOT, or Intune regression check on **1 single interactive session only** (catching unexpected SSO prompts, broken sync dialogs, or blocked UI flows that PerfMon counters miss). Never used for multi-session density load. Must apply [cua-executor-spec.md](cua-executor-spec.md) §5 wrapper controls: strip `CommandLineExecutor`, disable the default public `gradio.live` OmniParser endpoint, prohibit raw screenshots leaving the lab, and keep `UFO³` Galaxy out of scope. |

### Bookends

| Bookend | Purpose | Candidate / Reference | License (file-verified) | Placement & Constraint |
|---|---|---|---|---|
| **Input (Calibration)** | Behavioral persona mix calibration (active/idle ratios, app-focus mixes for `light`/`medium`/`heavy`/`power`) | Inspired by [`ActivityWatch/activitywatch`](https://github.com/ActivityWatch/activitywatch) (and [`NVIDIA-NeMo/UserSim`](https://github.com/NVIDIA-NeMo/UserSim) for persona synthesis prior art) | MPL-2.0 (`LICENSE.txt`) / Apache-2.0 (`LICENSE`) | Reference model only for calibrating redacted workload curves. Never bundled as a standing production agent. |
| **Transport (`host-logon-storm`)** | Brokered AVD session launch across Entra ID and gateway (not raw port-3389 RDP) | Native Microsoft Remote Desktop client (`msrdc`) + [`Devolutions/MsRdpEx`](https://github.com/Devolutions/MsRdpEx), or Playwright driving the AVD Web Client ([`Devolutions/IronRDP`](https://github.com/Devolutions/IronRDP) noted as headless RDP protocol prior art) | MIT (`LICENSE` / `LICENSE-MIT`) | Runs **exclusively on the isolated driver VM** (`avd-benchmark-v2-spec.md` §3), never installed on SUT session hosts. |

### Explicitly Excluded / Prior-Art Only

| Candidate | License / Platform Status | Reason Excluded from Runtime |
|---|---|---|
| [`screenpipe/screenpipe`](https://github.com/screenpipe/screenpipe) | **Commercial** (`LICENSE.md`) | License trap: older releases were MIT, but current source uses the Screenpipe Commercial License, which prohibits business, production, shared/unattended machine, and embedded use without a paid Enterprise agreement. Prior art only. |
| [`microsoft/AutoGenesis`](https://github.com/microsoft/AutoGenesis) | MIT (`LICENSE`) | Reports usage telemetry to Microsoft Application Insights **by default** per its README. Unsuitable for strict-egress and air-gapped labs without auditing and stripping telemetry. |
| [`CursorTouch/Windows-MCP`](https://github.com/CursorTouch/Windows-MCP) | MIT (`LICENSE.md`) | Community MCP bridge (**not** a Microsoft project). Suited to ad-hoc interactive external-agent control; weak for multi-session load or deterministic replay. |
| [`trycua/cua`](https://github.com/trycua/cua) | **No single root `LICENSE`** | Subpackage license files only; license terms must be verified individually for each subpackage before any reuse or redistribution. |
| **Native Windows ODR (`odr.exe` / MCP on Windows)** | Windows 11 prerelease OS component | Requires Windows 11 build **`26220.7262+`** and MSIX package identity ([Microsoft Learn test prerequisites](https://learn.microsoft.com/windows/ai/mcp/servers/test-mcp-server)). Track as a future governance/containment control in `avd-assess` and `avd-security` only—not a GA multi-session simulator. |
| [`ubeeri/Invoke-UserSimulator`](https://github.com/ubeeri/Invoke-UserSimulator) & [`michaelb/simple-user-simulation`](https://github.com/michaelb/simple-user-simulation) | Unverified | Reference/prior art only for zero-binary PowerShell fallback patterns. |

---

## 3. Standalone `Ghosts.Client.Universal` Integration Contract

Source verification against [`cmu-sei/GHOSTS`](https://github.com/cmu-sei/GHOSTS) at commit `5f630d87` (`v9.9.2`) confirms that `Ghosts.Client.Universal` executes **100% standalone and offline** from a local `timeline.json` with zero PostgreSQL, Docker, or API server dependencies.

### 3.1 Required Offline `config/application.json`

Every server hook in `Program.cs` and `Comms/Updates.cs` short-circuits when disabled in `config/application.json`. All twin launches must ship and hash-verify this baseline offline configuration:

```json
{
  "Sockets": { "IsEnabled": false },
  "Id": { "IsEnabled": false },
  "ClientUpdates": { "IsEnabled": false },
  "ClientResults": { "IsEnabled": false },
  "Survey": { "IsEnabled": false },
  "HealthIsEnabled": false,
  "HandlersIsEnabled": true,
  "Listener": { "Port": -1 },
  "Timeline": { "Location": "config/timeline.json" }
}
```

**No permanent persistence:** `StartupTasks.SetStartup()` is a no-op (`// ignored`) in `v9.9.2`, so launching the client creates no Run-key or Startup-folder persistence.

### 3.2 Execution Modes

1. **Long-lived local timeline mode (`multisession-density` and FSLogix soak):**
   - `TimelineManager/Orchestrator.cs` reads the configured local `timeline.json` and drives handlers across the configured measurement window.
   - Watches `config/stop.txt` for clean, graceful shutdown without hard-killing active document saves before final FSLogix flushing.
2. **One-shot CLI mode (step-timed `Invoke-AvdBenchmark.ps1` orchestration):**
   - `Infrastructure/CommandLineFlagManager.cs` executes a single handler action without starting the long-lived agent:
     ```powershell
     ghosts.exe --handle word --command random --json
     ghosts.exe --handle browseredge --command browse --arg "https://mock.internal.example.com" --json
     ```
   - Ignores configured working hours, writes machine-readable JSON to `stdout` (logs to `stderr`), exits `0`/`1`, and is excluded from single-instance cleanup in `ProcessManager`.

### 3.3 Multi-Session Isolation

In `Infrastructure/ProcessManager.cs`, `GetProcessesInSession()` filters enumerated processes by `Process.GetCurrentProcess().SessionId` on Windows. Running one twin instance per user session on a multi-session host will not terminate another user's Office or browser processes during cleanup.

### 3.4 Lab-Confined Outputs and Fail-Closed `C25` Gate

- All raw `ghosts.exe` logs, handler `stdout`/`stderr`, generated scratch documents, and timeline telemetry **stay strictly inside the Tier B lab** and are purged before compute teardown.
- Only redacted, banded `C25` (`avd-benchmark-result/v2`) aggregates leave the lab after passing **`Test-AvdBenchmarkResult`** (fail-closed schema validation and leak scanner) inside the batch boundary.
- Under [Decision 0059](knowledge/decisions/0059-formal-validation-mathematics-and-reproducibility.md) (`avd-assess/tools/verify_math.py`), exported runs must record `experiment.batchId`, `experiment.lifecycleAttestation`, `telemetryIntegrity`, and right-censoring metadata (`censoredLowerBound` / `stepTimeoutSec`) for watchdog-terminated steps rather than silently dropping timeouts from `P95` distributions.

---

## 4. Five Verified Engineering and Licensing Gotchas

Every implementation PR targeting Slot 1 must satisfy all five mitigations below before entering a metered lab run:

### 1. Non-OSS DLL Boundary (`Redemption` and `AutoItX`)

`Ghosts.Client.Universal.csproj` references `lib\Redemption.dll` / `Redemption64.dll` (Outlook Redemption — commercial/proprietary) and `AutoItX` (freeware, not OSI open source).

- **Rule:** Never vendor, commit, or redistribute `Redemption*.dll` or `AutoItX` binaries in `avd-ops`, `avd-benchmark`, or public offline bundles.
- **Required mitigation:** Default to a **trimmed MIT-only self-contained `win-x64` build profile** that compiles out Outlook Redemption and AutoItX handlers (preserving `Word`, `Excel`, `PowerPoint`, `BrowserEdge`, `PowerShell`, `Clicks`, and `Print`). Operators who hold valid Outlook Redemption licensing and explicitly need `Outlook`/`Outlookv2` simulation may stage SHA-256-pinned upstream DLLs independently as an external lab override.

### 2. `.NET 11` Runtime Target (`net11.0-windows`)

Standard Windows 11 AVD marketplace and `FederalAVD` golden images rarely have `.NET 11` preinstalled.

- **Required mitigation:** Ship a **self-contained `win-x64` publish profile** (`dotnet publish -r win-x64 --self-contained true`) pinned in `manifest.sha256.json` so clean and air-gapped (`ussec`/`usnat`) guest VMs require zero runtime downloads or permanent framework installs.

### 3. Air-Gapped WebDriver Staging (`Selenium.WebDriver` 4.49)

Only `geckodriver` is auto-packed in `Ghosts.Client.Universal.csproj`. Without internet egress, Selenium Manager attempts to fetch `msedgedriver.exe` or `chromedriver.exe` externally and fails or hangs.

- **Required mitigation:** For `ussec`, `usnat`, and `defaultOutboundAccess: false` labs, pre-stage version-matched `msedgedriver.exe` (and/or `chromedriver.exe`) alongside the client inside the `packaging/federalavd/` offline bundle (`manifest.sha256.json`). Configure local WebDriver paths explicitly so Selenium Manager makes zero outbound requests, direct browser handlers solely to VNet-local mock sidecar URLs (`avd-benchmark-v2-spec.md` §3), and keep browser handlers behind the browser Job Object pre-flight gate (`rpa-workload-spec.md` §3.3).

### 4. Guest ACL Delta (`Install-AvdBenchmarkGuest.ps1`)

`avd-benchmark/packaging/federalavd/Install-AvdBenchmarkGuest.ps1` currently applies a non-inherited ACL granting `FullControl` solely to `BUILTIN\Administrators` and `NT AUTHORITY\SYSTEM` on `%ProgramFiles%\AvdBenchmark`, which blocks standard (non-admin) AVD session users from launching the twin binary.

- **Required least-privilege delta:**
  - **Binary directory (`%ProgramFiles%\AvdBenchmark`):** Keep `FullControl` write lock strictly on `BUILTIN\Administrators` and `NT AUTHORITY\SYSTEM`. Grant read-only **`ReadAndExecute`** (never `Write` or `Modify`) to `BUILTIN\Users` by default (compatible across all five `FederalAVD` identity models), with an optional `-SessionUserGroup` parameter for stricter lab scoping so sessions can execute verified binaries without tampering with them.
  - **Secrets directory (`%ProgramData%\AvdBenchmark\Secrets`):** Unchanged — strictly `SYSTEM` and `Administrators` only; zero access for standard session users.
  - **Mutable per-user state (split by role):** Never write timelines, logs, or scratch files under `%ProgramFiles%`. Store harness configs, logs, and `stop.txt` in per-SID subfolders of **`%SystemDrive%\AvdBmTmp`** (outside FSLogix VHDX containers). Write simulated user docs and caches under **`%LOCALAPPDATA%\AvdBenchmarkTwin`** **only** when FSLogix profile soak is explicitly enabled, and purge them cleanly on `-Action Uninstall`.
  - **Reparse safety and uninstall parity:** Preserve `Test-ReparsePoint` validation on install, verify, and uninstall. Extend `-Action Uninstall` to stop lingering twin processes, remove per-user twin directories, and delete `%ProgramFiles%\AvdBenchmark` and `%SystemDrive%\AvdBmTmp` cleanly so zero golden-image footprint remains.

### 5. Unattended Fatal-Error Hang (`Console.ReadLine()` in `Program.cs`)

On fatal startup or configuration errors, `Program.cs` blocks waiting for `Console.ReadLine()`, which would stall an unattended metered sandbox batch until the crash TTL sweeper fires.

- **Required mitigation:** Always launch `ghosts.exe` under an **out-of-job supervisor wrapper** that:
  1. Closes or redirects `stdin` (so `Console.ReadLine()` hits EOF immediately rather than waiting indefinitely).
  2. Enforces explicit per-step and total wall-clock timeouts.
  3. Places the `ghosts.exe` process tree in a `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE` Windows Job Object so timeout expiration terminates child Office/browser workers cleanly without leaving orphaned processes.
  4. Maps watchdog-enforced step timeouts (`AvdUserTwin.psm1`) to `C25` `v2` right-censoring and integrity fields (`censoredLowerBound`, `stepTimeoutSec`, `telemetryIntegrity` per [Decision 0059](knowledge/decisions/0059-formal-validation-mathematics-and-reproducibility.md) / [formal-validation-math-spec.md](formal-validation-math-spec.md)) so timed-out steps remain explicitly accounted for in `P95` statistics and offline verification (`avd-assess/tools/verify_math.py`).
  5. Prefers timeout-wrapped one-shot `--handle` invocations whenever `Invoke-AvdBenchmark.ps1` orchestrates bounded step timings.

---

## 5. Persona Profiles and `C25` Mapping (`requires-ephemeral-twin`)

Every metric generated by a User Digital Twin run is tagged **`requires-ephemeral-twin`** (aligning with [digital-twin-spec.md](digital-twin-spec.md) §4): static Tier A simulation cannot validate live Windows input queues, Office COM overhead, Defender minifilter interaction, or FSLogix VHDX I/O.

| Persona (`profile.workloadClass`) | Representative MIT-Only Handler Mix* | Cadence & Jitter Bounds | Working Hours Policy | FSLogix / Disk I/O Profile | Primary `C25` Metrics Captured |
|---|---|---|---|---|---|
| **`light`** | `BrowserEdge` (60%, VNet mock sidecar), `Word` (20%), `Clicks` (15%), `PowerShell` (5% idle/dir checks) | 45–120 s step interval; ±25% uniform jitter; frequent idle pauses | Timeline mode: `08:00–17:00` local window; `--handle` mode ignores working hours for bounded runs | Low: small document saves, modest cached reads under profile/temp | `sessionsPerVcpuTested`, `inputDelayMs`, `cpuPct`, `pqlPerCore`, `availableMemoryMiB`, `memoryPerSessionMiB`, `timeToConnectMs`, `profileLoadMs` |
| **`medium`** | `BrowserEdge` (45%), `Word` (25%), `Excel` (20%), `PowerPoint` (5%), `Print` (5% to virtual/null queue) | 20–60 s step interval; ±25% jitter; 2–3 concurrent open apps | Same as `light` | Moderate: mixed read/write VHDX growth, periodic Office AutoRecover/temp writes | Above + `vhdxAttachMs`, `readIops`, `writeIops`, `readLatencyMs`, `writeLatencyMs` |
| **`heavy`** | `BrowserEdge` (35%), `Excel` (30%, larger sheets/recalc), `Word` (15%), `PowerPoint` (10%), `PowerShell` (5%), `Print` (5%) | 10–30 s step interval; ±20% jitter; sustained multi-window switching | Same as `light` | High: frequent file save/open bursts and multi-tab browser cache churn | Above + `appLaunchMs`, `windowReadyMs`, `actionLatencyMs`, `saveCloseMs`, `stepSuccessRatePct`, `stepTimeoutRatePct` (one-shot mode) |
| **`power`** | `PowerShell` (25%, local builds/file ops), `Excel` (25%), `BrowserEdge` (25%), `Word` (10%), `PowerPoint` (10%), `Clicks`/`Print` (5%) | 5–15 s step interval; ±15% jitter; sustained CPU/RAM/I/O contention | Same as `light` | Very high: bursty temp-file churn, larger profile I/O, peak RAM pressure | All `multisession-density`, `storage-fslogix-io`, and one-shot step latency metrics above |

*\*`Outlook`/`Outlookv2` handlers are **excluded from the default MIT-only persona profiles** because they rely on proprietary Outlook Redemption (`lib\Redemption*.dll`). Operators may enable them only as a separate, operator-licensed, SHA-256-pinned override.*

**Reference-workload framing (external validity boundary):** Consistent with [T7 (proposed)](thesis/T7-empirical-performance-and-rightsizing.md) §2.1, the `light`, `medium`, `heavy`, and `power` profiles above are **standardized, open, reproducible reference workloads** (fixed stress curves for apples-to-apples comparisons across SKUs, WDOT, and security stacks). They are **not** empirically calibrated models of real enterprise user behavior; behavioral telemetry calibration (e.g., `ActivityWatch`-inspired studies) remains deferred future work.

### `C25` Schema Compatibility Note

`avd-assess/contracts/schemas/benchmark-result.schema.json` (`avd-benchmark-result/v2`, shipped in `avd-assess` `v5.0.0`+) enforces `additionalProperties: false` with closed enums. User Digital Twin runs emit into the existing **`multisession-density`** and **`host-logon-storm`** profiles (matching `euc-score-byo` for side-by-side Benchmark Explorer comparisons), distinguished by the additive category-based **`extensions.generator.kind: "user-twin"`** token (merged in `avd-assess` PR #164) plus **`profile.manifestCommit`**. All `source: estate` records remain restricted to the canonical 7 quasi-identifiers (`vmSku`, `osImage`, `profileStorageSku`, `profileAuth`, `networkEgress`, `sampleHostsBand >= "3-9"`, `sampleSessionsBand >= "10-25"`) per [Decision 0035](knowledge/decisions/0035-unretire-avd-benchmark-and-formalize-research-boundaries.md) §2.

---

## 6. Security, Privacy, and Red-Team Invariants

| Threat / Failure Mode | Required Mitigation |
|---|---|
| **Twin footprint on production hosts or golden images** | Run strictly inside ephemeral `avd-bm-batch-*` RGs or approved non-production `Azure/FederalAVD` lab pools (`ExternalAttach`; policy-compliant VM Applications only on Automated host pools). Execute `-Action Uninstall` and verify empty install/scratch roots before teardown. |
| **Unexpected outbound egress in `ussec` / `usnat` or private VNets** | Enforce offline `config/application.json` (all server/telemetry hooks `false`, `Listener.Port: -1`), pre-staged `msedgedriver.exe`/`chromedriver.exe`, VNet-local mock sidecar URLs only, and a pre-run negative check confirming `defaultOutboundAccess: false`. |
| **Tenant, sovereign endpoint, or PII leak in exported artifacts** | Run `Test-AvdBenchmarkResult` fail-closed inside the Tier B batch before export. Reject GUIDs, UPNs/emails, IPv4/IPv6 addresses, UNC paths, raw screenshots, window titles, and both commercial and sovereign storage/Key Vault suffixes (`.core.usgovcloudapi.net`, `.core.microsoft.scloud`, `.core.eaglex.ic.gov`, `.vault.usgovcloudapi.net`, `.vault.microsoft.scloud`, `.vault.eaglex.ic.gov`). |
| **Non-OSS DLL or tampered binary supply-chain risk** | Zero vendored `Redemption*.dll` or `AutoItX`; default trimmed MIT-only build; SHA-256 `manifest.sha256.json` open-then-hash-then-run verification; reparse-point rejection; batch-scoped WDAC allow rules removed at teardown. |
| **Unattended hang causing runaway cloud billing** | Wrap `ghosts.exe` with closed `stdin`, step/run timeouts, and `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`. Gate every live run with exact `-SandboxBatchApproval "go batch <id> $<total>"`, hash-bound `approval.json`, and an out-of-RG crash TTL sweeper ([never-leave-the-meter-running.md](never-leave-the-meter-running.md)). |
| **Canary-user (`UFO²`) privilege or screenshot exposure** | Single interactive session only; strip `CommandLineExecutor`; replace public `gradio.live` OmniParser endpoint; block raw screenshots and UIA text from leaving the lab; enforce out-of-band kill switch (`halt-actions`/`halt-agents`/`halt-all`). |

---

## 7. Phased Rollout Plan

1. **Phase 1 — Complete (`$0` Azure spend): Offline schemas, MADR & contract tests:**
   - Published `avd-ops` [Decision 0060](knowledge/decisions/0060-windows-user-digital-twin-workload-track.md) (PR #355), activating the User Digital Twin workload track under `avd-benchmark` v2 (keeping Decision 0031 `deprecated`).
   - Merged pinned upstream references and `extensions.generator.kind: "user-twin"` into `avd-assess` (PR #164, shipped in `v5.0.0`+).
   - Landed offline `config/application.json` schema/template, `light`/`medium`/`heavy`/`power` `timeline.json` definitions, MIT-only manifest checks (zero `Redemption*.dll`/`AutoItX`), `Install-AvdBenchmarkGuest.ps1` `ReadAndExecute` ACL / role-split scratch cleanup delta, and `AvdUserTwin.psm1` `Console.ReadLine()` timeout/Job Object supervisor wrapper + Pester/Node contract tests in `avd-benchmark` (PR #46).
2. **Phase 2a — Complete on Commercial (`2026-12-28`; `usgov` / `ussec` / `usnat` remain `[verify in cloud]`): Core MIT-only single-host Tier B spike (`go batch <id> $<total>`, zero browser):**
   - **Execution sequencing:** Per [T7 (proposed)](thesis/T7-empirical-performance-and-rightsizing.md) and the `2026-12-24` portfolio consolidation ([docs/thesis/README.md](thesis/README.md#portfolio-consolidation-and-6-month-execution-plan-2026-12-24)), live `C25` runs piggyback onto `Azure/FederalAVD` lab pools via `ExternalAttach` only **after** `T1` clears its 3-run `Invoke-FederalAvdDeploy.ps1` gate, with written-estimate owner approval (`go batch <id> $<total>`).
   - **Commercial proof (`b20261228-0905`):** Passed on a fresh `Azure/FederalAVD@83fd7b29e253` PoC Windows 11 multi-session host (`ExternalAttach`, `1x Standard_D2as_v6`, `centralus`, `law-avd-usc` inline `dailyQuotaGb=0.5`, `0` resources with `categoryGroup=allLogs`) running `avd-benchmark@898207ba5504` (PR `#82`) and the trimmed MIT-only self-contained `.NET 11` `win-x64` `cmu-sei/GHOSTS@5f630d870c17` (`v9.9.2`) prerelease bundle `user-twin-2a-20261227` (`SHA-256: ac64c805788f708e8b10bfbc54b1cac44cf43d0330720842c2f1769aa9a82eac`).
   - **Guest & telemetry assertions:** All 11 guest assertions passed (`mitOnlyManifestValid`, `cleanGuestNoNet11`, `usersReadExecOnly`, `secretsAdminOnly`, `sessionAIsolatedOk`, `sessionBIsolatedOk`, `stopTxtGracefulOk`, `watchdogTimedOut`, `watchdogStdinClosed`, `watchdogJobKilled`, `uninstallClean`). Three-state Log Analytics completeness passed (`dailyCapTruncated: "false"`, `capEvents=0`, `heartbeatCount=7`, `perfCount=1732`, `wvdHealthCount=32`, `allLogsUsed: false`).
   - **`C25` `v2` evidence & clean teardown:** Redacted pilot record `bm-20261228-multisession-density-d2asv6` (`profile: multisession-density/light`, `extensions.generator: { kind: "user-twin", version: "9.9.2", persona: "light" }`, `actionLatencyMs` `n=6` `exact-hf7` `p50=3409.0 ms`, `p95=3655.7 ms`, `censoredCount=0`, `stepSuccessRatePct=100.0`, `stepTimeoutRatePct=0.0`, `experienceGate: "insufficient"` under headless Session 0) passed `Test-AvdBenchmarkResult`, `verify_math.py`, and fail-closed leak scanning (`avd-assess` PR `#216`). Primary `Invoke-FederalAvdDeploy.ps1 -Teardown -Execute -DiscardLastCopy` exited `0` with zero fallback, zero leftover resources, and Key Vault purged (`0.5 h` elapsed vs. `1.0 h` planned).
   - **Live headless findings carried into Phase 2b:** Non-browser Office COM (`Word`) hangs in headless Session 0 and `PowerShell --command random` faults in `Ghosts.Client.Universal` `v9.9.2`, so headless validation uses MIT-only `LightWord`/`LightExcel`/`LightPowerPoint` + explicit `PowerShell` commands; `Timeline` returns exit code `-1` on `config/stop.txt` graceful exit and requires process-aware polling; and Session 0 `User Input Delay per Session` PerfMon counters produce empty samples (`experienceGate: "insufficient"`), leaving interactive desktop multi-session `inputDelayMs` validation and pre-staged `msedgedriver.exe` + `BrowserEdge` to Phase 2b.
3. **Phase 2b — Air-gapped browser pre-flight (`go batch <id> $<total>`):**
   - Add version-matched, pre-staged `msedgedriver.exe` and `BrowserEdge` targeting the VNet-local mock sidecar (satisfying [avd-benchmark-v2-spec.md](avd-benchmark-v2-spec.md) §1.3 and [rpa-workload-spec.md](rpa-workload-spec.md) §3.3 Job Object egress gates).
4. **Phase 3 — `FederalAVD` offline bundle integration & optional Track 2/3 spikes:**
   - Integrate the trimmed MIT-only twin binary and version-matched `msedgedriver.exe` into `packaging/federalavd/New-AvdBenchmarkOfflineBundle.ps1` for air-gapped `ussec`/`usnat` labs.
   - Lead **Track 2** (record-once deterministic LOB replay) with [`mediar-ai/terminator`](https://github.com/mediar-ai/terminator), keeping [`FlaUI/FlaUI`](https://github.com/FlaUI/FlaUI) `net48` as the minimal air-gap fallback.
   - Keep [`OpenAdaptAI/OpenAdapt`](https://github.com/OpenAdaptAI/OpenAdapt) and **Track 3** ([`microsoft/UFO`](https://github.com/microsoft/UFO) `UFO²` single-session canary UX smoke test) as opt-in spikes after Slot 1 and `FederalAVD` offline bundle integration land.

---

## 8. `avd-assess` Reference Pins (Pinned via `avd-assess` PR #164)

The following eight reference records are merged into `avd-assess` (PR #164, shipped in `v5.0.0`+), matching its YAML schema (`id`, `title`, `url`, `pin`, `read`, `license`, `areas`, `pillars`, `claims`) and allowlisted in `scripts/http_policy.py`:

| File | Upstream Source | License (file-verified) | Verified Pin (40-char SHA / Learn `git_commit_id`) | Pillars |
|---|---|---|---|---|
| `references/ghosts.yaml` | `cmu-sei/GHOSTS` | MIT (`LICENSE.md`) | `5f630d870c1759727d8d20e44ecc7d0e34e9236c` (`v9.9.2`) | `capacity`, `ux-measurement`, `profiles` |
| `references/terminator-uia.yaml` | `mediar-ai/terminator` | MIT (`LICENSE`) | `73a381c0c1c33eda55f2c0ecb1d918bf5ec7561a` | `ux-measurement`, `app-delivery` |
| `references/openadapt.yaml` | `OpenAdaptAI/OpenAdapt` | MIT (`LICENSE`) | `4acf097e2a71f29a90a95449aee7862647a2562d` | `ux-measurement`, `app-delivery` |
| `references/flaui.yaml` | `FlaUI/FlaUI` | MIT (`LICENSE.txt`) | `fd7cc64ab01908a0ae4cc7d05e704caa34f98d16` | `ux-measurement`, `app-delivery` |
| `references/ufo-desktop-agent.yaml` | `microsoft/UFO` (`UFO²`) | MIT (`LICENSE`) | `e2a03126241c696fdaf9a669a271ca3fca6d9916` (`v3.0.10`) | `ux-measurement`, `security-posture` |
| `references/msrdpex.yaml` | `Devolutions/MsRdpEx` | MIT (`LICENSE`) | `c487c4d44e2f2001adf9009880dc91a55fc04ee7` | `protocol`, `endpoints` |
| `references/activitywatch.yaml` | `ActivityWatch/activitywatch` | MPL-2.0 (`LICENSE.txt`) | `df53abdea1dd4b6466a4d64ded7b85e3828b8f8b` | `use-cases`, `ux-measurement` |
| `references/windows-mcp-odr.yaml` | Microsoft Learn (`windows/ai/mcp/servers/test-mcp-server`) | Microsoft Learn (link only) | `a5eb04a3022dae9fba3864b903cd14544e870757`, updated `2026-10-28` | `security-posture`, `governance` |

---

## 9. Resolved Design Decisions (2026-12-22)

1. **Governance track:** Keep [Decision 0031](knowledge/decisions/0031-digital-twin-architecture.md) `deprecated`; execute the User Digital Twin as an active `avd-benchmark` v2 workload track ([Decision 0052](knowledge/decisions/0052-prioritize-avd-benchmark-and-align-with-federalavd.md) / [Decision 0053](knowledge/decisions/0053-recenter-on-measurement-benchmarking-and-governed-automation.md)) with a short new MADR when Phase 1 starts.
2. **Slot 1 packaging & Outlook Redemption:** Ship a **trimmed MIT-only self-contained `win-x64` build profile** (compiling out `Redemption*.dll` and `AutoItX`) as the repo default; allow operator-staged BYO Redemption strictly as an external lab override.
3. **Guest ACL & scratch role split:** Grant read-only `ReadAndExecute` on `%ProgramFiles%\AvdBenchmark` to `BUILTIN\Users` (with optional `-SessionUserGroup`); store harness configs/logs/`stop.txt` in per-SID `%SystemDrive%\AvdBmTmp` (outside FSLogix) and write simulated user files to `%LOCALAPPDATA%\AvdBenchmarkTwin` only when FSLogix soak is enabled (cleaned on `-Action Uninstall`).
4. **`C25` schema mapping:** Emit into existing `multisession-density` and `host-logon-storm` profiles distinguished by additive `extensions.generator.kind: "user-twin"` plus `profile.manifestCommit`, keeping `source: estate` restricted to the canonical 7 quasi-identifiers.
5. **Phase 2 spike split:** Run **Phase 2a** (core MIT-only non-browser handlers, `.NET 11` self-contained, ACL, `SessionId` isolation, watchdog, `stop.txt`/`Uninstall`) first, then **Phase 2b** (pre-staged `msedgedriver.exe` + `BrowserEdge` against the VNet-local mock sidecar).
6. **Phase 3 optional tracks:** Lead Track 2 with `mediar-ai/terminator` (`FlaUI` `net48` minimal air-gap fallback); keep `OpenAdapt` and Track 3 (`microsoft/UFO` `UFO²` single-session canary) as opt-in spikes after Slot 1 and `FederalAVD` offline bundle integration land.
