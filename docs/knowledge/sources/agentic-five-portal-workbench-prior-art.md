---
title: "Agentic five-portal admin workbench prior art"
summary: "Verified Microsoft, PnP, and OSS MCP/CLI/Playwright upstreams and endpoint/scope checks evaluated on 2027-01-01 to inform ADR 0086."
topic: agents
status: verified
last_reviewed: 2027-01-01
sources:
  - "https://github.com/microsoft/mcp"
  - "https://learn.microsoft.com/graph/mcp-server/overview"
  - "https://learn.microsoft.com/mcp-servers/"
  - "https://learn.microsoft.com/power-platform/developer/howto/use-mcp"
  - "https://learn.microsoft.com/graph/unified-tenant-configuration-management-concept-overview"
  - "https://learn.microsoft.com/graph/api/user-assignlicense"
  - "https://learn.microsoft.com/graph/api/intune-devices-manageddevice-syncdevice"
  - "https://learn.microsoft.com/power-automate/ip-address-configuration#allow-users-on-your-network-to-use-power-automate"
  - "https://github.com/pnp/cli-microsoft365"
  - "https://github.com/pnp/cli-microsoft365-mcp-server"
  - "https://github.com/merill/lokka"
  - "https://github.com/microsoft/work-iq"
  - "https://github.com/modelcontextprotocol/ext-apps"
  - "https://github.com/microsoft/playwright"
---

# Agentic five-portal admin workbench prior art

Verified Microsoft, PnP, and open-source MCP, CLI, and Playwright upstreams checked on 2027-01-01 for unifying Azure, Entra, Intune, Microsoft 365, and Power Platform admin workflows.

<!-- more -->

This note supports [ADR 0086](../decisions/0086-agentic-five-portal-admin-workbench.md), [the companion specification](../../../docs/agentic-five-portal-workbench-spec.md), and [AI agents in the AVD repos](../agents/README.md). No proprietary code or unattributed upstream source code is copied into `avd-ops` or `avd-toolkit`.

## Evaluated upstreams and protocol status

Upstreams, APIs, and specs cover individual Microsoft admin planes and browser runbooks, but none unifies all five portals with sovereign parity and deterministic gating.

<!-- more -->

