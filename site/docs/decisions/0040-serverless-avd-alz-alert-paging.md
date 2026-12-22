---
title: "0040. Serverless OSS and Azure-native alert paging for AVD and ALZ"
summary: ""
topic: "decisions"
status: "proposed"
canonical: https://avd-ops.dev/docs/decisions/0040-serverless-avd-alz-alert-paging.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/decisions/0040-serverless-avd-alz-alert-paging.md
---

# 0040. Serverless OSS and Azure-native alert paging for AVD and ALZ

Adopt a split-surface OSS serverless paging router in `avd-hcl` (Terraform + Python) with Bicep parity in `avd-landing-zone` (`planes/platform/`), keeping `avd-remediate` parked.

## Context and Problem Statement

AVD and ALZ estates need wake-up alert escalation and deduplication at `$0–$2/month` idle cost without always-on PostgreSQL or paid paging SaaS.

Traditional open-source PagerDuty alternatives require an always-on PostgreSQL database and container compute (`~$15–$40+/month` with high availability), while classic Azure Functions Linux Consumption hosting retires on September 30, 2028. At the same time, [Guardrail 5](https://github.com/avd-ops/avd-ops/blob/main/docs/guardrails.md#5-free-and-open-first-paid-services-need-a-decision) requires free/platform-native/OSS options before paid services, [Decision 0034](0034-consolidate-control-planes-and-park-layers.md) keeps `avd-remediate` `parked`, and [toolchain lane rules](../concepts.md#toolchain-lanes) keep Terraform and HCL out of the Bicep repos. How should `avd-ops` govern and place a `$0–$2/month`, failure-isolated alert paging router across the repos?

## Considered Options

Three options were weighed.

- **Self-host GoAlert on Azure Container Apps with Azure Database for PostgreSQL Flexible Server:** Provides a full web UI and schedules, but violates the `$0–$2/month` idle budget once past the 12-month free trial (`~$15–$35+/month` for Managed Postgres + ACA replicas).
- **Use Azure Monitor Action Groups alone with no Durable orchestrator:** Costs `$0/month` within US free limits, but lacks cross-alert deduplication, primary-to-secondary escalation timers, and Entra-authenticated acknowledgment tracking.
- **Deploy a split-surface Python Durable Functions router on Flex Consumption in `avd-hcl` using strictly OSS and Azure-native delivery (`0040`):** Separates `AzureMonitor`-restricted alert intake (`func-paging-intake`) from Entra-authenticated browser acknowledgment (`func-paging-ack`), uses Table Storage (`allowSharedKeyAccess = false`) instead of PostgreSQL, and limits v1 delivery to native Action Groups plus private authenticated OSS webhooks.

## Decision Outcome

Chosen option: "Deploy a split-surface Python Durable Functions router on Flex Consumption in avd-hcl using strictly OSS and Azure-native delivery (0040)".

Why: This satisfies the `$0–$2/month` envelope, isolates paging in a secondary `platform-management` region away from the AVD workload VNet and hub firewall, and honors [Guardrail 5](https://github.com/avd-ops/avd-ops/blob/main/docs/guardrails.md#5-free-and-open-first-paid-services-need-a-decision) by deferring paid Pushover/Twilio/ACS PSTN channels to a future MADR. Keeping one canonical Python Flex Consumption application bundle in `avd-hcl` while `avd-landing-zone` (`planes/platform/`) deploys the matching Bicep infrastructure and PowerShell Cloud Shell runbooks against a SHA-pinned bundle lets both IaC paths run v1 in Python without duplicating security-critical state-machine code or unfreezing `avd-remediate`.

### Consequences

- Good, because `avd-hcl` owns the Terraform module (`modules/alert-paging/`) and one canonical Python Flex Consumption application codebase, while `avd-landing-zone` (`planes/platform/`) offers full Bicep + PowerShell Cloud Shell parity for Bicep-first adopters without duplicating `paging_core` source files.
- Good, because `avd-remediate` stays `parked` under [Decision 0034](0034-consolidate-control-planes-and-park-layers.md); any optional [Decision 0027](0027-helpdesk-simulator-and-ticket-adapter.md) ticket hook remains gated until unfreeze criteria clear.
- Bad, because `always-ready = 0` introduces cold-start latency that must be benchmarked against Flex Consumption's 30-second init timeout, and non-US subscriptions may incur per-SMS/Voice charges outside US free allowances.

## More Information

Technical specification and related governance decisions.

- Full specification (revised through twelve 3-lens red-team iterations, `status: plan` pending implementation and proving checks): [Serverless AVD and ALZ alert paging specification](../concepts/serverless-alert-paging-spec.md).
- Near-zero Azure hosting guardrail: [Decision 0026](0026-github-free-limits-and-near-zero-azure-hosting.md).
- Consolidated control planes and parked `avd-remediate` layer: [Decision 0034](0034-consolidate-control-planes-and-park-layers.md).
- Normalized ticket adapter boundary: [Decision 0027](0027-helpdesk-simulator-and-ticket-adapter.md).
- Amended by [Decision 0042](0042-native-first-iac-park-avd-hcl-opentofu-port.md): relocates canonical Python paging bundle ownership to `avd-landing-zone/planes/platform/` while `avd-hcl` is parked.
