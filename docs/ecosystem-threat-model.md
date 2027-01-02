# avd-ops Ecosystem Threat Model

> Community research project. Use at your own risk. No warranty. Not for production, provided as is, and not affiliated with the author's employer or Microsoft.

- **Status:** Accepted
- **Last reviewed (prose):** `2027-01-02` *(automated freshness tracks YAML `last_reviewed` in the [KB overview](knowledge/concepts/ecosystem-threat-model.md))*
- **Active scope:** `avd-ops/avd-ops`, `avd-ops/avd-inspect`, `avd-ops/avd-toolkit` ([ADR 0084](knowledge/decisions/0084-consolidate-org-to-three-active-repos-and-archive-vault.md))
- **Cadence:** Quarterly target (~90–120 days via monthly `kb-freshness.yml` running [`scripts/kb/freshness.py`](../scripts/kb/freshness.py) `--max-age-days 90`) + advisory PR triggers in [`.github/instructions/code-review.instructions.md`](../.github/instructions/code-review.instructions.md)
- **Overview:** [`docs/knowledge/concepts/ecosystem-threat-model.md`](knowledge/concepts/ecosystem-threat-model.md) · [`avd-ops.dev/security.html`](https://avd-ops.dev/security.html)

Single canonical, living threat model for the three-repo `avd-ops` ecosystem across three planes — **maintainers/developers**, **adopters**, and the **tooling-to-estate seam** — covering classic supply-chain/cloud threats and **agentic attackers** (automated probing, indirect prompt injection, and fast token replay).

---

## 1. Scope, Trust Boundaries, and Explicit Non-Goals

### In-scope boundary (strict solo-maintainer OSS)

1. **Plane 1 — Maintainers/devs:** `avd-ops`, `avd-inspect`, `avd-toolkit`; reusable/release Actions; `avd-ops-release` GitHub App tokens; GHCR images; Cloudflare edge router (`workers/app-router/`); AI discovery files (`site/assets/webmcp.js`, `.well-known/agent-skills/`, `llms.txt`); coding agents and MCPs reading untrusted PRs, issues, or feeds.
2. **Plane 2 — Adopters:** `avd-inspect`, `avd-toolkit` (`deploy/`, `benchmark/`, `workbench/`), Cloud Shell / local `pwsh 7` paste-backs, static portals (`/deploy/`, `/intake/`, `/assess/`, `/status/`, `/benchmark/`, `/customizer/`, `workbench.*`), and optional adopter AI/MCP flows.
3. **Plane 3 — AVD estates (seam only):** Only where `avd-ops` tooling collects from, deploys into, configures, contains, or measures an AVD estate. Estate-wide classes remain in `C38` and ADR 0047 (§6).

### Explicit non-goals and out-of-scope assumptions

- **Cloud/platform control planes:** Compromises of GitHub, Cloudflare, or Azure/Entra control planes themselves.
- **Adopter endpoints/extensions:** Compromised adopter OS hosts, browser extensions, or hardware outside an AVD host.
- **Physical/non-AVD compromises:** Physical access, corporate LANs outside the AVD/W365 seam, and non-AVD workloads.
- **SLA / 24×7 SOC:** Community research project; no SLA, managed SOC, or incident-response guarantee.
- **Model-weight flaws:** Zero-day LLM training flaws or backdoors; LLM inputs/outputs are treated as untrusted at boundaries.
- **Archived repos:** The 13 archived repos in [`lifecycle.json`](../lifecycle.json) are read-only and out of scope for code edits (stale doc references to them *are* in scope as drift risks).

### Trust-boundary diagram

```mermaid
flowchart LR
  subgraph Untrusted["External / Untrusted Inputs"]
    EXT_PR["Fork PRs, issues, comments"]
    EXT_FEED["Upstream feeds (KEV, MSRC, Learn, RSS)"]
    EXT_BOT["Agentic scanners & probing bots"]
  end

  subgraph P1["Plane 1: Maintainers & CI/CD"]
    AGENT_M["Maintainer coding agents & MCP"]
    GH_CI["GitHub Actions, reusable workflows & App"]
    REG["GitHub Releases, Pages & GHCR"]
    EDGE["Cloudflare workers/app-router/ (Zone A/B)"]
  end

  subgraph P2["Plane 2: Adopters"]
    PORTAL["Static portals (/deploy, /intake, /assess, /status, /benchmark, /customizer, workbench.*)"]
    SHELL["Cloud Shell / local pwsh 7 paste-backs"]
    AGENT_A["Adopter local AI / MCP & workbench"]
    INSPECT["avd-inspect (read-only collector)"]
  end

  subgraph P3["Plane 3: AVD Estate Seam"]
    DEPLOY["avd-toolkit/deploy/ & waivers"]
    CONTAIN["L1 containment & canary lures (ADR 0047)"]
    ESTATE["Adopter AVD / Entra / FSLogix estate"]
  end

  EXT_PR -->|"TB1: untrusted input"| AGENT_M
  EXT_PR -->|"TB1: fork CI gate"| GH_CI
  EXT_FEED -->|"TB1: 3-job radar"| GH_CI
  EXT_BOT -->|"TB1: automated probing"| GH_CI
  EXT_BOT -->|"TB1: HTTP / WebMCP (no rate limit today)"| EDGE

  AGENT_M -->|"TB2: PR-only, human merge*"| GH_CI
  GH_CI -->|"TB3: attest & publish"| REG
  REG -->|"TB4: upstream proxy & AI discovery"| EDGE

  EDGE -->|"TB5: CSP & SRI boundary"| PORTAL
  REG -->|"TB5: signed/pinned target (mutable main today)"| SHELL
  REG -->|"TB5: release/image supply"| DEPLOY
  SHELL -->|"TB6: privileged operator token"| ESTATE
  INSPECT -->|"TB6: read-only GET"| ESTATE
  ESTATE -->|"TB7a: tags, logs, tickets (IPI)"| AGENT_A
  AGENT_A -->|"TB7b: proposed params (tool use)"| DEPLOY
  DEPLOY -->|"TB6: gated IaC apply"| ESTATE
  CONTAIN -->|"TB8: deterministic L1"| ESTATE
```

| Boundary | Crossing | Primary Security Requirement |
| :--- | :--- | :--- |
| **TB1** | External PRs, issues, feeds, bots → Maintainer agents, CI & Edge | Treat external text as untrusted data; zero secrets in fork PR CI; sanitize/nonce-wrap before LLM review. *Open gap:* `EXT_BOT → EDGE` currently has zero rate/spend limits (see `ECO-M04`, `ECO-M05`). |
| **TB2** | Maintainer agents, local dev & CI App tokens → GitHub repos | PR-only, human merge across all PRs including Dependabot (`dependabot-auto-merge.yml` retired), separate OS login for outside agents; least-privilege CI App tokens (`cut-release.yml`, `blog-digest.yml`, `board-sync.yml`). |
| **TB3** | GitHub Actions → Releases, Pages, GHCR | 40-char SHA pins, pinned installs in attest jobs, digest-pinned container builds, tag rulesets (admin + `avd-ops-release` App `bypass_actors` prereq on `avd-toolkit` `30940238` before enabling `creation`). |
| **TB4** | `avd-ops.github.io` & `avd-ops.dev` (`/deploy`, `/linecheck`, `/assets`) → `workers/app-router/` → external agents | Zone A/B isolation, safe path checks, `MAX_REWRITE_BYTES = 1 MB`, cookie and upstream `Access-Control-*` stripping, `redirect: 'manual'` (fail-closed `502` except same-upstream HTTPS trailing-slash redirects), strict `HUB_CSP` on `/`; upstream CSP stripped on rewritten routes and preserved on `/linecheck/*` and `/assets/*` (`/assets/*` falls back to `ASSET_MINIMAL_CSP` if absent; `/linecheck/*` keeps `frame-ancestors 'none'` for `<meta>` CSP probes); serves `site/assets/webmcp.js`, `.well-known/agent-skills/`, and `llms.txt` to external browsing agents. |
| **TB5** | Edge / Releases → Adopter browser, shell & `deploy/` | Per-zone CSP (`connect-src 'none'` on `/deploy/`; `/intake/` holds estate inputs client-side in-memory with zero backend upload), signed/pinned release & container targets (currently mutable `main` until `R4`), `*.github.io` boot refusal on `avd-inspect`/`avd-toolkit` Pages portals (browser verification pending; not `site/deploy/`). |
| **TB6** | Adopter tokens & tooling → AVD/Entra estate | Physical **repo** separation of read-only `avd-inspect` (not host-level isolation inside a shared Cloud Shell session), delegated scopes, spend/approval gates before writes. |
| **TB7a / TB7b** | **TB7a:** Estate metadata/logs/tickets → Adopter AI/MCP · **TB7b:** AI proposed params → `deploy/` | **TB7a:** Input segmentation, Prompt Shields (`workbench/` `S2`), raw-log firewall. **TB7b:** Tool-use boundary — policy ban on AI-authored waivers, human approval before IaC apply. |
| **TB8** | Deterministic containment & lures → AVD host | Zero LLM in L1 (ADR 0047), `ContainmentEnabled = false` kill switch, canary tag exclusion. |

---

## 2. Prior Art and Upstream Validation

- **Checked:** `2027-01-01` | **Surface:** 3-plane OSS + AI/MCP + Cloud Shell + static portal threat-model format & taxonomy | **Sources:** `OWASP`, `Threagile`, `microsoft`, `NIST`, Microsoft Learn, `scripts/kb/prior_art.py`

| Source / Repo | License | Freshness / Runtime | Verdict | Impact |
| :--- | :--- | :--- | :--- | :--- |
| **Markdown-as-Code + Mermaid DFD** (STRIDE + agentic) | Repo MIT / CC0 pattern | Zero deps; git-diffable | **Adopt (Format)** | Lowest-ceremony solo artifact; `scripts/kb/validate.py` validates the KB overview under `docs/knowledge/`, and `tests/site.test.mjs` / `build-security.mjs --check` validate rendered docs/links (no `tests/*.test.mjs` parses `docs/ecosystem-threat-model.md` directly). |
| **OWASP Agentic Security Initiative (ASI) Top 10 Draft** ([`initiatives/agent_security_initiative/agentic-top-10/`](https://github.com/OWASP/www-project-top-10-for-large-language-model-applications/tree/99f4395589bdbd120ae961f9cd179e79d7f9b27f/initiatives/agent_security_initiative/agentic-top-10); [ASI hub](https://genai.owasp.org/initiatives/#agenticinitiative)) | `CC BY-SA 4.0` (API: `NOASSERTION`) | `ASI01`–`ASI10` draft (separate from archived 2023 LLM Top 10 `Archive/1_1_vulns/`); legacy repo moved active LLM Top 10 to `GenAI-Security-Project/GenAI-LLM-Top10` | **Borrow / Cite** | Maps `ASI01` Goal Hijack, MCP abuse, and token replay without copying prose into MIT files. |
| **NIST AI 100-2e2025** ([CSRC](https://csrc.nist.gov/pubs/ai/100/2/e2025/final)) + 2026 drafts | Public Domain (US Gov) | Final `E2025` + drafts | **Borrow Terms** | Standard vocabulary for IPI, memory poisoning, and tool-use exploitation. |
| **MS Zero Trust AI Attack Catalog** ([Prompt Injection](https://learn.microsoft.com/security/zero-trust/catalog-ai-attack-techniques/prompt-injection)) | Official Docs | Live Learn | **Align / Cite** | Grounds STRIDE + Zero Trust prompt-injection controls. |
| [`OWASP/threat-dragon`](https://github.com/OWASP/threat-dragon) | `Apache-2.0` | Pushed `2026-12-31`; GUI/JSON | **Skip** | Noisy JSON diffs and GUI overhead for a solo owner. |
| [`Threagile/threagile`](https://github.com/Threagile/threagile) | `MIT` | Pushed `2026-12-25` (Action archived `2024-05-03`) | **Skip** | Microservice-oriented; lacks Cloud Shell/portal/MCP rules. |
| [`OWASP/pytm`](https://github.com/OWASP/pytm) | `NOASSERTION` | Pushed `2026-12-09`; Python DSL | **Exclude / Skip** | Unclear SPDX metadata + extra build dep. |
| [`microsoft/threat-modeling-templates`](https://github.com/microsoft/threat-modeling-templates) | `MIT` | Stale (`2022-11-28`); `.tm7` | **Skip** | Windows GUI, poor diffing, predates agentic/MCP classes. |
| [`microsoft/PyRIT`](https://github.com/microsoft/PyRIT) | `MIT` | Pushed `2027-01-01`; Python harness | **Watch (Eval)** | Future option for `workbench/` IPI evals; not an authoring format. |

- **Why Build (Markdown-as-Code)?** No permissive zero-dep tool covers 3-repo OSS + Cloudflare edge + Cloud Shell + coding-agent/MCP seams without GUI/binary ceremony.
- **Re-check Trigger:** `> 30` days plus a new architectural surface (such as a stateful Worker/backend API or hosted MCP server), or OWASP Agentic Top 10 v2 / NIST SP 2400-102 final release.

---

## 3. Existing Controls Baseline (Cross-Linked, Not Duplicated)

| Area | Canonical Source | Enforced Baseline (with Noted Open Items) |
| :--- | :--- | :--- |
| **CI/CD & OPSEC** | [`cicd-opsec-hardening-spec.md`](cicd-opsec-hardening-spec.md) | 40-char SHA pins, org `sha_pinning_required: true`, read-only default permissions, CodeQL High/Critical blocking, Dependabot 3-day cooldown, immutable releases, Trivy/SBOM/digest-pinned `gitleaks` (`secrets.yml` live across `avd-ops`, `avd-inspect`, and `avd-toolkit#51`), GHCR SLSA provenance attestation (`avd-toolkit#51`, `R5`), tag rulesets `27748181`/`30940238` (`R8`), `cloudflare-app-router` `main`-only env, `dependabot-auto-merge.yml` retired (manual owner merge on all Dependabot PRs, removing `pull_request_target` auto-merge), split `issue-guard.yml` (`issues`/`issue_comment`, `contents: read` + `issues: write`, running `use-local-tools: true` on branch-protected default branch `main` -- accepting the mutable-default-branch tradeoff under PR-only protection to avoid dynamic checkout refs on `issue_comment` -- while external callers of `reusable-issue-guard.yml` fetch a hardcoded literal 40-char SHA, closing CodeQL `actions/untrusted-checkout/high` Alert `#50`; `tools-ref` is retained and validated for backwards-compatible caller interfaces only) and `pr-text-guard.yml` (`pull_request`, `contents: read` only) backed by `scan_issue_leaks.py`, explicit least-privilege `permission-*` / `repositories:` scoping on `cut-release.yml` (split dry-run-read / tag-only vs. `avd-ops`-only BOM PR tokens), `blog-digest.yml`, and `board-sync.yml`, hash-locked non-release CI Python installs (`--require-hashes` on `scripts/kb/requirements.txt`, `migration-factory/requirements-dev.txt`, and `scripts/ops/requirements-dev-pip-audit.txt`), SHA-256-verified PSGallery module installation (`scripts/ops/Install-PinnedPsModule.ps1`, zero `-SkipPublisherCheck`), and `env:` input binding in `kb-curator.yml` / `kb-freshness.yml`. Open ledger status: `R1`/`R5`/`R6`/`R8` live, `R7` dropped, `R2` open and `R4` awaiting first `avd-toolkit` V2 component releases (§7A). |
| **Outside Agents & Hygiene** | [`outside-agents.md`](outside-agents.md) | Dedicated fork-only account, separate OS/VM login, zero fork CI secrets, `scripts/ops/check_hygiene.py` (`use-local-tools: false`; code-comment `#`/`//`/`/* */`/`<# #>` IPI, visible harness-impersonation/authority-laundering, `# vX.Y.Z` SHA-comment, `docker run` `@sha256:` digest, and local reusable caller-vs-callee `permissions:` checks), `scan_issue_leaks.py` (`repos.json` `banned` term scanning without echoing raw matches), `scripts/kb/prior_art.py` untrusted-metadata sanitization for `$GITHUB_STEP_SUMMARY`, `scripts/kb/sources.py` bounded HTTP reads (`10 MiB`, `http`/`https` only), `scripts/site/build-security.mjs` URL + `.lock.json` SHA-256 verification, `pr_preflight.py` PR-text leak & security-page checks, `gh_org_audit.py` `R8` tag-prefix / PVR non-404 HTTP error / `startup_failure` streak checks, and advisory `@copilot` nonce-wrapped triage (`pr_review_gate.py`). |
| **Guardrails & Disclosure** | [`guardrails.md`](guardrails.md), [`SECURITY.md`](../SECURITY.md) | Zero secrets/IDs/tenant data/banned names (`gitleaks`, `validate.py`), PR-only, ADR 0046 centralized checks, GitHub PVR on `avd-ops` (no estate data in public issues). |
| **Edge & Portal Isolation** | `workers/app-router/`, `site/deploy/`, ADRs 0064/0080/0084 | Zone A (`avd-ops.app`) / Zone B (`workbench.avd-ops.app`) split; proxies `avd-ops.github.io` and `avd-ops.dev` (`/deploy`, `/linecheck`, `/assets`); strict `HUB_CSP` on `/` (`HUB_CUSTOMIZER_CSP` scoped to `/customizer/`); `connect-src 'none'` and `form-action 'none'` aligned across Worker `DEPLOY_CSP` and `site/deploy/index.html` `<meta>` CSP; `/intake/` client-side in-memory only; `preserveUpstreamCsp` covers `/linecheck/*` (absent-CSP fallback `frame-ancestors 'none'` so `<meta>` probe CSP stays active) and `/assets/*` (absent-CSP fallback `ASSET_MINIMAL_CSP`); `redirect: 'manual'` fail-closed proxy; upstream `Access-Control-*` header stripping; `hasUnsafeRawPath`; cookie stripping; `max-age=0` + `cf.cacheTtlByStatus: 0` on `.css`/`.js`/`.mjs` (SRI skew trade-off documented in `workers/app-router/README.md` with Free-tier threshold); `MAX_REWRITE_BYTES = 1 MB`; `*.github.io` boot refusal on `avd-inspect`/`avd-toolkit` Pages portals (*open item:* browser check pending; `site/deploy/` shows `public-host-banner` only); zero third-party CDNs. |
| **AVD Threat Defense** | [`avd-threat-defense-and-secure-defaults-spec.md`](avd-threat-defense-and-secure-defaults-spec.md) ([ADR 0079](knowledge/decisions/0079-avd-threat-register-secure-defaults-radar-and-swarm-defense.md)) | `C38` (`AVD-T01`–`T18`) + `C39`, `securityWaivers[]` (floor, `<= 180d`, no AI authoring), isolated 0-token `threat_radar.py`, `workbench/` MCP allowlist (**11 tools today, 12 post-ADR 0074 `avd_workload_model`**, zero new security MCP tools; `S2` gates). |
| **L1 Containment & Canaries** | [`aof-defensible-architecture-spec.md`](aof-defensible-architecture-spec.md) ([ADR 0047](knowledge/decisions/0047-defensible-avd-architecture-and-preauthorized-l1-containment.md)) | Zero LLM in L1, 8 fail-closed Isolate gates, `ContainmentEnabled = false`, raw-log firewall excluding trap text from LLMs. Only **Tier 1 control-plane decoys** are `$0` idle; separately funded standing meters (Ghost Trap disks/workspace/snapshots + Entra P1/P2 Mode A CA, proposed [ADR 0085](knowledge/decisions/0085-deterministic-canary-lures-keyed-redaction-and-giveaway-checks.md) Key Vault/alerting, `HubPeered` Firewall/peering/Flow Logs) live in `aof-spec` §3 and ADR 0085 Track 1. |
| **DART & LASR Lenses** | [`dart-agentic-containment-recovery.md`](knowledge/concepts/dart-agentic-containment-recovery.md), [`defensive-minimalism-lasr.md`](knowledge/concepts/defensive-minimalism-lasr.md) | 90-min SP/App containment (Microsoft DART advisory `4582026`), 4-phase identity recovery, LASR 9×6 reduction lens, offline single-file HTML security bundle. |

---

## Ranking Rubric (Applies to §§4–6)

- **Exploitability:** `Low (1)`, `Med (2)`, `High (3)` · **Blast Radius:** `Low (1)`, `Med (2)`, `High (3)`, `Critical (4)`.
- **Score:** `Exploitability × Blast Radius` (`1–12`), sorted descending. Equal-score ties (`M03`/`M04`, `A02`/`A06`, `E02`/`E05`, `E03`/`E04`) are ordered by **maintainer priority judgment** (higher Blast Radius first, then faster agentic exposure). `ECO-*` IDs stay stable regardless of sort order.

---

## 4. Plane 1 — Maintainers and Developers

- **Assets:** `avd-ops`, `avd-inspect`, `avd-toolkit` integrity; `avd-ops-release` App keys; tags/attestations; GHCR images; Cloudflare Worker secrets/routing; `avd-ops.dev`/`avd-ops.app` integrity; zero leaks/banned terms.
- **Entry points & actors:** Fork PRs, issues, comments; KEV/MSRC/Learn/RSS feeds; MCP tool responses; local shells/IDEs; Actions triggers; Worker HTTP/WebMCP routes; classic supply-chain and **agentic attackers** (fork-PR probing, IPI, token replay).

| ID | Score (`E×B`) | Risk & Attack Vector (Classic + Agentic) | Taxonomy | Existing Control | Gap / Follow-Up |
| :--- | :---: | :--- | :--- | :--- | :--- |
| **`ECO-M01`** | **9** (`3×3`) | **IPI & authority laundering against maintainer agents:** Prompt injections in code comments (`#`, `//`, `/* */`, `<# #>`), un-sanitized issue/PR bodies, release notes, web docs, or MCP responses steer agents to weaken checks or launder worker→planner authority. | `ASI01` / NIST AI 100-2 / `E`+`T` | `check_hygiene.py` catches bidi/invisible/tag chars, HTML/ref-link/code-comment (`#`, `//`, `/* */`, `<# #>`) IPI, and visible harness-impersonation/authority-laundering directives (also redacted in `scan_and_redact_untrusted_text`); `prior_art.py` sanitizes external GitHub metadata before `$GITHUB_STEP_SUMMARY`; `sources.py` enforces bounded `http`/`https` reads (`10 MiB`); `pr_review_gate.py` nonce-wraps `@copilot` triage; `threat_radar.py` sanitizes Tier-1 feeds. | **Partial (§7B `P1`):** Static repo/script guardrails implemented; direct interactive reads of upstream issues/docs/MCP still rely on operational nonce-wrapping discipline. |
| **`ECO-M02`** | **8** (`2×4`) | **Token replay & optional release environment:** Local agents/MCPs reuse live `gh`/`az`/Graph/Cloudflare/App creds under `required_approving_review_count: 0` (local owner `gh` token collapses owner/agent identity). In CI, `cut-release.yml` stays gated by `github.actor == 'nickprignano'` without an owner-configured `release` environment yet; all three CI App workflows now mint explicitly scoped tokens (`cut-release.yml` split tag vs. `avd-ops`-only BOM PR tokens with `avd-ops-release` live `repository_selection: "selected"`, `blog-digest.yml` single-repo `contents`/`pull-requests`, `board-sync.yml` 3-repo + `organization-projects: write`). | `S`+`E` / Token Replay | Outside agents use separate OS login + fork-only `<= 30d` PAT; maintainer local-agent TTL/MCP isolation checklist documented in `docs/outside-agents.md`; PR-only protection; `cloudflare-app-router` `main`-only env; explicit `permission-*` / `repositories:` scoping on `cut-release.yml`, `blog-digest.yml`, and `board-sync.yml`. | **Partial (§7B `P2`):** `docs/outside-agents.md` local-agent TTL/MCP checklist complete; evaluate an owner-configured `release` environment for `cut-release.yml` (do not add an unprotected stub environment). |
| **`ECO-M03`** | **6** (`2×3`) | **Supply-chain & attestation gaps:** Unpinned PyPI/Pester packages run inside `id-token: write`/`attestations: write`; tag-pinned Dockerfiles drift; `avd-toolkit` lacks `gitleaks`; tag rulesets miss prefixes. | `T`+`E` / Supply Chain | 40-char SHA pins, org `sha_pinning_required: true`, 3-day cooldown, immutable releases, CodeQL blocking, Trivy/SBOM/digest-pinned `gitleaks` (`avd-ops`, `avd-inspect`, `avd-toolkit#51`), GHCR SLSA provenance attestation (`avd-toolkit#51`, `R5`), tag rulesets `27748181`/`30940238` (`R8`), `dependabot-auto-merge.yml` retired (manual owner merge on all PRs), non-release CI `--require-hashes` PyPI locks, SHA-256-verified PSGallery installs (`scripts/ops/Install-PinnedPsModule.ps1`), and `env:` input binding in `kb-curator.yml` / `kb-freshness.yml`. | **Mostly closed (`cicd-opsec`):** `R5`, `R6`, `R8`, and org `sha_pinning_required: true` live; bump `avd-toolkit` `hygiene.yml`/`.avd-ops-tools` after Slice 7 merges, and optionally add `gitleaks` to `avd-toolkit` `main-protection`. |
| **`ECO-M04`** | **6** (`2×3`) | **Edge-router upstream trust, WebMCP & amplification DoS:** `workers/app-router/` proxies `avd-ops.github.io` and `avd-ops.dev` (`/deploy`, `/linecheck`, `/assets`). Tampered `site/assets/webmcp.js` or `.well-known/agent-skills/` discovery files could steer browsing agents under the `avd-ops.app` origin (`ASI01`), and `agent.mjs` computes `sha256:` dynamically at runtime (transport integrity only, paired with `main`-only deploys and CI parity checks). Every `.css`/`.js`/`.mjs` hit sets `max-age=0` + `cf.cacheTtlByStatus: 0` with zero Worker-side rate limits (Free tier `100,000` req/day cap, GitHub Pages `100 GB/mo` soft bandwidth guideline). | `T`+`I`+`D` / `ASI01` | Zone A/B split, strict `HUB_CSP` on `/`, per-zone CSPs, `/assets/*` `ASSET_MINIMAL_CSP` absent-CSP fallback (`/linecheck/*` keeps `frame-ancestors 'none'` for `<meta>` CSP), `redirect: 'manual'` fail-closed proxy, upstream `Access-Control-*` stripping, `hasUnsafeRawPath`, cookie stripping, `MAX_REWRITE_BYTES = 1 MB`, `max-age=0` SRI skew guard, `tests/webmcp.test.mjs` digest & tool-list parity test, `workers/app-router/README.md` Free-tier & WAF trigger docs. | **Implemented (§7B `P1`):** Dashboard WAF rate-limit rule remains an owner escalation trigger if probing approaches the `50,000` req/day accepted-risk threshold. |
| **`ECO-M05`** | **6** (`3×2`) | **Automated fork-PR & CI probing / quota burn:** Agentic scanners flood PRs/issues to probe workflows, exhaust Actions minutes, or trigger disclosure gaps. GitHub Free private-repo/fork caps apply (`ADR 0026`: `2,000` Actions min/mo, `500 MB` storage, and **Environment required reviewers silently stop pausing on private Free repos**). | `D`+`I`+`E` / Recon | Approval gate for external fork PR workflows, zero fork secrets, read-only default token, `avd-ops` `main` ruleset `30248739` (8 checks, `integration_id: 15368`). | **Existing (`cicd-opsec`):** `R1` (PVR protects disclosure **confidentiality only** — not probing/DoS; owner toggle pending on `avd-inspect`/`avd-toolkit`). Edge probing/amplification tracked in `ECO-M04`. |
| **`ECO-M06`** | **2** (`1×2`) | **Cross-repo pin, lockfile & doc drift:** Unreviewed `site/data/*.lock.json` bumps, stale pins, or pre-ADR-0084 paths mislead maintainers and automated reviewers. | `T`+`R` | `build-security.mjs` (runtime CLI lock verification and `https://` no-userinfo URL checks), `pr_preflight.py`, `gh_org_audit.py`, `tests/site.test.mjs`, `tests/standards.test.mjs`, `family-check.mjs`, and `validate.py` (duplicate ADR-number uniqueness, Guardrail 1 leak scanning across `docs/*.md`/`docs/blog/*.md`/`docs/knowledge/`, and threat-model date parity). | **Partial (§7B `P3`):** Duplicate `0074`/`0079` ADRs renumbered to `0090`/`0091` with `validate.py` uniqueness/leak/date-parity checks and `SECURITY.md`/`outside-agents.md`/`code-signing.md`/`artifact-signing-setup.md` parity done; `site/data/security-review.json` (`C20`) awaits `avd-toolkit/standards/security-review.yaml` refresh. |

---

## 5. Plane 2 — `avd-ops` Adopters

- **Assets:** Adopter Azure/Entra/Intune creds & RBAC; live AVD/W365 estate; confidentiality of local `avd-inspect` JSON; deployed IaC and `workbench/` agents.
- **Entry points & actors:** Getting-started paste-backs (Cloud Shell / `pwsh 7`), `avd-inspect`, `avd-toolkit` (`deploy/`, `benchmark/`, `workbench/`), static portals, adopter AI/MCP assistants; mutable refs, malicious tenant metadata, operator errors, and **agentic IPI**.

| ID | Score (`E×B`) | Risk & Attack Vector (Classic + Agentic) | Taxonomy | Existing Control | Gap / Follow-Up |
| :--- | :---: | :--- | :--- | :--- | :--- |
| **`ECO-A01`** | **9** (`3×3`) | **Mutable `main` refs & archived-repo drift:** Paste-backs clone unpinned `main` instead of attested immutable releases, blocking `gh attestation verify` and exposing adopters to silent upstream drift. | `T`+`S` / Supply Chain | Immutable org releases enabled; attestation + `.sha256` release workflows exist in `avd-inspect` and `avd-toolkit`. | **Existing (`cicd-opsec`):** `R4` — no first V2 releases cut yet; 10 getting-started docs clone `main`; 9 `avd-toolkit/deploy/docs/` files reference archived `avd-landing-zone`. |
| **`ECO-A03`** | **8** (`2×4`) | **Over-scoped operator tokens & paste-backs:** Standing Owner/Contributor or broad Graph roles execute where RBAC cannot scope boundaries (`hostPools/write` vs. `customRdpProperty`; tenant-wide `DeviceManagementConfiguration.ReadWrite.All`). | `E` / Least Privilege | `avd-inspect` rejects `.ReadWrite.*`/`.Manage.*` (`ReadOnlyGuard.Tests.ps1`); `P1` checks `customRdpProperty`; `P3` parked; delegated operator app guidance. | **Existing (`avd-threat-defense-spec`):** `P3` stays parked; adopters own PIM/JIT elevation and script verification. |
| **`ECO-A02`** | **6** (`2×3`) | **Tenant-metadata IPI into adopter AI/MCP:** Attacker-controlled ARM names, tags, logs, or tickets steer adopter AI assistants toward unsafe `deploy/` params, shell commands, or `securityWaivers[]` bypasses. | `ASI01` / NIST AI 100-2 / `E`+`T` | `workbench/` `S2` gates (Prompt Shields `enforce`, egress proxy, human approval); policy bans AI-authored waivers; `blocks.psQuote` (`site/assets/engine/blocks.js`) escapes PS strings; `site/deploy/deploy-core.js` `SMUGGLE_BMP_RE` / `SMUGGLING_CHAR_RE_TEST` + `ASTRAL_TAG_GLOBAL_RE` now enforce full BMP/astral parity with `check_hygiene.py` (`\u0080-\u009f`, `\u00ad`, `\u034f`, `\u061c`, `\u200b-\u200f`, `\u202a-\u202e`, `\u2060-\u2064`, `\u2066-\u2069`, `\ufeff`, `\ufff9-\ufffb`, `\u{E0000}-\u{E007F}`). | **Remaining (§7B `P2`):** Walkthrough guidance for local coding assistants reading cloned output (Slices 6/7). |
| **`ECO-A06`** | **6** (`2×3`) | **`workbench/` container/MCP drift & `S2` cost cliffs:** Deploying 4 GHCR images (`mcp`, `buddy`, `agent-api`, `alert-job`) from mutable tags without digest pinning, egress proxy, Prompt Shields `enforce`, audit sinks, or kill switch; private-fork `R5` double-builds pressure `ADR 0026` `500 MB` storage. | `T`+`E`+`D` / Tool Abuse | Fixed 11-tool MCP allowlist today (12 post-ADR 0074 `avd_workload_model`), zero new security MCP tools, documented `S2` gates, `avd-toolkit#51` digest-pinned Dockerfiles + GHCR SLSA provenance attestation (`R5`). | **Existing (`avd-threat-defense-spec` §7.3):** `403`/`429` drift in `near-zero-siem-spec.md` fixed; cross-link `S2` meters / Prompt Shields F0 caps (`5,000` tx/mo, `<= 150` 1,000-char records/day, `5 RPS`), ACR Basic/compute (`~$7/mo`), egress/state, ADR 0043 `$3/day`/`$40/mo` caps. |
| **`ECO-A04`** | **4** (`2×2`) | **Unredacted `avd-inspect` local exports:** Adopters accidentally paste raw local JSON (IDs, hostnames, policy details) instead of `public-redacted` into public issues or external LLMs. | `I` / Data Leakage | `public-redacted` profile + physical repo isolation (ADR 0084); `SECURITY.md` and issue template warnings. | **Net-new (§7B `P2`):** Add explicit redaction-status banner checks in adopter walkthroughs. |
| **`ECO-A05`** | **3** (`1×3`) | **Static portal client-side seam:** Pasted ARM outputs live in browser memory; `/intake/` and `/benchmark/` allow `connect-src 'self'`, `/customizer/` allows `style-src 'unsafe-inline'` + SVG/PNG/WebP/JPEG local uploads (`/` now enforces strict `HUB_CSP`). Compromised Pages JS or DOM-XSS executes in origin. | `I`+`T` / Client-Side | In-memory state (ADR 0064), per-zone CSP (`site/deploy/index.html` `<meta>` CSP aligned to `form-action 'none'`, matching Worker `DEPLOY_CSP`), `frame-ancestors 'none'`, `*.github.io` boot refusal on `avd-inspect`/`avd-toolkit` Pages portals (browser check open; `site/deploy/` toggles `public-host-banner` only), offline zip, zero 3rd-party CDNs (ADR 0080). | **Closed for `site/deploy/` CSP (§7B `P1`):** Browser check of `*.github.io` refusal on `avd-inspect`/`avd-toolkit` Pages portals remains open. |

---

## 6. Plane 3 — AVD Estates (Tooling-to-Estate Seam Only)

> **Non-duplication:** Durable AVD/W365 attack classes (`AVD-T01`–`AVD-T18`) stay in [`avd-threat-defense-and-secure-defaults-spec.md`](avd-threat-defense-and-secure-defaults-spec.md) ([ADR 0079](knowledge/decisions/0079-avd-threat-register-secure-defaults-radar-and-swarm-defense.md), [`security.html#threat-register`](https://avd-ops.dev/security.html#threat-register)), [`aof-defensible-architecture-spec.md`](aof-defensible-architecture-spec.md) ([ADR 0047](knowledge/decisions/0047-defensible-avd-architecture-and-preauthorized-l1-containment.md)), [`dart-agentic-containment-recovery.md`](knowledge/concepts/dart-agentic-containment-recovery.md), and [`defensive-minimalism-lasr.md`](knowledge/concepts/defensive-minimalism-lasr.md). Plane 3 maps **only** the tooling-to-estate seam.

| ID | Score (`E×B`) | Seam Risk (Tooling × Estate) | Cross-Link | Existing Control | Gap / Follow-Up |
| :--- | :---: | :--- | :--- | :--- | :--- |
| **`ECO-E01`** | **8** (`2×4`) | **Unverified enforcement & containment seams:** Incomplete real-cloud proof: `imdsBlockLabVerified = false`, ~60-min SP token + CAE `cp1` window, mutable VM tag quarantine (`avd-quarantine-prev-nsg`, `avd-quarantine-hold`), open `Standalone` `AzureCloud`/`Storage` `:443` egress. Locked `site/data/threat-register.json` (`C38`, 72 slots): **`0/72 lab_verified`**, **`23/72 static_verified`** across 12 threats (`AVD-T01, T02, T04, T06, T08, T09, T11, T12, T15, T16, T17, T18`), **`49/72 not_assessed`** (6 wholly unassessed: `AVD-T03, T05, T07, T10, T13, T14`). | `C38`, `aof-spec` §8, DART `4582026`, `ECO-E05` | Fail-closed `cloudParity` (Secret/TS & omitted `graphCloud` → `unknown`), `RetainQuarantineNsgOnAutoRevert = true` *(note: standing-VM / Autoscale billing impact tracked in `ECO-E05`)*, WireServer guest fallback, read-only `P4` L3 checklist. | **Existing (`avd-threat-defense-spec` / `aof-spec` §8):** Complete `N >= 5` Class B drills, Phase 2 non-tag quarantine state + dedup receiver, and sovereign parity proof before claiming `lab_verified`. |
| **`ECO-E02`** | **6** (`2×3`) | **Secure-default erosion via `securityWaivers[]` / `isLab: true`:** Up to 180-day waivers or lab exemptions weaken estates if checkpoint re-validation is bypassed or prod mimics lab allowlists. | `avd-threat-defense-spec` Wave 1B, `C38` | Non-waivable floor, `<= 180d`, handle-only `approvedBy`, checkpoint re-validation, `isLab` sandbox binding, aggregate-only reporting. | **Existing (§7A `ECO-E02`):** Adopter-owned governance, timely expiry, and checkpoint re-validation; keep `C39` private and out of 256-char ARM tags. |
| **`ECO-E05`** | **6** (`2×3`) | **Burst/meter-exhaustion DoS & quarantine/autoscale billing:** (a) LA `dailyQuotaGb = 0.05` blinds hot KQL while Platform Logs Data Processed, Hot append blobs (no Cool tiering), transactions, Auxiliary Logs, and `> 50%` DCR filter fees bypass `dailyQuotaGb` with no Cost Management auto-pause (plus cyclic `StorageRead`/`Write`/`Delete` loop); (b) Automation `Basic` `500` free job-min/mo burns 1-min-rounded jobs on fail-closed Isolate retries before Phase 2 dedup (`MonthlyJobMinutesBudget = 400` target only, risking `100`-min revert headroom); (c) `RetainQuarantineNsgOnAutoRevert = true` keeps quarantined VMs billing and doesn't stop AVD Autoscale starting standby hosts (`avd-scaling-exclude=true` tags only that host; same risk on `P2` rollback). | `aof-spec` §2.1–§2.2, §3; `near-zero-siem-spec` §3.1–§3.2 | Target `MonthlyJobMinutesBudget = 400`; `avd-scaling-exclude=true` per-host tag; deterministic L1 fail-closed gates. | **Existing / Unbuilt Phase 2:** No hard auto-stop before Phase 2 external dedup receiver & cohort-level autoscale hold. |
| **`ECO-E03`** | **4** (`2×2`) | **Canary/deception & raw-log contamination:** `avd-inspect` probes could trip lures if `avd-security-canary=true` drifts; Ghost Trap raw attacker logs entering LLM context trigger `ASI01`. | `aof-spec` Gap D, proposed [ADR 0085](knowledge/decisions/0085-deterministic-canary-lures-keyed-redaction-and-giveaway-checks.md) | `avd-inspect` excludes `avd-security-canary=true`; Snap-Shut + raw-log firewall; Tier 1 decoys `$0` idle (Ghost Trap / ADR 0085 separately funded). | **Existing (`aof-spec` / ADR 0085):** Finalize ADR 0085 review and automate `avd-inspect` canary-exclusion tests. |
| **`ECO-E04`** | **4** (`2×2`) | **Coupled lab ID exposure & residual-billing/teardown hazards:** Covers two coupled lab/benchmark seams: (1) CI identifier exposure (`cicd-opsec` `R2`: `benchmark-live.yml` `vars.*` unmasked IDs + `ci-gate.yml` exclusion), and (2) residual teardown billing (`avd-quarantine-hold=true` `<= 7d` without Phase 2 auto-deallocate, Ghost Trap `startVMOnConnect` wake loops, VNet-before-NSG delete errors, soft-deleted purge-protected KV/HSM `7–90d` locks, `RoleDefinitionHasAssignments` races, missing `-DiscardLastCopy`/backup SHA-256 preflight, and recurring M365/Entra P1/P2 trials or Marketplace SaaS with 7d MCA / 72h refund windows). Private-Free-fork Environment reviewer caveat lives in Plane 1 (`ECO-M05` / `ADR 0026`). | `cicd-opsec` `R2`, `avd-threat-defense-spec` §7.1, `ECO-M05` | `benchmark-live` reviewer + `main` policy (public/Pro+ only); `approvedMaximum`, 30-day retail/`usgov` pricing staleness gate (`canApproveGoBatch=false`), hash-bound `go batch`, pre-armed `aa-avdbm-runs` teardown & 6 outcome classes (`deleted`, `soft-deleted`, `retained-by-policy`, `residual-billable`, `unexpected-leftover`, `verification-unavailable`). | **Existing (`R2`) + Net-new (§7B `P2`):** Clear `R2` (`vars.*` + 3 W1 findings); track Phase 2 hold-expiry auto-deallocate and recurring-commitment cancellation checks. |

**Hard subscription & regional quotas** (cross-link [`avd-threat-defense-and-secure-defaults-spec.md`](avd-threat-defense-and-secure-defaults-spec.md) §7.1, [`sandbox-batches.md`](knowledge/concepts/sandbox-batches.md) §0):
- **`activityLogAlertCeiling`:** Target headroom **`< 80`** against Azure's **`100`** hard non-increasable subscription Activity Log Alert limit.
- **Automation Account free-minute & regional slot planning:** `500` free job-min/mo subscription cap (`sku: Basic`) is shared across `aa-avdbm-runs`, `aa-avdbm-guard`, and Gap A containment (`MonthlyJobMinutesBudget = 400` leaves `100` free min/mo revert headroom); verify live regional Automation Account slots, `20`-workspace tenant Sentinel quota, live regional vCPU/SKU quota, and LA `dailyQuotaGb` minimum (`0.02` vs. `~0.023 GB`) before queueing drills.

---

## 7. Consolidated Follow-Up Ledger

No duplicate issue trackers are introduced. `R7` in `cicd-opsec-hardening-spec.md` is **dropped**.

### A. Existing tracked items

| Ref | Maps To | Canonical Source | Summary |
| :--- | :--- | :--- | :--- |
| `cicd-opsec` `R1` | `ECO-M05` | [`cicd-opsec-hardening-spec.md`](cicd-opsec-hardening-spec.md) | Shipped (owner toggle pending): enable PVR on `avd-inspect`/`avd-toolkit` (confidentiality only). |
| `cicd-opsec` `R2` | `ECO-E04` | [`cicd-opsec-hardening-spec.md`](cicd-opsec-hardening-spec.md) | Scoped to `benchmark-live.yml` `vars.*` unmasked IDs + `ci-gate.yml` exclusion (3 W1 findings). |
| `cicd-opsec` `R3` | `ECO-M03` | [`cicd-opsec-hardening-spec.md`](cicd-opsec-hardening-spec.md) | Pin pip/Pester installs inside `id-token: write` attesting release jobs. |
| `cicd-opsec` `R4` | `ECO-A01` | [`cicd-opsec-hardening-spec.md`](cicd-opsec-hardening-spec.md) | Cut first signed V2 releases; replace `main` clones & 9 `avd-landing-zone` refs. |
| `cicd-opsec` `R5` | `ECO-M03`, `ECO-A06` | [`cicd-opsec-hardening-spec.md`](cicd-opsec-hardening-spec.md) | **Done (`avd-toolkit#51`):** Digest-pinned Dockerfiles + split build/publish GHCR SLSA provenance attestation workflows. |
| `cicd-opsec` `R6` | `ECO-M03` | [`cicd-opsec-hardening-spec.md`](cicd-opsec-hardening-spec.md) | **Done (`avd-toolkit#51` + org policy):** Standalone digest-pinned `gitleaks`, refreshed `reusable-security.yml` hash-pinned `pip-audit`, and org `sha_pinning_required: true`. |
| `cicd-opsec` `R8` | `ECO-M03` | [`cicd-opsec-hardening-spec.md`](cicd-opsec-hardening-spec.md) | **Done (live verified `2027-01-02`):** `avd-ops` tag ruleset `27748181` covers `v*`/`platform-v*`/`pe-v*`/`ds-v*`; `avd-toolkit` `30940238` adds `creation` + admin/`avd-ops-release` bypass actors. |
| `aof-spec` §8 & `C38` | `ECO-E01`, `ECO-E03`, `ECO-E05` | [`aof-defensible-architecture-spec.md`](aof-defensible-architecture-spec.md), [`avd-threat-defense-and-secure-defaults-spec.md`](avd-threat-defense-and-secure-defaults-spec.md) | Verify IMDS NSG block, non-tag quarantine state + dedup receiver, autoscale hold, `N >= 5` drills, ADR 0085. |
| `Wave 1B` waivers | `ECO-E02` | [`avd-threat-defense-and-secure-defaults-spec.md`](avd-threat-defense-and-secure-defaults-spec.md) | Enforce non-waivable floor, `<= 180d` expiry, handle-only `approvedBy`, checkpoint re-validation, `isLab` sandbox binding. |
| `S2` Prompt Shields caps | `ECO-A06` | [`avd-threat-defense-and-secure-defaults-spec.md`](avd-threat-defense-and-secure-defaults-spec.md) §7.3 | Enforce Prompt Shields F0 (`5,000` tx/mo, `<= 150` 1,000-char records/day, `5 RPS`), ACR Basic/compute (`~$7/mo`), and ADR 0043 `$3/day`/`$40/mo` caps. |
| `P3` Intune scoping | `ECO-A03` | [`avd-threat-defense-and-secure-defaults-spec.md`](avd-threat-defense-and-secure-defaults-spec.md) | Parked pending scoped Graph/Intune auth without tenant-wide write. |

### B. Net-new proposed items (all `Unfiled proposal`; no new JSON schema)

| Priority | Proposed Item | Maps To | Repo(s) | Status | Done When (Falsifiable Exit Check) |
| :---: | :--- | :--- | :--- | :--- | :--- |
| **P1** | **Code-comment & MCP-read agent-safety rules** | `ECO-M01` | `avd-ops` | Partial (static guardrails implemented) | `check_hygiene.py` catches `#`/`//`/`/* */`/`<# #>` IPI, visible harness-impersonation/authority-laundering, `# vX.Y.Z` SHA comments, unpinned `docker run` images, and reusable caller-vs-callee `permissions:`; `scan_issue_leaks.py` checks `repos.json` `banned` terms; `prior_art.py` sanitizes `$GITHUB_STEP_SUMMARY`; `sources.py` bounds HTTP reads (`10 MiB`); `build-security.mjs` verifies URLs & `.lock.json` SHA-256; `pr_preflight.py` runs PR-text leak & security-page checks; `gh_org_audit.py` checks `R8` tag prefixes, PVR HTTP errors, and `startup_failure` streaks. Interactive MCP/doc reads still rely on nonce-wrapping discipline. |
| **P1** | **CI GitHub App token downscoping** | `ECO-M02`, `ECO-M03` | `avd-ops` | Implemented (CI tokens & `gitleaks` digest pinned) | `cut-release.yml` (split dry-run-read / tag-only vs. `avd-ops`-only BOM PR tokens), `blog-digest.yml`, and `board-sync.yml` declare minimal verified `permission-*` scopes (`board-sync.yml` adds `repositories:` matching `scripts/board/repos.txt`); `secrets.yml` pins `zricethezav/gitleaks:v8.28.0` by `@sha256:` digest. **`blog-digest.yml` PR-bot decision:** retain `avd-ops-release` rather than registering a separate PR-bot App because `blog-digest.yml` triggers only on `schedule`/`workflow_dispatch` (never `pull_request`/forks), `avd-ops-release` holds only `{contents: write, metadata: read, pull_requests: write}` (`repository_selection: "selected"`), and single-repo `permission-*` scoping caps the token to `avd-ops` PR creation without adding another solo-maintainer keypair to rotate. |
| **P1** | **Edge-router upstream, CSP, WebMCP & amplification review** | `ECO-M04`, `ECO-M05`, `ECO-A05` | `avd-ops` | Implemented | `workers/app-router/README.md` records Workers Free tier (`100k/day`), `max-age=0` SRI trade-off, `50k/day` accepted-risk threshold & WAF trigger; `HUB_CSP`, `/assets/*` `ASSET_MINIMAL_CSP` fallback, `redirect: 'manual'`, upstream CORS strip, `tests/webmcp.test.mjs` digest/tool-list parity, `customizer.mjs` `accept=`, and `site/deploy/index.html` `<meta>` `form-action 'none'` merged and verified. |
| **P2** | **Maintainer local-agent token TTL & MCP isolation checklist** | `ECO-M02` | `avd-ops` | Implemented | `docs/outside-agents.md` carries public-safe TTL and process-isolation defaults for local coding agents/MCPs coexisting with `gh`/`az`/Cloudflare/`avd-ops-release`. |
| **P2** | **Adopter local-AI, `public-redacted` & Unicode-parity notes** | `ECO-A02`, `ECO-A04` | `avd-ops`, `avd-inspect`, `avd-toolkit` | Partial (`deploy-core.js` Unicode parity done) | `deploy-core.js` smuggling regex parity vs. `check_hygiene.py` (`\u061c`, `\u2060-\u2064`, `\u00ad`, `\u034f`, `\ufff9-\ufffb`) tested; getting-started docs warnings for estate-metadata IPI and `public-redacted` exports remain (Slices 6/7). |
| **P2** | **Hold-expiry auto-deallocate & recurring-commitment check** | `ECO-E04` *(teardown half)*, `ECO-E05` *(hold billing)* | `avd-ops`, `avd-toolkit` | Unfiled proposal | Phase 2 spec/runbook covers `avd-quarantine-hold` auto-deallocate and M365/Entra/Marketplace trial cancellation windows with teardown verification check. |
| **P3** | **Thin pointers, ADR 0084 cleanup & `403`/`429` sync** | `ECO-M06`, `ECO-A06` | `avd-ops`, `avd-inspect`, `avd-toolkit` | Partial (`avd-ops` Slice 7 done; `C20` awaits `avd-toolkit`) | Duplicate `0074`/`0079` ADRs renumbered to `0090`/`0091` with `validate.py` uniqueness/leak/date-parity checks; `docs/near-zero-siem-spec.md` `403`/`429` wording matches `avd-threat-defense-spec` §7.3; `SECURITY.md`/`artifact-signing-setup.md`/`code-signing.md`/`roadmap-spec.md`/`open-plans.md` synced; `site/data/security-review.json` (`C20`) awaits `avd-toolkit/standards/security-review.yaml` refresh. |

---

## 8. Living Review & Freshness Cadence

Zero new scheduled cron workflows are added:

1. **Quarterly target (~90–120 days via monthly cron):** [`docs/knowledge/concepts/ecosystem-threat-model.md`](knowledge/concepts/ecosystem-threat-model.md) holds YAML `last_reviewed: 2027-01-02`, checked by [`scripts/kb/freshness.py`](../scripts/kb/freshness.py) (`--max-age-days 90`); `scripts/kb/validate.py` enforces parity with this spec's prose `**Last reviewed (prose):**` header. Monthly `kb-freshness.yml` carries three blind spots: up to ~120-day alert lag, pauses under `KB_PAUSED`/`directives.py`, and GitHub's 60-day idle disable.
2. **Event-driven advisory PR trigger:** [`.github/instructions/code-review.instructions.md`](../.github/instructions/code-review.instructions.md) rule #8 is **advisory-only** (`excludeAgent: "coding-agent"`), flagging PRs touching `.github/workflows/`, `.github/instructions/`, `workers/app-router/`, `site/deploy/`, `site/assets/webmcp.js`, `scripts/ops/check_hygiene.py`, `scripts/ops/pr_review_gate.py`, `docs/outside-agents.md`, `docs/near-zero-siem-spec.md`, `docs/knowledge/decisions/`, `SECURITY.md`, or major V2/platform releases.
3. **Prior-art re-check:** `> 30` days plus a new architectural surface (such as a stateful Worker/backend API or hosted MCP server), or OWASP Agentic Top 10 v2 / NIST SP 2400-102 final release.
