---
title: "0079. AVD threat register, secure-by-default front door, threat radar, and governed swarm defense"
summary: ""
topic: "decisions"
status: "accepted"
canonical: https://avd-ops.dev/docs/decisions/0079-avd-threat-register-secure-defaults-radar-and-swarm-defense.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/decisions/0079-avd-threat-register-secure-defaults-radar-and-swarm-defense.md
---

# 0079. AVD threat register, secure-by-default front door, threat radar, and governed swarm defense

Unify AVD threat tracking, fail-closed `avd-landing-zone` defaults, a zero-token radar, and L2 `avd-swarm` playbooks while holding L1 strictly to ADR 0047.

## Context and Problem Statement

Putting `avd-landing-zone` in front of `Azure/missionlz` and `Azure/FederalAVD` raises the bar: adopters treat our defaults, overlays, and agents as secure by default.

Since [Decision 0078](0078-reframe-avd-landing-zone-as-ai-assisted-avd-win365-front-door.md) promoted `avd-landing-zone` back to `active`, `avd-ops` now owns the CLI, agent, and MCP orchestration layer in front of upstream deployers. Meanwhile, the official Microsoft Learn *Azure security baseline for Azure Virtual Desktop* carries an MCSB v1.0 outdated banner, `deploy-config/v2` carries no explicit security-waiver mechanism, and [near-zero security posture and detection validation](../getting-started/near-zero-security-validation.md) tracks unassessed AVD-specific surfaces (multi-session LPE, RDP redirection pivots, FSLogix ACLs/AV exclusions, IMDS/MI token harvesting, and rogue host joins) without a continuous threat-to-control feedback loop.

How should the six-repo active core stay continuously current on AVD and Windows 365 threats, enforce secure-by-default front-door posture without forking upstream IaC, and wire governed `avd-swarm` remediation without violating [Decision 0047](0047-defensible-avd-architecture-and-preauthorized-l1-containment.md)'s zero-LLM L1 boundary?

## Considered Options

Four options were weighed across threat tracking, front-door enforcement, continuous monitoring, and automated remediation.

