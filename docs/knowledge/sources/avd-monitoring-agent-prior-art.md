---
title: "Intelligent AVD monitoring and telemetry triage prior art"
summary: "Verified MIT and Apache-2.0 monitoring upstreams and commercial Azure AIOps comparison informing ADR 0082"
topic: agents
status: verified
last_reviewed: 2026-12-29
sources:
  - "https://github.com/microsoft/Application-Insights-Workbooks"
  - "https://github.com/Azure/azure-monitor-baseline-alerts"
  - "https://github.com/microsoft/AzureMonitorCommunity"
  - "https://github.com/microsoft/mcp"
  - "https://github.com/Azure/sre-agent-plugins"
  - "https://github.com/robusta-dev/holmesgpt"
  - "https://learn.microsoft.com/azure/virtual-desktop/insights"
  - "https://learn.microsoft.com/azure/virtual-desktop/insights-costs"
  - "https://learn.microsoft.com/azure/sre-agent/pricing-billing"
  - "https://learn.microsoft.com/azure/sre-agent/evaluate"
  - "https://learn.microsoft.com/azure/azure-monitor/aiops/observability-agent-overview"
  - "https://learn.microsoft.com/azure/azure-monitor/aiops/observability-agent-resource"
  - "https://learn.microsoft.com/azure/azure-monitor/agents/azure-monitor-agent-overview"
  - "https://learn.microsoft.com/azure/azure-monitor/agents/azure-monitor-agent-windows-client"
  - "https://learn.microsoft.com/azure/azure-monitor/agents/azure-monitor-agent-extension-versions"
  - "https://learn.microsoft.com/azure/azure-monitor/logs/api/request-format"
---

# Intelligent AVD monitoring and telemetry triage prior art

Verified permissive monitoring upstreams and commercial Azure AIOps services evaluated on 2026-12-29 to inform ADR 0082.

<!-- more -->

This record backs [ADR 0082](../decisions/0082-intelligent-avd-monitoring-and-telemetry-triage.md) and links into [AI agents in the AVD repos](../agents/README.md). No proprietary service code or unattributed upstream source code is copied into `avd-ops` or `avd-swarm`.

## Adopted and borrowed permissive upstreams

Five MIT and Apache-2.0 repositories cover alert baselines, canonical AVD Insights KQL, MCP comparisons, and alert-driven RCA patterns.

<!-- more -->

| Source / Repository | License | Pin / Freshness (checked 2026-12-29) | Verdict | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `microsoft/Application-Insights-Workbooks` (`Workbooks/Windows Virtual Desktop/`) | MIT | Commit `1f382f0a5138ab55be8b7cfb3d81c92ed10959df` (2026-12-17); Azure Monitor Workbook JSON/KQL | Adopt / Borrow Queries | Defines canonical AVD Insights measures (`AVD Insights`, `Host Performance`, `Host Diagnostics`, `Connection Performance`, `Connection Diagnostics`, `Utilization Report`, `Autoscale`, `CheckAMAConfiguration`). Port parameterized queries with MIT `LICENSE`/`NOTICE` check and quarterly drift sync. |
| `Azure/azure-monitor-baseline-alerts` (AMBA AVD pattern v2.2.1+) | MIT | Commit `3c1180e84e0456ae5174a1147e4422c5502964e6` (2026-11-16); Bicep/ARM alert baseline | Adopt as Trigger Layer | Covers host CPU/memory/C:, host pool capacity (50/85/95%), FSLogix events, Azure Files latency/throttling, and Service Health alerts. Alerts deploy **disabled by default** until an owner enables a named subset; classify 50% capacity as non-LLM `report`. Standing Azure Monitor rule meters apply when enabled (`11x PT5M @ $1.50/mo`, `5x PT15M @ $0.50/mo`, `2x storage PT10M @ $1.00/mo`, `metricAlerts @ $0.10/mo` per time series after 10 free/sub); wire into `avd-swarm/templates/alert-path/`. |
| `microsoft/AzureMonitorCommunity` | MIT | Commit `cd43026ede6e873754e747b5fead43d7e0370ed6` (2026-08-31); KQL queries, alerts, workbooks | Borrow Pattern / Queries | Secondary reference for vetted Log Analytics ingestion cost-analysis and performance counter diagnostics queries. |
| `microsoft/mcp` (Azure MCP Server) | MIT | Active 2025/2026; Monitor, Log Analytics, and AVD read tools | Interop / Compare | Exposes `monitor_workspace_log_query`, `monitor_metrics_query`, `monitor_activitylog_list`, and `virtualdesktop_hostpool_*` — but permits arbitrary LLM-authored KQL without catalog-only IDs, scan/row caps, or ephemeral PII pseudonymization. |
| `robusta-dev/holmesgpt` | Apache-2.0 | Active OSS Python alert-investigation agent | Borrow Pattern | Validates alert-webhook -> read-only tool-grounded RCA synthesis. Kubernetes-centric runtime is not adopted directly in favor of `avd-swarm`'s existing MCP/Python stack. |

