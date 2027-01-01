---
title: "0086. Evolve AVD Workbench into an agentic five-portal Microsoft admin workbench"
summary: ""
topic: "decisions"
status: "proposed"
canonical: https://avd-ops.dev/docs/decisions/0086-agentic-five-portal-admin-workbench.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/decisions/0086-agentic-five-portal-admin-workbench.md
---

# 0086. Evolve AVD Workbench into an agentic five-portal Microsoft admin workbench

Extend `avd-toolkit/workbench/` into a five-portal admin workbench (Azure, Entra, Intune, M365, PAC, AVD) with zero-spend Tier 1 L2 writes and zero-write Tier 2 Hosting.

## Context and Problem Statement

Operators hop across five separate Microsoft portals (Azure, Entra, Intune, M365 Admin, and Power Platform Admin Center) to inspect or change a single user, device, group, host, or environment.

[Decision 0055](0055-avd-workbench-single-pane-of-glass.md) established **AVD Workbench** as an AVD-scoped 3-pane UI with strictly zero UI write path across Tier 0, Tier 1, and Tier 2. Today, `avd-toolkit/portals/workbench/workbench.js` already stubs five planes (`azure`, `entra`, `intune`, `m365`, `power-platform`), and Microsoft ships strong per-plane MCP/CLI tools (`microsoft/mcp`, IT Admins MCP, `pac` MCP, UTCM, `pnp/cli-microsoft365-mcp-server`). However, no upstream unifies all five portals into one fast, 0-token-default, cloud-aware, governed workspace—and real portal replacement requires executing routine, zero-spend, reversible L2 tasks locally across UI, AI harnesses, and Cloud Shell/CLI backups, backed by independent fact-checking for risky plans and HITL-gated browser runbooks for genuine API gaps.

## Considered Options

Three scope and write-path combinations were evaluated across `avd-ops` and `avd-toolkit`.

- **Keep strict ADR 0055 zero-write everywhere and stay AVD-scoped:** Preserves minimal attack surface, but forces operators to keep five Microsoft admin portals open for daily tasks and leaves the existing five-plane stubs unused.
- **Create a standalone multi-portal product repo with hosted BFF writes:** Allows delegated writes in Hosted ACA, but duplicates auth, CSP, SRI, and governance plumbing, breaks ADR 0084's three-active-repo core, and widens Hosted cloud blast radius (`tokenStore: false` lost).
- **Evolve `avd-toolkit/workbench/` with a risk- and runtime-tiered write boundary (chosen):** Keeps **AVD Workbench** branding and `avd-toolkit/workbench/` home, adds a hybrid `PlaneAdapter` fabric across all five planes + AVD, enables deterministic zero-spend, human-confirmed routine L2 writes in **Tier 1 Local Desktop only**, and preserves ADR 0055's zero-write / zero-browser-token posture in **Tier 2 Hosted**.

## Decision Outcome

Evolve `avd-toolkit/workbench/` into a five-portal **AVD Workbench** with zero-spend Tier 1 L2 execution, 3-surface parity, witness checks, ClickOps runbooks, and zero-write Tier 2 Hosting.

### Explicit amendments and boundary alignment

