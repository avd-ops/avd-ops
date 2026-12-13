# Intelligent AVD Insights Diagnostics UI Specification

Status: proposed (2026-12-13; red-teamed via 3-lens adversarial review and revised; parked behind [Decision 0034](knowledge/decisions/0034-consolidate-control-planes-and-park-layers.md) core-loop unfreeze gate).

> [!NOTE]
> Personal community research project, not for production, provided "as is" with no warranty, and not affiliated with the author's employer, Liquidware, ServiceNow, or Microsoft.

This specification defines an **intelligent, correlation-first diagnostics dashboard and triage UI** to replace the out-of-the-box Azure Virtual Desktop (AVD) Insights Azure Monitor Workbook. It pairs deterministic KQL correlation and ordered multi-factor bottleneck attribution with a static portal architecture aligned to [Design System](design-system.md), optional redacted BYO-LLM synthesis ([Decision 0025](knowledge/decisions/0025-unify-remediate-and-swarm-assistants.md)), and strictly human-gated remediation handoffs.

Per [Decision 0034](knowledge/decisions/0034-consolidate-control-planes-and-park-layers.md), UI implementation remains **parked** until the active core repositories (`avd-current-state`, `avd-hcl`, `avd-landing-zone`, `avd-assess`, `avd-ops`, `avd-linecheck`) pass end-to-end deploy, drift, and recovery drills.

---

## 1. Problem Statement & Out-of-the-Box Gaps

The stock AVD Insights Azure Monitor Workbook exposes useful raw telemetry across `WVD*` diagnostic tables and Azure Monitor Agent (AMA) performance counters, but fails operational triage in five predictable ways:

1. **Siloed tabs instead of causal correlation:** `WVDConnections`, `WVDCheckpoints`, `WVDErrors`, `WVDConnectionNetworkData`, and `WVDConnectionGraphicsDataPreview` all share `CorrelationId`, yet the stock workbook isolates them into separate tabs and forces operators to manually match timestamps against session-host `Perf` and `Event` tables.
2. **Missing bottleneck attribution:** Raw telemetry already distinguishes server encoding/contention (`ServerSkippedFramesPercentage`, `EncodingDelayOnServerInMs`, `User Input Delay`), network congestion (`NetworkSkippedFramesPercentage`, `EstRoundTripTimeInMs`, `EstAvailableBandwidthKBps`), client decoding (`ClientSkippedFramesPercentage`, `DecodingTimeOnClientInMs`, `RenderingTimeOnClientInMs`), and logon stalls (`WVDCheckpoints` phases: `Frxsvc`/FSLogix, `GPOs`, `Shell Start` -> `Shell Ready`). The workbook renders flat charts instead of computing an explicit verdict.
3. **No blast-radius clustering:** Forty users failing on one broken session host render as forty isolated user failures rather than one host incident ranked by unique impacted users (`dcount(UserName)`).
4. **Blind to control-plane and endpoint state:** Log Analytics alone cannot see host-pool load balancing, RDP Shortpath/NSG configuration, VM SKU/core counts, or client-side network reachability (`avd-linecheck` / `avdnettest.exe`).
5. **Unmonitored ingestion cost and silent cap blindness:** Microsoft's cost baseline puts default `Perf` counters at ~90–130 MB/VM/day (heavily driven by `User Input Delay per Process(*)` at 30-second intervals) compared to `< 1 MB/VM/day` for `WVD*` diagnostic logs—yet the stock UI surfaces neither per-counter ingestion volume nor workspace `dailyQuotaGb` saturation (`_LogOperation` `OverQuota`).

---

## 2. Hard Invariants & Safety Boundaries