- **Option 1 — Phased four-loop architecture (`C38`/`C39` + fail-closed `securityWaivers[]` + three-job 0-token radar + L2 `avd-swarm` playbooks) (chosen):** Add standalone durable contracts in `avd-assess`, enforce fail-closed defaults via a 3-step no-fork ladder and `securityWaivers[]` (`76/80` props in `deploy-config/v2` with `issuedUtc`), poll structured Tier-1 feeds with a stdlib-only CLI, hold automatic L1 strictly to ADR 0047, and extend existing `avd-swarm` specialists with zero new security MCP tools.
- **Option 2 — Extend `C20` (`avd-assess-security-review/v1`) and keep front-door warnings advisory only:** Minimizes new schemas, but couples volatile threat/CVE evidence to static review-map rendering and leaves upstream default weaknesses unblocked at preflight.
- **Option 3 — Per-CVE ledger with autonomous draft PRs and expanded L1 pool-wide containment:** Tracks individual advisories directly, but explodes manual maintenance, exposes schemas to untrusted external feed text, and risks attacker-triggered self-DoS on shared host pools.
- **Option 4 — Fork upstream `Azure/FederalAVD` / `Azure/missionlz` templates and add a dedicated `avd-swarm` security MCP server:** Gives direct template control, but breaks upstream-first alignment ([build or adopt](https://github.com/avd-ops/avd-ops/blob/main/docs/build-or-adopt.md)) and expands `avd-swarm`'s existing MCP allowlist (11 tools today; 12 once ADR 0074 lands).

### Prior Art and Upstream Validation

Checked `2026-12-29` across `org:microsoft`, `org:Azure`, `org:cisagov`, Microsoft Learn, and MSRC API docs for threat registries, radar feeds, and IaC checks.

| Source / Repo | License | Freshness / Spec | Verdict | Impact on Design |
| :--- | :--- | :--- | :--- | :--- |
| `microsoft/Azure-Threat-Research-Matrix` | MIT | `2026-12-16` | Interop / Reference | Cross-link official Azure `AZT*` IDs inside `C38`; lacks AVD multi-session/RDP/FSLogix specifics. |
| `microsoft/MSRC-Microsoft-Security-Updates-API` | MIT (API `cvrf/v3.0`) | `cvrf/v3.0` (CVRF + CSAF) | Adopt (Feed) | Poll `https://api.msrc.microsoft.com/cvrf/v3.0/` via stdlib Python in `tools/threat_radar.py`. |
| `cisagov/kev-data` (mirror of `cisa.gov/kev`) | Public Domain (`NOASSERTION` mirror; US Gov data) | `2026-12-29` | Adopt (Feed) | Pull CISA KEV JSON (`www.cisa.gov` primary; optional mirror) as the actively exploited feed. |
| `Azure/PSRule.Rules.Azure` | MIT | `2026-12-28` | Adopt + Complement | Keep for Bicep/ARM checks; front-door gate covers `deploy-config/v2`, `securityWaivers[]`, `planes/`, and `C11`/`C34`. |
| `Azure/Azure-Sentinel` | MIT | `2026-12-29` | Reference / Interop | Link WVD/AVD KQL hunting patterns in `detect` slots without requiring Sentinel. |
| `Azure/FederalAVD` & `Azure/missionlz` | MIT | `2026-12-29` / `2026-12-28` | Adopt (3-Step No-Fork) | Remain pinned upstream deployers; watch security diffs and contribute hardening PRs upstream. |
| `cisagov/ScubaGear` & `maester365/maester` | CC0-1.0 / MIT | `2026-12-28` / active | Interop (Existing) | Keep tenant-wide Entra/CA/M365 checks delegated per [Decision 0037](0037-maester-companion-and-custom-test-pack.md). |
| `Nextron-Labs/LASR` | MIT | Working draft `2026-12` | Reference (Pinned) | Retain 9-layer attack-surface taxonomy (`avd-assess/references/lasr.yaml`). |
| Microsoft Learn — *Azure security baseline for AVD* | Microsoft Learn (link only) | MCSB v1.0 (outdated banner) | Watch / Link Only | Outdated banner confirms pinning `avd-security-guide` plus `C38` fills a real gap. |

No active permissive upstream unifies AVD/Windows 365 kill-chain threats, fail-closed `deploy-config/v2` waivers, a zero-token stdlib radar, and governed L2 `avd-swarm` `C9` playbooks under ADR 0047.

## Decision Outcome

Adopt Option 1 as a phased four-loop architecture across the active core, shipping Wave 1 (`C38` + `avd-landing-zone` secure-by-default gate) first.

Why: Durable threat-to-control modeling separates slow-moving AVD attack classes from volatile CVEs, fail-closed waivers force insecure choices into plain view without forking upstream IaC, and holding automatic L1 to ADR 0047 prevents noisy triggers from self-DoS'ing shared pools while giving operators fast human-approved `C9` mitigations.

1. **Wave 1A — `C38` (`avd-threat-register/v1`) & `C39` (`avd-threat-triage/v1`) (`avd-assess`):** Create standalone Draft 2020-12 contracts (keeping `C24` strictly as `avd-remediation-plan/v1`). `avd-assess` owns both schemas; **`avd-swarm` emits `C39`** (`avd-current-state` emits `C11`/`C34` only). Seed `AVD-T01`–`AVD-T18` using a per-control `controls[]` array (`applicability`, `waivable`, `enforcementPath`, `enforcementState`; hard floors `AVD-T11`, `T17`, `T18` use `block`, never `waiver-or-block`; `report-only` never satisfies `defaultEnabled`), split Azure/Graph environment resolution plus normative 6-state `C38`→3-state `C26` conversion, `^https://` (no-userinfo) evidence links, Secret/Top Secret fail-closed notes, and multi-target `proofByCloud` (all seeded `not_assessed`; `lab_verified` requires matching non-symlink `observationRef`, `proofManifestRef`/SHAs, `N >= 5`, and derived `current` freshness before `cloudParity == "Verified"`).
2. **Wave 1B — Secure-by-Default Front Door (`avd-assess` → `avd-landing-zone` + `avd-ops` + `avd-current-state`):** Add optional `securityWaivers[]` canonically in `avd-assess` (`76/80` props, `maxProperties: 6` with `issuedUtc`, `uniqueItems: true`, hash-locked lockstep into `avd-ops/site/deploy/`). Treat waivers as **handle-restricted source waivers with aggregate-only public projection** (ban `@` in `approvedBy`, harden `reason` against smuggling/whitespace, enforce `issuedUtc <= now <= expiresUtc` and `<= 180d` window with strict calendar parsing, re-validate on every `deploy-checkpoint` resume, forbid AI-authored waivers). Bind `isLab: true` to an approved sandbox allowlist/tag and surface `isLab` in `C11`/`C34`. Read full waivers from local `--deploy-config` (never stuff 25 tuples into a 256-char ARM tag; emit at most count/digest tags), project aggregate counts only publicly (`C11`/`C34`, site; detailed tuples private to `C39`), settle `denySessionHostEastWest` canonically in `planes/security/`, and track deployment verification state separately from preflight validation.
3. **Wave 2 — Three-Job 0-Token AVD Threat Radar (`avd-assess/tools/threat_radar.py`):** Ship a stdlib-only Python 3.11+ CLI usable locally ([Decision 0032](0032-decouple-adopter-operations-from-github-actions.md)) and scheduled Monday + Wednesday UTC with a deterministic Patch-Tuesday+1d Python guard (avoiding POSIX OR crons). Split CI into `read-state` → `fetch-and-filter` (`permissions: {}`, zero `GITHUB_TOKEN`) → `publish-and-checkpoint` (`issues: write`, orphan `threat-radar-state` branch, `radar-unhealthy` signal on feed errors/dead-man's switch, `<= 60,000`-char rolling issue window, 60-day auto-disable keepalive). Enforce normalized `(host, path-prefix)` + per-hop HTTPS redirects, word-boundary `RDS`/`RDP` + CLFS/Win32k recall tests, `check_hygiene.py`-aligned sanitization (truncating before escaping and neutralizing autolinks), and zero auto-PRs/auto-edits.
4. **Wave 3 — L1 Hold, Read-Only `P4` & `S2`-Gated `P1`–`P3`:** Hold automatic zero-LLM L1 strictly to [Decision 0047](0047-defensible-avd-architecture-and-preauthorized-l1-containment.md), flagging IMDS NSG blocking (`AzurePlatformIMDS` vs. `/32`, Azure WireServer preserved — see companion spec) for lab verification and separating network isolation from auto-revert clearing (noting ADR 0047 amendment scope if changing the 15-min auto-revert default). Ship pure read-only `P4` DART `4582026` L3 checklist emission alongside L1. Keep `avd-swarm`'s existing MCP allowlist (11 tools today; 12 once [Decision 0074](0074-unified-workload-assessment-rightsizing-cost-modeling-and-placement.md) lands — zero new security MCP tools). Ship `S2`-gated `P1` (host-pool-RG role with app-enforced property guard), **`P2` composite** (drain reversible, token rotation irreversible; `floor()` capacity predicate), and **`P3` proposed pending Graph/Intune authorization feasibility proof** (with `AVD-T18` mapped to local stdlib hygiene check + human pin-hold).
5. **Wave 4 — Two-Tier Proof & `avd-ops.dev` Visibility:** Separate `$0` mandatory CI (`static_verified`) from periodic gated Class B sandbox drills requiring `written-cost-estimate/v2`, `go batch <id> $<total> <estimate-sha256>`, bounded component ceiling math (`runtime + boundedConsumption + fixed + residualRetention + replacementCapacity + teardownReserve`), provisional 3-day settlement, explicit teardown outcome classification, verified LA `dailyQuotaGb` minimum (cap-hit runs marked `inconclusive`, never `undetected`), and `N >= 5` plus negative controls ([sandbox-batches.md](../concepts/sandbox-batches.md) §0). Render `site/data/threat-register.json` via SHA-256 lockfile and `^https://`/no-userinfo `build-security.mjs` with `rel="noopener noreferrer"` and `as-of`/provenance metadata on `avd-ops.dev/security.html` and `dist/avd-ops-security-review.html`.

### Consequences

- Good, because adopters get provably secure-by-default front-door presets with explicit, expiring, handle-restricted source waivers and aggregate-only public projection instead of silent upstream weaknesses or hidden `isLab` relaxations.
- Good, because Waves 1–3 add `$0.00/mo` offline CI cost, keep adopter operations independent of GitHub Actions, and never place an LLM in autonomous write paths.
- Bad, because `C38`/`C39` add new cross-repo pinned contracts (`PINS.json` and `site/data/threat-register.lock.json`) and push `deploy-config/v2` to `76/80` top-level properties.
- Bad, because deployed Wave 1B controls carry their own entitlement/usage meters (Entra P1/P2, Private Link, Intune/AMA, Hub FW, immutable RSV locks), Wave 3 `P1`–`P3` writes remain gated on `S2` prerequisite meters (Prompt Shields F0 `429`/`403` split, ACR/compute, durable state, audit sink) and `P3` Graph/Intune auth feasibility, Ghost Trap is a separately funded feature class, and `lab_verified` proof requires metered sandbox runs.

## More Information

Companion phased specification, security concepts, and unchanged family decisions.

- Companion specification: [AVD Threat Defense & Secure-by-Default Architecture Specification](https://github.com/avd-ops/avd-ops/blob/main/docs/avd-threat-defense-and-secure-defaults-spec.md).
- Related concepts and runbooks: [DART agentic containment and recovery](../concepts/dart-agentic-containment-recovery.md), [defensive minimalism and LASR](../concepts/defensive-minimalism-lasr.md), [sandbox batches](../concepts/sandbox-batches.md), and [near-zero security posture and detection validation](../getting-started/near-zero-security-validation.md).
- **Complemented / unchanged decisions:** [0003](0003-the-family-ends-at-its-contracts.md), [0013](0013-azure-us-government-and-gcc-high-support.md), [0032](0032-decouple-adopter-operations-from-github-actions.md), [0037](0037-maester-companion-and-custom-test-pack.md), [0043](0043-foundry-is-an-optional-host-for-avd-swarm-agents.md), [0046](0046-centralized-script-and-report-guardrails.md), [0047](0047-defensible-avd-architecture-and-preauthorized-l1-containment.md), [0053](0053-recenter-on-measurement-benchmarking-and-governed-automation.md), [0066](0066-avd-benchmark-sandbox-runner-and-fleet-kit.md), [0067](0067-caf-naming-tagging-and-governance-bindings.md), [0074](0074-unified-workload-assessment-rightsizing-cost-modeling-and-placement.md), and [0078](0078-reframe-avd-landing-zone-as-ai-assisted-avd-win365-front-door.md).
- **Amended by:** [Decision 0084](0084-consolidate-org-to-three-active-repos-and-archive-vault.md) (consolidates `avd-assess`, `avd-landing-zone`, and `avd-swarm` targets into `avd-toolkit` under `standards/`, `deploy/`, and `workbench/`, and `avd-current-state` into `avd-inspect`).
- **Status:** `accepted` (`2026-12-29`; 1x internal 3-lens red-team and 1x cold 2-round Copilot + Claude panel findings folded; approved by owner).
