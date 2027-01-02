---
title: "AI-ready AVD toolkit"
summary: "Use avd-ops from a browser, Azure Cloud Shell, local MCP companion, or hosted Copilot tiers at $0 to $1/mo idle"
topic: "getting-started"
status: "verified"
canonical: https://avd-ops.dev/docs/getting-started/ai-ready-toolkit.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/getting-started/ai-ready-toolkit.md
---

# AI-ready AVD toolkit

Start in any browser or Azure Cloud Shell at near-$0 with zero local installs, add `$0` local MCP servers when ready, or deploy the `<= $1.00/mo` idle hosted tier.

This guide is the AI-first entry point for [avd-ops](https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/getting-started/README.md) alongside [Adopt AVD Workbench (.app)](workbench-adopter-onboarding.md) and [AI agents in the AVD repos](https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/agents/README.md).

Community research project, not for production, provided as is; not affiliated with the author's employer or Microsoft. Use a dedicated lab subscription and tenant.

## 1. Browser and Cloud Shell path (near-$0, zero installs)

Discover docs and skills directly from `avd-ops.dev`, collect read-only facts from Cloud Shell, run zero-LLM `T6` Design Intake, and step through `/deploy/` in any browser.

This path follows [working from Cloud Shell](cloud-shell.md) (Guardrail 6) with zero local packages required:

- **Agent-ready discovery endpoints (`$0`):** Point any browser or AI assistant at `https://avd-ops.dev/llms.txt` (concise index), `https://avd-ops.dev/llms-full.txt` (full published Markdown corpus), and `https://avd-ops.dev/.well-known/agent-skills/index.json` (RFC v0.2.0 SHA-256 skill manifests per [decision 0054](../decisions/0054-agent-readiness-for-avd-ops-sites.md)).
- **Cloud Shell storage mode (`$0` ephemeral vs. `~$0.30/mo` mounted):** Choose **No storage account required** (ephemeral) for `$0` one-off runs where `$HOME` is deleted on exit, or the default mounted storage account (`5 GiB` file share, `~$0.30/mo`) so `~/clouddrive` and cloned repos survive the 20-minute idle timeout ([Cloud Shell and its alternatives](shell-options.md)).
- **Read-only estate inventory (`$0`):** Run [avd-inspect](../repos/avd-inspect.md) in Cloud Shell with `Reader` rights only to produce redacted `C11` facts and `C21` assessment checks before any design or AI step.

```powershell
if (-not (Test-Path ~/avd-inspect/.git)) { git clone https://github.com/avd-ops/avd-inspect.git ~/avd-inspect }
Set-Location ~/avd-inspect; git checkout -q main; git pull -q --ff-only
Get-Help ./avd_current_state.ps1 -Examples
```

- **Zero-LLM `T6` Design Intake (`$0`):** Use the deterministic browser portal at `https://avd-ops.app/intake/` (permanent `301` from `/interrogate/*`; Mode B) or run `scripts/interrogation/interrogate.py` in Cloud Shell (`--constraints`, `--philosophy`, `--answers`, `--subset-splits`, `--ordering`, `--cohort-users`, `--now`, `--out`, plus `--out-intake`, `--estate`, `--answered-on`, `--existing-hub`, and `--preferred-regions` to emit `C19 avd-intake/v2` directly) per [decision 0062](../decisions/0062-deterministic-design-interrogation-engine.md) and [decision 0065](../decisions/0065-cross-repo-interrogation-integration.md).

```powershell
if (-not (Test-Path ~/avd-ops/.git)) { git clone https://github.com/avd-ops/avd-ops.git ~/avd-ops }
Set-Location ~/avd-ops; git checkout -q main; git pull -q --ff-only
python3 ./scripts/interrogation/interrogate.py --ordering active-info-gain --cohort-users 100
```