1. **Strictly read-only telemetry plane & least-privilege OAuth2 (`0034` & `0032`):**
   - Live workspace queries require only `Log Analytics Reader` (and document Azure Monitor table-level RBAC when workspaces also hold `SigninLogs` or `SecurityEvent`).
   - Browser MSAL sign-in mandates **Auth Code + PKCE**, **`cacheLocation: "memory"`** (zero `localStorage`/`sessionStorage` token caching), exact-origin `redirectUri` pinning, and explicit in-memory token wipe on sign-out.
   - OAuth2 scopes pin strictly to `https://api.loganalytics.io/Data.Read` (`commercial`) or `https://api.loganalytics.us/Data.Read` (`usgov`). `management.azure.com/user_impersonation` is forbidden in the core diagnostics flow; `C11` Estate Facts stay offline-uploaded by default (or behind a separate, explicit ARM `Reader`-only consent). The UI executes zero write operations and requires zero GitHub Actions/Environments ([Decision 0032](knowledge/decisions/0032-decouple-adopter-operations-from-github-actions.md)).
2. **Zero-backend static portal, strict CSP, & untrusted-input hardening:**
   - Built as plain classic scripts (`ES2020`, zero bundler, zero `unsafe-eval`, zero inline scripts/styles) using [Design System](design-system.md) tokens and shell. Phase 2 MSAL/REST/BYO-LLM clients live as a portal-specific adapter **outside** `avd-ops/site/assets/engine/` so [Portal Engine](portal-engine-spec.md)'s pure core and `probe.js` network boundary remain untouched.
   - Strict `<meta>` Content Security Policy: `default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; font-src 'self'; manifest-src 'self'; connect-src <enumerated-cloud-endpoints>`. `connect-src https:` is forbidden.
   - Supports **(a) Offline bundle upload/paste** (`<= 25 MB` max per file: KQL JSON/CSV exports + optional `C11` JSON + `avd-linecheck` JSON) with zero network requests, and **(b) Direct browser MSAL sign-in**.
   - Enforces [Portal Engine](portal-engine-spec.md) §8 DOM/import hygiene: `textContent`-only DOM rendering (zero `innerHTML`/`outerHTML`/`insertAdjacentHTML`), prototype-pollution-safe JSON parsing (stripping `__proto__`, `constructor`, `prototype`), CSV formula escaping on export (neutralizing leading `=`, `+`, `-`, `@`, `\t`, `\r`), and `check()`/`arg()` pattern allowlists before any telemetry value enters `C24`.
3. **KQL injection & query-input validation:**
   - All filter inputs (`CorrelationId`, `HostPool`, `SessionHostName`, `UserName`) and values loaded from `C11`/telemetry undergo strict structural allowlisting before KQL assembly: GUID regex (`^[0-9a-fA-F-]{36}$`) for `CorrelationId`; bounded character allowlists (`<= 128` chars, `^[A-Za-z0-9._@\\-]+$`) for names; and rejection of quotes (`'`, `"`), backslashes in literals, semicolons, `//`, and control characters.
4. **Typed schema allowlist & client-side redaction (`guardrails.md` & `0025`):**
   - Raw `UserName`, `SessionHostName`, `CorrelationId`, client/host IPs, subscription IDs, workspace IDs, and any optional Stage 3 BYO-LLM endpoint/key remain strictly in browser memory (never persisted to `localStorage` or committed).
   - Before any optional Stage 3 BYO-LLM call, diagnostics payloads pass through a **typed output schema allowlist (`diagnostics-incident-summary/v1`)** that unconditionally drops free-text `Event`, process, and client strings (emitting only typed enums, numeric percentiles, `CodeSymbolic`, and `<kind-n>` anonymized tokens), plus fail-closed JS regex scrubbing (`redact.js` extended with `DOMAIN\user`, single-label `Computer` hostnames, `C:\Users\<name>`, UPNs/emails, GUIDs, IPv4/IPv6, ARM `resourceId` paths, and tokens/URL query parameters).
