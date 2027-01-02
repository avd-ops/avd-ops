# Agentic Five-Portal Admin Workbench Specification

> [!WARNING]
> **Community research project. Use at your own risk. No warranty.**
>
> - Personal research project, not affiliated with, endorsed by, or supported by the author's employer or Microsoft.
> - Provided "as is" under the MIT License. Test write actions first in a dedicated lab tenant.
> - **Status:** Accepted (`2027-01-01`, companion to [ADR 0086](knowledge/decisions/0086-agentic-five-portal-admin-workbench.md)). Phases 1-3 merged in `avd-toolkit`; live Azure spend remains gated by explicit `go batch`.

## 1. Purpose, Naming, Amendments, and Repo Boundaries

- **Product name:** **AVD Workbench** — subtitle *"Agentic Microsoft Admin Workbench: Azure · Entra · Intune · M365 · PAC · AVD"*. Existing URLs (`https://workbench.avd-ops.app/`) and paths (`avd-toolkit/workbench/`, `avd-toolkit/portals/workbench/`) stay unchanged.
- **Plane taxonomy:** Five Microsoft admin control planes (`azure`, `entra`, `intune`, `m365`, `power-platform`) plus **`avd`** as a first-class domain pack over Azure Virtual Desktop. All UI pills, Posture payloads, and adapters use these exact six keys consistently (`avd` is a domain pack key alongside the five control planes, not a separate Microsoft cloud).
- **Repo ownership:** `avd-ops` holds ADR 0086, this spec, and prior-art notes; `avd-toolkit/workbench/` + `avd-toolkit/portals/workbench/` hold runtime code, connectors, schemas, and UI; `avd-inspect` remains physically isolated and strictly read-only (zero write scopes ever added).
- **Declared amendments and alignments:**
  - **ADR 0055 §1, §2, and §4 amendment:** Expands ADR 0055 strictly for Tier 1 Local Desktop zero-spend routine L2 execution (modifying §2's zero-in-UI-write rule locally while keeping Tier 2 Hosted strictly zero-write), five-plane scope, `ui://` MCP Apps parity, and additive envelope-wrapped schemas: 8 → **13** in Phase 1 (`tenant-profile/v1`, `five-plane-posture/v1`, `entity-360/v1`, `local-l2-plan/v1`, `local-l2-execution/v1`), **14** in Phase 2 (`witness-verdict/v1`), and **15** in Phase 3 (`clickops-runbook/v1`). Tier 2 Hosted ACA invariants remain unchanged.
  - **`C26` cloud enum reconciliation:** Maps `C26` `commercial` ↔ `commercial` and `C26` `usgov` ↔ `usgov-gcc | usgov-gcchigh | usgov-dod`.
  - **Guardrail 6 & ADR 0044 scoped alignment:** Tier 0 demo and Tier 2 Hosted remain 100% browser-accessible. Every cataloged API/CLI action emits a standalone Cloud Shell / local `pwsh 7` backup command. Tier 1 local execution, local WAM/broker sessions, and Phase 3 local Playwright ClickOps runbooks are explicitly scoped local-workstation capabilities.
  - **ADR 0081 extension:** Extends lockfile-pinned `microsoft/playwright` (`Apache-2.0`) to Phase 3 HITL-gated ClickOps runbooks (`apiGap: true` escape hatch) with zero LLM driving the browser at runtime.

## 2. Runtime & Risk-Tiered Write Boundary

| Runtime Tier | Host / Auth | Read Posture | Write Posture |
| :--- | :--- | :--- | :--- |
| **Tier 0** (Demo) | Static `workbench.avd-ops.app` (`?sim=1`) | Synthetic fixtures only | Simulated preview only (zero real writes) |
| **Tier 1** (Local Daily Driver) | Python 3.11+ loopback `127.0.0.1:<random-port>` PWA | Live 5-plane reads via local broker / BYO Public Client | **Zero-spend routine `L2-Light` & `L2-Standard` only**, deterministic zero-LLM commit path with human confirm; `L3`, `runCommand`, and spend-bearing ops strictly `403` / out-of-band |
| **Tier 2** (Hosted ACA) | Easy Auth ACA (`tokenStore: false`, `maxReplicas: 1`) | Fail-closed `agent_api`/MCP reads (ADR 0055 §1–§2, ADR 0075) | **Strictly zero-write** (zero browser tokens, zero UI RBAC/secrets, blocked `/.auth/me`) |

- **L0:** Autonomous `$0` reads (control-plane GETs, ARG, Analytics KQL, Entity 360).
- **L1:** Alert-only non-LLM containment observer (ADR 0047); zero trigger button in UI.
- **L2-Light (Tier 1 only, zero-spend):** Reversible, non-destructive, single-entity op; 1-click explicit confirm in Right Pane after diff view.
- **L2-Standard (Tier 1 only, zero-spend):** Reversible or bounded-impact state change; **typed target confirmation** (immutable target ID(s), and verb `add`/`remove` for dual-target ops).
- **L3 / destructive / `runCommand` / spend-bearing (all tiers):** Tenant-wide settings, directory role/RBAC, Conditional Access/policy mutations, wipe/retire/delete, VM `runCommand` (`avd.host.restart-agent`), and all spend-bearing operations (including `azure.vm.start`) — **never** an in-UI Execute button; strictly `403` on `/api/local/execute` and routed out-of-band (`go batch`, PR, CLI/Cloud Shell, ITSM).
- **Tier 2 Hosted gates (ADR 0055 & ADR 0075):** Phase 3 Hosted 5-plane read-only Posture stays exclusively behind `agent_api`/MCP with `appLogsConfiguration.destination == 'none'`, `0.05 GB/day` LA cap, `<= $1.00/mo` `standing-cost-ledger.json`, reaper gates, and zero sovereign data routed through commercial paths.

## 3. Three-Surface Parity (Workbench UI ↔ AI Harness MCP ↔ CLI / Cloud Shell)

One shared Python core (`avd-toolkit/workbench/`) backs three thin surfaces so adopters run the same workflows in the Workbench UI, their MCP-capable AI harness of choice (Antigravity, Claude Desktop/Code, Codex, OpenCode, VS Code, Cursor, GitHub Copilot, M365 Copilot), or standalone CLI/Cloud Shell:

1. **Workbench UI:** Tier 1 loopback PWA (full L0 + zero-spend Tier 1 L2) and Tier 0/2 read-only shells.
2. **AI Harness MCP (`avd-swarm-mcp`):** Local `stdio` (`$0` hosting) and hosted Streamable HTTP (`MCP 2026-07-28` + static `ui://` cards). Reads, Posture, Entity 360, diffs, and `propose_change` match the UI 1:1. **Zero-LLM commit invariant:** `stdio` MCP stays strictly read/propose-only (`approvable: false`, Reader-only auth). Calling `propose_change` returns a signed `local-l2-plan/v1` payload carrying `planHash64` plus two human confirmation handoffs:
   - Loopback UI deep link: `http://127.0.0.1:<port>/#plan/<planHash64>` (opens the plan directly in the Right Pane diff/gate).
   - Local CLI confirmation: `avd-workbench execute --plan-hash <64-hex>`.
   - *Future optional path:* Client-enforced `MCP 2026-07-28` interactive elicitation only on harnesses verified to collect confirmation outside the LLM context.
3. **Standalone Cloud Shell / Local CLI Backup (`avd-workbench` & `F1` blocks):** Every cataloged read, Entity 360 query, zero-spend L2 action, and out-of-band L3/spend action emits a deterministic, standalone `az` / `pwsh 7` / `Microsoft.Graph` / `pac` / `m365` command block validated with `F1` (`templateSha256` + `renderedSha256`, rejecting `'`, newlines, C0/C1, bidi, Tag, and zero-width characters). Standard REST/Graph/ARM/CLI backups run in Azure Cloud Shell or local `pwsh 7`; WAM/interactive browser auth and Phase 3 Playwright ClickOps runbooks require the adopter's local workstation.

## 4. Zero-LLM Commit Path & Hardened `POST /api/local/execute` Gate

1. **Structural separation:** LLM prompts and MCP servers can invoke `propose_change` only. No commit/execute tool is exposed to any model or `stdio` MCP server.
2. **Hardened loopback guards:** `POST /api/local/execute` requires:
   - Runtime strictly equals Tier 1 loopback (`127.0.0.1:<port>`, exact `Host` header, CORS disabled).
   - **60-second `#fragment` boot token** (`>= 256`-bit CSPRNG, single-use) exchanged once for an `HttpOnly; SameSite=Strict` session cookie and immediately cleared via `history.replaceState`. *Documented browser boundary:* `SameSite` cookies are not port-scoped on `127.0.0.1`; isolation relies on exact `Host`, exact `Origin`, session-HMAC `X-AVD-CSRF`, disabled CORS, and single-user workstation isolation.
   - **Multi-session Windows guard:** Detect multi-session/shared Windows hosts at startup and refuse to launch unless per-user loopback isolation is confirmed.
   - Active `profileId`, `cloud`, and `tenantHash` match the plan's bound profile; cross-profile plans return `409`.
   - **RFC 8785 JCS canonical 64-hex `planHash64`:** Recomputed server-side from canonical JSON covering `profileId`, `cloud`, `tenantHash`, `operator`, `catalogHash`, `actionId`, `targetRef`, `params`, and `beforeState`. Verified with **constant-time full 64-hex equality** (no prefix matching anywhere; any mismatch returns `409`).
   - **Freshness, replay, and concurrency guards:** Short `expiresAtUtc` (`<= 15 min`), single-use `jti` / `idempotencyKey` (replayed `jti` returns `409`), per-target in-process mutex lock, and `ETag` / `If-Match` where supported by the target API.
   - Action catalog lookup confirms `riskTier in {"L2-Light", "L2-Standard"}` and `spendClass == "zero"`; any `L3`, destructive, `runCommand`, spend-bearing, or unknown action returns `403`.
   - **Fresh live precondition re-read** right before mutation (`unknown` == fail/blocking).
   - **`L2-Standard` typed confirmation:** Exact server-side match after NFKC normalization, rejecting bidi, zero-width, and control characters. Dual-target actions (`entra.group.member-change`, `m365.user.license-change`) require **immutable target ID(s) plus the action verb (`add`/`remove`)**.
3. **Pre-dispatch audit & post-write verify:** Before calling the mutating API, append a **pre-dispatch intent marker** to the per-profile local JSONL log (`0600` on POSIX, owner-only NTFS ACL on Windows; refuse symlinks, junctions, and ADS). Execute via deterministic adapter call, immediately perform a fresh read-only GET to verify state, and append the terminal `local-l2-execution/v1` record with `operator`, `tenantHash`, `planHash64`, `jti`, before/after summary, `verifyStatus` (`verified | mismatch | pending | timed-out | unknown | failed`), and typed `rollbackRef`.

## 5. Hybrid `PlaneAdapter` Fabric, Pinned MCP Federation & Process Safety

Each plane implements a shared Python protocol: `plane_id`, `health()`, `posture()`, `search(query, entity_types, timeout_s)`, `get_entity_360(entity_ref)`, `preview_action(action_id, target, params)`, `emit_cli_backup(plan)`, and `execute_local_l2(verified_plan)`.

| Plane | Deterministic UI / Sovereign Transport (0 tokens) | Optional Upstream MCP (Phase 2, Pinned Read-Only) |
| :--- | :--- | :--- |
| `azure` | Azure Resource Graph (`az graph query`) + ARM REST `GET`/`POST` | `microsoft/mcp` (`--read-only`, frozen tool allowlist) |
| `avd` | Domain pack over ARM `Microsoft.DesktopVirtualization/*` + Analytics KQL | `microsoft/mcp` (`virtualdesktop`, `monitor`, `kusto` allowlist) |
| `entra` | Microsoft Graph REST (`/v1.0/users`, `/groups`, `/identity/conditionalAccess`, `/servicePrincipals`, `/directoryRoles`) | Microsoft MCP Server for IT Admins (Commercial opt-in only) / `merill/lokka` (wrapped read-only) |
| `intune` | Microsoft Graph REST (`deviceManagement/managedDevices`, `deviceCompliancePolicies`, `configurationPolicies`) | IT Admins MCP (read-only Intune, Commercial opt-in only) |
| `m365` | Microsoft Graph REST (`subscribedSkus`, `serviceAnnouncement/healthOverviews`) + UTCM (Commercial) + `m365` CLI | `pnp/cli-microsoft365-mcp-server` (MIT, pinned read-only allowlist) |
| `power-platform` | BAP REST (`scopes/admin/environments`) + `pac admin` CLI + ARM `enterprisePolicies` | Built-in `pac` CLI MCP server (pinned read-only allowlist) |

- **Positive tool allowlists & version pins:** Every attached upstream MCP requires a pinned package/binary version and an explicit positive read-only tool allowlist enforced inside Workbench's gateway before exposure. `microsoft/mcp --read-only` still requires a frozen tool allowlist; **`merill/lokka` is write-capable upstream** and must be wrapped behind a read-only allowlist; remote `mcp.svc.cloud.microsoft/admin` requires explicit per-profile Commercial opt-in. No upstream MCP write bypasses the local L2 gate or L3 ban.
- **Input & subprocess hardening:** Validate all IDs against strict UUID or canonical ARM-ID regexes; construct URLs strictly from hard-coded templates (never concatenating untrusted path segments); invoke CLIs with `shell=False`, argv-only lists safe against Windows `.cmd` argument injection (reject leading `-` values or insert `--`), and a minimal allowlisted child environment (never passing unrelated host secrets); parameterize all KQL and OData queries.
- **Rate limits & meter disclosure:** Enforce a client-side `100 req/min/user` limiter on IT Admins MCP. Disclose that `MicrosoftGraphActivityLogs` emits Log Analytics ingestion charges if enabled in the operator's tenant. Apply ADR 0074 USGov retail pricing parity when displaying cost context for sovereign profiles.

## 6. Cloud-Aware Single-Active-Tenant Profiles & Sovereign Endpoints

One active profile at a time prevents cross-tenant mixups. Persisted profile metadata (`tenant-profile/v1`) holds zero secrets and **never persists `byo-cloud`**.

| Capability / Setting | Commercial | USGov GCC | USGov GCC High | USGov DoD |
| :--- | :--- | :--- | :--- | :--- |
| **`C26` mapping** | `commercial` | `usgov` | `usgov` | `usgov` |
| **Entra Login Authority** | `login.microsoftonline.com` | `login.microsoftonline.com` | `login.microsoftonline.us` | `login.microsoftonline.us` |
| **ARM Endpoint & Audience** | `https://management.azure.com/` | `https://management.azure.com/` | `https://management.usgovcloudapi.net/` | `https://management.usgovcloudapi.net/` |
| **Microsoft Graph Endpoint** | `https://graph.microsoft.com` | `https://graph.microsoft.com` | `https://graph.microsoft.us` | `https://dod-graph.microsoft.us` |
| **Power Platform BAP Endpoint & Audience** | `https://api.bap.microsoft.com` | `https://gov.api.bap.microsoft.us` | `https://high.api.bap.microsoft.us` | `https://api.bap.appsplatform.us` |
| **`az cloud` Name** | `AzureCloud` | `AzureCloud` *(M365/PP GCC pairs with Azure Commercial)* | `AzureUSGovernment` | `AzureUSGovernment` |
| **`pac` CLI Cloud Flag** | `Public` | `UsGov` | `UsGovHigh` | `UsGovDod` |
| **IT Admins MCP** | Supported (opt-in) | Unsupported (`global` only) | Unsupported | Unsupported |
| **Graph UTCM** | Supported | Unsupported (`global` only) | Unsupported | Unsupported |

*Note: Secret/Top Secret clouds are omitted from automation assumptions; verify endpoints directly with the Microsoft account team. Switching profiles immediately clears in-memory caches, invalidates pending confirm tokens/plans, rotates the session CSRF HMAC key, and updates the top-bar cloud/profile badge.*

## 7. Brokered Zero-Secret Tier 1 Auth

- **`cli-broker` (default):** Acquires short-lived tokens from existing local `az`/WAM, `pac`, `m365`, or MSAL sessions. *Honest disk-cache boundary:* the underlying CLIs maintain their own OS-protected disk token caches; **Workbench's own process holds tokens strictly in memory** (zero Workbench disk token cache, zero browser/DOM/cookie/audit/LLM exposure).
- **Per-profile CLI isolation:** Isolate `AZURE_CONFIG_DIR` (and equivalent `pac`/`m365` config directories) per `profileId` so switching tenants never leaks cached sessions across profiles.
- **`byo-public-client` (optional per profile):** Operator-consented Entra Public Client (MSAL interactive/WAM + PKCE) using a **dedicated loopback OAuth callback URI/port** (fixed registered loopback port or RFC 8252 `http://localhost` callback) distinct from the PWA's random port (`127.0.0.1:<random-port>`). Read scopes default-on; L2 write scopes are requested strictly on opt-in/step-up.
- **JWT & cross-CLI verification:** Before any call, validate JWT `tid`, `oid`, cloud-matched `iss`, `aud`, `exp`, `nbf`, and `scp`/`roles` in memory (never log tokens), and confirm live `tid` and cloud equality across all active CLI/broker adapters.
- **Least-privilege scopes & compensating control:** M365 license ops use **`LicenseAssignment.ReadWrite.All`** (not `User.ReadWrite.All`). Intune `syncDevice` requires `DeviceManagementManagedDevices.PrivilegedOperations.All` (the sole Graph scope permitting `syncDevice`, which also covers `wipe`/`retire`/`delete`); Workbench acquires it strictly as an **ephemeral per-action step-up token discarded immediately after `syncDevice`** and documents this explicitly as an executor compensating control, not an IdP RBAC boundary.
- **Auth challenge mapping:** Surface Conditional Access (`claims`), Continuous Access Evaluation (`cp1`), and inactive PIM role elevation responses explicitly with actionable out-of-band remediation hints.

## 8. Mission + Universal Entity 360 UX

- **3-pane shell (`avd-toolkit/portals/workbench/`):** Left Rail adds plane filter pills (`All | Azure | Entra | Intune | M365 | PAC | AVD`) + 5-plane Inbox signals; Center Canvas keeps command thread (`/` commands + Stage 0–2 retrieval + optional AI); Right Pane hosts **Entity 360**, Mission, Posture/Drift, Plan & Gate, Witness Verdict (Phase 2), and Evidence.
- **`Ctrl+K` Universal Entity 360 bounds:** Cross-plane 0-token fan-out search with **`>= 300 ms` input debounce**, **`4 s` per-plane timeout**, **`$top <= 25`**, **`max_pages <= 2`**, and **`429`/`Retry-After` exponential backoff** (partial plane degradation allowed). Opens one correlated card for **User**, **Device**, **Group**, **Azure/AVD Resource**, or **PAC Environment** with 0-token quick actions wired to the local diff/gate and `F1` CLI backup copy button.
- **UI guardrails & budgets:** Zero-build JS/CSS with SHA-384 SRI, CSP Level 3 (`require-trusted-types-for 'script'; trusted-types default`, zero `innerHTML`/inline `<script>`/`<style>`), zero root `sw.js`, **`<= 80 KB` gz initial JS shell / `<= 350 KB` gz total transfer**, WCAG 2.2 AA, and `390/1023/1024/1199/1200 px` breakpoints.

## 9. Pluggable Tier 1 AI Modes & Phase 2 Cross-Family Witness Gate

### Tier 1 AI Modes

1. **`deterministic` (default, 0 tokens):** Full 5-plane UI, Posture, `Ctrl+K` search, Entity 360, `F1` backups, and zero-spend L2 actions run with zero AI calls.
2. **`local-ollama`:** Strictly validates `http` scheme + literal `127.0.0.1` or `[::1]` host only; rejects userinfo and HTTP redirects; sets `trust_env=False` (ignoring proxy env vars). Raw local context stays on the workstation; `F1`/`F4` UX guards still apply.
3. **`byo-cloud` / external MCP harness (default OFF, per-session only):** Never persisted sticky in `tenant-profile/v1`. Requires explicit per-session runtime opt-in, allowlist egress (`llmEgress: allowed` fields only), per-session 256-bit HMAC pseudonymization, `F1`/`F4`/`F5`, Prompt Shields `enforce` mode, and `secops_triage_reserved_f0=1500` when hosted/cloud AI runs. API keys live in OS keyring/env only (never browser storage).

### Phase 2 Cross-Family Witness Gate (`witness-verdict/v1`)

Generalizes `avd-toolkit/workbench/docs/outside-observer-spec.md` §2 Layer 3 into Tier 1 local and Tier 2 hosted workflows using provider-agnostic adapters:

- **Deterministic-first:** Hard policy invariants (`planHash64`, preconditions, spend/RBAC/canary exclusions, cloud bounds) execute **first** and can never be overridden by any LLM.
- **Cold isolation:** The witness model (independent model family or provider) receives **only** the redacted `local-l2-plan/v1`, live before-state, blast-radius diff, and rendered CLI/runbook hash — **never** the proposing model's chat history or rationale.
- **Pluggable witness adapters:** Supports two distinct local Ollama model families, local Ollama + BYO cloud, or two independent BYO cloud/CLI providers.
- **Coverage:** Configurable policy (`optional | required`) defaulting to `required` for risky `L2-Standard` actions (`entra.user.revoke-sessions`, `entra.group.member-change`, multi-target batches), ClickOps runbooks, and `L3` plans/decisions, plus an on-demand *"Second Opinion"* trigger across UI, CLI, and MCP.
- **Fail-closed dissent:** Witness returns `approve | warn | dissent | error` with `factChecks[]`, `missedRisks[]`, and `preconditionGaps[]`. Any `dissent` (or `error`/timeout when `witnessPolicy: required`) blocks 1-click confirmation, renders side-by-side in UI/CLI/MCP, and requires plan revision or explicit typed human override.
- **Sovereign & egress boundary:** Cloud witnesses obey per-session `byo-cloud` + `llmEgress: allowed` HMAC redaction (never `raw-local`). Sovereign cloud profiles default to local-only multi-model witnesses or approved sovereign Azure OpenAI endpoints.

## 10. Phase 3 HITL-Gated Playwright ClickOps Runbooks (`clickops-runbook/v1`)

- **Strict API-first gate:** ClickOps runbooks are allowed **only** for documented `apiGap: true` portal actions verified to lack an official Graph/ARM/BAP/CLI API, carrying an `apiRecheckAfter` date to retire the runbook once Microsoft ships an API.
- **Zero-LLM deterministic execution (extends ADR 0081):** Uses lockfile-pinned `microsoft/playwright` (`Apache-2.0`). An LLM may assist authoring offline, but **never drives the browser at runtime**. Runbooks use semantic accessibility-tree selectors (`getByRole` / `getByLabel`), SHA-256 pinned digests (`runbookSha256`), and `C26` cloud-pinned portal URL allowlists: Azure (`portal.azure.com` Commercial/GCC, `portal.azure.us` GCC High/DoD), Entra (`entra.microsoft.com` Commercial/GCC, `entra.microsoft.us` GCC High/DoD), Intune (`intune.microsoft.com` Commercial/GCC, `intune.microsoft.us` GCC High/DoD), M365 Admin (`admin.microsoft.com` Commercial/GCC, `portal.office365.us` GCC High, `portal.apps.mil` DoD), and Power Platform Admin Center (`admin.powerplatform.microsoft.com` Commercial, `gcc.admin.powerplatform.microsoft.us` GCC, `high.admin.powerplatform.microsoft.us` GCC High, `admin.appsplatform.us` DoD).
- **Tier 1 local headed browser only (never Tier 2 Hosted):** Reuses the operator's authenticated browser context or paused, uncaptured DOM sign-in per ADR 0081 §4 (zero stored passwords or exported cookies).
- **Two-stage HITL flow:**
  1. **Preview:** Read-only navigation to the target blade, asserting the active tenant/cloud header matches the profile, capturing a redacted pre-change DOM/screenshot snapshot, and pausing.
  2. **Approval & Commit:** After explicit human confirmation (`L2-Standard` typed target or `L3` explicit step confirmation, plus Phase 2 Witness Gate), Playwright executes the pinned commit steps, asserts post-change DOM state, and logs `rawArtifactSha256` vs `redactedArtifactSha256` to the local audit record.
- **Fail-closed on drift:** Any selector miss, unexpected origin, or tenant-banner mismatch aborts **before** clicking commit and presents the human-readable `manualFallbackSteps[]` embedded in the same runbook.

## 11. Additive Contract Schemas (Envelope-Wrapped, `additionalProperties: false`)

All seven additive schemas wrap inside `envelope.v1.schema.json` and pass `egress.py` redaction whenever leaving `127.0.0.1`:

1. **`tenant-profile/v1` (Phase 1):** `profileId`, `label`, `cloud`, `badgeColorToken`, `authMode`, `publicClientId?`, `enabledPlanes[]`, `aiMode` (`deterministic | local-ollama`; zero sticky `byo-cloud`, zero secrets).
2. **`five-plane-posture/v1` (Phase 1):** per-plane `{ status, collectedAtUtc, gapCount, degradedReason?, summaryCounters }` across `azure`, `avd`, `entra`, `intune`, `m365`, `power-platform`.
3. **`entity-360/v1` (Phase 1):** `entityType` (`user | device | group | azure-resource | pac-environment`), `opaqueRef`, `planeSections{}` with explicit `status` enum `ok | missing-scope | missing-license | unsupported-cloud | timeout`.
4. **`local-l2-plan/v1` (Phase 1):** `planId`, `planHash64`, `profileId`, `cloud`, `tenantHash`, `operator`, `catalogHash`, `actionId`, `riskTier`, `targetRef`, `params`, `beforeState`, `preconditions[]`, `cliBackup` (`templateSha256`, `renderedSha256`, `command`), `handoff` (`loopbackUrl`, `cliConfirmCommand`), `expiresAtUtc`, `jti`, `approvable`.
5. **`local-l2-execution/v1` (Phase 1):** `executionId`, `jti`, `profileId`, `cloud`, `tenantHash`, `operator`, `planHash64`, `actionId`, `riskTier`, `targetRef`, `preconditionStatus`, `beforeSummary`, `afterSummary`, `verifyStatus` (`verified | mismatch | pending | timed-out | unknown | failed`), `rollbackRef` (`{ actionId?, params?, manualHint }`), `executedAtUtc`.
6. **`witness-verdict/v1` (Phase 2):** `witnessId`, `planHash64`, `verdict` (`approve | warn | dissent | error`), `deterministicGatePassed`, `modelFamily`, `providerType` (`local-ollama | byo-cloud | external-cli`), `egressMode` (`redacted | local-only`), `factChecks[]`, `missedRisks[]`, `preconditionGaps[]`, `evaluatedAtUtc`.
7. **`clickops-runbook/v1` (Phase 3):** `runbookId`, `runbookSha256`, `apiGap` (`true`), `apiRecheckAfter`, `plane`, `riskTier`, `allowedOriginsByCloud{}`, `previewAssertions[]`, `commitSteps[]`, `verifyAssertions[]`, `manualFallbackSteps[]`, `rawArtifactSha256?`, `redactedArtifactSha256?`.

## 12. Phase 1 Flagship Action Catalog, Exclusions & Phased Gates

### Seven Flagship Zero-Spend Tier 1 L2 Actions

| Action ID | Plane | Tier | Call / Least-Privilege Scope | Guards, Verify & Rollback |
| :--- | :--- | :--- | :--- | :--- |
| `entra.user.revoke-sessions` | `entra` | `L2-Standard` | `POST /users/{id}/revokeSignInSessions` (`User.RevokeSessions.All`) | Typed UPN/immutable ID; break-glass & self-lockout guard; warn ~1h live access-token window; confirm `signInSessionsValidFromDateTime` advanced (non-reversible) |
| `entra.group.member-change` | `entra` | `L2-Standard` | `POST`/`DELETE /groups/{id}/members/$ref` (`GroupMember.ReadWrite.All`) | Typed immutable group+user IDs + verb `add`/`remove`; blocks `isAssignableToRole`, dynamic, CA/PIM/RBAC/licensing, and `onPremisesSyncEnabled` groups; re-GET membership; inverse toggle |
| `intune.device.sync` | `intune` | `L2-Light` | Hard-coded `POST https://{graphHost}/v1.0/deviceManagement/managedDevices/{uuid}/syncDevice` (`DeviceManagementManagedDevices.PrivilegedOperations.All` ephemeral step-up) | Strict UUID regex; token discarded immediately after call (compensating control); poll `lastSyncDateTime`; no-op rollback |
| `m365.user.license-change` | `m365` | `L2-Standard` | `POST /users/{id}/assignLicense` (**`LicenseAssignment.ReadWrite.All`**) | Typed immutable user ID + SKU + verb; check `subscribedSkus` spare seats (`enabled - consumed >= 1`), `usageLocation`, security-SKU removal block; prepaid reassignment only; re-GET `assignedLicenses`; inverse toggle |
| `avd.host.toggle-drain` | `avd` | `L2-Light` | `PATCH` `allowNewSession` (Desktop Virtualization Contributor / custom drain role) | Autoscale standby-VM double-billing notice, optional drain TTL, `avd-security-canary=true` / `avd-quarantine-hold=true` exclusions; re-GET `allowNewSession`; flip boolean |
| `azure.vm.deallocate` | `azure` | `L2-Standard` | `POST .../deallocate` (custom role: `deallocate/action` + read/`instanceView` only) | Active-session/drain check, canary/hold exclusions, residual disk/public-IP billing disclosure; poll `instanceView`; out-of-band start command in `rollbackRef.manualHint` |
| `pac.env.toggle-admin-mode` | `power-platform` | `L2-Standard` | `pac admin set-runtime-state` (Power Platform Admin) | Typed environment ID; `shell=False` argv-only execution; re-read `runtimeState`; flip back |

### Hard-Excluded Out-of-Band Actions (`403` on `/api/local/execute`, emit `F1` CLI/Cloud Shell backup)

- **`azure.vm.start`** (spend-bearing — emits `writtenCostEstimate`, `go batch` gate, TTL reaper, and standalone CLI/Cloud Shell command).
- **`avd.host.restart-agent`** (`virtualMachines/runCommand/action` / `NT AUTHORITY\SYSTEM` per ADR 0055 §2 — emits pinned CLI/Cloud Shell command).
- **L3 & destructive actions:** Intune `wipe`/`retire`/`delete`, Entra directory role assignments / Conditional Access edits, Azure resource/RG delete, M365 tenant-wide settings, and PAC environment delete/reset.

### Phased Rollout, Testing & Rollback Gates

- **Phase 1 (MVP):** `PlaneAdapter` + profile manager + 5-plane Posture + 5 Entity 360 views + 7 zero-spend Tier 1 L2 actions + UI/`stdio`-MCP/CLI parity + `F1` Cloud Shell backups. Testing scope: `Azure/double` for RG/auth/`429` emulation plus contract-pinned hermetic mocks for AVD, Compute, Graph, and BAP; `403` negative tests for `azure.vm.start`, `avd.host.restart-agent`, and all L3 actions; constant-time 64-hex `planHash64`, `jti` replay, ACL, multi-session, CSP Level 3, SHA-384 SRI, `<= 80 KB` gz JS / `<= 350 KB` gz total, and `axe-core` WCAG 2.2 AA green. *Rollback:* run with `--read-only` or revert branch; Tier 0/2 unaffected.
- **Phase 2:** Cross-Family Witness Gate (`witness-verdict/v1`, cold-isolation + fail-closed dissent tests) + pinned upstream MCP federation (`microsoft/mcp`, IT Admins MCP opt-in, `pac` MCP, `cli-microsoft365-mcp-server`, read-only wrapped `merill/lokka`) + Commercial UTCM drift. *Rollback:* disable witness/federation config keys; Phase 1 deterministic adapters continue independently.
- **Phase 3:** HITL-gated Playwright ClickOps runbooks (`clickops-runbook/v1`, DOM-drift fail-closed + zero-LLM runtime tests) + expanded per-plane packs + Tier 2 Hosted read-only 5-plane Posture parity via `agent_api`/MCP under ADR 0055/0075 gates. *Rollback:* disable ClickOps runner (fall back to embedded manual steps) / revert Hosted posture route.

## 13. Prior Art and Upstream Validation

Checked `2027-01-01`. Full matrix and links: [knowledge/sources/agentic-five-portal-workbench-prior-art.md](knowledge/sources/agentic-five-portal-workbench-prior-art.md).

- **Composed / Adopted:** `microsoft/mcp` (MIT), Microsoft MCP Server for IT Admins (Global-only, ToU), `pac` CLI MCP (Microsoft Terms), Graph UTCM (Global-only), `pnp/cli-microsoft365` & MCP server (MIT), `modelcontextprotocol/ext-apps` (MIT), `microsoft/playwright` (Apache-2.0, ADR 0081).
- **Fallback / Watch:** `merill/lokka` (MIT, write-capable upstream wrapped read-only for sovereign/custom Graph fallback), `microsoft/work-iq` (adjacent productivity surface).
- **Why Build:** No active permissive upstream unifies all five admin portals with 0-token Entity 360, cloud-aware single-active-tenant profiles, USGov L4/L5 parity, Cross-Family Witness checks, HITL Playwright ClickOps runbooks, and a zero-LLM local L2 commit gate.