- **Amends [Decision 0055](0055-avd-workbench-single-pane-of-glass.md) §1, §2, and §4** strictly for Tier 1 Local Desktop zero-spend routine L2 execution (modifying §2's zero-in-UI-write rule locally while keeping Tier 2 Hosted zero-write), five-plane scope, `ui://` parity, and additive envelope-wrapped schemas (expanding 8 → 13 in Phase 1, 14 in Phase 2 with `witness-verdict/v1`, and 15 in Phase 3 with `clickops-runbook/v1`). Tier 2 Hosted ACA invariants (`tokenStore: { enabled: false }`, zero UI RBAC/secrets, zero browser tokens, blocked `/.auth/me`, fail-closed `agent_api`/MCP reads) stay intact.
- **Reconciles `C26` cloud enum:** Maps `C26` `commercial` to `commercial` and `usgov` to `usgov-gcc | usgov-gcchigh | usgov-dod`.
- **Scoped alignment with [Guardrail 6](https://github.com/avd-ops/avd-ops/blob/main/docs/guardrails.md#6-works-from-a-browser) and [Decision 0044](0044-local-terminal-for-dev-cloud-shell-for-adopter-ux.md):** Tier 0 and Tier 2 remain 100% browser-accessible, and every cataloged API/CLI action emits a standalone Cloud Shell / local `pwsh` backup (`F1`-hashed). Tier 1 local execution, local WAM/broker sessions, and Phase 3 local Playwright ClickOps are explicitly scoped local-workstation capabilities.
- **Extends [Decision 0081](0081-oss-cua-for-uat-architecture.md):** Reuses lockfile-pinned `microsoft/playwright` (`Apache-2.0`) for Phase 3 HITL-gated ClickOps runbooks (`apiGap: true` escape hatch) with zero LLM driving the browser at runtime.
- **Leaves intact:** [Decision 0073](0073-adaptive-avd-assistant-and-rename.md), [Decision 0074](0074-unified-workload-assessment-rightsizing-cost-modeling-and-placement.md), [Decision 0075](0075-outcome-first-mission-overview-and-swarm-ux-alignment.md), [Decision 0080](0080-adopter-azure-github-only-boundary.md), and [Decision 0084](0084-consolidate-org-to-three-active-repos-and-archive-vault.md). `avd-inspect` remains physically isolated and strictly read-only.

### Core architectural decisions

1. **Runtime- and risk-tiered write boundary (zero-spend Tier 1):** Tier 1 (`127.0.0.1`) executes strictly zero-spend, human-confirmed `L2-Light` and `L2-Standard` actions (7 flagship Phase 1 actions across all five planes + AVD). `L3`, destructive actions, VM `runCommand` (`avd.host.restart-agent`), and all spend-bearing operations (including `azure.vm.start`) stay strictly `403`/out-of-band everywhere (`go batch`, PR, CLI/Cloud Shell, ITSM). Tier 2 Hosted stays strictly zero-write.
2. **UI ↔ AI Harness ↔ CLI/Cloud Shell 3-surface parity (zero-LLM commit):** One shared Python core (`avd-toolkit/workbench/`) serves the Workbench UI, `avd-swarm-mcp` (`stdio` `$0` + hosted `MCP 2026-07-28` + static `ui://` cards), and local CLI (`avd-workbench`). MCP `stdio` stays strictly read/propose-only (`approvable: false`, Reader-only auth), returning `fullPlanHash64`, a loopback UI deep link (`http://127.0.0.1:<port>/#plan/<hash>`), a local CLI confirm command (`avd-workbench execute --plan-hash <64-hex>`), and standalone `F1`-hashed Cloud Shell / `pwsh` backup commands. Optional client-enforced `MCP 2026-07-28` interactive elicitation is deferred to verified harnesses only.
3. **Hardened loopback executor & audit:** Every Tier 1 execution verifies exact `Host`, exact `Origin`, `X-AVD-CSRF`, disabled CORS, 60-second `#fragment` boot-token exchange (`history.replaceState`), multi-session Windows isolation, constant-time full 64-hex RFC 8785 JCS `planHash`, short `expiresAtUtc`, single-use `jti`/idempotency key, per-target mutex, and fresh live precondition re-read. A pre-dispatch marker is written to an owner-only (`0600` / NTFS ACL, symlink-refusing) per-profile JSONL audit log before mutation.
4. **Hybrid `PlaneAdapter` fabric + pinned optional MCP federation:** 0-token deterministic adapters (ARM/ARG, Graph/UTCM, `az`/`pac`/`m365` CLIs) power the UI, Entity 360, and sovereign parity. Upstream MCPs (`microsoft/mcp`, IT Admins MCP in Commercial opt-in, `pac` MCP, `pnp/cli-microsoft365-mcp-server`, and `merill/lokka` wrapped read-only) attach only behind positive read-only tool allowlists, pinned versions, the redactor, and the kill switch.
5. **Mission + Universal Entity 360 UX:** Keep the zero-build SHA-384 SRI 3-pane PWA (`<= 80 KB` gz initial JS / `<= 350 KB` gz total), plane filter pills (`All | Azure | Entra | Intune | M365 | PAC | AVD`), and `Ctrl+K` Universal Entity 360 (`>= 300 ms` debounce, bounded `$top`/pages/timeouts, `429` backoff).
6. **Cloud-aware single-active-tenant profiles & brokered zero-secret Tier 1 auth:** Support named profiles (`commercial | usgov-gcc | usgov-gcchigh | usgov-dod`) with strictly one active tenant at a time, isolated `AZURE_CONFIG_DIR`/CLI dirs, full JWT claim checks (`tid`, `oid`, cloud `iss`, `aud`, `exp`, `nbf`, `scp`/`roles`), and cross-CLI cloud/tenant parity checks. Acquire `DeviceManagementManagedDevices.PrivilegedOperations.All` only as an ephemeral per-action step-up token for `intune.device.sync` (explicitly documented compensating control), and use least-privilege `LicenseAssignment.ReadWrite.All` for M365 licenses.
7. **Pluggable Tier 1 AI modes & Phase 2 Cross-Family Witness Gate (`witness-verdict/v1`):** Default to 0-token `deterministic`; harden loopback-only `local-ollama` (`http` literal `127.0.0.1`/`[::1]`, no userinfo/redirects, `trust_env=False`); keep `byo-cloud` strictly per-session opt-in (never persisted sticky in `tenant-profile/v1`) behind `llmEgress: allowed` HMAC redaction, `F1`/`F4`/`F5`, and Prompt Shields (`secops_triage_reserved_f0=1500`). Phase 2 adds a cold, deterministic-first **Cross-Family Witness Gate** generalizing `outside-observer-spec.md` Layer 3 so an independent model/provider fact-checks risky `L2-Standard`, ClickOps, and `L3` plans before human confirmation, failing closed on `dissent`.
8. **Phase 3 HITL-gated Playwright ClickOps runbooks (`clickops-runbook/v1`) & Hosted Posture parity:** Enforce strict API-first (`apiGap: true` plus retirement freshness checks). Execute lockfile-pinned `microsoft/playwright` (`Apache-2.0`, extending ADR 0081) only in headed Tier 1 local mode with zero LLM driving the browser at runtime: read-only Preview + tenant-banner assertion → explicit HITL approval → Commit → post-change DOM verification + redacted audit evidence, failing closed on DOM drift to embedded manual steps. Hosted Tier 2 5-plane read-only posture routes exclusively through `agent_api`/MCP under ADR 0055/0075 gates.
9. **Phased vertical slice:** **Phase 1** (5-plane Posture + 5 Entity 360 views + 7 flagship zero-spend Tier 1 L2 actions + UI/Harness/CLI parity + Cloud Shell backups) → **Phase 2** (Cross-Family Witness Gate + pinned upstream MCP federation + Commercial UTCM) → **Phase 3** (HITL Playwright ClickOps runbooks + expanded packs + Hosted Tier 2 read-only Posture parity).

### Prior art and upstream validation

Checked `2027-01-01` across official Microsoft orgs, PnP, and MCP/browser specs; full table in [agentic five-portal admin workbench prior art](https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/sources/agentic-five-portal-workbench-prior-art.md). `microsoft/mcp`, IT Admins MCP (Global-only, Intune read-only), `pac` MCP, Graph UTCM (Global-only), `pnp/cli-microsoft365-mcp-server`, `modelcontextprotocol/ext-apps`, and `microsoft/playwright` are composed rather than reimplemented; no upstream unifies all five portals with sovereign parity, witness checks, ClickOps fallback, and zero-LLM local commit gating.

## More Information

Companion technical contracts, schemas, action catalog, witness and ClickOps gates, and exit criteria live in the repository specification.

- Companion specification: [docs/agentic-five-portal-workbench-spec.md](https://github.com/avd-ops/avd-ops/blob/main/docs/agentic-five-portal-workbench-spec.md).
- Phase 0 prior-art note: [agentic five-portal admin workbench prior art](https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/sources/agentic-five-portal-workbench-prior-art.md).
- Related decisions: [0010](0010-expand-assess-and-current-state-across-five-control-planes.md), [0044](0044-local-terminal-for-dev-cloud-shell-for-adopter-ux.md), [0055](0055-avd-workbench-single-pane-of-glass.md), [0073](0073-adaptive-avd-assistant-and-rename.md), [0074](0074-unified-workload-assessment-rightsizing-cost-modeling-and-placement.md), [0075](0075-outcome-first-mission-overview-and-swarm-ux-alignment.md), [0080](0080-adopter-azure-github-only-boundary.md), [0081](0081-oss-cua-for-uat-architecture.md), [0084](0084-consolidate-org-to-three-active-repos-and-archive-vault.md).