5. **Near-`$0` ingestion discipline (`near-zero-siem-spec.md`):**
   - Reuses existing `WVD*` diagnostics and AMA DCRs; deploys zero collector VMs or duplicate storage sinks.
   - **Quota-safe `Perf` gate:** When `dailyQuotaGb <= 0.05` (`lab` default in [Near-Zero SIEM Spec](near-zero-siem-spec.md)), `User Input Delay per Process(*)` and `Perf` DCRs remain disabled by default to avoid PAYG burst charges and `OverQuota` drops of `< 1 MB/VM/day` `WVD*` logs; enabling `Perf` requires a preflight per-host MB/day estimate.
   - Checks `_LogOperation` (`Category =~ "Ingestion" and Detail contains "OverQuota"`) and table plans (`Basic`/`Auxiliary` tables gated off default scans to prevent per-GB scan billing).
6. **Azure Monitor Logs Query API budget compliance:**
   - Respects documented per-user service limits: max **5 concurrent Analytics queries** (FIFO queue limit 200; 3-minute queue timeout -> HTTP `429`), **200 requests/30s**, **500,000 records / ~104 MB uncompressed (64 MB compressed)** per response, and **10-minute** query cap.
   - Initial load consolidates `_LogOperation` and fleet triage into **<= 3 top-level requests** (`<= 5` `$batch` sub-queries max), uses `Prefer: wait=30` with HTTP `202` async polling, cancels stale in-flight queries via `AbortController` on filter changes, backs off exponentially on `429`/`504`, and flags `ResponseTruncated` / row-limit hits in `telemetryCoverage`.
7. **Sovereign cloud parity (`C26` / `Decision 0013`):**
   - Supports `commercial` and `usgov` (Azure US Government + M365 GCC High, non-DoD unclassified only; DoD is out of scope per [GovCloud Support Spec](govcloud-support-spec.md)).
   - Proposes an additive `logAnalyticsApi` field in `avd-assess` `C26` (`avd-cloud-environments/v1`): `https://api.loganalytics.io` (`commercial`) and `https://api.loganalytics.us` (`usgov`), paired with `loginEndpoint`.

---

## 3. Canonical Telemetry & Correlation Model

### 3.1 Data Sources & Join Keys

| Plane / Signal | Source Table / Artifact | Primary Join Key(s) | Notes & Known Caveats |
|---|---|---|---|
| **Session lifecycle** | `WVDConnections` | `CorrelationId`, `UserName`, `SessionHostName`, `_ResourceId` | Reports `Started`, `Connected`, `Completed` states; `Started` without `Completed` after `15m` classifies as `incomplete_or_failed_logon`; `ResourceAlias` reflects only the first app in RemoteApp sessions |
| **Logon & app checkpoints** | `WVDCheckpoints` | `CorrelationId`, `TimeGenerated` | Tracks logon stages (`Frxsvc` FSLogix, `GPOs`, `Shell Start` -> `Shell Ready`) and RemoteApp launches; all timestamps normalized to UTC with `10m` join tolerance |
| **Errors & service attribution** | `WVDErrors` | `CorrelationId`, `CodeSymbolic` | `ServiceError == true` requires Microsoft support (`CorrelationId` exported locally only); `ServiceError == false` indicates customer-actionable errors |
| **Network quality** | `WVDConnectionNetworkData` | `CorrelationId`, `TimeGenerated` | Protocol-agnostic (TCP/UDP) `EstRoundTripTimeInMs` and `EstAvailableBandwidthKBps` emitted every ~2 minutes |
| **Graphics & frame drops** | `WVDConnectionGraphicsDataPreview` | `CorrelationId`, `TimeGenerated` | Emits **only** when graphical health degrades ("Okay"/"Poor", max once per 2 min); columns include `EndToEndDelayInMs`, `EncodingDelayOnServerInMs`, `DecodingTimeOnClientInMs`, `RenderingTimeOnClientInMs`, `ServerSkippedFramesPercentage`, `NetworkSkippedFramesPercentage`, `ClientSkippedFramesPercentage` |
| **Host agent & registration** | `WVDAgentHealthStatus`, `WVDHostRegistrations`, `WVDSessionHostManagement` | `SessionHostName` / `_ResourceId` | Surfaces host health-check failures, expired registration tokens, and drain/management events |
| **Autoscale evaluations** | `WVDAutoscaleEvaluationPooled` | `_ResourceId` (host pool), `TimeGenerated` | Explains unexpected host drains, capacity shortfalls, and ramp-up/ramp-down thrash |
| **Host OS pressure (AMA DCR)** | `Perf`, `Event` (`FSLogix-Apps/Operational`, `TerminalServices`) | `_ResourceId` / FQDN (fallback short `Computer` only when unique in pool) + `bin(TimeGenerated, 1m)` | Disabled by default in `lab` (`dailyQuotaGb <= 0.05`); disambiguates cross-pool hostname collisions before joining |
| **Control plane & endpoint** | `C11` Estate Facts (`avd-current-state`), `avd-linecheck` export | Host pool ARM ID / region | Offline-uploaded read-only overlay (VM cores, load balancer, Shortpath/NSG flags, diagnostic settings) and client-side STUN/TURN/TCP probe |

