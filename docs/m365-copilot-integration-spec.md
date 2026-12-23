# Spec: Tier 1 Microsoft 365 Copilot Integration (`avd-ops`)

Status: Accepted (`2026-12-22`), companion technical specification to [Decision 0057](knowledge/decisions/0057-m365-copilot-tier1-integration.md). Phases 0–4 are merged (`avd-ops` #345/#362, `avd-swarm` #216/#224/#227/#229/#231, `avd-assess` #157/`v5.0.0`/#175, `avd-current-state` #190, `avd-landing-zone` #289/#290/#291, `avd-remediate` #31, `avd-second-brain` #238); `$0.00` live Microsoft Graph Plane B validation, live hosted `avd-swarm-mcp` Mode B ACA validation, the ACA `ingress.corsPolicy` `OPTIONS` preflight re-check, and the Plane B Win11 multi-session guest-OS pilot all passed (`2026-12-23`, with Intune MDM/TRv2 enrollment-lag caveat and 4 observed SxS binaries recorded in `avd-assess`). Optional Phase A2 (Microsoft 365 Agents SDK Custom Engine Agent) remains parked, and zero standing spend is authorized. Microsoft Learn facts below were verified on `2026-12-22`.

> [!NOTE]
> Community research project. Use at your own risk. No warranty. Personal project, not for production, provided "as is", and not affiliated with, endorsed by, or supported by the author's employer, Liquidware, ServiceNow, or Microsoft.

**Bottom line.** Make Microsoft 365 Copilot a Tier 1 integration across **both planes** without adding a second write path, a second plan store, or mandatory paid licenses: **(Plane A)** a pro-code, `$0` Copilot Chat–eligible **Declarative Agent + MCP Plugin + MCP Apps** frontend over `avd-swarm-mcp` Mode B (with an optional **Microsoft 365 Agents SDK** Custom Engine Agent adapter for gateway-shielded Teams/Copilot turns), and **(Plane B)** a closed-loop rollout of [secure-staff-ai-use-avd.md](knowledge/concepts/secure-staff-ai-use-avd.md) across `avd-assess`, `avd-current-state`, `avd-landing-zone/planes/`, and `avd-remediate`. GitHub Copilot stays distinct across the repo dev-loop and external MCP harness lanes.

---

## 1. Two-Plane Architecture and Copilot Lane Map

| Product / Plane | Role in `avd-ops` | Primary Surface | Runtime / Repo Touchpoints | Status Target |
|---|---|---|---|---|
| **M365 Copilot — Plane A (Operator Front End)** | Conversational and widget-based AVD operations frontend over `avd-swarm` | M365 Copilot Chat (Phase A1); optional Teams + M365 Copilot (Phase A2) | `avd-swarm-mcp` Mode B (`Streamable HTTP`), `adapters/m365-copilot/`, optional Agents SDK adapter | **Tier 1** (Decision 0057) |
| **M365 Copilot — Plane B (Estate / Staff AI Governance)** | Sole v1 sanctioned AI service for staff working inside pooled AVD session hosts, with layered EDP/TRv2/Edge/RDP/Purview controls | Windows 11 Enterprise multi-session + Edge for Business | `avd-assess`, `avd-current-state`, `avd-landing-zone/planes/{entra,intune,m365}`, `avd-remediate`, `avd-second-brain` | **Tier 1** (Decision 0057) |
| **GitHub Copilot — Dev-Loop** | Coding, PR authoring, and advisory PR review across `avd-ops` repositories | IDE Chat, Copilot CLI, Coding Agent, Code Review | `.github/copilot-instructions.md`, `.github/instructions/`, `.github/agents/`, `.github/prompts/`, `.github/hooks/`, `copilot-setup-steps.yml`, `.claude/skills/` | **Tier 1** (PR #344 in `avd-ops`) |
| **GitHub Copilot — Operator MCP Harness** | External MCP client calling `avd-swarm-mcp` alongside Antigravity, Claude Desktop/Code, Codex, OpenCode, VS Code, and Cursor | VS Code / Copilot CLI | `avd-swarm-mcp` Mode A (`stdio`) and Mode B (`Streamable HTTP`) under `interactive-harness` (`isPerson: false`) | Listed explicitly in `avd-swarm` spec follow-up |

---

## 2. Plane A — Phase A1: Declarative Agent + MCP Plugin + MCP Apps (Primary Tier 1 Path)

```text
M365 Copilot Chat (zero-PAYG baseline)
  |
  |  Declarative Agent (declarativeAgent.json + ai-plugin.json)
  |  - Pro-code Git manifests validated by wiqd / CI
  |  - Zero tenant SharePoint/Graph/Dataverse knowledge sources
  |  - Pinned 11-tool allowlist (dynamic tool discovery OFF)
  v
Entra SSO (preferred) or Static OAuth 2.1 + PKCE S256 (DCR disabled)
  |
  v
avd-swarm-mcp Mode B (Streamable HTTP, ACA minReplicas: 0)
  |  - Caller mapped by azp/appid -> interactive-harness (isPerson: false)
  |  - Presenting Mcp.Tools.ReadWrite returns 403
  |  - requestedBy := token.oid; zero token passthrough; zero Plan Store write role
  |  - --egress-mode redacted (allowlist + HMAC + nonce-delimited untrusted framing)
  |  - Kill switch: halt-agents blocks M365 Copilot (403); Workbench L0 reads stay open
  v
11 Frozen-Allowlist Tools + Sandboxed ui:// Preact MCP Apps
  |  - Widget host CORS allowlist: {hashed-mcp-domain}.widget-renderer.usercontent.microsoft
  |  - Zero Azure writes, zero L1 triggers, zero in-chat / in-widget approve buttons
  v
Out-of-Band L2 Approval ONLY (cli / itsm / github-env)
  - Full 64-hex planHash + writtenCostEstimate + go batch <id> $<total>
```

### 2.1 Pro-code Git packaging and pinned tools

- **Canonical location:** `avd-swarm/adapters/m365-copilot/` holds source-controlled manifests (`declarativeAgent.json`, `ai-plugin.json`, app manifest, icons, and README). Low-code portal-authored Copilot Studio agents are **excluded from Tier 1** to prevent portal-only data-plane drift.
- **Validation toolchain:** Author and validate offline using **Work IQ Dev Tools** (`wiqd agent validate --mode source`, `wiqd agent package`) per Microsoft Learn ([build-mcp-plugins](https://learn.microsoft.com/plugins/build-mcp-plugins), checked 2026-12-22); Microsoft 365 Agents Toolkit remains supported for existing VS Code workflows.
- **Mandatory pinned tool catalog:** Disable `ai-plugin.json` dynamic tool discovery. Pin the exact 11 frozen-allowlist tools from `avd-swarm/docs/mcp-server-spec.md` §4:
  1. `avd_posture_get` (`estate-posture/v1`, L0 read)
  2. `avd_blueprint_draft` (`deploy-blueprint/v1`, L0 read, inert `.parameters.json` only)
  3. `avd_plan_inspect` (`plan-gate-inspector/v1`, L0 read, full 64-hex `planHash`)
  4. `avd_benchmark_compare` (`benchmark-optimize/v1`, L0 read)
  5. `avd_brain_query` (`second-brain-lineage/v1`, L0 read)
  6. `avd_evidence_query` (`evidence-console/v1`, L0 Analytics tables only)
  7. `avd_evidence_query_metered` (`evidence-console/v1` + L2 draft, Basic/Aux never execute inline)
  8. `avd_propose_change` (`plan-gate-inspector/v1`, L0 draft -> L2 apply out-of-band)
  9. `avd_propose_playbook_run` (`plan-gate-inspector/v1`, L0 draft -> L2 apply out-of-band)
  10. `avd_status_get` (`status-summary/v1`, L0 read)
  11. `avd_budget_check` (`budget-summary/v1`, L0 read)
- **Hard exclusions:** Zero Azure write tools, zero L1 containment triggers, and zero `/halt` prompt exposure.
- **Zero tenant knowledge sources in `declarativeAgent.json`:** Omit SharePoint, Copilot Connectors, Dataverse, Email, People, Teams messages/meetings, and embedded files from the Declarative Agent manifest. All AVD estate facts, runbooks, and KB lineage flow strictly through `avd-swarm-mcp`, keeping the agent within the `$0` incremental **Copilot Chat (no usage-based billing)** tier (Section 4).

### 2.2 Authentication and caller binding

Per Microsoft Learn ([plugin-authentication](https://learn.microsoft.com/plugins/plugin-authentication) and [plugin-mcp-apps](https://learn.microsoft.com/plugins/plugin-mcp-apps), checked 2026-12-22):

- **Dynamic Client Registration (DCR) stays disabled** in `avd-swarm-mcp` (`Decision 0055`).
- **Preferred scheme — Microsoft Entra SSO:** Register the delegated consent redirect URI `https://teams.microsoft.com/api/platform/v1.0/oAuthConsentRedirect` on the M365 Copilot plugin Entra client configuration. (Note: Microsoft documents that VS Code does not currently support SSO for dev-time tool fetching; use pinned manifests in Git rather than interactive SSO tool fetches.)
- **Alternative scheme — Static OAuth 2.1 + PKCE (`S256`):** Use redirect URI `https://teams.microsoft.com/api/platform/v1.0/oAuthRedirect` for Copilot (and `https://vscode.dev/redirect` only for dev-time Agents Toolkit tool fetch when needed). Include `offline_access` if automatic token refresh is required.
- **`governance/mcp-callers.yml` binding:** Register the M365 Copilot Entra client `azp`/`appid` under `interactive-harness` (`isPerson: false`) with delegated scopes split into `Mcp.Tools.Harness.Read` and `Mcp.Tools.Harness.Propose`. `resolve_mcp_caller()` must evaluate harness `azp`/`appid` **before** `person`, returning `403` if the client presents `Mcp.Tools.ReadWrite`. Set `requestedBy := token.oid` server-side, never forward inbound bearer tokens downstream, and keep zero Plan Store write role on the MCP server Managed Identity.

### 2.3 MCP Apps widget origin and CSP

Per Microsoft Learn ([plugin-mcp-apps](https://learn.microsoft.com/plugins/plugin-mcp-apps), checked 2026-12-22):

- **Widget host CORS allowlist:** Allow only the deterministic per-server widget renderer origin `{hashed-mcp-domain}.widget-renderer.usercontent.microsoft`, where `{hashed-mcp-domain}` is the SHA-256 hash of the `avd-swarm-mcp` hostname (no wildcard CORS).
- **Sandboxed `ui://` Artifact rendering:** Reuse Decision 0055's compiled Preact Artifact widgets under strict CSP Level 3 (`default-src 'none'; connect-src 'none'; img-src 'none'; script-src 'self'; style-src 'self'; font-src 'self'; object-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'; require-trusted-types-for 'script'; trusted-types default`). Render `approvalRoute` as copyable text or a server-templated `https:` link with exact parsed path-segment equality, displaying the **full 64-hex `planHash`** and zero approve buttons.

### 2.4 Security, redaction, and kill-switch invariants (Decision 0055 unchanged)

Because Microsoft 365 Copilot's orchestrator LLM runs **outside `avd-swarm/gateway/` Prompt Shields**, every compensating control from Decision 0055 and `avd-swarm/docs/mcp-server-spec.md` remains mandatory:

1. **Redacted allowlist egress (default):** `--egress-mode redacted` returns only typed fields marked `llmEgress: allowed`, applies a 256-bit CSPRNG per-session HMAC key for pseudonymization, and scrubs IPv4/IPv6, SAS, bearer tokens, connection strings, storage keys, and registration tokens.
2. **Untrusted-data framing:** Every tool, resource, and prompt response is NFKC-normalized with bidi/zero-width characters stripped and wrapped in per-response random-nonce delimiters (`<untrusted_avd_data nonce="<hex>">...</untrusted_avd_data nonce="<hex>">`).
3. **Ghost Trap canary exclusion:** Deterministically exclude `avd-security-canary=true` resources before computing aggregates ([Decision 0047](knowledge/decisions/0047-defensible-avd-architecture-and-preauthorized-l1-containment.md)).
4. **Zero in-chat approvals:** No Adaptive Card, widget button, or chat reply may approve an L2 action. All mutations require out-of-band approval (`cli`, `itsm`, or `github-env`) with `writtenCostEstimate`, full 64-hex `planHash`, and exact `go batch <id> $<total>` for spend-bearing plans.
5. **Kill-switch matrix:** `halt-actions` limits `propose_*` to non-persisted previews (`approvable: false`) and blocks metered LA queries; `halt-agents` refuses **all** M365 Copilot MCP tool, resource, and prompt calls (`403`) while browser AVD Workbench Layer 0 reads remain open; `halt-all` or an unreadable flag fails closed for every caller.

---

## 3. Plane A — Phase A2: Optional Custom Engine Agent Adapter (Microsoft 365 Agents SDK)

Off by default and separate from Phase A1. Deploy only when an adopter requires **Teams channel collaboration**, **mandatory `avd-swarm/gateway/` Prompt Shields** on every turn, **atomic gateway token caps**, or a **non-Copilot model** (Claude / Azure OpenAI / Foundry Hosted on Azure) inside M365 Copilot:

- **Framework:** Pro-code **Microsoft 365 Agents SDK** adapter (`avd-swarm/adapters/m365-agents-sdk/`) forwarding turns to `avd-swarm`'s existing `agent_api` and `gateway/`.
- **Why not Copilot Studio low-code orchestration:** Copilot Studio generative orchestration introduces recurring Copilot Credits billing and portal-managed data-plane state that is harder to govern in Git (parallel to [Decision 0043](knowledge/decisions/0043-foundry-is-an-optional-host-for-avd-swarm-agents.md)'s refusal of Foundry portal workflows). Excluded from Tier 1 under [Guardrail 5](guardrails.md#5-free-and-open-first-paid-services-need-a-decision).
- **Streaming ordering:** Per Microsoft Learn ([overview-custom-engine-agent](https://learn.microsoft.com/microsoft-365/copilot/extensibility/overview-custom-engine-agent), checked 2026-12-22), emit a single streaming sequence per user turn so Teams and M365 Copilot render text, widgets, and final messages deterministically.
- **Shared-channel tone and safety:** Omit playful `buddy-voice` asides in shared Teams channels (`avd-swarm/docs/buddy-voice.md` VQ2 default). Keep zero Adaptive Card approve buttons and enforce `halt-agents` / `halt-all`.
- **No Foundry-portal publishing:** Mirrors the updated verdict in [foundry-ops-agent-spec.md](foundry-ops-agent-spec.md) §5—skip Foundry's portal "Publish to Teams and M365 Copilot" flow in favor of Git-governed manifests and the Agents SDK adapter.

---

## 4. Licensing, Cost, and Sovereign Cloud Capability Matrix

### 4.1 Plane A licensing and cost (checked 2026-12-22)

Source: Microsoft Learn [Set up your development environment for your plugin](https://learn.microsoft.com/plugins/prerequisites#agent-capabilities-and-licensing-models).

| Capability | Copilot Chat (no PAYG) | Copilot Chat (PAYG Copilot Credits) | Licensed M365 Copilot (`+$30`/`+$21` user/mo) | Used by `avd-ops` Plane A? |
|---|---|---|---|---|
| Declarative Agent custom MCP actions | Included (usage limits apply) | Included | Included | **Yes (Phase A1 baseline)** |
| MCP Apps (`ui://` interactive widgets) | Included (usage limits apply) | Included | Included | **Yes (Phase A1 baseline)** |
| Custom Engine Agent (M365 Agents SDK) | Included (usage limits apply) | Included | Included | **Optional (Phase A2)** |
| Tenant knowledge (SharePoint / Connectors / Dataverse) | Not included | Metered (Copilot Credits) | Included | **No (omitted intentionally)** |
| Tenant knowledge (Email / People / Teams) | Not included | Not included | Included | **No (omitted intentionally)** |

External hosting costs for `avd-swarm-mcp` Mode B (`Streamable HTTP` ACA, `minReplicas: 0`) remain governed by [Decision 0055](knowledge/decisions/0055-avd-workbench-single-pane-of-glass.md) and its `$1.00/mo` Phase 2 idle ledger blocker.

### 4.2 Sovereign cloud matrix (Decisions 0013 and 0051)

| Cloud Environment | Plane A: Declarative Agent + MCP Plugin / Apps | Plane A: Agents SDK Custom Engine Agent | Fallback Path |
|---|---|---|---|
| **Commercial** | **Primary target** (`$0` Copilot Chat eligible) | Optional adapter | AVD Workbench (Tier 0/1/2) + `stdio` MCP |
| **GCC / GCC High** | Verify per-cloud feature parity before enabling; **usage-based billing (PAYG) is explicitly unsupported in GCC and GCCH** | Verify endpoint/bot parity per cloud | AVD Workbench + `stdio` MCP |
| **DoD / USSEC / USNat (air-gapped)** | Unsupported / not targeted | Unsupported / not targeted | Local Tier 1 AVD Workbench (`127.0.0.1`) + `stdio` MCP + `Azure/FederalAVD` Template Specs |

---

## 5. Plane B — Closed-Loop Staff AI Governance Rollout

Promotes the v1 reference baseline in [secure-staff-ai-use-avd.md](knowledge/concepts/secure-staff-ai-use-avd.md) (M365 Copilot / Copilot Chat with Enterprise Data Protection as the sole sanctioned v1 AI service on AVD session hosts) into code, posture checks, policy packs, and playbooks across four repositories:

| Stage | Repository | Deliverable | Key Controls & Verified Caveats |
|---|---|---|---|
| **1. Standards & claims** | `avd-assess` | Reference claims (`references/m365-copilot-avd.yaml`) + method checks | EDP + Entra CA; Windows TRv2 MSA block; Edge for Business work-profile lock, `ExtensionInstallBlocklist`, `DnsOverHttpsMode = off`, `URLBlocklist`; AVD RDP/SCP (`drivestoredirect`, `usbdevicestoredirect`, `redirectcomports`, `redirectprinters` disabled; `SCClipLevel = 0`; SCP enabled); MDE WCF / DNS Resolver Policy; Tier 1 Purview Copilot DLP + Edge inline DLP (documenting `claude.ai` gap, AVD Endpoint DLP browser limitation, and Entra GSA multi-session exclusion). |
| **2. Read-only posture checks** | `avd-current-state` | `C11`/`C21` collectors and validators | Inspect host pool `customRdpProperty`, SCP, Intune Edge/TRv2/WDAC assignment posture via read-only Graph `GET`, and egress/DNS resolver signals. Emit `cant-tell` when Graph scopes are missing—never false-pass. |
| **3. Optional policy-as-code pack** | `avd-landing-zone` (`planes/{entra,intune,m365}`) + `Azure/FederalAVD` guidance | Opt-in Intune Settings Catalog / Graph JSON profiles | Work-account Edge lock (`RestrictSigninToPattern`), TRv2 MSA block, consumer-AI `URLBlocklist`, and `Audit`-first WDAC allowlisting `C:\Program Files\Microsoft RDInfra` SxS binaries so clipboard/window resizing stay intact. Verify ADMX/ADML backing before editing any Windows policy setting. |
| **4. Playbooks & known errors** | `avd-remediate` & `avd-second-brain` | Playbooks + KB known errors | Triage Copilot EDP Conditional Access blocks, TRv2 cross-tenant blocks, SCP vs. Teams VDI 2.0 black-screen regressions, WDAC SxS clipboard breaks, and Edge-vs-Endpoint DLP precedence checks. |

---

## 6. Cross-Repo Phasing, Ownership, and Exit Gates

| Phase | Repo(s) | Scope | Exit Gate |
|---|---|---|---|
| **Phase 0** *(this PR)* | `avd-ops` | [Decision 0057](knowledge/decisions/0057-m365-copilot-tier1-integration.md), this spec, and cross-links in `foundry-ops-agent-spec.md`, `secure-staff-ai-use-avd.md`, and Decision 0055 | Merged — `avd-ops` #345 (proposed), #362 (accepted) |
| **Phase 1** | `avd-swarm` | Update `docs/mcp-server-spec.md` and `docs/workbench-spec.md` to list **Microsoft 365 Copilot** (Declarative Agent + MCP Apps) and **GitHub Copilot** (VS Code / Copilot CLI) explicitly in the harness matrix, caller binding table, and `{hashed-mcp-domain}.widget-renderer.usercontent.microsoft` CORS rule | Merged — `avd-swarm` #216 |
| **Phase 2** | `avd-assess`, `avd-current-state` | Add Plane B reference claims/checks (`m365-copilot-avd.yaml`) and read-only `C11`/`C21` posture checks (`cant-tell` on missing scopes) | Merged — `avd-assess` #157 / `v5.0.0` & #175 (live Graph observations); `avd-current-state` #190 (opt-in C34 staff-AI checks) |
| **Phase 3** | `avd-swarm` *(alongside MCP Phase B)* | Scaffold `adapters/m365-copilot/` pro-code manifests (11 pinned tools, zero tenant knowledge sources, Entra SSO / OAuth 2.1 `S256` without DCR) + CI validation via `wiqd agent validate --mode source` | Merged — `avd-swarm` #224, #227 (`mcp-image.yml`), #229 (ACA Easy Auth), #231 (`ingress.corsPolicy`); live Mode B ACA validation and `ingress.corsPolicy` re-check passed (`2026-12-23`: unauthenticated `OPTIONS /mcp` returns `200` before `Return401`, single exact `Access-Control-Allow-Origin` on `POST /mcp`, untrusted origins rejected with `401`/`403`; recorded in `avd-assess`); optional `wiqd` validation skipped where CLI absent |
| **Phase 4** | `avd-landing-zone`, `avd-remediate`, `avd-second-brain`, `avd-swarm` *(optional)* | Opt-in Plane B `planes/` policy pack, remediation playbooks, known errors, and optional Phase A2 M365 Agents SDK Custom Engine Agent adapter | Merged — `avd-landing-zone` #289/#290/#291 (live Graph Settings Catalog validated), `avd-remediate` #31, `avd-second-brain` #238; live Win11 multi-session guest-OS pilot passed (`2026-12-23`: Entra join, dynamic group membership, `Available` session host, C11/C34 posture checks, 4 SxS binaries under `Microsoft RDInfra`, and Intune MDM/TRv2 enrollment-lag observation recorded in `avd-assess`); optional Phase A2 Agents SDK parked |

## Non-Goals

- Enabling in-chat or in-widget L2 approvals inside M365 Copilot or Teams.
- Requiring paid M365 Copilot seat licenses, PAYG Copilot Credits, or Copilot Studio generative orchestration for Plane A.
- Publishing directly from the Microsoft Foundry portal to Teams or M365 Copilot.
- Indexing raw estate data or private vaults into tenant-wide SharePoint/Graph Connectors.
- Replacing Cloud Shell paste blocks or AVD Workbench Tier 0/1/2 runtimes.
