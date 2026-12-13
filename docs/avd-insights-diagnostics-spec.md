# Intelligent AVD Insights Diagnostics UI Specification

Status: proposed and parked (2026-12-13). Second red-team review 2026-12-13 found 1 CRITICAL, 10 HIGH, 10 MEDIUM and 4 LOW defects; all are folded into this revision except the owner questions in [section 8.3](#83-open-questions-for-the-owner). Parked behind the [Decision 0034](knowledge/decisions/0034-consolidate-control-planes-and-park-layers.md) core-loop unfreeze gate.

> [!NOTE]
> Personal community research project, not for production, provided "as is" with no warranty, and not affiliated with the author's employer, Liquidware, ServiceNow, or Microsoft.

This specification defines a **correlation-first diagnostics dashboard and triage UI** to sit beside the out-of-the-box Azure Virtual Desktop (AVD) Insights Azure Monitor Workbook. It pairs deterministic KQL correlation and ordered multi-factor bottleneck attribution with a static portal aligned to the [Design System](design-system.md), optional redacted AI synthesis in served mode only ([Decision 0025](knowledge/decisions/0025-unify-remediate-and-swarm-assistants.md)), and a local incident summary for a person to act on. The UI writes nothing to Azure and emits no remediation contract.

Per [Decision 0034](knowledge/decisions/0034-consolidate-control-planes-and-park-layers.md), `avd-remediate` (the proposed home of Phases 1 and 2) is frozen in place, and UI implementation stays **parked** until the core repositories pass end-to-end deploy, drift, and recovery drills.

---

## 1. Problem Statement & Out-of-the-Box Gaps

The stock AVD Insights workbook exposes useful telemetry across `WVD*` diagnostic tables and Azure Monitor Agent (AMA) performance counters, but leaves triage to the operator in five ways:

1. **Siloed tabs instead of correlation:** `WVDConnections`, `WVDCheckpoints`, `WVDErrors`, `WVDConnectionNetworkData`, and `WVDConnectionGraphicsDataPreview` share `CorrelationId`, yet the workbook shows them on separate tabs and leaves the operator to line up timestamps against session-host `Perf` and `Event` rows.
2. **No bottleneck verdict:** the graphics table already separates server encoding (`EncodingDelayOnServerInMs`, `ServerSkippedFramesPercentage`), network (`NetworkSkippedFramesPercentage`, plus `EstRoundTripTimeInMs` and `EstAvailableBandwidthKBps` in the network table), and client decoding (`DecodingTimeOnClientInMs`, `RenderingTimeOnClientInMs`, `ClientSkippedFramesPercentage`); the workbook charts them but does not compute a verdict.
3. **No blast-radius clustering:** forty users failing on one broken session host appear as forty user failures rather than one host incident ranked by unique impacted users (`dcount(UserName)`).
4. **Blind to control-plane and endpoint state:** Log Analytics alone cannot see host-pool load balancing, RDP Shortpath configuration, VM sizes, or client-side reachability (`avd-linecheck`).
5. **Ingestion cost and cap blindness:** Microsoft's [Insights cost estimate](https://learn.microsoft.com/azure/virtual-desktop/insights-costs) puts default performance counters at about 90–130 MB per VM per day (the per-process input delay counter at 30 seconds is a large share) against under 1 MB per VM per day for the six core diagnostic tables (`WVDCheckpoints`, `WVDConnections`, `WVDErrors`, `WVDFeeds`, `WVDManagement`, `WVDAgentHealthStatus`). The workbook shows neither per-table ingestion nor daily-cap saturation (`_LogOperation`, `OverQuota`).

---

## 2. Hard Invariants & Safety Boundaries

1. **Read-only telemetry plane and least privilege ([Decision 0034](knowledge/decisions/0034-consolidate-control-planes-and-park-layers.md), [Decision 0032](knowledge/decisions/0032-decouple-adopter-operations-from-github-actions.md)):**
   - Live queries need query access to the workspace. The built-in [Log Analytics Reader](https://learn.microsoft.com/azure/role-based-access-control/built-in-roles/monitor#log-analytics-reader) role works but also grants `*/read` on the scope it is assigned at, so assign it at the workspace, or use a custom role or table-level access where the workspace also holds `SigninLogs`, `SecurityEvent` or similar.
   - **Bring your own app registration.** The repo ships no client ID. The operator registers a single-tenant SPA app in their own tenant (delegated permission `Data.Read` on the Log Analytics API; redirect URI below) and types the tenant ID, client ID and workspace ID into the page each session; all three stay in memory. The walkthrough gives the registration as a self-contained Cloud Shell block. Whether `Data.Read` needs admin consent is the tenant's setting; the page shows the full Entra error when consent is refused.
   - Browser sign-in uses MSAL.js (`@azure/msal-browser`, vendored at a pinned version and hash, no CDN) with authorization code + PKCE, `cacheLocation: "memoryStorage"`, and the **popup** flow only (`loginPopup` / `acquireTokenPopup`); MSAL does not support the redirect flow with memory storage ([caching](https://learn.microsoft.com/entra/msal/javascript/browser/caching)). A page refresh signs the operator out by design. The redirect URI is a blank same-origin page (`/diagnostics/auth.html`) registered as a SPA redirect; supported origins are `http://localhost:<port>` (served mode) and one named hosted origin. A page opened from `file://` supports offline bundle mode only. Sign-out calls `logoutPopup` and discards the `PublicClientApplication` instance.
   - The token scope is `Data.Read` on the Log Analytics API audience for the cloud (`https://api.loganalytics.io/Data.Read` in commercial; the `usgov` scope string is confirmed in a Phase 2 offline test before the phase opens). The scope limits what the page can call regardless of the role. `management.azure.com/user_impersonation` is not requested; `C11` estate facts are uploaded offline. The UI performs zero writes and needs no GitHub Actions or Environments.
2. **Static portal, strict CSP, and untrusted-input hardening:**
   - Plain classic scripts (`ES2020`, no bundler, no `unsafe-eval`, no inline script or style) using [Design System](design-system.md) tokens and shell. The MSAL and REST client live in a portal-specific adapter **outside** `avd-ops/site/assets/engine/`, so the [Portal Engine](portal-engine-spec.md) pure core, `probe.js` network boundary and `redact.js` stay unchanged and hash-pinned.
   - **Offline bundle mode CSP:** `default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; font-src 'self'; manifest-src 'self'; connect-src 'none'; base-uri 'none'; form-action 'none'`.
   - **Live mode CSP**, one policy per cloud, generated from `C26` and tested equal to it: the offline policy with `connect-src <loginEndpoint> <logAnalyticsApiHost hosts>` and `frame-src <loginEndpoint>` (MSAL silent renewal uses a hidden iframe). Commercial: `https://login.microsoftonline.com`, `https://api.loganalytics.io`, `https://api.loganalytics.azure.com`. `usgov`: `https://login.microsoftonline.us`, `https://api.loganalytics.us`. No other origin, no wildcard, no `https:`, and no model endpoint ever.
   - `frame-ancestors` is ignored in a `<meta>` policy, so a hosted copy must send `Content-Security-Policy: frame-ancestors 'none'` as a response header; served mode sets it, and a static host that cannot send headers runs offline mode only. Prerequisite: page styles live in a stylesheet, not a `<style>` block ([Portal Engine](portal-engine-spec.md) §8, Q5).
   - Supports **(a) offline bundle upload or paste** (KQL JSON/CSV exports, optional `C11` JSON, `avd-linecheck` export) with zero network requests, and **(b) live sign-in** (Phase 2).
   - **Import limits:** 25 MB per file, 500,000 rows, 200 columns, 32 KB per cell, JSON depth 32, parsed by a streaming parser that handles quoted newlines and never evaluates content. JSON parsing drops `__proto__`, `constructor` and `prototype` keys.
   - **DOM and export hygiene** per [Portal Engine](portal-engine-spec.md) §8: `textContent`-only rendering (no `innerHTML`, `outerHTML`, `insertAdjacentHTML`), and CSV export neutralizes cells starting with `=`, `+`, `-`, `@`, tab or carriage return.
   - **Personal data:** bundles and exports hold user names and IP addresses. They stay on the operator's machine and never go into a repo, issue, PR or fixture; the page says so next to the upload control.
3. **KQL injection:** Azure Monitor does not support KQL query parameters ([language differences](https://learn.microsoft.com/azure/azure-monitor/logs/log-query-overview#language-differences)), so no user or telemetry value is ever concatenated into query text as a literal. Query text is otherwise fixed templates.
   - `CorrelationId` must match `^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$`.
   - Every other filter value (user, session host, host pool resource ID) is length-checked (`<= 256`), refused if it holds a control character, then UTF-8 base64-encoded and compared as `base64_decode_tostring('<base64>')`; the base64 alphabet cannot close a string or start an operator.
   - A value that fails a check is refused with a visible message, never dropped silently. Host pool filters apply to `_ResourceId` (there is no `HostPool` column).
4. **Redaction before anything leaves the page ([guardrails](guardrails.md), [Decision 0025](knowledge/decisions/0025-unify-remediate-and-swarm-assistants.md)):**
   - Raw `UserName`, `SessionHostName`, `CorrelationId`, client and host IPs, subscription, workspace, tenant and client IDs stay in browser memory, never in `localStorage`, `sessionStorage` or files the page writes unasked.
   - The only object that can leave the page (to the served-mode Stage 3 adapter) is a typed `diagnostics-incident-summary/v1` object: enums, numeric percentiles, `CodeSymbolic`, `telemetryCoverage` flags and `<kind-n>` pseudonymous tokens. Free-text `Event`, process and client strings are dropped unconditionally.
   - Redaction uses the engine's `redact(text, { known, patterns })` unchanged. The adapter passes every `UserName`, `SessionHostName`, `Computer`, IP address and resource ID present in the loaded telemetry as `known` values (names are removed because they are known, not guessed), plus adapter-owned `patterns` for `DOMAIN\user`, IPv6, private IPv4 (which the engine deliberately keeps) and ARM paths.
   - **Fail-closed** means: after redaction the payload is checked again against the known-value list and an independent canary pattern set; any hit blocks the send and shows which kind matched.
5. **Near-`$0` ingestion discipline ([Near-Zero SIEM Spec](near-zero-siem-spec.md)):**
   - Reuses existing `WVD*` diagnostic settings and AMA data collection rules; deploys no collector VM or extra sink.
   - **Quota check before `Perf`:** the UI and the Phase 0 pack compute `hosts x 90-130 MB/day` (Learn's estimate, pinned) plus measured `WVD*` volume against the workspace's `dailyQuotaGb` when it is known, and warn when the estimate exceeds 80% of the cap. One session host's default counters exceed a 0.05 GB cap. Reaching the cap stops **all** billable tables, `WVD*` included, until the workspace's reset hour; the cap is not exact and overage is billed ([daily cap](https://learn.microsoft.com/azure/azure-monitor/logs/daily-cap)).
   - Today `avd-landing-zone`'s AVD Insights workspace (`bicep/modules/monitoring.bicep`) has no cap, and its default `microsoft-avdi-*` DCR collects the per-process input delay counter at 30 seconds; the 0.05 GB default belongs to the near-zero SIEM workspace in `planes/security`. This spec changes neither; a change to the landing zone's defaults is a separate issue there.
   - The "< 1 MB/VM/day" figure covers the six core `WVD*` tables only; `WVDConnectionNetworkData` (a row every two minutes per session), the graphics table and autoscale are measured, not assumed.
   - Saturation check: `_LogOperation | where Category =~ "Ingestion" | where Detail contains "OverQuota"`.
   - Queries name Analytics-plan tables explicitly and never use `search *` or `union *`. The query API cannot read Basic or Auxiliary tables ([query Basic and Auxiliary](https://learn.microsoft.com/azure/azure-monitor/logs/basic-logs-query)), and the `WVD*` tables used here do not support those plans.
6. **Logs Query API budget ([service limits](https://learn.microsoft.com/azure/azure-monitor/fundamentals/service-limits)):**
   - Per user: at most 5 concurrent Analytics queries (queue of 200; 3 minutes queued then `429`), 200 requests per 30 seconds, 500,000 records and about 104 MB raw (64 MB compressed) per response, 10-minute maximum query time.
   - Initial load sends **at most 3 single queries** to `POST /v1/workspaces/{id}/query`, each with an explicit `timespan` and `Prefer: wait=180` (the service default; maximum 600). No `$batch`: the batch operation is deprecated, support ends 2028-03-31 ([migration](https://learn.microsoft.com/azure/azure-monitor/logs/api/migrate-batch-and-beta)).
   - A query that exceeds its wait returns `504` ([timeouts](https://learn.microsoft.com/azure/azure-monitor/logs/api/timeouts)); the page retries once with a narrower time range, then reports `truncated`. `429` and `504` back off exponentially with jitter.
   - A `200` carrying `error.code == "PartialError"` ([response format](https://learn.microsoft.com/azure/azure-monitor/logs/api/response-format)), or a result at 500,000 rows, sets the matching `telemetryCoverage` field to `truncated` and shows the service's error details. Stale requests are cancelled with `AbortController`.
7. **Sovereign clouds (`C26`, [Decision 0013](knowledge/decisions/0013-azure-us-government-and-gcc-high-support.md)):**
   - Supports `commercial` and `usgov` (Azure US Government + M365 GCC High, non-DoD unclassified; DoD is out of scope per [GovCloud Support Spec](govcloud-support-spec.md)).
   - Proposes an optional `logAnalyticsApiHost` field in `avd-assess` `C26` (`avd-cloud-environments/v1`), the name `avd-current-state` already reads with a hard-coded fallback: `api.loganalytics.io` (commercial), `api.loganalytics.us` (`usgov`), bare host like `brokerHost`. The schema's `environmentEntry` and the `clouds` profile body are both closed, so the field is added in both places, with a `NOT-BREAKING:` line in the avd-assess release PR. Consumers bump their pin on the owner's go.

---

## 3. Canonical Telemetry & Correlation Model

### 3.1 Data Sources & Join Keys

| Plane / Signal | Source Table / Artifact | Primary Join Key(s) | Notes & Known Caveats |
|---|---|---|---|
| **Session lifecycle** | `WVDConnections` | `CorrelationId`, `UserName`, `SessionHostName`, `_ResourceId` | States `Started`, `Connected`, `Completed`; `Completed` is written when the session disconnects ([Learn](https://learn.microsoft.com/azure/virtual-desktop/diagnostics-log-analytics)). `Started` with no `Connected` within 15 minutes and no `WVDErrors` row is `connect_not_established`; with a `WVDErrors` row it is `failed`. `Connected` with no `Completed` is an **active session**, never a failure. `TransportType` (Shortpath, TURN, Websocket) gives UDP vs TCP. `ResourceAlias` shows only the first app in RemoteApp sessions |
| **Time to connect** | `WVDCheckpoints` | `CorrelationId`, `TimeGenerated` | Learn documents `ShellReady` (desktop), `RdpShellAppExecuted` (RemoteApp, first launch), `LaunchExecutable` and Shortpath checkpoints. The workbook's logon stage labels (Profiles, Group Policy, Shell Start, FSLogix) map to checkpoint names and parameters that Learn does not document: **unverified** until recorded from a real run |
| **Errors & service attribution** | `WVDErrors` | `CorrelationId`, `CodeSymbolic` | `ServiceError == true` means escalate to Microsoft with the `CorrelationId` (kept local); `ServiceError == false` is customer-actionable |
| **Network quality** | `WVDConnectionNetworkData` | `CorrelationId`, `TimeGenerated` | Protocol-agnostic `EstRoundTripTimeInMs` and `EstAvailableBandwidthKBps`, about every 2 minutes |
| **Graphics & frame drops** | `WVDConnectionGraphicsDataPreview` | `CorrelationId`, `TimeGenerated` | Preview table. Emitted **only** when a metric is "Okay" or "Bad", at most once per 2 minutes, and "isn't a reliable environment baseline" ([Learn](https://learn.microsoft.com/azure/virtual-desktop/connection-latency)). Skipped-frame columns hold the worst second in the interval |
| **Host agent** | `WVDAgentHealthStatus`, `WVDHostRegistrations` | `SessionHostName` / `_ResourceId` | Health-check failures; registration content beyond the event itself is **unverified** |
| **Session host management** | `WVDSessionHostManagement` | `_ResourceId` | Session host update and provisioning operations (for example `UpdateMethod`, `ToSessionHostConfigVer`), not drain events |
| **Autoscale evaluations** | `WVDAutoscaleEvaluationPooled` | `_ResourceId` (host pool), `TimeGenerated` | Pooled host pools only; its diagnostic category is "Costs to export: Yes" |
| **Host OS pressure (AMA DCR)** | `Perf`, `Event` (`FSLogix-Apps/Operational`, `TerminalServices`) | `_ResourceId` / FQDN (short `Computer` only when unique in the pool) + `bin(TimeGenerated, 1m)` | Present by default in the landing zone's Insights DCR; absent wherever `Perf` is off. "Users per core" is derived (sessions ÷ cores), and cores need a VM size to core count source since `C11` holds `vmSizes`, not cores |
| **Control plane & endpoint** | `C11` estate facts (`avd-current-state`), `avd-linecheck` export | Host pool ARM ID / region | Offline overlay: VM sizes, load balancing, `hostPools/*/udp/*` and Shortpath facts; `C11` has no per-host-pool diagnostic-category fact today |

### 3.2 Unified `telemetryCoverage` Contract

Every verdict carries a `telemetryCoverage` object with a closed enum:
- `wvdDiagnostics`: `ok` | `missing` | `over_quota` | `truncated`
- `amaHostPerf`: `ok` | `missing` | `partial` (missing input delay or disk counters) | `truncated`
- `graphicsPreview`: `active` (rows observed) | `no_degraded_events_observed` (0 rows **and** a `C11` fact proves the category is enabled) | `disabled_unverified` (0 rows without that proof). The needed `C11` fact (enabled log categories per host pool) does not exist yet; it is proposed in avd-assess first, and until then the value is always `disabled_unverified`.
- `quotaState`: `ok` | `over_quota` | `unknown` (`_LogOperation` unreadable or cap not known)
- `controlPlaneFacts`: `attached` (`C11` loaded) | `none`

Missing data is never shown as healthy.

---

## 4. Deterministic Attribution Engine (Stage 1–2, `$0` LLM)

All triage, scoring and grouping runs in KQL and client-side pure functions before any optional AI step.

**Threshold provenance.** Every threshold is either **pinned** (an avd-assess claim ID for the Learn page at its `git_commit_id`) or marked **assumption** (ours, no upstream source, to be confirmed against captured runs). An assumption can add a `secondaryFactors[]` entry but cannot by itself set `primaryAttribution`. Sources used below: [connection quality](https://learn.microsoft.com/troubleshoot/azure/virtual-desktop/troubleshoot-connection-quality) (RTT), [Insights glossary](https://learn.microsoft.com/azure/virtual-desktop/insights-glossary) (input delay, time to connect), [connection latency](https://learn.microsoft.com/azure/virtual-desktop/connection-latency) (graphics bands). The pinned claim IDs are added to avd-assess as `dimensions.yaml` rows before Phase 0 code starts.

### 4.1 Time to Connect

Time to connect runs from `WVDConnections` `State == "Started"` to `WVDCheckpoints` `Name == "ShellReady"` (desktop) or the first `Name == "RdpShellAppExecuted"` (RemoteApp), per Learn. The logon stage breakdown (Profiles, Group Policy, Shell Start, FSLogix) is shown as **overlapping bars, not a sum**, because Learn says the components can run in parallel, and only for checkpoint names and parameters recorded from a real run in a named fixture. Until then the stage breakdown is `unverified` and the UI shows total time to connect only. Stage shares of total time are not used as criteria.

**Baselines:** median and median absolute deviation over the prior 7 days **excluding the window under review**, new sessions only (Learn: new sessions take longer than reconnects), `n >= 30`; P95 is shown only at `n >= 100`. Below that: `insufficient_baseline` and fixed thresholds only. All baseline numbers are **assumptions**.

Stage verdicts (once stage data is verified):
- **Profile-bound:** profile stage `>= 15s` (assumption) or `Event` shows profile attach / VHD lock errors (`FSLogix-Apps/Operational`).
- **Group-Policy-bound:** Group Policy stage `>= 20s` (assumption).
- **Host-contention-bound:** Shell stage `>= 20s` (assumption) alongside host CPU `>= 85%`, `Available Mbytes < 1024`, or `Avg. Disk Queue Length >= 2.0` (all assumptions; only when `amaHostPerf == ok`).

### 4.2 Ordered Multi-Factor Lag Attribution (`primaryAttribution` + `secondaryFactors[]`)

Network, host and client bottlenecks can co-occur, so every degraded window outputs **one `primaryAttribution`** (first matching row in the order below, counting **pinned** criteria only) plus **`secondaryFactors[]`** listing every other criterion met, pinned or assumption. Graphics criteria use Microsoft's published bands: dropped frames at or above the "Okay" band (10% at low frame rate, 20% at high frame rate) and end-to-end delay `>= 150 ms`. Network is evaluated before Host in Mode A, because server skipped frames alone cannot separate encoder starvation from network back-pressure.

| Order & Bucket | Criteria (P = pinned, A = assumption) | Drill-Down Evidence |
|---|---|---|
| **1. `ControlPlaneOrService`** | `WVDErrors` row for the correlation (P), `WVDAgentHealthStatus` failed check (P), `WVDAutoscaleEvaluationPooled` capacity shortfall (A) | `ServiceError == true` builds a local-only support summary with `CorrelationId`; `ServiceError == false` maps `CodeSymbolic` to a playbook |
| **2. `NetworkBound`** | `EstRoundTripTimeInMs > 200` (P; `> 150` warning, P) **OR** `NetworkSkippedFramesPercentage` at or above the Okay band (P) **OR** `EstAvailableBandwidthKBps < 1500` (A) **OR** `TransportType` not Shortpath when the host pool's `C11` UDP facts say Shortpath is expected (A) | TCP vs UDP share, gateway and client OS correlation, `avd-linecheck` endpoint latency and STUN/TURN check |
| **3. `HostBound`** | **Mode B (`amaHostPerf == ok`):** `User Input Delay per Session(*)\Max Input Delay >= 500 ms` (P: Poor 500–2,000, Bad > 2,000) **AND** (`ServerSkippedFramesPercentage` at or above the Okay band (P) or `EncodingDelayOnServerInMs >= 100` (A) or CPU / memory / disk queue criteria from 4.1 (A)).<br>**Mode A (`WVD*` only):** `ServerSkippedFramesPercentage` at or above the Okay band with no network criterion met (P) | Mode B: top processes from `User Input Delay per Process(*)\Max Input Delay`, derived users per core, `% Committed Bytes In Use`, `Avg. Disk sec/Transfer`; Mode A: server frame drop and encoding series |
| **4. `ClientBound`** | `ClientSkippedFramesPercentage` at or above the Okay band (P) **OR** (`EndToEndDelayInMs >= 150` (P) **AND** `DecodingTimeOnClientInMs + RenderingTimeOnClientInMs >= 0.6 * EndToEndDelayInMs` (A)) | `ClientType`, `ClientVersion`, `ClientOS` cohort failure rate |

A window that meets only assumption criteria gets `primaryAttribution: "unattributed"` with the assumptions in `secondaryFactors[]`.

### 4.3 Blast-Radius Incident Clustering

Group errors and degraded sessions over the selected window (`1h`, `6h`, `24h`, `7d`) by `(host pool _ResourceId, SessionHostName, CodeSymbolic, primaryAttribution)` and rank by:
1. Unique affected users (`dcount(UserName)`),
2. Impact ratio (`degraded_or_failed / total_attempts`; below `total_attempts >= 5` (assumption) marked `low_sample_n`),
3. Recency (last 15 minutes, or a current `WVDAgentHealthStatus` failure).

---

## 5. Multi-Screen UI Layout

Aligned with the [Design System](design-system.md) ("one screen at a time, bottom line first in plain words, color only pairs with word and shape"):

1. **Incident Overview ("What is degraded right now?"):** `telemetryCoverage` row (including `quotaState`), active incident count, ranked incident rows with the plain-language verdict first, an attribution pill (`Service` / `Network` / `Host` / `Client` / `Unattributed`), and one-click drill-down.
2. **Session Debugger:** search by `UserName` or `CorrelationId` (always available, in memory only). Shows `Started` -> `Connected` -> time to connect (with overlapping stage bars only when verified) -> in-session quality -> `Completed` / error / active, with `primaryAttribution` and `secondaryFactors[]` and host `Perf` pinned to the session window.
3. **Host Pool Density & Autoscale Timeline:** per-host derived users per core, input delay median and P95 (when `n` allows), `WVDAgentHealthStatus` failures, and `WVDAutoscaleEvaluationPooled` evaluations (pooled only) on one time axis.
4. **Client, Transport & Endpoint Matrix:** cohorts by `ClientType`, `ClientVersion`, `ClientOS` with error rate, RTT, and `TransportType` share, plus an import slot for an `avd-linecheck` export.
5. **Telemetry Cost & DCR Tuner:**
   - `_BilledSize` with `_IsBillable == true`, per table and per counter, as **GB/day ingested**. Dollar figures appear only from a price file the operator loads (a saved Azure Retail Prices API response for the workspace region and the Log Analytics ingestion meter); the page makes no pricing request. The 5 GB monthly free allowance is per billing account, so no per-workspace bill is claimed.
   - `dailyQuotaGb` and headroom are `unknown` unless `C11` (`c11.logAnalytics.dailyQuotaGb`) is attached.
   - DCR suggestions are limited to counter and interval changes in `dataSources` (for example dropping `User Input Delay per Process(*)` in a lab). A `transformKql` filter that drops more than 50% of incoming data is charged for the volume dropped above 50%, waived for Analytics tables when Sentinel is enabled ([transformation cost](https://learn.microsoft.com/azure/azure-monitor/data-collection/data-collection-transformations#cost-for-transformations)).

**Developer Mode (`.iconbtn.dev`):** off by default. Turning it on shows raw KQL, `CodeSymbolic`, table and column names, and contract identifiers (`C11`, `C26`), without blocking the Screen 2 search.

---

## 6. Optional AI Synthesis & Local Handoff (Stage 3)

1. **Optional AI synthesis; the page works fully without it ([Decision 0025](knowledge/decisions/0025-unify-remediate-and-swarm-assistants.md)):**
   - Stage 3 is **not available in the static page**. It runs only in served mode through `avd-remediate`'s existing local adapter (`scripts/server.mjs`), which holds the endpoint and key in the operator's environment, sends only the redacted `diagnostics-incident-summary/v1` object after the fail-closed check in §2.4 passes, and can resolve and refuse private or rebinding addresses on the server side. The page's CSP never lists a model endpoint.
   - From Decision 0025: the explicit "Synthesize with AI" click (never on page load), the `F4` verdict-phrase filter, and the "unshielded local BYO-LLM (redacted)" badge when Prompt Shields is absent.
   - Adopted from [Near-Zero SIEM Spec](near-zero-siem-spec.md) §4 as limits for this adapter: `max_completion_tokens <= 800` and at most 20 calls per day, with a clean fallback on `401` / `403` / `429`. That spec's ban on unshielded external calls governs the avd-swarm path; in the local avd-remediate path Decision 0025's badge applies.
   - In `usgov`, Stage 3 is off unless the operator states the endpoint is inside their authorization boundary; the choice is shown on the badge.
2. **Prompt ceiling:** only the redacted `diagnostics-incident-summary/v1` object (`<= 4,000` characters) leaves the browser.
3. **Local handoff, no remediation contract:**
   - **Infrastructure, host and config fixes:** this UI does not write `C24`. `C24` (`avd-remediation-plan/v1`) is produced by avd-current-state's assessment portal from a `C21` report, is a closed schema, and holds no resource IDs. The UI exports a local-only **incident summary** (`diagnostics-incident-summary/v1`) and, where an incident maps to an existing assessment check, the `asm-*` check ID so the operator can open the matching item in a `C24` plan they already have. A machine-readable handoff to a remediation tool needs a new contract proposed in avd-assess after the Decision 0034 unfreeze; it is out of scope here. Any downstream tool re-reads live state before it acts.
   - **Microsoft service faults (`ServiceError == true`):** a local-only support summary (timestamps, region, host pool class, `CodeSymbolic`, `CorrelationId`) for the operator's ticket; `CorrelationId` never goes to Stage 3 or persistent storage.

---

## 7. Delivery Phases, Repo Ownership, Sandbox Binding, & Verification

| Phase | Scope & Repo Home | Gate / Status |
|---|---|---|
| **Phase 0 (KQL pack)** | Three read-only queries (time to connect + `_LogOperation` coverage; ordered attribution + clustering; `_IsBillable` ingestion audit) and synthetic fixture tests in **avd-current-state only**, extending `Export-AvdInsightsUsage.ps1` and the existing `_LogOperation` helper (`Get-AvdSiemRuntimeTelemetry`) and the `c11.insights.*` facts instead of duplicating them. Thresholds and their sources go to avd-assess as `dimensions.yaml` rows and claims, never query text (avd-assess is methodology only). Output with user or host names goes to the operator's `output/` folder | Opens as an issue in avd-current-state for the owner; not started from this spec |
| **Phase 1 (Offline bundle portal)** | Static 5-screen page (`avd-remediate/site/diagnostics/`, no runtime dependency on `scripts/server.mjs`) reading offline exports, `C11` and an `avd-linecheck` export | **Parked**: `avd-remediate` is frozen by [Decision 0034](knowledge/decisions/0034-consolidate-control-planes-and-park-layers.md) until the core deploy, drift and recovery drills pass |
| **Phase 2 (Live sign-in + served Stage 3)** | Bring-your-own-app MSAL (popup, `memoryStorage`, `Data.Read`), `C26` `logAnalyticsApiHost`, served-mode Stage 3 adapter | **Parked** behind Phase 1, the additive `C26` PR, and a sandbox batch with its own estimate and the owner's exact go |

### Phase 2 Live Sandbox Binding

A live Phase 2 run is a queued sandbox batch with its own written estimate; it does not inherit the near-zero SIEM `<= $0.50` ceiling, which assumes `Perf` off. The estimate lists each billable line with a Retail Prices meter and hours: session hosts (count, size), OS disks, and Log Analytics ingestion at `hosts x 130 MB/day` with `Perf` on, against the run's stated `dailyQuotaGb`; nothing else. No Azure OpenAI or Content Safety resource is deployed; Stage 3 is tested against a mock. The owner types `go batch <id> $<total>`; a bare or relayed go is not approval. Teardown is manifest-driven in the [Near-Zero SIEM Spec](near-zero-siem-spec.md) §3.4 order with the `-DiscardLastCopy` or verified-copy preflight, ends with the leftover query returning zero, and nothing keeps running unless the owner opts in with `-KeepRunning <until>` ([Never Leave the Meter Running](never-leave-the-meter-running.md)).

### Falsifiable Acceptance Checks (Before Implementation Ships)

Fixtures are **synthetic only**; a real run's shape is recorded as field names and value ranges, never rows.

- **Attribution suite:** at least 15 named fixtures, each with one expected `primaryAttribution`, exact `secondaryFactors[]` and `telemetryCoverage`: profile lock, Group Policy stall, host CPU saturation, disk queue stall, Mode A host fallback, TCP fallback with high RTT, client decode drop, network + host overlap (network wins), `ServiceError == true`, `OverQuota`, graphics `disabled_unverified`, `insufficient_baseline`, an active session with no `Completed` (must not be a failure), assumption-only criteria (must be `unattributed`), and `_LogOperation` unreadable (`quotaState: unknown`). Pass = every fixture matches exactly.
- **Leak suite:** seed 20 canary values of each kind (`DOMAIN\user`, single-label host, `C:\Users\<name>`, UPN, GUID, private and public IPv4, IPv6, ARM path, SAS and bearer tokens) into the fixture and assert none appears in any export or Stage 3 payload; canaries are generated independently of the redactor's patterns.
- **Untrusted input suite:** `__proto__` payloads, CSV formula cells, HTML in process and client fields, KQL-injection strings (`' | union *`) and over-limit files (26 MB, 500,001 rows, depth 33): zero DOM HTML injection, escaped CSV, refused inputs with a visible message, and query text that contains no input byte outside a base64 literal.
- **API and auth suite (mocked):** popup flow, `cacheLocation: "memoryStorage"`, `Data.Read` only, `<= 3` initial single queries, no `$batch`, `Prefer: wait=180`, `504` narrowing retry, `PartialError` -> `truncated`, `429` backoff, `AbortController` cancellation.
- **CSP suite:** each mode's `<meta>` CSP has no inline script or style, no `unsafe-eval`, no `https:` source, and live `connect-src` / `frame-src` equal the `C26` list for the cloud exactly; `usgov` lists no commercial host.
- **Layout:** `document.documentElement.scrollWidth <= clientWidth` at 390, 820 and 1440 px in light and dark themes.

---

## 8. Red-Team Review

### 8.1 First review (2026-12-13, 3-lens)

Reported 0 CRITICAL, 7 HIGH, 5 MEDIUM, 0 LOW (8 grouped items), all marked resolved. The second review found items 2, 3, 4, 7 and 8 not actually resolved; their replacements are below.

### 8.2 Second review (2026-12-13, Fable, read-only)

Verdict before folding: **Needs-Fixes**, 1 CRITICAL, 10 HIGH, 10 MEDIUM, 4 LOW. Facts were checked against Microsoft Learn and the sibling repos (avd-assess `8c4bf36`, avd-landing-zone `b26b35a`). The full report is kept in the owner's private project files. All findings are folded into this revision:

| ID | Severity | Finding | Fixed in |
|---|---|---|---|
| AI-C1 | CRITICAL | `C24` export named fields the closed schema lacks (`targetResourceId`, `checkId`, `preflight`, `rollback`, TTL) and the contract forbids IDs; avd-current-state is its producer | §6.3 (local incident summary, `asm-*` link only) |
| AI-H1 | HIGH | `cacheLocation: "memory"` is not an MSAL value; memory storage does not support redirect; no redirect origin | §2.1 (`memoryStorage`, popup, `auth.html`) |
| AI-H2 | HIGH | CSP blocked MSAL (no `connect-src`/`frame-src` hosts), lacked `base-uri`/`form-action`, relied on `<meta>` `frame-ancestors`, conflicted with `<style>` block | §2.2 (two policies from `C26`, header for `frame-ancestors`) |
| AI-H3 | HIGH | No app registration model; a project app would put a client ID in a public repo | §2.1 (bring your own app) |
| AI-H4 | HIGH | BYO-LLM endpoint rules contradictory and unenforceable in a browser (fixed CSP, DNS rebinding, proxy = backend, `localhost` ban vs "local" path, `usgov` boundary) | §6.1 (served mode only) |
| AI-H5 | HIGH | HTTP `202` polling does not exist; `$batch` deprecated; `ResponseTruncated` undocumented (`PartialError` is) | §2.6 |
| AI-H6 | HIGH | `Started` without `Completed` labeled live sessions as failed logons; logon checkpoint names undocumented; stages run in parallel, not a waterfall | §3.1, §4.1 |
| AI-H7 | HIGH | Thresholds unsourced; 5% skipped frames and 100 ms end-to-end delay sit in Microsoft's "Good" bands; Host before Network mislabels Mode A | §4 preamble, §4.2 (pinned vs assumption, order changed) |
| AI-H8 | HIGH | Phase 0 in avd-assess breaks its methodology-only rule; ignored existing avd-current-state Insights export, `_LogOperation` helper and `c11.insights.*` facts | §7 Phase 0 |
| AI-H9 | HIGH | Quota gate misdescribed the landing zone (Insights workspace has no cap, per-process counter on by default); cap stops all tables, is imprecise, overage billed | §1.5, §2.5, §3.1 |
| AI-H10 | HIGH | Phase 2 binding had no written estimate, inherited a ceiling that assumes `Perf` off, listed unpriced AI resources, read `-KeepRunning` as a guard | §7 binding |
| AI-M1 | MEDIUM | GUID regex accepted 36 hyphens; name regex contradicted itself; no quoting rule; KQL parameters unsupported; no `HostPool` column | §2.3 (strict GUID, base64 literals) |
| AI-M2 | MEDIUM | Log Analytics Reader grants `*/read`; `api.loganalytics.azure.com` replacement host; `usgov` scope unverified | §2.1, §2.2 |
| AI-M3 | MEDIUM | `C26` field name `logAnalyticsApi` collides with `logAnalyticsApiHost` already read by avd-current-state; two closed places in the schema | §2.7 |
| AI-M4 | MEDIUM | Token and call limits credited to Decision 0025 come from near-zero SIEM §4; "fail-open" wording | §6.1 |
| AI-M5 | MEDIUM | `redact.js` claims did not match the file; extending it contradicted "engine untouched"; "fail-closed" undefined | §2.4 (known values + adapter patterns + recheck) |
| AI-M6 | MEDIUM | `TransportType` vs a per-VM counter; `WVDSessionHostManagement` content; autoscale pooled only; users per core derived; no `C11` diagnostic-category fact | §3.1, §3.2 |
| AI-M7 | MEDIUM | `n >= 10` makes P95 the maximum; baseline included the incident; new and reconnect mixed | §4.1 baselines |
| AI-M8 | MEDIUM | "Anonymized real" fixtures break guardrail 1; circular leak test; unnamed layout check; missing cases | §7 acceptance checks |
| AI-M9 | MEDIUM | Import limits and personal-data handling missing | §2.2 |
| AI-M10 | MEDIUM | `pricing_get` is a tool name, not an API; a price fetch breaks the CSP | §5.5 (operator-loaded price file) |
| AI-L1 | LOW | Basic/Auxiliary gate moot: query API cannot read those plans and `WVD*` tables don't support them | §2.5 |
| AI-L2 | LOW | `transformKql` charge is for the volume dropped above 50%, waived with Sentinel | §5.5 |
| AI-L3 | LOW | Section 8 overstated resolution | §8.1 |
| AI-L4 | LOW | Graphics labels are Good/Okay/Bad; "replace" overstated for a parked page | §3.1, intro |

Still **unverified** and to be checked before the phase that relies on them: checkpoint names behind the logon stages, the `usgov` `Data.Read` scope string, browser CORS behavior of the Log Analytics API, `WVDHostRegistrations` content, whether the pinned msal-browser build ships a classic-script file, and ARM naming rules for host pool names.

Adjacent defects found outside this spec (no change made here; issues in avd-current-state on the owner's go): `Export-AvdInsightsUsage.ps1` filters on undocumented checkpoint names and substitutes 14 s / 26 s defaults when a duration is missing, which would report invented logon times as measured; the collector's `logAnalyticsApiHost` fallback is the commercial audience even for `usgov`.

### 8.3 Open questions for the owner

Each has a recommendation, and this revision follows the recommendation until the owner says otherwise.

1. **App registration:** bring your own per adopter (recommended) or a project-owned multi-tenant app.
2. **Stage 3:** served mode only through the existing adapter (recommended) or also in the static page.
3. **Handoff:** local incident summary now and a new contract after the 0034 unfreeze (recommended), or extend `C24`.
4. **Phase 0 home:** avd-current-state only with thresholds as avd-assess rows (recommended), and open the two adjacent issues.
5. **`C26` field name:** `logAnalyticsApiHost` (recommended) or `logAnalyticsApi`.
6. **Landing zone defaults:** a separate avd-landing-zone issue on capping its Insights workspace or dropping the per-process counter in dev (recommended); this spec changes neither.