| Source / Repo | License | Freshness / Spec / Runtime (checked 2027-01-01) | Verdict | Impact on Design |
| :--- | :--- | :--- | :--- | :--- |
| [`microsoft/mcp`](https://github.com/microsoft/mcp) (Azure MCP Server) | MIT | Active 2027-01-01; `--read-only` and namespace allowlist (`virtualdesktop`, `monitor`, `kusto`, `policy`, `role`, `pricing`, etc.) | Adopt / Compose | Primary optional MCP adapter for Azure control-plane reads alongside deterministic ARM/ARG adapters; attach behind a frozen positive tool allowlist. |
| [Microsoft MCP Server for IT Admins](https://learn.microsoft.com/graph/mcp-server/overview) (`mcp.svc.cloud.microsoft/admin`) | Microsoft APIs ToU (`$0` extra) | Live; MCP `2026-07-28` elicitation; **Global commercial only** (no USGov L4/L5/China); 100 req/min/user; delegated only | Adopt / Compose (Commercial opt-in) | Supersedes `/enterprise`. Supports Entra R/W + Intune read-only (no Intune writes/reporting, M365, or PAC). Logs via AppId in `MicrosoftGraphActivityLogs` (ingestion meter disclosed). |
| [Power Platform CLI (`pac`) built-in MCP server](https://learn.microsoft.com/power-platform/developer/howto/use-mcp) | Microsoft CLI Terms (`$0`) | Live; local Windows/cross-platform MCP built into `pac` CLI | Adopt / Compose | Optional MCP adapter for Power Platform admin (`pac admin`), solutions, and copilots alongside BAP REST and `pac` CLI calls. |
| [Microsoft Graph UTCM (TCM)](https://learn.microsoft.com/graph/unified-tenant-configuration-management-concept-overview) | Microsoft Graph API | Live; hundreds of resource types across Defender, Entra, Exchange Online, Intune, Purview, Teams, and preview Agent/Copilot workloads; **Global commercial only** (no national clouds); `applyOnce` beta preview | Adopt / Compose (Commercial) | Cloud-native snapshot and drift target replacing legacy Windows PowerShell 5.1 `Microsoft365DSC` where commercial coverage exists. |
| [`pnp/cli-microsoft365`](https://github.com/pnp/cli-microsoft365) and [`pnp/cli-microsoft365-mcp-server`](https://github.com/pnp/cli-microsoft365-mcp-server) | MIT | Active (`2026-12-31` / `2026-12-22`); TypeScript / JS CLI and MCP wrapper | Adopt / Compose | Covers M365 Admin, SharePoint, Teams, Planner, and Power Platform gaps outside IT Admins MCP scope; pin behind read-only tool allowlist. |
| [`merill/lokka`](https://github.com/merill/lokka) | MIT | Active (`2026-12-29`); JS Graph MCP server (write-capable upstream) | Borrow Pattern / Fallback | Optional local fallback for sovereign or custom Graph MCP access where `mcp.svc.cloud.microsoft/admin` is unavailable; **must be wrapped behind a positive read-only tool allowlist**. |
| [`microsoft/work-iq`](https://github.com/microsoft/work-iq) | Microsoft | Active (`2027-01-01`); MCP + CLI for M365 user productivity data (mail, files, Teams) | Watch / Optional | Adjacent end-user/M365 data surface, not core tenant administration. |
| [`modelcontextprotocol/ext-apps`](https://github.com/modelcontextprotocol/ext-apps) | MIT | Active (`2027-01-01`); `2026-01-26` `text/html;profile=mcp-app` spec | Adopt | Standard embedded `ui://` MCP Apps card protocol for external harnesses. |
| [`microsoft/playwright`](https://github.com/microsoft/playwright) | Apache-2.0 | Lockfile-pinned browser automation adopted in [ADR 0081](../decisions/0081-oss-cua-for-uat-architecture.md) | Adopt / Extend | Powers Phase 3 headed, zero-LLM, HITL-gated ClickOps runbooks strictly for `apiGap: true` portal actions with DOM-drift fail-closed fallback. |

## Verified scope and endpoint checks

Targeted Microsoft Learn verification confirmed Graph permissions and sovereign Power Platform endpoints for Phase 1 actions.

<!-- more -->

- **M365 license assignment (`assignLicense`):** Verified via [Microsoft Learn (`user: assignLicense`)](https://learn.microsoft.com/graph/api/user-assignlicense) that least-privilege delegated permission is **`LicenseAssignment.ReadWrite.All`** (not `User.ReadWrite.All`).
- **Intune device sync (`syncDevice`):** Verified via [Microsoft Learn (`syncDevice`)](https://learn.microsoft.com/graph/api/intune-devices-manageddevice-syncdevice) that **`DeviceManagementManagedDevices.PrivilegedOperations.All`** is the sole Graph permission permitting `syncDevice` (and also covers `wipe`/`retire`/`delete`), requiring ephemeral per-action step-up token handling as a compensating control.
- **USGov DoD Power Platform BAP endpoint:** Verified via [Microsoft Learn (Power Automate IP/domain configuration)](https://learn.microsoft.com/power-automate/ip-address-configuration#allow-users-on-your-network-to-use-power-automate) that DoD BAP is **`api.bap.appsplatform.us`** (`*.api.bap.appsplatform.us`), paired with `pac auth create --cloud` flag **`UsGovDod`**.

## Gaps and re-check triggers

No active permissive upstream unifies all five Microsoft admin planes with deterministic 0-token browsing, sovereign cloud parity, and risk-tiered write gating.

<!-- more -->

- **Why build on `avd-toolkit/workbench`:** Microsoft's per-plane MCPs solve individual API reach, but leave operators juggling separate tools without cross-portal Entity 360 correlation, unified tenant/cloud profile isolation, a 0-token deterministic UI, Cross-Family Witness verification, HITL ClickOps runbook fallback, zero-LLM local commit gating, or USGov L4/L5 parity (both IT Admins MCP and UTCM are Global-only today).
- **License boundary:** Proprietary Microsoft hosted endpoints and CLIs (`mcp.svc.cloud.microsoft/admin`, `pac`, `work-iq`) are recorded in `credits.json` `prior_art[]` only and never bundled into MIT repositories.
- **Re-check trigger:** Re-run Phase 0 if Microsoft MCP Server for IT Admins adds USGov L4/L5 support, Intune writes, M365, or PAC; if the Microsoft catalog for MCP servers / Agent 365 ships an open unified admin UI; or after 30 days (`2027-01-31`) on a surface pivot.