### 3.2 Unified `telemetryCoverage` Contract

Every rendered verdict carries a deterministic `telemetryCoverage` object using a closed enum:
- `wvdDiagnostics`: `ok` | `missing` | `over_quota` | `truncated`
- `amaHostPerf`: `ok` | `missing` | `partial` (missing `User Input Delay` or disk counters) | `truncated`
- `graphicsPreview`: `active` (rows observed) | `no_degraded_events_observed` (0 rows **and** `C11` diagnostic settings confirm table enabled) | `disabled_unverified` (0 rows without diagnostic-settings proof)
- `controlPlaneFacts`: `attached` (`C11` loaded) | `none`

---

## 4. Deterministic Root-Cause & Attribution Engine (Stage 1–2, `$0` LLM)

All triage, scoring, and incident grouping runs deterministically in KQL + client-side pure functions before any optional AI layer executes.

### 4.1 Logon Waterfall Attribution
For every `CorrelationId` reaching `Connected` (or classified `incomplete_or_failed_logon`), compute phase durations from `WVDCheckpoints` (`Broker/Gateway` -> `Auth` -> `FSLogix (Frxsvc)` -> `GPOs` -> `Shell Start` -> `Shell Ready`). Trailing 7-day host-pool P50/P95 baselines require a minimum sample floor **`n >= 10` completed sessions** (otherwise emit `insufficient_baseline` and compare against fixed thresholds):
- **FSLogix-bound:** `Frxsvc` duration `>= 15s` (or `>= 2x` P50 baseline) or `Event` shows profile attach/VHD lock errors (`FSLogix-Apps/Operational`).
- **GPO-bound:** `GPOs` phase `>= 20s` (or `>= 50%` of total logon time).
- **Host-contention-bound:** `Shell Start` -> `Shell Ready` `>= 20s` alongside concurrent host CPU `>= 85%`, `Available Mbytes < 1024`, or `Avg. Disk Queue Length >= 2.0` (when `amaHostPerf == ok`).

### 4.2 Ordered Multi-Factor Lag Attribution (`primaryAttribution` + `secondaryFactors[]`)
Because network, host, and client bottlenecks can co-occur, every degraded session window outputs **one ordered `primaryAttribution`** (evaluated top-down in strict precedence below) plus **`secondaryFactors[]`** listing every other threshold breached:

| Precedence & Bucket | Mode A (`WVD*`-Only) & Mode B (`+ AMA Perf`) Criteria | Actionable Drill-Down Evidence |
|---|---|---|
| **1. `ControlPlaneOrService`** | `WVDErrors` present (`ServiceError == true` or `false`), `WVDAgentHealthStatus` unhealthy check, or `WVDAutoscaleEvaluationPooled` insufficient capacity | `ServiceError == true` builds a local-only support packet with `CorrelationId`; `ServiceError == false` maps `CodeSymbolic` to playbook |
| **2. `HostBound`** | **Mode B (`amaHostPerf == ok`):** `User Input Delay per Session(*)\Max Input Delay >= 500 ms` (`Poor` >= 500 ms, `Bad` > 2000 ms) **AND** (`ServerSkippedFramesPercentage >= 5` or `EncodingDelayOnServerInMs >= 100` or CPU `>= 85%` / `Available Mbytes < 1024` / `Avg. Disk Queue Length >= 2.0`).<br>**Mode A (`WVD*`-only fallback):** `ServerSkippedFramesPercentage >= 5` **OR** `EncodingDelayOnServerInMs >= 100` | Mode B: top processes from `User Input Delay per Process(*)\Max Input Delay`, `Users per core`, `% Committed Bytes in Use`, `Avg. Disk sec/Transfer`; Mode A: server-side frame drop & encoding latency series |
| **3. `NetworkBound`** | `EstRoundTripTimeInMs > 200` (degraded; `> 150` warning) **OR** `NetworkSkippedFramesPercentage >= 5` **OR** `EstAvailableBandwidthKBps < 1500` **OR** (`amaHostPerf == ok` and `RemoteFX Network(*)\Current UDP Bandwidth == 0` when Shortpath expected) | TCP vs. UDP fallback indicator, gateway/client OS correlation, `avd-linecheck` endpoint latency & STUN/TURN check |
| **4. `ClientBound`** | `ClientSkippedFramesPercentage >= 5` **OR** (`EndToEndDelayInMs >= 100` **AND** `(DecodingTimeOnClientInMs + RenderingTimeOnClientInMs) >= 0.6 * EndToEndDelayInMs`) | `ClientType`, `ClientVersion`, `ClientOS` cohort failure rate (outdated client build or high-resolution software-decode endpoint) |

### 4.3 Blast-Radius Incident Clustering
Group active errors and degraded sessions over the selected window (`1h`, `6h`, `24h`, `7d`) by `(HostPool, SessionHost, CodeSymbolic, primaryAttribution)` and rank by:
1. Unique affected users (`dcount(UserName)`),
2. Impact ratio (`degraded_or_failed / total_attempts`, requiring `total_attempts >= 5` or marked `low_sample_n`),
3. Recency / ongoing status (`WVDAgentHealthStatus` or last 15 minutes).

---

## 5. Multi-Screen UI Layout

Aligned with [Design System](design-system.md) ("one screen at a time, bottom line first in plain words, color only pairs with word and shape"):

1. **Incident Overview ("What is degraded right now?"):**
   - Top status row: `telemetryCoverage` + `_LogOperation` `OverQuota` check + active incident count.
   - Ranked incident rows showing plain-language verdict first (for example: high input delay across multiple users on a host pool alongside host CPU and disk queue saturation), attribution pill (`Host` / `Network` / `Client` / `Service`), and one-click drill-down.
2. **Session Waterfall & 4-Way Debugger:**
   - Operator search by `UserName` or `CorrelationId` (always available regardless of Developer Mode, kept strictly in-memory).
   - Displays end-to-end connection waterfall (`Started` -> `Connected` -> `Logon Phases` -> `In-Session Quality` -> `Completed/Error`) with `primaryAttribution` + `secondaryFactors[]` highlighted and correlated host `Perf` counters pinned to the exact session window.
3. **Host Pool Density & Autoscale Timeline:**
   - Per-host matrix of `Users per core`, P50/P95 `User Input Delay`, `WVDAgentHealthStatus` check failures, and `WVDAutoscaleEvaluationPooled` scaling evaluations on a shared time axis to separate noisy-neighbor VMs from autoscale starvation.