## Commercial managed services evaluated

Two Microsoft managed AIOps agents were reviewed as parity checklists and watch items rather than core runtime dependencies.

<!-- more -->

| Service | License / Billing | Status & Scope (as documented on 2026-12-29) | Verdict | Key Constraints |
| :--- | :--- | :--- | :--- | :--- |
| Azure SRE Agent (`Azure/sre-agent-plugins` MIT) | Managed SaaS (proprietary); plugins repo MIT | 25 Commercial regions; plugins repo checked 2026-12-26 with **0 AVD plugins** (as documented on 2026-12-29) | Watch / Parity Checklist | Bills **4 AAUs/agent-hour** always-on (`$0.10/AAU`, roughly `$292/mo` per [AI agents in the AVD repos](../agents/README.md)) continuously until deleted (even when stopped), plus active-flow AAUs. Per [Evaluate Azure SRE Agent](https://learn.microsoft.com/azure/sre-agent/evaluate): *"When the trial period ends, standard Azure SRE Agent pricing applies automatically and always-on charges begin. There's no second confirmation step."* (The pricing page FAQ conflict is already noted in [AI agents in the AVD repos](../agents/README.md).) Default identity holds `Monitoring Contributor` on the subscription; no US Government or air-gapped cloud availability documented. |
| Azure Copilot Observability Agent | Managed SaaS (proprietary); AAC consumption billing since 2026-07-01 | Public preview in 9 Commercial regions; max 5 `Microsoft.Monitor/observabilityAgents` resources per subscription (as documented on 2026-12-29) | Watch | Autonomous preview resource (`Microsoft.Monitor/observabilityAgents`) scopes to 1 Application Insights resource in portal (10 via API). **Virtual machine scope isn't a supported configuration in public preview** (existing VM scopes continue to work and aren't blocked, but aren't a tested path). On-demand Chat and Deep investigations continue to run without that resource under signed-in user RBAC across Logs, AKS, App Insights, and VMs. OpenAI-only text generation; no AVD host-pool / `WVD*` Log Analytics coverage today. |

## Grounding gaps and re-check triggers

Commercial services conflict with bounded cost, multi-cloud portability, or AVD workspace scope; re-check triggers below define when to revisit.

<!-- more -->

- **Why build on `avd-swarm` + MIT upstreams:** Neither commercial service satisfies all four `avd-ops` grounding constraints simultaneously (bounded Azure Monitor meters with zero idle LLM tokens, multi-cloud and offline testability, catalog-bounded KQL with typed-field PII allowlisting, and maturity-tagged `C25` baseline correlation). Composing MIT `Application-Insights-Workbooks` and `AMBA` targets an adoption goal of `80%+` of the Phase 1 deterministic query/alert inventory.
- **Additional Microsoft Learn references checked (2026-12-29):** [Enable Insights to monitor Azure Virtual Desktop](https://learn.microsoft.com/azure/virtual-desktop/insights) (AMA + DCR + `WVD*` diagnostic categories), [AMA overview — supported regions](https://learn.microsoft.com/azure/azure-monitor/agents/azure-monitor-agent-overview#supported-regions), [Set up AMA on Windows client devices](https://learn.microsoft.com/azure/azure-monitor/agents/azure-monitor-agent-windows-client) and [AMA extension versions](https://learn.microsoft.com/azure/azure-monitor/agents/azure-monitor-agent-extension-versions) (air-gapped clouds use the Windows MSI client installer rather than the VM extension), [Estimate Azure Virtual Desktop monitoring costs](https://learn.microsoft.com/azure/virtual-desktop/insights-costs) (Log Analytics ingestion audit query pattern), [Log Analytics REST API request format](https://learn.microsoft.com/azure/azure-monitor/logs/api/request-format) (request body accepts `query`, `timespan`, and `workspaces` only — no separate parameter-binding map), [Pricing and billing for Azure SRE Agent](https://learn.microsoft.com/azure/sre-agent/pricing-billing), [Evaluate Azure SRE Agent](https://learn.microsoft.com/azure/sre-agent/evaluate), and [Azure Copilot Observability Agent](https://learn.microsoft.com/azure/azure-monitor/aiops/observability-agent-overview).
- **Re-check trigger:** Re-run Phase 0 if Azure Copilot Observability Agent adds Log Analytics Workspace + VM/AVD GA support, if Microsoft publishes an official AVD plugin in `Azure/sre-agent-plugins` with a zero-idle tier, or after 30 days (2027-01-28) before starting a new surface.