- **Zero-network `/deploy/` stepper (`$0`):** Open `https://avd-ops.app/deploy/` (`connect-src 'none'`) to import optional local-only `C37` (`avd-caf-binding/v1`) `org` and `stamp` JSON bindings in browser memory, export `deploy-config.json` (`deploy-config/v2`, backward-compatible `v1` ingest), generate `Azure/FederalAVD` deployment blocks plus Wave 1 `EXECUTIVE-SUMMARY.md`, `cost-comparison.json`, formula-safe Pricing Calculator CSV, `DEPLOYMENT-GUIDE.md`, and optional two-job OIDC workflow artifacts ([decision 0064](../decisions/0064-federalavd-paste-back-deploy-stepper.md), [decision 0067](../decisions/0067-caf-naming-tagging-and-governance-bindings.md), [decision 0072](../decisions/0072-enhance-avd-design-engine-front-door.md), [design engine prior art](https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/sources/design-engine-front-door-prior-art.md)), scrub sensitive/CAF tokens on `public-redacted` exports, and wipe transient state on `pagehide`, or open the Zone B Tier 0 static demo at `https://workbench.avd-ops.app/`.
- **Fail-closed `C19 v2` to `deploy-config/v1` compilers and `$0` estimate (`$0` offline):** Compile a validated `avd-intake/v2` export (+ optional `C37` CAF bindings) into `deploy-config/v1` using either `scripts/interrogation/compile_deploy_config.py` (`--c19`, `--org-caf-binding`, `--caf-binding`, `--strict-naming`, `--strict-interrogation`, `--acknowledge-cost-guard-tension`, `--now-utc`, `--identity-solution`, `--resolve-estimate-ceilings`, `--audit-retention-days`, `--estimated-monthly-ingestion-gb`, `--out`) in `avd-ops` or the PowerShell 7+ Cloud Shell bridge `avd-toolkit/deploy/scripts/deploy/ConvertFrom-AvdIntakeToDeployConfig.ps1` (`-Path`, `-OrgCafBindingPath`, `-CafBindingPath`, `-AuditRetentionDays`, `-EstimatedMonthlyIngestionGb`, `-StrictNaming`, `-NowUtc`, `-IdentitySolution`, `-AcknowledgeCostGuardTension`, `-IsLab`, `-NonLabOptIn`, `-OutputPath`), then verify spend offline with `avd-toolkit/deploy/scripts/deploy/Invoke-FederalAvdDeploy.ps1` `-ConfigFile` and `-EstimateOnly` (see `docs/federalavd-cli-harness-spec.md`).

```powershell
if (-not (Test-Path ~/avd-ops/.git)) { git clone https://github.com/avd-ops/avd-ops.git ~/avd-ops }
Set-Location ~/avd-ops; git checkout -q main; git pull -q --ff-only
python3 ./scripts/interrogation/compile_deploy_config.py --help
if (-not (Test-Path ~/avd-toolkit/.git)) { git clone https://github.com/avd-ops/avd-toolkit.git ~/avd-toolkit }
Set-Location ~/avd-toolkit; git checkout -q main; git pull -q --ff-only
Get-Help ./deploy/scripts/deploy/ConvertFrom-AvdIntakeToDeployConfig.ps1 -Examples
Get-Help ./deploy/scripts/deploy/Invoke-FederalAvdDeploy.ps1 -Parameter EstimateOnly
```

## 2. Optional local desktop companion ($0, MCP stdio)

Connect your local IDE or desktop MCP client over `stdio` to pinned read-only Azure, redacted estate RAG, and redacted `avd-swarm-mcp` Mode A servers at `$0` Azure hosting cost.

Keep these three servers strictly read-only and scoped on your workstation:

| Server | Exact invocation & flags | Boundary & privacy note |
|---|---|---|
| **Azure MCP Server** | `npx -y @azure/mcp@4.0.0-beta.14 --mode all --read-only --namespace virtualdesktop` | Pinned exact version (never `@latest`). **Privacy notice:** Azure `Reader` still returns real tenant resource names, IDs, and metadata into the connected model's context window. |
| **AVD Estate RAG (`C36`)** | `avd-estate-rag --root <path-to-redacted-index> serve-mcp` | Implemented in `brain/estate_rag/avd_estate_rag/cli.py`. Defaults to `--privacy-mode redacted` and ingests enriched `C21` assessments only (rejecting raw interrogation bundles or sessions); optional `--vault-root` enforces OS-isolated path separation from raw vaults; subcommands `search`, `query`, `explain`, `diff`, `check`. |
| **AVD Swarm MCP (Mode A)** | `avd-swarm-mcp --egress-mode redacted` | Implemented in `avd-toolkit/workbench/mcp_server/avd_swarm_mcp/__main__.py`. Optional `--vault`, `--bundle-dir`, `--switch-file`, `--repo-root`; enforces server-side `isPerson: false`, zero Azure writes, and `approvable: false` local bundles until out-of-band `approve-local` CLI re-hash. |

**Agent Plugins 1.0 bundle on `WS2`:** Install or load the read-only companion as a single Agent Plugins 1.0 package via `.github/plugin/marketplace.json` (`"source": "."`, `"strict": false`, downward `./site/.well-known/agent-skills/*` paths with zero `..` traversal) or `plugins/avd-ops/plugin.json` (referencing `plugins/avd-ops/mcp.json` and the 6 canonical `WS2` skill directories in `site/.well-known/agent-skills/` with zero duplicate `SKILL.md` sources). The bundled `plugins/avd-ops/mcp.json` exposes the exact read-only 3-server stdio triad above (`azure-mcp`, `avd-estate-rag`, and `avd-swarm-mcp --egress-mode redacted` with server-side `isPerson: false` and zero autonomous Azure writes).

For the progressive Tier 0 (`?sim=1`), Tier 1 (`buddy/server.py` loopback), and Tier 2 desktop-to-hosted Workbench path, follow [Adopt AVD Workbench (.app)](workbench-adopter-onboarding.md). For private vault setup and local remediation, see [Stand up and use an estate vault](estate-vault.md) and [Run remediate and avd-swarm in a lab](remediate-and-swarm.md).

## 3. Hosted tier and staff AI governance (Plane A & Plane B)

Use M365 Copilot Plane A on Azure Container Apps (`<= $1.00/mo` idle) with explicit `go batch` spend gates, and govern staff AI inside AVD session hosts via Plane B.

Under [decision 0055](../decisions/0055-avd-workbench-single-pane-of-glass.md) and [decision 0057](../decisions/0057-m365-copilot-tier1-integration.md), hosted AI splits cleanly into two planes:

- **Plane A (Operator front end on ACA Mode B):** Deploys `avd-toolkit` (`workbench/` and `avd-swarm-mcp` Mode B) on scale-to-zero Azure Container Apps (`<= $1.00/mo` idle modeled in `workbench/standing-cost-ledger.json` within subscription ACA free-grant limits). Declarative Agent manifests run on `$0` incremental Copilot Chat (no paid Copilot Credits), keep Dynamic Client Registration disabled, bind `interactive-harness` (`isPerson: false`), block external harnesses on `halt-agents` while keeping Workbench Layer 0 reads open, and require written cost estimates plus exact `go batch <id> $<total>` confirmation before any spend-bearing L2 action.
- **Plane B (Staff AI governance inside AVD):** Treats [Near-zero-cost controls for staff AI use in AVD](../concepts/secure-staff-ai-use-avd.md) as the closed-loop baseline—approving Microsoft 365 Copilot / Copilot Chat with Enterprise Data Protection (EDP) as the sole v1 sanctioned staff AI service while locking RDP clipboard/drive/printer redirection, Edge for Business sign-in/URL controls, Windows Tenant Restrictions v2, hostname filtering, and optional pilot-scoped Purview DLP.

## Next steps

Pick the walkthrough that matches your environment's current stage.

- Explore the static Workbench demo and Tier 0–2 rollout in [Adopt AVD Workbench (.app)](workbench-adopter-onboarding.md).
- Create your private companion vault using [Stand up and use an estate vault](estate-vault.md).
- Understand the Dev-loop AI, Operator harness, and Staff AI boundaries in [AI agents in the AVD repos](https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/agents/README.md).
