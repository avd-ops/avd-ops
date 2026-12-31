---
title: "Near-zero-cost controls for staff AI use in AVD"
summary: "avd-ops v1 reference design for securing staff AI use in AVD: M365 Copilot with EDP, strict RDP controls, controls ladder, pilot plan, and red-team fixes"
topic: concepts
status: plan
last_reviewed: 2026-12-31
sources:
  - https://learn.microsoft.com/defender-endpoint/web-content-filtering
  - https://learn.microsoft.com/azure/firewall/features-by-sku
---

# Near-zero-cost controls for staff AI use in AVD

A near-zero-cost controls ladder for seeing, steering, and limiting staff AI use in AVD using included Microsoft 365 and Azure capabilities first.

<!-- more -->

This design note applies three architectural patterns—**cooperative gateway**, **network-level TLS inspection**, and **browser/endpoint controls**—to pooled Azure Virtual Desktop (AVD) session hosts, following [defensive minimalism and LASR](defensive-minimalism-lasr.md), [avd-toolkit](../repos/avd-toolkit.md) (`deploy/`), and [Decision 0026](../decisions/0026-github-free-limits-and-near-zero-azure-hosting.md). **No tenant, policy, or firewall setting is changed by this document**; every change below is a pilot step for the environment owner to approve and run.