4. **Client, Transport & Endpoint Matrix:**
   - Cohort table by `ClientType`, `ClientVersion`, and `ClientOS` showing error rates, P95 RTT, and UDP vs. TCP transport share, paired with an import slot for `avd-linecheck` browser diagnostics.
5. **Telemetry Cost & DCR Tuner:**
   - Queries `_BilledSize` filtered strictly by **`_IsBillable == true`** to show per-table and per-counter daily **ingested volume (GB/day)** rather than guessing net workspace bill (since the workspace/billing-account `5 GB/mo` free grant requires Billing Account Reader outside `Log Analytics Reader` scope). Monetary estimates appear only when paired with live Azure Retail Prices (`pricing_get`) or pinned regional rate snapshots.
   - Marks `dailyQuotaGb` and PAYG headroom as `unknown` unless `C11`/ARM `Reader` data is attached.
   - Restricts DCR recommendations to `dataSources` counter/interval changes (for example disabling `User Input Delay per Process(*)` in `lab`), and warns explicitly that `transformKql` filters dropping `> 50%` of ingested data incur `Azure Monitor: Logs Processed GB` transformation fees when Sentinel is off ([Near-Zero SIEM Spec](near-zero-siem-spec.md)).

**Developer Mode (`.iconbtn.dev`):** Off by default. Plain-language labels and verdicts appear first; toggling Developer Mode reveals raw KQL queries, `CodeSymbolic` internals, table/column names, and `avd-ops` contract identifiers (`C11`, `C24`, `C26`), without blocking operator-initiated `CorrelationId` lookups in Screen 2.

---

## 6. Redacted AI Synthesis, Decision 0025 Guards, & `C24` Handoff (Stage 3)

1. **Optional, fail-open AI synthesis ([Decision 0025](knowledge/decisions/0025-unify-remediate-and-swarm-assistants.md)):**
   - Disabled by default and never auto-invoked on page load; requires an explicit operator `"Synthesize with AI"` click plus an in-session endpoint/key (stored in memory only, never in `localStorage` or repo files).
   - Endpoint validation enforces `HTTPS`-only URLs (rejecting HTTP, loopback `127.0.0.1`/`::1`/`localhost`, RFC 1918 private IPv4, link-local `169.254.0.0/16`, and IPv6 ULA hosts) and must match an enumerated CSP `connect-src` origin (or an operator-pinned same-origin proxy).
   - Displays the mandatory `"unshielded local BYO-LLM (redacted)"` badge whenever Azure AI Content Safety Prompt Shields (`F0`/`S0` quota-gated) is absent, enforces Decision 0025's **`F4` deterministic verdict-phrase filter**, caps generation at `max_completion_tokens <= 800`, and enforces a **`<= 20` calls/day** client-side circuit breaker with clean fallback on `401`/`403`/`429`.
2. **Strict prompt ceiling & typed payload:** Only a redacted `diagnostics-incident-summary/v1` JSON object (`<= 4,000` characters, containing anonymized tokens such as `<session-host>`, `<cohort-id>`, numeric percentiles, `CodeSymbolic`, and `telemetryCoverage` flags) leaves the browser. Free-text `Event`, process, and client strings are dropped unconditionally.
3. **Human-gated action exports (`C24` & local support packets):**
   - **Infrastructure / host / config fixes:** Export a read-only `C24` (`avd-remediation-plan/v1`) plan mapping validated target identifiers (`targetResourceId`, `plane`, `checkId`, `preflight`, `rollback`) with a **`15`-minute snapshot freshness TTL** and a mandatory **pre-execution live-state re-read** check before any downstream execution in `avd-remediate` / `avd-landing-zone`.
   - **Microsoft service faults (`ServiceError == true`):** Export a **local-only** support escalation summary (timestamps, region, host pool class, `CodeSymbolic`, `CorrelationId`) for the operator's ticket; `CorrelationId` never leaves the browser to Stage 3 or persistent storage.

