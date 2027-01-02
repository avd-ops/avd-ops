---
title: "Ecosystem threat model"
summary: "Unified three-plane threat model covering avd-ops maintainers, adopters, and AVD tooling-to-estate seams across classic supply-chain and agentic threats"
topic: "concepts"
status: "verified"
canonical: https://avd-ops.dev/docs/concepts/ecosystem-threat-model.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/concepts/ecosystem-threat-model.md
---

# Ecosystem threat model

A unified three-plane living threat model covering avd-ops maintainers, adopters, and AVD tooling-to-estate seams across classic supply-chain and agentic threats.

This overview summarizes the canonical accepted specification in [docs/ecosystem-threat-model.md](https://github.com/avd-ops/avd-ops/blob/main/docs/ecosystem-threat-model.md). It models classic supply-chain and cloud threats alongside **agentic attackers** — automated PR/repo probing, indirect prompt injection (`ASI01` / NIST AI 100-2), and fast credential/token replay — using Markdown-as-Code with Mermaid trust-boundary diagrams rather than GUI tooling.

## Scope and non-goals

This model covers the three active avd-ops repositories under a strict solo-maintainer OSS boundary and excludes cloud provider or endpoint compromise.

- **In scope:** [avd-ops](https://github.com/avd-ops/avd-ops), [avd-inspect](../repos/avd-inspect.md), and [avd-toolkit](../repos/avd-toolkit.md) ([ADR 0084](../decisions/0084-consolidate-org-to-three-active-repos-and-archive-vault.md)), CI/CD and release workflows, CI GitHub App tokens (`cut-release.yml`, `blog-digest.yml`, `board-sync.yml`), the Cloudflare edge router (`workers/app-router/`), static browser portals, Cloud Shell and local PowerShell 7 paste-backs, coding-agent and MCP seams, and the tooling-to-estate seam.
- **Out of scope:** Compromised GitHub/Cloudflare/Azure control planes, compromised adopter browser extensions or OS hosts, physical/endpoint compromise outside an AVD session host, production SLA or 24×7 SOC operations, zero-day LLM model-weight flaws, and the 13 archived repositories.

## Three planes and ranked residual risks

Residual risks use stable IDs per plane and an ordinal Exploitability times Blast Radius score (`1–12`), linking directly to existing CI, security, and AVD registers.

| Plane | Top Residual Risks (Sorted Descending) | Primary References |
|---|---|---|
| **Plane 1 — Maintainers & devs** | `ECO-M01` (9) code-comment/harness IPI, `prior_art.py` summary sanitization, and `sources.py` bounded HTTP reads done (interactive MCP reads rely on nonce discipline); `ECO-M02` (8) local token replay & optional release env (CI App tokens downscoped); `ECO-M03` (6) supply-chain, release-job pins (`R3`) & `30940238` tag-lock bypass prereq (non-release CI hash-locked; `check_hygiene.py` enforces `# vX.Y.Z`, `docker run` digests & reusable caller `permissions:`; `scan_issue_leaks.py` checks `banned` terms); `ECO-M04` (6) edge-router hardened (`HUB_CSP`, `/assets/*` `ASSET_MINIMAL_CSP` fallback, `redirect: 'manual'`, CORS strip, WebMCP parity; Free-tier `50k/day` WAF trigger); `ECO-M05` (6) fork-PR probing (`R1` confidentiality only; `ADR 0026` Free-fork limits); `ECO-M06` (2) `build-security.mjs` URL + `.lock.json` verification, `pr_preflight.py` leak/security checks, `gh_org_audit.py` `R8`/PVR/`startup_failure` checks done (ADR dedup deferred to Slice 7). | [docs/cicd-opsec-hardening-spec.md](https://github.com/avd-ops/avd-ops/blob/main/docs/cicd-opsec-hardening-spec.md) (`R1`–`R6`, `R8`; `R7` dropped), [docs/outside-agents.md](https://github.com/avd-ops/avd-ops/blob/main/docs/outside-agents.md) |
| **Plane 2 — Adopters** | `ECO-A01` (9) mutable `main` clones & archived refs; `ECO-A03` (8) over-scoped operator tokens; `ECO-A02` (6) tenant-metadata IPI (`deploy-core.js` smuggling regex parity done; walkthrough notes pending); `ECO-A06` (6) `workbench/` container drift & `S2` Prompt Shields caps; `ECO-A04` (4) unredacted local `avd-inspect` exports; `ECO-A05` (3) portal client-side seam (`site/deploy/` `form-action 'none'` aligned; `*.github.io` browser check open). | [docs/cicd-opsec-hardening-spec.md](https://github.com/avd-ops/avd-ops/blob/main/docs/cicd-opsec-hardening-spec.md) (`R4`, `R5`), [avd-inspect](../repos/avd-inspect.md), [avd-toolkit](../repos/avd-toolkit.md) |
| **Plane 3 — AVD estate seam** | `ECO-E01` (8) unverified containment & `C38` `proofByCloud` (`0/72 lab_verified`, `23/72 static_verified`, `49/72 not_assessed`); `ECO-E02` (6) `securityWaivers[]`/`isLab` erosion; `ECO-E05` (6) burst/meter-exhaustion DoS & quarantine/autoscale billing; `ECO-E03` (4) canary tag drift & raw-log firewall; `ECO-E04` (4) coupled `R2` (`vars.*`) & residual-billing/teardown hazards. | [ADR 0047](../decisions/0047-defensible-avd-architecture-and-preauthorized-l1-containment.md), [ADR 0079](../decisions/0079-avd-threat-register-secure-defaults-radar-and-swarm-defense.md), [DART containment](dart-agentic-containment-recovery.md) |

See the full threat-ID tables, quota notes, Mermaid trust-boundary diagram, prior-art card, and exit-checked follow-up ledger in [docs/ecosystem-threat-model.md](https://github.com/avd-ops/avd-ops/blob/main/docs/ecosystem-threat-model.md).

## Non-duplication with AVD estate defense

Estate-wide AVD attack classes stay in C38, ADR 0047, and LASR; this model tracks only the seam where avd-ops tooling touches or weakens an estate.

- **18 AVD/W365 attack classes (`C38`):** Maintained in `avd-toolkit` standards and rendered at [avd-ops.dev/security.html](https://avd-ops.dev/security.html#threat-register) (spec: [avd-threat-defense-and-secure-defaults-spec.md](https://github.com/avd-ops/avd-ops/blob/main/docs/avd-threat-defense-and-secure-defaults-spec.md)).
- **Pre-authorized deterministic L1 containment:** Specified in [aof-defensible-architecture-spec.md](https://github.com/avd-ops/avd-ops/blob/main/docs/aof-defensible-architecture-spec.md) ([ADR 0047](../decisions/0047-defensible-avd-architecture-and-preauthorized-l1-containment.md)) and [DART agentic containment and recovery](dart-agentic-containment-recovery.md).
- **Attack-surface-reduction lens:** Documented in [defensive minimalism and LASR](defensive-minimalism-lasr.md).

## Review cadence and triggers

Freshness targets quarterly review (~90–120 days via monthly cron), paired with advisory event-driven pull request checks on high-risk workflows, edge routing, and paste-back flows.

1. **Quarterly target (~90–120 days via monthly cron):** `scripts/kb/freshness.py --max-age-days 90` monitors this page's YAML `last_reviewed` (not the spec's prose header); monthly `kb-freshness.yml` has ~120-day lag, pauses under `KB_PAUSED`, and hits GitHub's 60-day idle disable.
2. **Advisory PR trigger:** `.github/instructions/code-review.instructions.md` rule #8 (`excludeAgent: "coding-agent"`) flags PRs touching `.github/workflows/`, `.github/instructions/`, `workers/app-router/`, `site/deploy/`, `site/assets/webmcp.js`, `scripts/ops/check_hygiene.py`, `scripts/ops/pr_review_gate.py`, `docs/outside-agents.md`, `docs/near-zero-siem-spec.md`, `docs/knowledge/decisions/`, `SECURITY.md`, or major V2/platform releases.
