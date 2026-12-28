---
title: "0057. Make Microsoft 365 Copilot a Tier 1 integration across operator and estate planes"
summary: ""
topic: "decisions"
status: "accepted"
canonical: https://avd-ops.dev/docs/decisions/0057-m365-copilot-tier1-integration.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/decisions/0057-m365-copilot-tier1-integration.md
---

# 0057. Make Microsoft 365 Copilot a Tier 1 integration across operator and estate planes

Integrate Microsoft 365 Copilot across two lanes: a zero-PAYG Declarative Agent over avd-swarm-mcp with MCP Apps, plus closed-loop AVD staff-AI governance.

## Context and Problem Statement

M365 Copilot was skipped as an operator front end and left spec-only for staff AVD governance, while GitHub Copilot lanes lacked explicit separation.

In `avd-ops`, "Copilot" refers to two distinct Microsoft product lines that serve three separate jobs. First, [foundry-ops-agent-spec.md](https://github.com/avd-ops/avd-ops/blob/main/docs/foundry-ops-agent-spec.md) §5 previously skipped publishing to Microsoft 365 Copilot and Teams as an open `avd-swarm` question, and [Decision 0055](0055-avd-workbench-single-pane-of-glass.md) plus `avd-swarm/docs/mcp-server-spec.md` omitted M365 Copilot from the supported harness matrix even though Microsoft Learn (`2026-12-22`) confirms Declarative Agents with custom MCP plugins and interactive **MCP Apps** work on `$0` **Copilot Chat (no usage-based billing)** within included limits. Second, [secure-staff-ai-use-avd.md](../concepts/secure-staff-ai-use-avd.md) designates M365 Copilot / Copilot Chat with Enterprise Data Protection (EDP) as the sole v1 sanctioned AI service inside AVD, yet remains `status: plan` with zero `avd-assess` claims, `avd-current-state` checks, `planes/` policy packs, or `avd-remediate` playbooks. Third, GitHub Copilot (IDE/CLI/Coding Agent/Code Review via `.github/` customization and external MCP client usage) needs explicit separation from Microsoft 365 Copilot so engineering docs and operator specs stay unambiguous.

## Considered Options

Four options were weighed for bringing Microsoft 365 Copilot to Tier 1 across operator workflows and staff AVD estates.

- **Option 1 — Keep skipping M365 Copilot as an operator front end and leave Plane B as docs only:** Zero spec work, but leaves M365-centric operators without native Copilot Chat access to `avd-swarm-mcp` and leaves AVD staff-AI controls unverified by `avd-assess` and `avd-current-state`.
- **Option 2 — Low-code Copilot Studio agent as the primary M365 Copilot front end:** Fast visual prototyping, but adds portal-managed state outside Git, recurring Copilot Credits billing for generative orchestration, and weaker parity with Decision 0055's frozen-allowlist MCP server.
- **Option 3 — Custom Engine Agent (Microsoft 365 Agents SDK) only:** Preserves `avd-swarm/gateway/` Prompt Shields and token caps on every turn, but requires Bot/SDK hosting even for operators who only need lightweight MCP tool and widget access inside `$0` Copilot Chat.
- **Option 4 — Unified two-plane Tier 1 integration with phased Declarative Agent, optional Agents SDK, and closed-loop Plane B governance:** Reuses `avd-swarm-mcp` Mode B with pro-code Git manifests (`$0` Copilot Chat eligible) for Phase A1, keeps the M365 Agents SDK Custom Engine Agent as an optional Phase A2 adapter for gateway-shielded Teams/Copilot turns, closes the Plane B loop across the four core repos, and keeps GitHub Copilot's lanes explicit.

## Decision Outcome

Chosen option: "Option 4 — Unified two-plane Tier 1 integration with phased Declarative Agent, optional Agents SDK, and closed-loop Plane B governance".

Why: Option 4 delivers native Microsoft 365 Copilot value without duplicating `avd-swarm`'s backend, write gate, or Artifact UI, preserves the `$0` incremental Copilot Chat baseline, and turns Plane B from a standalone design note into measurable, closed-loop AVD governance. The full technical design lives in [m365-copilot-integration-spec.md](https://github.com/avd-ops/avd-ops/blob/main/docs/m365-copilot-integration-spec.md).

### 1. Plane A: Operator Front End (`avd-swarm-mcp` and optional Agents SDK)

- **Phase A1 (primary Tier 1 path):** Pro-code Git manifests under `avd-swarm/adapters/m365-copilot/` (`declarativeAgent.json` and `ai-plugin.json`, validated offline with Work IQ Dev Tools `wiqd agent validate --mode source`). Disable dynamic tool discovery and pin the exact 11 frozen-allowlist tools from `avd-swarm/docs/mcp-server-spec.md` §4 alongside sandboxed `ui://` zero-JS static **MCP Apps** cards (`ext-apps` `2026-01-26` `text/html;profile=mcp-app`, `_meta.ui.csp` with empty `connectDomains`/`resourceDomains`, `_meta["io.avd-ops/readOnly"]`, zero `sandbox` key, and zero dynamic `ui/initialize`/`postMessage` hydration in v1). Hosted `avd-swarm-mcp` serves **MCP `2026-07-28` stateless primary** (`server/discover`, `Mcp-Method`/`Mcp-Name`, `resultType: "complete"`, `cacheScope: "private"`, `ttlMs: 0`) alongside **legacy `2025-11-25` and `2025-06-18` compatibility** (strict `initialize` + `notifications/initialized`, session ownership/caps, and HTTP `404` on unknown/expired sessions) under `MCP-01..MCP-12` controls.
- **Phase A2 (optional adapter, off by default):** Pro-code **Microsoft 365 Agents SDK** Custom Engine Agent routing M365 Copilot and Microsoft Teams turns through `avd-swarm`'s `agent_api` and `gateway/`, preserving gateway Prompt Shields, atomic token caps, and Claude/Foundry model choice without Copilot Studio generative-orchestration billing.
- **Excluded from Tier 1:** Low-code Copilot Studio generative orchestration ([Guardrail 5](https://github.com/avd-ops/avd-ops/blob/main/docs/guardrails.md#5-free-and-open-first-paid-services-need-a-decision)) and direct publishing from the Microsoft Foundry portal ([Decision 0043](0043-foundry-is-an-optional-host-for-avd-swarm-agents.md)).

### 2. Unchanged Security, Redaction, and Approval Invariants (Decision 0055)

- **Caller binding and auth:** Keep DCR **disabled** (`POST /register -> 403 dcr-disabled`). Host `ca-avdswarm-mcp` with ACA Easy Auth `unauthenticatedClientAction: 'AllowAnonymous'` (removing `excludedPaths`) and RFC 9728 Protected Resource Metadata (`/.well-known/oauth-protected-resource` and `/.well-known/oauth-protected-resource/mcp`; `404` on removed `oauth-authorization-server`), using Microsoft Entra SSO (preferred; `oAuthConsentRedirect`) or static OAuth 2.1 + PKCE `S256` (`oAuthRedirect`). Bind M365 Copilot client `azp`/`appid` to `interactive-harness` (`isPerson: false`), checked **before** `person`, enforce per-tool OAuth scopes (requiring `Mcp.Tools.Harness.Propose` or `Mcp.Tools.ReadWrite` for write proposals, returning `403 insufficient-scope` with RFC 6750 `WWW-Authenticate`), and verify via a mandatory live ACA smoke-test gate that invalid Bearer tokens never populate `X-MS-CLIENT-PRINCIPAL`. Set `requestedBy := token.oid` (including on `halt-actions` `preview_only` results and persisted bundles) with zero token passthrough and zero Plan Store write role on the MCP server Managed Identity.
- **Zero writes, zero L1, zero in-chat approvals:** No Azure mutations, no L1 triggers, no `/halt` prompt, and no in-chat or in-widget L2 approve buttons. Out-of-band `cli`, `itsm`, or `github-env` approval with full 64-hex `planHash` and exact `go batch <id> $<total>` remains mandatory.
- **Compensating controls for external orchestrator LLM:** Because M365 Copilot's orchestrator runs outside `avd-swarm/gateway/` Prompt Shields, keep `--egress-mode redacted` allowlist + per-session HMAC pseudonymization, nonce-delimited untrusted-data framing, Ghost Trap canary exclusion ([Decision 0047](0047-defensible-avd-architecture-and-preauthorized-l1-containment.md)), and deterministic `{hashed-mcp-domain}.widget-renderer.usercontent.microsoft` widget-origin CORS allowlisting (no wildcard CORS).
- **Kill-switch isolation:** `halt-agents` blocks all M365 Copilot tool, resource, and prompt calls (`403`) while browser AVD Workbench Layer 0 reads remain open; `halt-actions` forces genuine `preview_only` without quota consumption or bundle persistence; `halt-all` or any unrecognized/unreadable switch value fails closed (`503`), paired with bounded per-`oid` and per-`(oid, tool)` rate limiters.

### 3. Licensing and Sovereign Cloud Posture

- **`$0` Copilot Chat baseline:** Omit SharePoint, Copilot Connectors, Dataverse, Email, People, Teams, and embedded-file knowledge sources from `declarativeAgent.json` so Phase A1 runs on **Copilot Chat (no usage-based billing)** within included limits—no paid M365 Copilot seat or Copilot Credits required.
- **Commercial-first with explicit sovereign-cloud fallback:** Usage-based billing is unsupported in GCC and GCC High ([prerequisites](https://learn.microsoft.com/plugins/prerequisites#agent-capabilities-and-licensing-models)). Verify per-cloud MCP Plugin/Apps parity before enabling Plane A in GCC/GCC High; DoD and air-gapped (`USSEC`/`USNat`) estates fall back to local Tier 1 AVD Workbench + `stdio` MCP + `Azure/FederalAVD` Template Specs ([Decision 0013](0013-azure-us-government-and-gcc-high-support.md), [Decision 0051](0051-federalavd-alignment-chaining-and-universal-documentation.md)).

### 4. Plane B: Closed-Loop Staff AI Governance

Promote [secure-staff-ai-use-avd.md](../concepts/secure-staff-ai-use-avd.md) across four staged repositories:

1. **`avd-assess`:** Add reference claims (`references/m365-copilot-avd.yaml`) and method checks covering EDP, Entra CA, Windows TRv2 MSA block, Edge policies, strict RDP/SCP, MDE WCF / DNS Resolver Policy, and Tier 1 Purview DLP caveats.
2. **`avd-current-state`:** Add read-only `C11`/`C21` posture checks (`cant-tell` on missing Graph scopes, never false-pass).
3. **`avd-landing-zone` (`planes/{entra,intune,m365}`) and `Azure/FederalAVD` guidance:** Provide optional policy-as-code packs with `Audit`-first WDAC allowlisting `C:\Program Files\Microsoft RDInfra` SxS binaries.
4. **`avd-remediate` and `avd-second-brain`:** Add troubleshooting playbooks and known errors for Copilot EDP, TRv2, SCP/Teams VDI 2.0, WDAC SxS, and Edge-vs-Endpoint DLP precedence.

### 5. Distinct GitHub Copilot Lanes

- **Dev-loop lane:** Repository engineering, PR preparation, and advisory review across `avd-ops` (`.github/copilot-instructions.md`, scoped `.instructions.md`, agents, prompts, hooks, `copilot-setup-steps.yml`, and shared `.claude/skills/`).
- **Operator MCP harness lane:** Explicitly list **GitHub Copilot (VS Code / Copilot CLI)** alongside **Microsoft 365 Copilot** in `avd-swarm/docs/mcp-server-spec.md` under `interactive-harness` (`isPerson: false`).

### Consequences

- Good, because operators gain native M365 Copilot Chat access to AVD Workbench tools and sandboxed Artifact widgets at `$0` incremental Copilot licensing without creating a second backend or write gate.
- Good, because Plane B graduates from a static design note into auditable, closed-loop assessment, observation, policy-as-code, and remediation artifacts.
- Good, because Microsoft 365 Copilot and GitHub Copilot lanes are clearly separated across specs, governance, and CI.
- Bad, because Phase A1's orchestrator LLM runs outside `avd-swarm/gateway/` Prompt Shields, requiring strict redacted allowlist egress, nonce framing, and zero in-chat approvals (adopters needing gateway Prompt Shields must opt into Phase A2).
- Bad, because GCC/GCC High parity for MCP Plugins and MCP Apps requires verification per cloud before rollout outside Commercial tenants.

## More Information

Companion technical specification, related platform decisions, and downstream rollout tracking.

- Technical specification: [m365-copilot-integration-spec.md](https://github.com/avd-ops/avd-ops/blob/main/docs/m365-copilot-integration-spec.md).
- Plane B design baseline: [secure-staff-ai-use-avd.md](../concepts/secure-staff-ai-use-avd.md).
- Reconciled Foundry spec: [foundry-ops-agent-spec.md](https://github.com/avd-ops/avd-ops/blob/main/docs/foundry-ops-agent-spec.md) §5.
- Related decisions: [0013](0013-azure-us-government-and-gcc-high-support.md), [0025](0025-unify-remediate-and-swarm-assistants.md), [0026](0026-github-free-limits-and-near-zero-azure-hosting.md), [0032](0032-decouple-adopter-operations-from-github-actions.md), [0043](0043-foundry-is-an-optional-host-for-avd-swarm-agents.md), [0047](0047-defensible-avd-architecture-and-preauthorized-l1-containment.md), [0051](0051-federalavd-alignment-chaining-and-universal-documentation.md), [0053](0053-recenter-on-measurement-benchmarking-and-governed-automation.md), [0055](0055-avd-workbench-single-pane-of-glass.md), [0056](0056-ci-policy-reforms-and-staged-repo-consolidation.md), [0068](0068-scoped-licensing-trademarks-and-research-cc-by-sa.md) (`credits.json` prior-art licensing).
- Upstream Microsoft Learn references (checked `2026-12-22`, re-aligned `2026-12-28`): [prerequisites & licensing](https://learn.microsoft.com/plugins/prerequisites#agent-capabilities-and-licensing-models), [build MCP plugins](https://learn.microsoft.com/plugins/build-mcp-plugins), [plugin authentication](https://learn.microsoft.com/plugins/plugin-authentication), [MCP Apps in Copilot](https://learn.microsoft.com/plugins/plugin-mcp-apps), [custom engine agents](https://learn.microsoft.com/microsoft-365/copilot/extensibility/overview-custom-engine-agent).