---

## 7. Delivery Phases, Repo Ownership, Sandbox Teardown, & Verification

| Phase | Scope & Repo Home | Gate / Status |
|---|---|---|
| **Phase 0 (Portable KQL Pack)** | 3 consolidated read-only KQL queries (Logon Waterfall + `_LogOperation` coverage, Ordered 4-Way Lag Attribution + Blast-Radius Clustering, `_IsBillable` Ingestion Audit) + sanitized fixture tests in `avd-current-state` / `avd-assess` | Can ship as read-only query helpers after core checks; zero UI or write risk |
| **Phase 1 (Offline Bundle Portal)** | Standalone static 5-screen SPA (`avd-remediate/site/diagnostics/`, zero runtime server dependency on `scripts/server.mjs`) accepting `<= 25 MB` KQL JSON/CSV exports + `C11` + `avd-linecheck` | **Parked** per [Decision 0034](knowledge/decisions/0034-consolidate-control-planes-and-park-layers.md) until `avd-landing-zone` / `avd-current-state` core deploy, drift, and recovery drills pass |
| **Phase 2 (Direct MSAL + Stage 3)** | Portal-specific Entra MSAL (`PKCE`, memory-only cache, `Data.Read` scope, `C26` `logAnalyticsApi`) + optional Stage 3 BYO-LLM adapter | **Parked** behind Phase 1 + additive `C26` endpoint PR + live sandbox cost/teardown gate (`go batch <id> $<total>`) |

### Phase 2 Live Sandbox Cost & Teardown Binding
Any live Phase 2 validation run must follow [Near-Zero SIEM Spec](near-zero-siem-spec.md) §3.3–3.4 and [Never Leave the Meter Running](never-leave-the-meter-running.md): preflight Cost Management budget + `standing-cost-ledger.json` / `run-cost.json` ceiling before `go batch <id> $<total>`, `-KeepRunning <until>` auto-expiry guard, and manifest-driven teardown covering sandbox session hosts, workspaces, DCRs, and any Azure OpenAI / Content Safety resources followed by a post-teardown zero-orphan verification.

### Falsifiable Acceptance Checks (Before Implementation Ships)
- **Non-circular attribution & sparse-telemetry suite:** Golden + negative + multi-fault overlapping + anonymized real captured telemetry fixtures covering `>= 12` scenarios (FSLogix lock, GPO stall, host CPU saturation, disk queue stall, Mode A `WVD*`-only host fallback, TCP fallback/high RTT, client decode drop, multi-fault host+network overlap, `ServiceError == true`, `OverQuota` cap, `WVDConnectionGraphicsDataPreview` `disabled_unverified` vs. `no_degraded_events_observed`, and `insufficient_baseline` `n < 10`) must achieve exact expected `primaryAttribution` + `secondaryFactors[]` without mislabeling missing data as healthy.
- **Zero-leak & untrusted-input security suite (pure Node/JS tests):** Adversarial fixtures with `DOMAIN\user`, single-label `Computer`, `C:\Users\<name>`, UPNs, GUIDs, IPv4/IPv6, SAS/bearer tokens, `__proto__` payloads, CSV formula cells (`=CMD|...`), HTML/XSS payloads in process/client fields, and KQL-injection strings (`' | union *`) must emit zero matches on JS leak assertions, zero DOM HTML injection, safe CSV escaping, and hard rejection of malformed KQL inputs.
- **API budget, MSAL, & CSP tests:** Mocked MSAL query driver enforces Auth Code + PKCE, `cacheLocation: "memory"`, `Data.Read`-only scope, `<= 3` initial requests (`<= 5` `$batch` sub-queries), `AbortController` cancellation, HTTP `202` polling, and `429`/`504` backoff; `<meta>` CSP check rejects inline scripts/styles, `unsafe-eval`, and `connect-src https:`; layout passes `390px` and `1440px` checks in light and dark themes.