- **Cooperative gateway (API/LLM proxy):** Internal apps point their base URL at a gateway that holds provider keys and logs calls. Zero decryption, zero CA trust, and strong control for apps you own—but useless for third-party web AI tools staff open directly.
- **Network-level TLS inspection (forward proxy / SWG):** Intercepts encrypted HTTPS by terminating TLS with an organization-trusted root/intermediate CA. Sees paths and prompt payloads across clients, but breaks certificate-pinned apps and per-runtime trust stores (Python `SSL_CERT_FILE`, Node `NODE_EXTRA_CA_CERTS`, Java, Git), adds double-TLS latency, buffers streamed replies, creates a high-value CA key and prompt log, and is unsupported on AVD control-plane traffic ([proxy-server-support](https://learn.microsoft.com/azure/virtual-desktop/proxy-server-support#dont-use-ssl-termination-on-the-proxy-server)).
- **Endpoint and browser controls:** Run inside the managed OS and browser *before* encryption. They see the signed-in user, target site, and pasted/uploaded content with no CA deployment and work on any egress path—making them the best near-zero fit for AVD session hosts.

### Baseline assumptions from `avd-ops` and licensing (checked 2026-12-19)

This page is an **`avd-ops` v1 reference design** targeting [avd-toolkit](../repos/avd-toolkit.md) (`deploy/`)—not an audit of a specific existing tenant. **v1 approves Microsoft 365 Copilot / Microsoft Copilot Chat (with Enterprise Data Protection) as the sole sanctioned AI service**, locks strict RDP/Direct Stream defaults (drive, USB, COM, and printer redirection disabled; server-to-client clipboard off; Screen Capture Protection on), and **defers cooperative API gateways (`2g`) to v2**. Because no specific tenant license is assumed for `avd-ops` adopters, the matrix below maps controls to the standard AVD license tiers documented in [Licensing Azure Virtual Desktop](https://learn.microsoft.com/azure/virtual-desktop/licensing) and commercial annual list pricing (checked 2026-12-19; actual EA/CSP agreements vary). Because this page has `status: plan`, the automated 90-day `kb-freshness` check does not track it yet—re-verify SKU, pricing, and preview claims every 90 days or split them into a `verified` reference page after adopter validation.

| License tier (Windows 11 Enterprise multi-session eligible) | Commercial list (annual, per user/mo) | Key AI-control inclusions relevant here |
|---|---|---|
| Microsoft 365 Business Premium (max 300 users) | `$22.00` | Entra ID P1, Intune, Defender for Business (Web Content Filtering), Edge MAM DLP, **Copilot Chat with EDP (`$0` incremental)**. Does **not** include Defender for Cloud Apps or Purview inline/Endpoint DLP. |
| Microsoft 365 E3 (with Teams / without Teams) | `$39.00` / `$30.45` | Entra ID P1, Cloud App Discovery (log upload), Intune, MDE Plan 1 (Web Content Filtering), Edge MAM DLP, **Copilot Chat with EDP (`$0` incremental)** (no Purview inline/Endpoint DLP) |
| Microsoft 365 E5 (with Teams / without Teams) | `$60.00` / `$51.45` | Everything in E3 plus Entra ID P2, MDE Plan 2, Defender for Cloud Apps, Purview Suite (Endpoint DLP + Edge inline DLP + **Copilot DLP location** + DSPM for AI) |
| Microsoft 365 Copilot add-on (Enterprise / Business) | `+$30.00` / `+$21.00` | Optional full Graph / Work IQ grounding (web-grounded **Copilot Chat with EDP** is already `$0` on eligible plans; Business Premium with Copilot bundle is `$32.00/user/mo`) |
| Microsoft Purview Suite add-on (for M365 E3) | `+$12.00` | Adds Endpoint DLP, Edge for Business inline Purview DLP, **Copilot DLP location**, Insider Risk, and DSPM for AI (note: BP + Purview add-on lacks full E3+Purview parity for 3rd-party DSPM for AI) |
| Microsoft Entra Suite add-on (requires Entra ID P1) | `+$12.00` | Adds Entra Internet Access (`$5.00` standalone) and Private Access; note Windows GSA client **does not support AVD multi-session** |

In the [avd-toolkit](../repos/avd-toolkit.md) (`deploy/`) reference baseline, session hosts are already Entra-joined and Intune-managed (`AADLoginForWindows` + Intune), carry VDI-tuned Defender AV/ASR/FSLogix exclusions (`deploy/planes/intune`), egress either through a `Standalone` NAT Gateway or a `HubPeered` firewall/NVA (`oss-nva` with `squid` + `nftables`, or `azure-firewall`), and default to `drivestoredirect:s:` and `usbdevicestoredirect:s:` (disabled) while leaving `redirectclipboard:i:1` and `redirectprinters:i:1` enabled (disabled in its stricter ITAR/CUI profile alongside Screen Capture Protection).

## 1. Inventory: seeing AI use from session hosts today

Inventory existing licenses, egress paths, and AI traffic using free Cloud App Discovery, MDE signals, or low-cost VNet DNS logging before enforcing blocks.

<!-- more -->

### Adopter pre-flight (read-only checks in a target tenant)

Because `avd-ops` assumes no specific existing environment, adopters deploying this v1 design confirm three facts in their own portals before piloting:

1. **User licenses and active Defender mode:** Check M365 Admin Center > Billing > Your products, and Microsoft Defender portal > Settings > Endpoints > Licenses (verify whether session hosts run MDE P1, Defender for Business, or MDE P2, and whether Defender for Cloud Apps or Purview Suite is assigned).
2. **Session-host egress path:** Inspect the `0.0.0.0/0` route on `snet-session-hosts` (`10.100.0.0/23` in the reference layout) to confirm whether hosts exit via a `Standalone` NAT Gateway, a `HubPeered` Azure Firewall (Basic/Standard/Premium), or a hub NVA such as `squid` + `nftables`.
3. **Existing diagnostic logging:** Check diagnostic settings on any hub firewall or DNS resolver to see whether `AZFWDnsQuery`, `AZFWApplicationRule`, or `DNSQueryLogs` already flow to Log Analytics or Storage, and note the workspace daily cap and ingestion tier.

### Discovery options, cheapest first (checked 2026-12-19)

| Source | Incremental cost | License / infra prerequisite | What it sees | Multi-session caveat |
|---|---|---|---|---|
| **Defender for Cloud Apps + MDE integration** ([docs](https://learn.microsoft.com/defender-cloud-apps/mde-integration)) | `$0` (if already licensed) | MDE **Plan 2** or Defender for Business **plus** Defender for Cloud Apps license (included together in M365 E5; **not** in E3 or standalone BP) | Auto-discovers 31,000+ cloud apps filtered by *Generative AI* category with risk scores; no firewall log upload | MDE P1 (M365 E3) alone does **not** stream native discovery signals to Defender for Cloud Apps |
| **Cloud App Discovery (log upload)** ([docs](https://learn.microsoft.com/defender-cloud-apps/editions-cloud-app-security-aad)) | `$0` (if FW/NVA exists) | Entra ID P1, EMS E3, or M365 E3 **plus** an existing `HubPeered` firewall/proxy log export | Same 31,000+ cloud app catalog and Generative AI risk scores from uploaded firewall/proxy logs | Not available on `Standalone` NAT Gateway without an added proxy/DNS log source; attribution inherits log IP/user fields |
| **Hub Azure Firewall logs** (`AZFWDnsQuery` / `AZFWApplicationRule`) | `$0` firewall delta + **`$2.30/GB`** Log Analytics (`eastus` Analytics Logs, `$0.10/GB/mo` retention after 31 days) | Existing `HubPeered` Azure Firewall Basic or Standard | DNS names, target FQDNs, bytes, and allow/deny actions | Logs session-host private IP only; correlate with AVD Insights `WVDConnections` for user attribution; set Basic Logs or daily cap |
| **Hub OSS NVA (`squid` + `nftables`) logs** | `$0` incremental | Existing `HubPeered` `oss-nva` deployment | HTTP CONNECT / TLS SNI hostnames, bytes, allow/deny | Logs session-host private IP unless NVA performs auth; correlate with `WVDConnections` |
| **Azure DNS Resolver Policy (`Alert` mode)** ([docs](https://learn.microsoft.com/azure/dns/dns-security-policy)) | `$0.60/1M` queries + `$0.50/mo` per 1,000 domains (`$2.30/GB` if sent to LA) | `Standalone` VNet with no firewall (**no `$180/mo` Private Resolver endpoints required**) | Logs `DNSQueryLogs` directly to Storage (pennies/mo; add 14–30 day lifecycle deletion) or Log Analytics; chases CNAME chains | Logs session-host private IP only; blinded by DoH/DoT unless blocked; 1 policy per VNet applies to all subnets |
| **Purview DSPM for AI / Activity Explorer** ([docs](https://learn.microsoft.com/purview/dspm-for-ai)) | `$0` if licensed | M365 E5 or E3 + Purview Suite (verify in portal; community Q&A notes BP + Purview add-on excludes 3rd-party DSPM for AI) | Prompt/file interactions with supported unmanaged AI sites in Edge for Business | Applies only to supported AI sites and browsers; can retain sensitive snippets—separate viewer RBAC from AVD/IT admins |
| **Entra Global Secure Access Shadow AI Discovery** ([docs](https://learn.microsoft.com/entra/global-secure-access/how-to-install-windows-client)) | Not viable for pooled AVD | Entra Internet Access (`$5/user/mo` or Entra Suite `$12/user/mo`) | Network-based Generative AI + SaaS MCP discovery | **Excluded:** Windows GSA client explicitly does **not** support AVD multi-session |

### Practical multi-session attribution and log-protection rule

Because multiple staff share one Windows 11 Enterprise multi-session host IP, network/DNS logs alone cannot tell *which* user hit `api.openai.com` or `chatgpt.com`. Pair host-IP network logs with AVD Insights session timestamps (`WVDConnections`), or rely on endpoint/browser telemetry (MDE, Edge, Purview), which already knows the signed-in Entra user. Treat AI activity, DSPM for AI, and DLP logs as **sensitive assets**: separate Purview Content Explorer / prompt-log viewer RBAC from routine AVD/IT admin roles, prefer metadata-only retention (no raw prompt capture by default), and apply short retention (14–30 day Storage lifecycle expiry or workspace retention cap) before starting Week 1 simulation.

## 2. Controls ladder (cheapest first)

Layer identity, Edge browser, RDP session, and hostname controls first; add Purview inline DLP only for gaps and defer costly TLS inspection.

<!-- more -->

| Control | Incremental cost | Effort | Covers | Misses |
|---|---|---|---|---|
| **2a. Identity** (CA + client-side TRv2 + disable user OAuth consent) | `$0` (Entra ID P1 in E3/E5/BP/F3) | Low (1–2 hrs) | Work-account MFA/device compliance on approved SSO AI; blocks consumer MSA + external Entra tenants in Windows/Edge | Non-Microsoft IdPs (personal Gmail/email logins); Chrome, Firefox, and `.NET` apps unless blocked |
| **2b. Browser** (Edge for Business policies; optional Purview inline DLP) | `$0` policies (`+$12/user/mo` Purview Suite on E3; BP step-up required) | Low–Med (2–6 hrs) | Extension allowlist, single work profile, `URLBlocklist`, DoH off; with E5/Purview, inline SIT/label blocking on text/file uploads to 19 unmanaged AI apps | Inline Purview excludes `claude.ai` (as of 2026-12-19); non-Edge browsers/CLIs unless blocked by WDAC/AppLocker |
| **2c. RDP / Direct Stream session policy** (clipboard, drives, print, SCP) | `$0` (native AVD + Intune/GPO) | Low (1–2 hrs) | Blocks drive/USB/printer exfil, disables host-to-client clipboard (or allows plain-text client-to-host), deters OS screenshots and camera photos | Does not stop browsing AI directly *inside* the AVD session; SCP is not DRM; watermarking blocks unsupported clients |
| **2d. Hostname / domain rules** (MDE WCF/indicators, existing FW/NVA, or DNS Resolver Policy) | `$0` MDE/existing FW (`$0.60/1M` queries + `$0.50/mo/1K` domains DNS policy; LA `$2.30/GB` if used) | Low–Med (2–4 hrs) | Blocks whole unsanctioned AI domains across browsers and non-browser tools with zero decryption | Shared consumer/enterprise domains; prompt payloads inside allowed AI; AI embedded in approved SaaS; TCP/UDP 443 DoH/QUIC/ECH if unblocked |
| **2e. Endpoint DLP on session hosts** (Purview Devices location) | `$0` on E5 (`+$12/user/mo` Purview Suite on E3) | Med (4–8 hrs) | File-level/local-app/print/RDP/USB (`Copy to network share`) sensitive-data egress on onboarded hosts | **AVD known issue:** cannot monitor Copy to Clipboard or enforce Endpoint DLP via browsers on AVD; only handles local/RDP actions |
| **2f. TLS inspection** (Azure Firewall Premium + optional AI Security preview) | **`~$1,358/mo`** Premium (`+$840/mo` AI Security preview) before GB/req/LA meters | Very High (weeks) | Full URL path filtering, IDPS, and (with preview add-on) prompt/network DLP over decrypted TCP HTTPS | Unsupported on AVD control plane; no QUIC/ECH/mTLS; pinned apps & runtime trust stores break; AI Security preview limited to 3 regions, portal-only |
| **2g. Cooperative gateway** *(deferred to v2)* | `$0/mo` idle (Foundry MI, public APIM Consumption, stateless CF Free); **`~$700/mo`** APIM Standard v2 for PE/VNet | Med (4–16 hrs) | Internal apps/agents calling model APIs: gateway holds keys, centralizes logging, rate limits, and optional DLP | **Deferred to v2** in `avd-ops`; v1 blocks direct external API hosts at `2d`; zero coverage for third-party web AI |

### 2a. Identity: Conditional Access and Tenant Restrictions v2

Enforce Microsoft Entra Conditional Access (`$0` incremental on Entra ID P1) on Microsoft 365 Copilot / Copilot Chat (the **sole v1 approved AI service**, covered by [Enterprise Data Protection](https://learn.microsoft.com/copilot/plan/enterprise-data-protection), checked 2026-12-19—no foundation-model training, DPA/Product Terms coverage, tenant Exchange/Purview audit logging): require MFA, compliant/Entra-joined session host, and restrict user OAuth app consent so staff cannot silently grant third-party AI apps Graph/mail/Drive access. Scope pilot CA rules strictly to the pilot AVD app or device filter to avoid tenant-wide lockouts.

Deploy **client-side Windows Tenant Restrictions v2 (TRv2)** (`Cloud Policy Details` via Intune or GPO ADMX) with zero proxy required ([tenant-restrictions-v2](https://learn.microsoft.com/entra/external-id/tenant-restrictions-v2), checked 2026-12-19). Point hosts to your Entra directory ID and cross-tenant access policy ID, and create a partner policy blocking the consumer Microsoft Account (MSA) tenant (see Microsoft's [TRv1-to-TRv2 migration guide](https://learn.microsoft.com/entra/external-id/tenant-restrictions-migration#technical-considerations) for the published MSA tenant ID). Together with forced Edge work-account sign-in (`2b`), this cleanly blocks **consumer MSA Copilot** while keeping work-account Copilot Chat/EDP available.

- **Verified limits:** Windows TRv2 protects Windows and Microsoft Edge (including data-plane protection for M365 resources). It does **not** protect Chrome, Firefox, or `.NET` apps such as PowerShell—restrict unsupported browsers and unauthorized runtimes/CLI tools (`curl`, `python`) with App Control for Business (WDAC) or AppLocker after an `Audit`-mode pre-flight. It also cannot stop personal Gmail or email+password accounts on non-Microsoft AI sites.

### 2b. Browser: Edge for Business policies and built-in DLP

Apply mandatory Edge for Business policies via Intune Settings Catalog or `MSEdge.admx` (`$0` incremental, checked 2026-12-19):

- **Identity and profile lock:** `BrowserSignin = Forced`, `RestrictSigninToPattern = .*@contoso\.com$` (escape literal dots and anchor the end; replace `contoso\.com` with your verified tenant domain(s), [docs](https://learn.microsoft.com/deployedge/microsoft-edge-policies/restrictsignintopattern)), `BrowserAddProfileEnabled = false` ([docs](https://learn.microsoft.com/deployedge/microsoft-edge-policies/browseraddprofileenabled)), and `BrowserGuestModeEnabled = false`.
- **Extensions:** `ExtensionInstallBlocklist = ["*"]` paired with an explicit `ExtensionInstallAllowlist` (prevents AI sidebar/scraper extensions from reading open tabs).
- **DNS and URL controls:** `DnsOverHttpsMode = off` ([docs](https://learn.microsoft.com/deployedge/microsoft-edge-policies/dnsoverhttpsmode)) so browser DNS obeys VNet resolver policies; `URLBlocklist` (max 1,000 entries, [docs](https://learn.microsoft.com/deployedge/microsoft-edge-policies/urlblocklist)) blocking third-party consumer AI sites (`chatgpt.com`, `claude.ai`, `gemini.google.com`, `deepseek.com`, `perplexity.ai`, `grok.com`) while allowing work-account M365 Copilot / Copilot Chat endpoints. Note `URLBlocklist` does not intercept dynamic SPA updates without a page reload, and it is bypassed in unmanaged browsers.
- **Browser and runtime restriction:** Enforce App Control for Business (WDAC) or AppLocker to block Firefox, Chrome, Brave, portable browsers, and unauthorized CLI/script runtimes. Run WDAC/AppLocker in **`Audit` mode first (Weeks 1–2)** and **allowlist Intune/FSLogix/AVD management scripts plus the AVD SxS Network Stack executables** under `C:\Program Files\Microsoft RDInfra` (`rdpinit.exe`, `rdpshell.exe`, `rdpstartup.exe`, `rdpstartuplauncher.exe`, `rdpvchost.exe`, `rdpclipcdv.exe`, `rdpinputcdv.exe`) or clipboard redirection and window resizing will break ([troubleshoot-device-redirections](https://learn.microsoft.com/troubleshoot/azure/virtual-desktop/troubleshoot-device-redirections#clipboard-and-window-resizing-issues-after-sxs-network-stack-update), checked 2026-12-19).
- **Built-in Edge DLP split:**
  - *M365 E3 / Business Premium:* Includes **Edge for Business MAM DLP** (profile-wide Protected Clipboard, Screen Capture Protection, and Protected Downloads—**not** content-aware Sensitive Information Type scanning; [docs](https://learn.microsoft.com/deployedge/microsoft-edge-enabling-dlp-features)).
  - *M365 E5 / E3 + Purview Suite (`+$12/user/mo` on E3):* Includes **Microsoft Purview inline DLP in Edge for Business** (Edge v158+, Intune-managed hosts, **no Purview device onboarding needed**; [dlp-browser-dlp-learn](https://learn.microsoft.com/purview/dlp-browser-dlp-learn), checked 2026-12-19) **and** the native **Microsoft 365 Copilot and Copilot Chat** Purview DLP policy location ([docs](https://learn.microsoft.com/purview/dlp-microsoft365-copilot-location-learn-about)) to block processing sensitive/labeled content inside the approved v1 Copilot experience. Inline Edge DLP blocks or audits text uploads (`<= 4 MB`) and file uploads (`<= 3 MB`) matching SITs or sensitivity labels to managed apps and **19 named unmanaged AI apps** (Adobe Firefly, CapCut, ChatGPT consumer, Cohere, DeepAI, DeepSeek, Google Gemini, Grok, Meta AI, Microsoft Copilot consumer, Notion AI, Otter.ai, Perplexity AI, QwenAI, Qwen Chat, Runway, Textcortex, Textcortex Zenochat, You.com).
  - **Verified gaps in Purview Edge DLP:** `claude.ai` is **not** on Microsoft's 19-app list as of 2026-12-19; B2B guest users are excluded; tenants using Intune multi-admin approval are unsupported; and setting an unmanaged-app rule to **Block** automatically pushes Intune policies that block Firefox and other browsers (and Chrome unless the Purview extension is installed) ([dlp-create-policy-block-to-ai-via-edge](https://learn.microsoft.com/purview/dlp-create-policy-block-to-ai-via-edge), checked 2026-12-19). Scope Purview policies strictly to pilot user groups and separate pilot/licensed host pools so auto-pushed Intune rules never spill over onto unlicensed co-tenants on shared hosts.

### 2c. RDP / Direct Stream session policy

Use native AVD Host Pool properties and Intune/GPO (`$0`) so sensitive data cannot leave the session into an unmanaged client browser running an unsanctioned AI tool. **`avd-ops` v1 locks these strict defaults:**

- **Drives, USB, COM, and printers:** Disabled by default in v1: `drivestoredirect:s:;usbdevicestoredirect:s:;redirectcomports:i:0;redirectprinters:i:0` (closing local-drive, USB, and print-to-local-PDF exfiltration).
- **Clipboard direction and data types:** Default in v1 is **server-to-client clipboard disabled** (keep `redirectclipboard:i:1` at the host pool and set **Restrict clipboard transfer from server to client = Enabled** → **`Disable clipboard transfers from server to client`** (`SCClipLevel = 0`), optionally allowing `client to server = Plain text`)—or full `redirectclipboard:i:0` for high-sensitivity pools. Requires Windows 11 Enterprise multi-session 22H2/23H2+ with KB5039212 or later, and the most restrictive setting wins ([clipboard-transfer-direction-data-types](https://learn.microsoft.com/azure/virtual-desktop/clipboard-transfer-direction-data-types), checked 2026-12-19).
- **Screen Capture Protection (SCP):** Enabled by default in v1 (`fEnableScreenCaptureProtection`) to block OS screenshot/recording APIs on client devices ([screen-capture-protection](https://learn.microsoft.com/azure/virtual-desktop/screen-capture-protection), checked 2026-12-19). Verify Microsoft Teams VDI 2.0 compatibility so authorized screen sharing does not turn black. SCP is **not** DRM and cannot stop a phone camera.
- **Watermarking (optional):** Overlays a QR code carrying Connection ID or Device ID to deter photos ([watermarking](https://learn.microsoft.com/azure/virtual-desktop/watermarking), checked 2026-12-19). Caveats: unsupported clients are **rejected** with a generic error, RemoteApp is not watermarked, and direct `mstsc.exe` bypasses watermarking.

### 2d. Hostname / domain rules without decryption

Block unsanctioned AI domains across browsers, scripts, and CLI tools without managing a decryption CA:

- **Microsoft Defender for Endpoint Web Content Filtering + Custom Indicators (`$0` incremental):** Included with M365 E3 (MDE P1), Business Premium (Defender for Business), and E5 (MDE P2)—all eligible for Windows 11 Enterprise multi-session ([onboard-windows-multi-session-device](https://learn.microsoft.com/defender-endpoint/onboard-windows-multi-session-device), checked 2026-12-19). Uses SmartScreen in Edge and Network Protection on non-Edge processes (blocking HTTPS FQDNs on all ports provided QUIC and Encrypted Client Hello are disabled in non-Edge browsers; [web-protection-overview](https://learn.microsoft.com/defender-endpoint/web-protection-overview)). Custom indicator propagation takes up to 2 hours.
- **Existing Hub Azure Firewall or `oss-nva` (`squid` + `nftables`) (`$0` incremental):** Add FQDN deny rules for third-party consumer AI domains (`chatgpt.com`, `claude.ai`, `gemini.google.com`, `deepseek.com`, `perplexity.ai`, `grok.com`), public DoH endpoints, and direct model APIs (`api.openai.com`, `api.anthropic.com`, `generativelanguage.googleapis.com`, `api.x.ai`).
- **Azure DNS Resolver Policy (for `Standalone` VNets with no firewall):** Attach directly to the AVD VNet in the same region (1 policy per VNet, applies to all subnets). Retail pricing: **`$0.60` per million queries** and **`$0.50/month` per 1,000 domains** in a domain list—**no `$180/month` DNS Private Resolver endpoints required** ([Azure DNS pricing](https://azure.microsoft.com/pricing/details/dns/), [dns-security-policy](https://learn.microsoft.com/azure/dns/dns-security-policy), checked 2026-12-19). Route `DNSQueryLogs` to Azure Storage with a 14–30 day lifecycle deletion rule rather than un-capped Log Analytics (`$2.30/GB` in `eastus`). Pair with Edge `DnsOverHttpsMode = off`, NSG egress deny on external TCP/UDP `53` and `853` (**explicitly allow the [Azure platform DNS wire IP](https://learn.microsoft.com/azure/virtual-network/what-is-ip-address-168-63-129-16) and VNet-internal DNS**), and MDE/firewall blocks on known public DoH providers (note: TCP/UDP `443` DoH to unlisted endpoints remains a residual DNS bypass).
- **Avoid buying a new Azure Firewall just for hostname blocking:** Live `eastus` retail prices (checked 2026-12-19): Basic is `$0.395/hr` (`~$288.35/mo` + `$0.065/GB`), and Standard is `$1.25/hr` (`~$912.50/mo` + `$0.016/GB` + `$0.07/hr` capacity unit).

### 2e. Endpoint DLP on session hosts (if licensed)

Included only with **M365 E5** or **E3 + Microsoft Purview Suite** (`+$12/user/mo` on E3; not included in E3 or Business Premium standalone per the [Purview service description](https://learn.microsoft.com/office365/servicedescriptions/microsoft-365-service-descriptions/microsoft-365-tenantlevel-services-licensing-guidance/microsoft-purview-service-description#microsoft-data-loss-prevention-endpoint-data-loss-protection-dlp), checked 2026-12-19).

- **Multi-session support:** Microsoft lists **Windows 11 Enterprise multi-session** as supported on AVD (docs list 21H2 and 22H2; validate newer 23H2/24H2/25H2 builds in pilot before production rollout; [endpoint-dlp-getting-started](https://learn.microsoft.com/purview/endpoint-dlp-getting-started#windows-10-and-windows-11-onboarding-procedures), checked 2026-12-19).
- **Critical AVD known issue:** Microsoft explicitly documents that **you cannot monitor Copy to Clipboard or enforce Endpoint DLP on AVD via browsers**—that egress is monitored via RDP session actions instead, and redirected USBs appear as `Copy to network share`.
- **Operational takeaway and precedence test:** On multi-session AVD, use **Edge for Business inline Purview DLP (`2b`)** for browser paste/upload protection, and reserve **Endpoint DLP** for local-file, print, non-browser app, and RDP-level controls. Because Endpoint DLP takes precedence over Edge inline DLP when both match the same user, context, and action, add an explicit pilot test confirming Edge inline DLP still fires when Endpoint DLP is enabled on the same host.

### 2f. TLS inspection (Azure Firewall Premium / SSE) — only if a gap remains

**Not recommended as a near-zero default.** Live `eastus` retail prices (Azure Retail Prices API, checked 2026-12-19) and platform limitations make network TLS inspection the most expensive and brittle layer:

| Option | Retail cost (`eastus`, 730 hrs/mo) | Multi-session AVD & AI coverage reality |
|---|---|---|
| **Azure Firewall Premium** (base TLS inspection) | **`~$1,358/mo` standing** (`$1.75/hr` deployment + `$0.11/hr` CU) + `$0.016/GB` data | Provides IDPS, full URL path filtering, and advanced web categories—**not** AI prompt/DLP scanning by itself |
| **+ Azure Firewall AI Security add-on** (public preview) | **`+~$840/mo` standing** (`$1.00/hr` deployment + `$0.15/hr` CU) + `$0.17/GB` DLP + `$2.26/100K` Malware + `$0.30/100K` App Threat req | Total **`~$2,197/mo` standing** before GB/request/Key Vault/Log Analytics meters. **Portal-only (no Bicep/CLI/Terraform)** and limited to East Asia, UK South, and West Central US ([ai-security-concepts](https://learn.microsoft.com/azure/firewall/ai-security-concepts), checked 2026-12-19)—piloting from `eastus` adds cross-region peering/egress fees and manual cleanup outside IaC teardown |
| **Microsoft Entra Internet Access** (SSE / GSA) | `$5/user/mo` standalone (`$12/user/mo` Entra Suite) | **Windows GSA client explicitly does not support AVD multi-session** ([how-to-install-windows-client](https://learn.microsoft.com/entra/global-secure-access/how-to-install-windows-client), checked 2026-12-19) |

- **Known breakage and operational costs** ([firewall-known-issues](https://learn.microsoft.com/troubleshoot/azure/firewall/firewall-known-issues#azure-firewall-premium-known-issues), checked 2026-12-19):
  - AVD required endpoints **must bypass TLS inspection** (Microsoft prohibits SSL termination on AVD service traffic).
  - No QUIC/HTTP3 inspection (must block UDP 443 to force TCP fallback), no Encrypted SNI/ECH, no mutual TLS (client cert auth), and client-side TLS downgrades to TLS 1.2.
  - Intermediate CA key in Key Vault requires lifecycle rotation (known issue warns of expiration up to 2 months early; self-signed CAs do not auto-renew).
  - Certificate-pinned apps break or require exemptions (blind spots), and every non-Windows trust store on golden images (Python `SSL_CERT_FILE`, Node `NODE_EXTRA_CA_CERTS`, Java keystore, Git) needs explicit CA configuration.
  - Double-TLS handshakes add connection latency and logon-time OCSP/CRL overhead; scanning streaming AI responses buffers output and delays time-to-first-token.

### 2g. Cooperative gateway for internal apps or agents *(deferred to v2)*

**Deferred to v2 in `avd-ops`.** In v1, session hosts simply block direct external LLM API domains (`api.openai.com`, `api.anthropic.com`, `generativelanguage.googleapis.com`, `api.x.ai`) at `2d`. The options and security boundaries below are preserved for v2 when internal scripts, LOB apps, or agents need managed model API access.

If internal scripts, LOB apps, or agents call LLM APIs in v2, **never store provider keys or shared gateway keys** (`LITELLM_MASTER_KEY`, virtual keys, APIM subscription keys) on session hosts, and **never attach `Cognitive Services OpenAI User` or gateway-caller RBAC to the session-host VM Managed Identity**—on a pooled host, any user session can query IMDS (`169.254.169.254`) or read host environment/config secrets (respecting the LASR IMDS boundary in [defensive minimalism and LASR](defensive-minimalism-lasr.md)). Require **per-user Entra ID OAuth/OIDC bearer tokens** for in-session callers, or isolate LLM calls to off-host backend services. Disable request/response body logging by default (metadata and token counts only), and configure **per-key/per-model token and dollar spend caps** on every backend to stop runaway loops.

| Gateway option | Incremental cost (live `eastus` / vendor docs, 2026-12-19) | Fit and caveats |
|---|---|---|
| **Azure OpenAI / Microsoft Foundry + Managed Identity** | `$0` gateway fee (upstream token spend only) | Best for Azure-hosted off-host backends; assign `Cognitive Services OpenAI User` to the backend identity, never the session host VM |
| **Azure API Management** ([docs](https://learn.microsoft.com/azure/api-management/genai-gateway-capabilities), [tiers](https://learn.microsoft.com/azure/api-management/api-management-features)) | Consumption: `$0/mo` idle (`1M` free, `$0.035/10K`); Basic v2: `~$150/mo` (`$0.03/10K`); Standard v2: `~$700/mo` (`$0.025/10K`) + LA ingestion | **Consumption is public-endpoint-only** (no Private Endpoint or VNet integration). Basic v2 adds Anthropic Messages API but still lacks PE/VNet. **Standard v2 (`~$700/mo`)** is the lowest v2 tier with inbound Private Endpoints and outbound VNet integration |
| **Cloudflare AI Gateway (BYOK)** ([docs](https://developers.cloudflare.com/ai-gateway/features/)) | `$0/mo` on Workers Free (BYOK + 2 predefined DLP profiles free; Guardrails billed as Workers AI tokens) | Subject to Workers Free daily request/neuron ceilings; configure upstream BYOK spend caps and fail-closed behavior; crossing into paid tiers triggers a [Guardrail 5](https://github.com/avd-ops/avd-ops/blob/main/docs/guardrails.md#5-free-and-open-first-paid-services-need-a-decision) decision record; legacy spend limits deprecated; DLP response scanning buffers streams |
| **Self-hosted LiteLLM Proxy (MIT) on Azure Container Apps** | Stateless mode scales to zero (near-`$0` idle); **stateful mode adds 24/7 PostgreSQL + ACR + LA standing meters** | DB-backed virtual keys and per-app budgets **cannot** run at `$0` idle; requires Key Vault-backed `LITELLM_MASTER_KEY` inside the gateway runtime and patching upkeep |

Pair the gateway with egress hostname blocks (`2d`) on direct provider APIs (`api.openai.com`, `api.anthropic.com`, `generativelanguage.googleapis.com`, `api.x.ai`) from session hosts so apps cannot bypass the gateway.

## 3. Recommended minimum stack and residual gaps

Start with the included Tier 0 baseline and add Tier 1 Purview Edge DLP only when allowing an AI service requires content-aware blocking.

<!-- more -->

### Tier 0: Included near-zero baseline (recommended starting point)

- **Cost:** `$0` incremental on existing M365 E3, Business Premium, or E5 for endpoint/browser/RDP controls—plus metered log ingestion (`$2.30/GB` if sent to Log Analytics) and **`$0.60/1M` queries + `$0.50/mo` per 1,000 domains** if adding Azure DNS Resolver Policy on a `Standalone` VNet with no existing firewall or NVA.
- **Bundle (v1):**
  1. **Discovery (`1`):** MDE-to-MDA (if E5 or Defender for Business **plus** MDA license), Cloud App Discovery log upload (if E3 **plus** existing `HubPeered` FW/NVA), or `Alert`-mode DNS Resolver Policy to Storage with 14–30 day lifecycle expiry (`Standalone` VNet).
  2. **Identity (`2a`):** Entra CA (MFA + compliant/Entra-joined host on work-account Microsoft 365 Copilot / Copilot Chat EDP), disable user OAuth app consent, and Windows TRv2 blocking consumer MSA Copilot + external Entra tenants.
  3. **Browser and runtimes (`2b`):** Edge for Business mandatory sign-in (`RestrictSigninToPattern = .*@contoso\.com$`), single work profile, `ExtensionInstallBlocklist = ["*"]` + allowlist, `DnsOverHttpsMode = off`, `URLBlocklist` blocking third-party consumer AI domains, and WDAC/AppLocker (`Audit` pre-flight first) restricting unmanaged browsers and unauthorized CLI/script runtimes (allowlisting Intune/FSLogix/AVD scripts and SxS stack binaries).
  4. **RDP session (`2c`, locked v1 defaults):** `drivestoredirect:s:;usbdevicestoredirect:s:;redirectcomports:i:0;redirectprinters:i:0`, **Restrict clipboard transfer from server to client = Enabled → `Disable clipboard transfers from server to client`** (or full `redirectclipboard:i:0`), and Screen Capture Protection enabled (`fEnableScreenCaptureProtection`, after Teams VDI 2.0 check).
  5. **Hostname rules (`2d`):** MDE Web Content Filtering + Custom Indicators, paired with existing Hub FW / `oss-nva` or Azure DNS Resolver Policy blocking third-party consumer AI domains, known public DoH hosts, and direct external API endpoints (`api.openai.com`, `api.anthropic.com`, `generativelanguage.googleapis.com`, `api.x.ai`). Cooperative API gateways (`2g`) are **deferred to v2**.

### Tier 1: Targeted content-aware add-on (only if a real gap remains)

- **Cost:** `$0` if M365 E5 is already licensed; **`+$12/user/mo`** commercial annual list for **Microsoft Purview Suite** on M365 E3 (scope first to high-risk groups on dedicated hosts so auto-pushed Intune policies do not hit unlicensed co-tenants). **SMB step-up note:** Business Premium (`$22/user/mo`, 300-seat cap) lacks full parity with E3 + Purview Suite (e.g., 3rd-party DSPM for AI), so stepping up to Tier 1 costs **`$42.45–$51.00/user/mo`** (E3 + Purview) or **`$51.45–$60.00/user/mo`** (E5). **Use free trial seats—not 12-month NCE purchases—for the 4-week pilot.**
- **Use:** Enable the **Microsoft 365 Copilot and Copilot Chat** Purview DLP policy location (to stop sensitive/labeled data entering the approved v1 Copilot tool) plus **Purview inline DLP in Edge for Business (`2b`)** as defense-in-depth for any supported unmanaged AI sites not blocked by hostname. Add Endpoint DLP (`2e`) only for non-browser file/print/RDP egress. Do **not** buy Azure Firewall Premium TLS inspection (`2f`) unless a regulatory mandate requires network-level inspection for non-browser traffic that endpoint controls cannot cover.

### What this minimum stack still misses

- **Unmanaged personal devices / BYOD:** Staff opening personal AI tools outside AVD unless Entra Conditional Access restricts M365 app access to compliant devices or Edge MAM profiles.
- **Physical analog exfiltration:** Personal phones photographing screens or staff manually retyping short values (watermarking only deters and traces; it cannot prevent).
- **Embedded AI inside approved SaaS:** AI features built into allowed Microsoft 365, CRM, ticketing, note-taking, design, or IDE tools route through those vendors' domains and evade hostname blocklists.
- **New AI domains, mirrors, and unlisted DoH:** Newly launched AI sites evade static `URLBlocklist` and DNS lists until updated (MDE Web Content Filtering reduces lag); non-Edge processes using DoH over TCP/UDP `443` to unlisted endpoints can bypass DNS-only rules.
- **Non-listed unmanaged AI in Purview Edge DLP:** Services outside Microsoft's 19-app list (such as `claude.ai` as of 2026-12-19) require explicit hostname blocking (`2d`) or enterprise SSO controls rather than Purview unmanaged-app inline DLP.
- **Content sent to Microsoft 365 Copilot / Copilot Chat:** While EDP protects prompts under Microsoft's DPA/Product Terms (no foundation-model training), Tier 0 does not block pasting sensitive or labeled files into Copilot Chat—that requires Tier 1 Purview's **Microsoft 365 Copilot and Copilot Chat** DLP location and sensitivity labels.
- **Local/offline LLMs:** Small local models run on hosts unless prevented by WDAC/AppLocker and standard-user permissions.

## 4. Pilot plan (one host pool)

Run a four-week pilot on one isolated host pool with baseline logon metrics, audit-first rollout, and tiered rollback procedures.

<!-- more -->

### Pilot scope and budget boundary

- **Target:** One **pre-existing** isolated pilot host pool (`10–25` volunteer users across 2–3 representative roles, including at least 1–2 power/analyst users who rely on copy/paste, printing, or Teams screen sharing).
- **Isolation:** Dedicated Entra pilot group, Intune assignment filter/group targeting pilot hosts only, pilot-pool RDP properties, and—for `Standalone` VNets—link DNS Resolver Policy **only if a pre-existing isolated pilot VNet with egress exists** (if hosts share a production VNet, skip VNet-wide DNS Resolver Policy during the pilot and test host/Edge/MDE controls only).
- **Cost boundary:** The **`<= $10/mo`** cap applies strictly to **policy and telemetry deltas on pre-existing pilot compute/VNet resources**. Budget dedicated pilot VMs/disks/FSLogix/NAT Gateway (`~$32.85/mo + $0.045/GB`), shared hub Log Analytics ingestion (`$2.30/GB`), and M365 license trials separately.

### Schedule (4 weeks)

| Week | Phase | Actions (owner-executed) |
|---|---|---|
| **Week 0** | Baseline, guardrails & notice | Confirm licenses and egress path; start **free trial seats** only if testing Tier 1 (no annual NCE buy); issue written **staff privacy & acceptable-use notice**; set Purview/prompt-log viewer RBAC separate from IT admins; configure Azure Budget action group, VM autoscale/deallocate schedule, and Log Analytics daily cap; snapshot existing RDP, Intune, MDE, NSG, CA, and FW configs; record 5-day baseline logon duration (P50/P95 from `WVDCheckpoints`, stratified cold vs. warm host). |
| **Weeks 1–2** | Audit / discovery | Enable Cloud App Discovery / MDE integration, DNS Resolver Policy in `Alert` mode (if isolated pilot VNet), **WDAC/AppLocker in `Audit` mode** (verify Intune/FSLogix/AVD scripts and SxS binaries), and (if E5/Purview trial) Purview Edge DLP in **simulation** mode (metadata-only if possible). Review top discovered AI domains and finalize allowlist/blocklist. |
| **Week 3** | Soft enforce | Apply pilot-scoped CA/TRv2, Edge sign-in/profile/extension lock, `DnsOverHttpsMode = off`, NSG 53/853 deny (allowing Azure platform DNS wire IP), directional clipboard (`Enabled → Disable server to client`), Screen Capture Protection, and hostname blocks on pilot pool. Set Purview DLP (if licensed) to **Warn / policy tip** with business justification. |
| **Week 4** | Block, test & decide | Move approved unsanctioned-AI blocks, validated WDAC/AppLocker rules, and (if tested) Purview DLP text/file upload rules to **Block**. Run negative-control bypass tests (incognito, alternate browser, DoH probe, direct API `curl`, and Edge-vs-Endpoint DLP precedence check if both active). Decide go/no-go or Tier 1 licensing. |

### Metrics and pass/fail gates

| Metric | Source | Pass gate for broader rollout |
|---|---|---|
| Block effectiveness & bypass rate | Negative-control tests + MDE, `DNSQueryLogs`, FW/NVA, Purview logs | Top 10 domains classified; `100%` of scripted pilot bypass probes blocked (or explicitly accepted as residual gap) |
| False blocks / app breakage | Pilot helpdesk tickets + Teams screen-share & SxS clipboard checks | `0` unresolved **P1** (cannot sign in / core LOB down) or **P2** (primary task blocked with no workaround) tickets; SxS binaries & FSLogix/Intune scripts clean |
| User friction (enforcement weeks only) | End-of-Week 3 & Week 4 3-question survey (`>= 70%` response rate) | `< 20%` of respondents report material daily friction; work-account Microsoft 365 Copilot / Copilot Chat (EDP) documented and linked as the v1 approved AI alternative |
| Logon time impact (P50 and P95) | AVD Insights `WVDCheckpoints` (profile load + session start phases, cold vs. warm stratified) | **Both** `P50 < +10% AND < +3s`, **and** `P95 < +15% AND < +6s` vs. Week 0 warm baseline (note: flag 10–25 user P95 as directional) |
| Pilot policy/telemetry delta spend | Azure Cost Management (pilot + shared hub LA delta) | `<= $10/mo` policy/telemetry delta on pre-existing compute/VNet (automated Budget alert wired at `$8/mo`) |

### Tiered rollback procedure and meter teardown

- **Fast reversion (`< 15` min):**
  - *AVD RDP properties & SCP (`< 5` min):* Revert `customRdpProperty` and SCP profile from Week 0 snapshot (applies on next connect).
  - *DNS Resolver Policy (`< 5` min):* Switch rules from `Block` to `Alert` or unlink the pilot VNet.
  - *NSG TCP/UDP `53`/`853` rule (`< 5` min):* Remove the pilot deny rule if DNS breakage occurs.
  - *Entra CA & OAuth consent (`< 5` min):* Set pilot CA policy to `Report-only` or exclude the pilot group.
  - *Edge & TRv2 Intune profiles (`< 15` min):* Remove pilot group assignment and trigger sync (`edge://policy` reload).
- **Delayed propagation (`<= 2` hr / reboot):**
  - *MDE Custom Indicators & WCF (`<= 2` hr):* Flip indicator to `Allow` or remove pilot device group from WCF block policy.
  - *WDAC / AppLocker (policy removal + host reboot):* Remove CI policy / revert to `Audit` mode and reboot pilot hosts to restore blocked binaries.
  - *Endpoint DLP (`2e`):* Exclude pilot devices/users from the DLP policy and allow policy sync.
  - *Purview Edge DLP unmanaged-app policies:* Disable the Purview policy **and manually verify** companion auto-pushed Intune/Edge browser-blocking policies were retracted (do not assume automatic cleanup) so Chrome/Firefox do not stay locked out.
- **Mandatory meter teardown (end of pilot, if not promoted):** Delete temporary DNS Resolver Policies and domain lists (`$0.50/mo/1K` domains), remove diagnostic settings (`AZFWDnsQuery`, `AZFWApplicationRule`, `DNSQueryLogs`), delete or set 14–30 day lifecycle expiry on Storage log sinks, and deallocate/remove any temporary pilot VMs, disks, shares, or NAT Gateways.

## 5. Red-team review and revisions

An independent three-lens red-team review produced 7 high, 12 medium, and 2 low findings; all actionable fixes are folded into this note.

<!-- more -->

Prior to opening the PR, an independent 3-lens adversarial review (**Security & Privacy**, **Cost & Meters**, **Contracts & Rigor**) audited this design note (0 `CRITICAL`, 7 `HIGH`, 12 `MEDIUM`, 2 `LOW`). Key revisions applied:

| Severity | Finding summary | Revision applied in this note |
|---|---|---|
| **HIGH** | Inverted clipboard GPO (`Restrict clipboard transfer from server to client = Disabled` leaves exfiltration open) | Fixed `2c`, Tier 0, and Week 3 to **`Enabled` → `Disable clipboard transfers from server to client` (`SCClipLevel = 0`)**. |
| **HIGH** | Shared gateway keys or gateway-authorized VM MIs on pooled session hosts expose credentials via IMDS / host memory | Strengthened `2g` and Tier 0: forbid shared gateway keys and VM MIs on hosts; require per-user Entra tokens or off-host backends. |
| **HIGH** | Stateful LiteLLM Proxy claimed `"near-$0 idle"` despite needing a 24/7 database; missing backend spend caps | Separated stateless vs. stateful LiteLLM standing meters (PostgreSQL/ACR/LA) and mandated per-key/per-model token and dollar spend caps in `2g`. |
| **HIGH** | Pilot `<= $10/mo` cap collided with dedicated compute/NAT, shared hub LA ingestion, and Purview seat trials | Scoped `<= $10/mo` strictly to policy/telemetry delta on pre-existing compute/VNet; required Week 0 Budget alert, autoscale/deallocate, LA daily cap, and free trials. |
| **HIGH** | Rollback SLA contradiction (`< 15 min` vs. `<= 2 hr`), missing rollbacks (WDAC, Endpoint DLP, NSG, CA), and incomplete meter teardown | Split rollback into `< 15 min` vs. `<= 2 hr`/reboot, added all missing rollback steps + Purview Intune retraction verification, and added mandatory meter teardown. |
| **HIGH** | Pilot metrics used `or`, left P95 unconstrained, mixed audit/enforce survey weeks, and lacked bypass probes | Replaced with `AND`-ed P50/P95 `WVDCheckpoints` thresholds (cold/warm stratified), Weeks 3–4 survey denominator, objective P1/P2 definitions, and bypass probes. |
| **HIGH** | Generated KB/site artifacts (`README.md`, `llms.txt`, `site/docs/`) must be rebuilt and pass checks before PR | Rebuilt via `scripts/kb/build.py` and `scripts/site/build-docs.mjs` and verified via `validate.py`, `unittest`, and `node --test`. |
| **MEDIUM** | Prompt-payload RBAC omitted Purview DSPM/Activity Explorer and cooperative gateways | Separated Purview Content Explorer/prompt viewer RBAC from IT admins; defaulted cooperative gateways to metadata-only logging. |
| **MEDIUM** | NSG 53/853 deny lacked Azure platform DNS wire IP exclusion and missed TCP/UDP 443 DoH | Added Azure platform DNS/VNet exclusion, public DoH endpoint blocking, and documented unlisted TCP/443 DoH bypass in `2d` and Section 3. |
| **MEDIUM** | WDAC/AppLocker scope drifted between `2a` and Tier 0; lacked `Audit`-mode pre-flight | Aligned Tier 0 with `2a` (browsers + CLI/script runtimes) and added Weeks 1–2 `Audit` pre-flight protecting Intune/FSLogix/AVD scripts and SxS binaries. |
| **MEDIUM** | Missing blast-radius guards (CA, Purview auto-policies, co-tenant spillover) & Edge-vs-Endpoint DLP precedence test | Scoped pilot CA and Purview policies to pilot groups/dedicated hosts; added explicit Edge-vs-Endpoint DLP precedence test in Week 4. |
| **MEDIUM** | Weak `RestrictSigninToPattern` regex (`.*@contoso.com`) | Escaped dot and anchored end: `.*@contoso\.com$`. |
| **MEDIUM** | Omitted live `eastus` Log Analytics ingestion (`$2.30/GB`), APIM PE/VNet gap, `+$189.80/mo` Firewall CU meters, Cloudflare quotas/Guardrail 5, BP-to-E3/E5 step-up, and MDA/log-upload entitlement contradictions | Updated live pricing across Sections 1, 2d, 2f (`~$1,358/mo` Premium + `~$840/mo` AI Security), 2g (APIM Standard v2 `~$700/mo` for PE/VNet; Cloudflare quotas + Guardrail 5), and reconciled Business Premium/Cloud App Discovery prerequisites. |
| **MEDIUM** | Contradiction between `summary` and pending Section 5, `"none yet"` survey gate conflict, and `kb-freshness` exemption | Populated Section 5, locked v1 approved AI to M365 Copilot/EDP (removing the `"none yet"` survey branch), and noted 90-day manual re-check for `status: plan` pricing claims. |
| **LOW** | Pilot VNet 1-policy-per-VNet ambiguity & duplicate `sources:` front-matter URLs | Clarified skip-DNS-policy option for shared production VNets and trimmed `sources:` to non-inline URLs only. |

## 6. v1 scope decisions and adopter checklist

v1 locks Microsoft 365 Copilot with strict RDP controls for avd-ops and defers cooperative API gateways to v2; adopters still configure four tenant-local items before piloting.

<!-- more -->

### Locked `avd-ops` v1 scope decisions

| Item | v1 decision |
|---|---|
| **Target** | `avd-ops` reference architecture ([avd-toolkit](../repos/avd-toolkit.md) `deploy/`)—not a specific existing tenant |
| **Approved AI service** | **Microsoft 365 Copilot / Microsoft Copilot Chat (with Enterprise Data Protection)** only; block third-party consumer AI domains and consumer MSA Copilot |
| **Assumed licenses** | None hard-coded; license-tier matrix covers Business Premium, E3, E5, and optional Purview Suite / Copilot add-ons |
| **Session UX defaults (`2c`)** | Drives, USB, COM, and local printers disabled (`drivestoredirect:s:;usbdevicestoredirect:s:;redirectcomports:i:0;redirectprinters:i:0`); server-to-client clipboard disabled (`SCClipLevel = 0`, or full disable); Screen Capture Protection enabled (Teams VDI 2.0 verified) |
| **Cooperative API gateway (`2g`)** | **Deferred to v2**; v1 blocks direct external LLM API domains at `2d` |

See [Decision 0057](../decisions/0057-m365-copilot-tier1-integration.md) and [m365-copilot-integration-spec.md](../../m365-copilot-integration-spec.md) for the staged Plane B closed-loop rollout into `avd-toolkit` (`standards/` and `deploy/planes/`) and `avd-inspect` (with `avd-remediate` archived under [Decision 0084](../decisions/0084-consolidate-org-to-three-active-repos-and-archive-vault.md), alongside Plane A operator integration via `avd-swarm-mcp` in `avd-toolkit/workbench/`).

### Adopter pre-pilot checklist (tenant-local settings)

Each adopter deploying this v1 design inside a real tenant still supplies four local choices before starting Week 0:

1. **Tenant M365 SKUs:** Confirm active Business Premium, E3, E5, Defender for Cloud Apps, Purview Suite, or M365 Copilot seat entitlements.
2. **Egress and VNet topology:** Identify whether session hosts use a `Standalone` NAT Gateway, a hub Azure Firewall (SKU), or an OSS/third-party NVA, and whether an isolated pilot VNet exists for DNS Resolver Policy.
3. **Privacy notice and log RBAC:** Supply the jurisdiction-appropriate employee monitoring notice, assign Purview Content Explorer / prompt-log viewer RBAC separately from IT admins, and set metadata-only retention where required.
4. **Pilot host pool and BYOD posture:** Pick one pre-existing pilot host pool (`10–25` volunteers) and decide whether Entra Conditional Access blocks unmanaged personal devices from M365 apps in parallel.