---

## 8. Red-Team Review

Reviewed via 3-lens adversarial `red-team-workflow` (Security & Privacy, Cost & Meters, Contracts & Rigor; **0 CRITICAL, 7 HIGH, 5 MEDIUM, 0 LOW**), with all 12 findings resolved in this revision:

1. **Attribution overlap, thresholds, & `Perf` vs. `dailyQuotaGb` conflict (`HIGH`, resolved §2.5, §3.1, §4.1–4.2):** Replaced mutually-exclusive claims with ordered `primaryAttribution` + `secondaryFactors[]`, pinned numeric thresholds and verified `WVDConnectionGraphicsDataPreview` columns, added Mode A `WVD*`-only host fallback, gated `Perf` / `User Input Delay per Process(*)` off when `dailyQuotaGb <= 0.05`, added `n >= 10` baseline floor, `15m` incomplete-session rule, `10m` UTC skew tolerance, and `_ResourceId`/FQDN `Perf.Computer` join disambiguation.
2. **MSAL PKCE, OAuth2 scope pinning, & token caching (`HIGH`, resolved §2.1):** Mandated Auth Code + PKCE, `cacheLocation: "memory"`, exact `redirectUri`, `Data.Read`-only scope (forbidding `management.azure.com/user_impersonation`), and table-level RBAC guidance.
3. **CSP / BYO-LLM `connect-src` contradiction & `portal-engine-spec.md` alignment (`HIGH`, resolved §2.2, §6.1, §7):** Completed CSP directives, forbade `connect-src https:`, enforced HTTPS-only non-private endpoint validation + in-memory key storage, and placed the Phase 2 MSAL/REST adapter outside `site/assets/engine/`.
4. **External spec & repo-ownership conflicts (`HIGH`, resolved §2.7, §5, §6.3, §7):** Removed out-of-scope DoD references, specified an additive `C26` `logAnalyticsApi` extension, clarified `avd-current-state`/`avd-assess` (Phase 0) vs. parked static `avd-remediate/site/diagnostics/` (Phase 1/2), fixed Screen 2 search vs. Developer Mode visibility, and added `C24` schema mapping + `15m` TTL + live re-read.
5. **KQL injection & untrusted import hardening (`HIGH`/`MEDIUM`, resolved §2.2–2.3, §7):** Added structural GUID/regex allowlists and literal character rejection before KQL interpolation, `textContent`-only DOM rendering, prototype-safe JSON parsing, CSV formula escaping, and `<= 25 MB` upload limits.
6. **Non-circular `telemetryCoverage` & verification (`HIGH`, resolved §3.2, §7):** Unified the coverage enum (`disabled_unverified` vs. `no_degraded_events_observed`) and expanded Section 7 tests to negative, multi-fault, and anonymized real telemetry cases.
7. **Phase 2 sandbox teardown, TTL, & cost ceiling (`HIGH`, resolved §7):** Bound live sandbox runs to `near-zero-siem-spec.md` §3.3–3.4 teardown, `-KeepRunning`, zero-orphan checks, and cost ledgers.
8. **Stage 3 prompt injection, `redact.js`, Decision 0025, query budget, & `_BilledSize` math (`MEDIUM`, resolved §2.4–2.6, §5.5, §6.1–6.2):** Dropped free-text fields from Stage 3, added JS leak rules (`DOMAIN\user`, single-label hostnames, `C:\Users\<name>`), enforced Decision 0025 (`F4`, click gate, unshielded badge, `<= 800` tokens, `<= 20` calls/day, Prompt Shields F0/S0 gating), consolidated initial queries (`<= 3` / `<= 5` `$batch` + `AbortController` + `202` + truncation flags + `Basic`/`Aux` gate), filtered `_BilledSize` on `_IsBillable == true`, and added `transformKql` `> 50%` fee + `unknown` quota headroom guards.
