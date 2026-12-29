# AVD Threat Defense & Secure-by-Default Architecture Specification

**Status:** Accepted (paired with [ADR 0079](knowledge/decisions/0079-avd-threat-register-secure-defaults-radar-and-swarm-defense.md))  
**Date:** 2026-12-29  
**Scope:** Cross-repository security architecture, `C38` (`avd-threat-register/v1`) and `C39` (`avd-threat-triage/v1`) contracts, `avd-landing-zone` secure-by-default waiver gate, zero-token AVD Threat Radar, governed `avd-swarm` L2 `C9` playbooks, and two-tier verification across the six-repo active core (`avd-ops`, `avd-assess`, `avd-landing-zone`, `avd-current-state`, `avd-benchmark`, `avd-swarm`).

> Community research project. Use at your own risk. No warranty. Test first in a dedicated lab subscription and tenant before using in production.

---

## 1. Executive Summary & Scope Boundaries

Promoting `avd-ops/avd-landing-zone` back to `active` as the CLI, agent, and MCP orchestration front door over pinned `Azure/missionlz`, `Azure/FederalAVD`, and `planes/` overlays ([ADR 0078](knowledge/decisions/0078-reframe-avd-landing-zone-as-ai-assisted-avd-win365-front-door.md)) raises the security bar: adopters treat front-door defaults and emitted contracts as secure by default.

This specification unifies four continuous security loops across the six-repo active core without reviving competing IaC, adding LLM write authority, or introducing standing cloud spend:

1. **Wave 1A — Durable Threat-to-Control Register (`avd-assess`):** New versioned Draft 2020-12 contract `C38` (`avd-threat-register/v1`) covering 18 durable AVD and Windows 365 attack classes (`AVD-T01`–`AVD-T18`) with dated CVE/KEV/advisory evidence links, split Azure-plane vs. Graph-plane cloud parity with explicit `C38`→`C26` conversion, per-control `controls[]` (`applicability`, `waivable`, `enforcementPath`, `enforcementState`), and multi-target `proofByCloud`.
2. **Wave 1B — Secure-by-Default Front Door & `securityWaivers[]` (`avd-assess` → `avd-landing-zone` + `avd-ops` + `avd-current-state`):** Fail-closed hardened defaults derived from `C38`, explicit named waivers (`76 / 80` properties in `deploy-config/v2` including `issuedUtc`, canonically updated in `avd-assess` first per ADR 0078), a 3-step no-fork ladder over upstream deployers, an offline `$0` CI preset/overlay invariant gate, and **aggregate-only public waiver counts** in public `C11`/`C34` (with detailed non-PII tuples strictly inside authorized private `C39`).
3. **Wave 2 — 0-Token AVD Threat Radar (`avd-assess/tools/threat_radar.py`):** Portable stdlib-only Python CLI usable locally by any adopter and scheduled weekly Monday + Wednesday UTC (with a deterministic Patch-Tuesday+1d Python guard) in a **three-job** `avd-assess` CI workflow (`read-state` → `fetch-and-filter` with `permissions: {}` → `publish-and-checkpoint`) to poll structured Tier-1 feeds and update one rolling human-triaged issue on AVD-relevant deltas only.
4. **Wave 3 & 4 — Governed `avd-swarm` Security Playbooks & Two-Tier Proof:** Hold automatic zero-LLM L1 containment strictly at [ADR 0047](knowledge/decisions/0047-defensible-avd-architecture-and-preauthorized-l1-containment.md) (flagging IMDS NSG blocking for lab verification and separating network isolation from auto-revert clearing), keep `avd-swarm`'s existing MCP allowlist (11 tools today; 12 once [ADR 0074](knowledge/decisions/0074-unified-workload-assessment-rightsizing-cost-modeling-and-placement.md) Wave 3 `avd_workload_model` lands — zero additional security MCP tools added), emit deterministic read-only Threat-to-Estate Impact Triage (`C39` `avd-threat-triage/v1`, leaving `C24` strictly as `avd-remediation-plan/v1`), ship read-only `P4` L3 checklist emission alongside L1, gate three human-approved L2 `C9` write playbooks (`P1` app-enforced property restriction; **`P2` composite** where drain is reversible and token rotation is irreversible; **`P3` proposed pending Graph/Intune authorization feasibility proof**) behind `S2` unfreeze prerequisites, and publish two-tier proof (`static_verified`, `lab_verified`, `not_assessed`) on `avd-ops.dev/security.html` and its offline bundle.

### 1.1 Explicit Non-Goals

- **No competing IaC or upstream forks:** Never fork or patch `Azure/FederalAVD` or `Azure/missionlz` Bicep templates locally inside `avd-landing-zone` ([build or adopt](build-or-adopt.md), [ADR 0078](knowledge/decisions/0078-reframe-avd-landing-zone-as-ai-assisted-avd-win365-front-door.md)).
- **No LLM in autonomous L1 containment:** Every LLM, coding agent, and `avd-swarm` workflow remains strictly at L2 (propose exact plan, human approves) or L3 (person-only) per [ADR 0043](knowledge/decisions/0043-foundry-is-an-optional-host-for-avd-swarm-agents.md) and [ADR 0047](knowledge/decisions/0047-defensible-avd-architecture-and-preauthorized-l1-containment.md). No pool-wide or tenant-wide automatic L1 actions are authorized.
- **No additional security MCP tools:** Keep `avd-swarm`'s existing MCP allowlist (11 tools today; 12 once ADR 0074 Wave 3 `avd_workload_model` lands — zero additional security MCP tools added); extend existing Desktop DevOps specialists and `remediate/` rather than adding a new specialist or expanding the security MCP surface.
- **No adopter GitHub Actions dependency:** Every radar, invariant check, and verification helper runs locally from standard tooling ([ADR 0032](knowledge/decisions/0032-decouple-adopter-operations-from-github-actions.md), stdlib-only Python per Guardrail 6).
- **No Secret/Top Secret parity claims:** Public Commercial, Azure Government, M365 GCC High, or DoD docs never prove Secret/Top Secret availability; those rows fail closed with `"not publicly documented — verify with Microsoft account team"`.
- **No unattended schema or waiver mutations:** Neither `tools/threat_radar.py` nor any agent opens autonomous PRs, edits `C38` from external feed text, or populates `securityWaivers[]`.

### 1.2 Prior Art and Upstream Validation

Checked `2026-12-29` across `org:microsoft`, `org:Azure`, `org:cisagov`, Microsoft Learn, and MSRC API documentation for the AVD/Windows 365 threat register, secure-default waiver gate, zero-token threat radar, and L2 `avd-swarm` playbook surface.

| Source / Repo | License | Freshness / Spec | Verdict | Impact on Design |
| :--- | :--- | :--- | :--- | :--- |
| `microsoft/Azure-Threat-Research-Matrix` | MIT | `2026-12-16` | Interop / Reference | Cross-link official Azure `AZT*` technique IDs alongside MITRE ATT&CK and LASR layers inside `C38`; does not cover AVD multi-session/RDP/FSLogix specifics. |
| `microsoft/MSRC-Microsoft-Security-Updates-API` | MIT (API `cvrf/v3.0`) | `cvrf/v3.0` (CVRF + CSAF) | Adopt (Feed) | Poll `https://api.msrc.microsoft.com/cvrf/v3.0/` (replacing legacy `v2.0`) via stdlib Python in `tools/threat_radar.py`; zero PowerShell module dependency needed. |
| `cisagov/kev-data` (mirror of `cisa.gov/kev`) | Public Domain (`NOASSERTION` mirror; US Gov data) | `2026-12-29` | Adopt (Feed) | Pull CISA KEV JSON (`www.cisa.gov` primary; optional `raw.githubusercontent.com/cisagov/kev-data/develop/` mirror) as the highest-urgency actively exploited vulnerability feed. |
| `Azure/PSRule.Rules.Azure` | MIT | `2026-12-28` | Adopt + Complement | Keep running for Bicep/ARM substrate checks; add the `avd-landing-zone` invariant gate only for what PSRule cannot inspect (`deploy-config/v2` defaults, `securityWaivers[]`, `planes/` overlays, `C11`/`C34`). |
| `Azure/Azure-Sentinel` | MIT | `2026-12-29` | Reference / Interop | Link relevant WVD/AVD KQL hunting patterns in `C38` `detect` slots; never require Sentinel (`Paid-only`/`Metered`, outside near-`$0` baseline). |
| `Azure/FederalAVD` & `Azure/missionlz` | MIT | `2026-12-29` / `2026-12-28` | Adopt (3-Step No-Fork) | Remain pinned upstream deployers; watch release/commit security diffs in `tools/threat_radar.py` and contribute hardening gaps upstream. |
| `cisagov/ScubaGear` & `maester365/maester` | CC0-1.0 / MIT | `2026-12-28` / active | Interop (Existing) | Delegate tenant-wide Entra/CA/M365 posture checks per [ADR 0037](knowledge/decisions/0037-maester-companion-and-custom-test-pack.md); watch Maester releases in `tools/threat_radar.py`. |
| `Nextron-Labs/LASR` | MIT | Working draft `2026-12` | Reference (Pinned) | Retain as the 9-layer attack-surface taxonomy in `C38` (`avd-assess/references/lasr.yaml`). |
| Microsoft Learn — *Azure security baseline for AVD* | Microsoft Learn (link only) | MCSB v1.0 (official outdated banner) | Watch / Link Only | Learn banner notes it is based on MCSB v1.0 and may be outdated — confirms pinning `avd-security-guide` + building `C38` fills a real gap. |

- **Why Build?** No active, permissively licensed upstream unifies AVD/Windows 365-specific kill-chain threats (multi-session LPE, RDP redirection, FSLogix ACLs/AV exclusions, IMDS/MI scope, sovereign cloud parity) with a fail-closed `deploy-config/v2` + `securityWaivers[]` front-door gate, a near-`$0` stdlib AVD threat radar, and human-gated `avd-swarm` `C9` playbooks under ADR 0047's zero-LLM L1 boundary.
- **Re-check Trigger:** Microsoft publishes an updated MCSB v2+ AVD security baseline, `Azure/FederalAVD` adds native security-profile/waiver enforcement, `microsoft/Azure-Threat-Research-Matrix` adds a dedicated AVD/W365 matrix, or `> 30` days pass with a new architectural surface.

---

## 2. Four-Loop Architecture & Repo Lane Ownership

```mermaid
flowchart TD
    RADAR["Wave 2: 0-Token Threat Radar (avd-assess/tools/threat_radar.py)\nThree-job CI: read-state -> fetch (permissions: {}) -> publish-and-checkpoint"]
    ISSUE["Rolling Human-Triaged Issue + radar-unhealthy\n(zero auto-PRs, zero schema auto-edits)"]
    REG["Wave 1A: C38 avd-threat-register/v1 (avd-assess)\n18 durable AVD/W365 threats + controls[] + proofByCloud"]
    LZ["Wave 1B: Secure-by-Default Front Door (avd-landing-zone)\ndeploy-config/v2 (from avd-assess) + securityWaivers[] + planes/security/"]
    UP["Pinned Upstream Deployers\nAzure/missionlz + Azure/FederalAVD + planes/"]
    CS["Read-Only Posture (avd-current-state)\nC11/C34 only + aggregate-only public waiver counts"]
    L1["Deterministic L1 + P4 Checklist (planes/security/, ADR 0047)\nZero-LLM single-host drain + quarantine NSG (IMDS lab-verify)"]
    SWARM["Wave 3: Governed L2 avd-swarm (no new security MCP tools)\nEmits C39 triage + S2-gated P1-P3 C9 playbooks"]
    DRILL["Wave 4: Gated Class B Sandbox Drills (go batch + sha256)\nN>=5 + negative control -> avd-assess/observations/"]
    SITE["avd-ops.dev/security.html + Offline Bundle\nSHA-256 locked site/data/threat-register.json"]

    RADAR -->|"AVD-relevant deltas only"| ISSUE
    ISSUE -->|"human PR"| REG
    REG -->|"SHA-256 PINS.json"| LZ
    REG -->|"SHA-256 PINS.json"| SWARM
    REG -->|"SHA-256 lockfile"| SITE
    LZ --> UP
    UP --> CS
    CS -->|"C11/C34 + isLab"| SWARM
    UP -->|"dual correlated signal"| L1
    L1 -->|"read-only L3 P4 checklist"| SWARM
    REG -->|"targeted drills"| DRILL
    DRILL -->|"proofManifestRef / observationRef"| REG
    CS -->|"aggregate coverage metrics"| SITE
```

### 2.1 Repository Lane Ownership (ADR 0003 Contract-Only Boundaries)

| Repo | Role in This Architecture | Reads / Vendors (SHA-256 `PINS.json`) | Owns / Produces |
| :--- | :--- | :--- | :--- |
| **`avd-assess`** | Canonical schemas, threat register, radar CLI, observation evidence | Upstream feeds (in `tools/threat_radar.py`) | `C38` (`avd-threat-register/v1`) and `C39` (`avd-threat-triage/v1`) **schemas**, canonical `deploy-config/v2` schema (per ADR 0078), `tools/threat_radar.py`, `observations/*.yaml`, `avd-assess-bundle/v1` *(does NOT emit `C39`)* |
| **`avd-landing-zone`** | Active orchestration front door & canonical `planes/security/` owner | `C38`, `deploy-config/v2`, `C37` | Hardened parameter emitters, `planes/` overlays, **canonical `planes/security/`** (`denySessionHostEastWest` + L1 runbook + pure read-only `P4` DART `4582026` L3 checklist), 3-step no-fork invariant gate |
| **`avd-ops`** | Vendored schema lockstep, docs, CI, hosted UI | `C38`, `deploy-config/v2`, `avd-assess` bundle | Hash-locked `site/deploy/deploy-config.schema.json` + `deploy-checkpoint.schema.json`, `site/data/threat-register.json` + `site/data/threat-register.lock.json`, `site/security.html`, `dist/avd-ops-security-review.html`, `credits.json` |
| **`avd-current-state`** | Read-only estate posture collector (zero writes) | `C38`, `C11`, `C34`, optional local `--deploy-config` | Emits **`C11`/`C34` only** *(never emits `C39`)*; reads full waiver inventory from local `--deploy-config`; projects **aggregate counts only** in `public-redacted` outputs plus explicit `isLab` visibility |
| **`avd-swarm`** | Governed L2 Desktop DevOps triage & remediation (existing MCP allowlist: 11 tools today, 12 post-ADR 0074 — zero new security MCP tools) | `C38`, `C39` schema, `C11`/`C34`, `C26`, `C24`, `C9` | **Emits `C39`** (`avd-threat-triage/v1`) outputs; three `S2`-gated L2 `C9` playbooks (`P1` app-enforced property restriction, `P2` composite drain+rotate, `P3` proposed pending Graph/Intune auth feasibility proof); offline `agentops_eval.py` cases |
| **`avd-benchmark`** | Unchanged ADR 0066 sandbox runner & fleet kit owner | N/A (read-only interop) | Hosts gated Class B sandbox drill execution infrastructure when approved via `go batch <id> $<total> <estimate-sha256>` |

---

## 3. Wave 1A — `C38` (`avd-threat-register/v1`) & `C39` (`avd-threat-triage/v1`) (`avd-assess`)

Standalone versioned contracts avoid overloading `C20` (`avd-assess-security-review/v1`) and preserve published `C24` strictly as `avd-remediation-plan/v1` while decoupling volatile CVE/KEV IDs from durable architectural controls. Register both `C38` (`contracts/schemas/threat-register.schema.json`) and `C39` (`contracts/schemas/threat-triage.schema.json`) in `avd-assess/contracts/README.md`, with schema-validated examples checked by `tests/check_contracts.py`.

**Python stdlib boundary (Guardrail 6):** Runtime and adopter CLIs (`tools/threat_radar.py`, local preflight helpers) remain **stdlib-only Python using JSON** so plain `python3` / `py -3` works with zero installs. Repository CI schema validators (`tests/check_contracts.py`) use documented dev dependencies for YAML parsing and JSON Schema Draft 2020-12 validation.

### 3.1 `C38` JSON Schema Shape (`contracts/schemas/threat-register.schema.json`)

- Draft 2020-12 JSON Schema, `additionalProperties: false` on root and entry objects, shipped inside `avd-assess-bundle/v1` and verified by `avd-assess/tests/check_contracts.py`.
- Top-level fields: `schema` (`"avd-threat-register/v1"`), `version`, `updated` (`YYYY-MM-DD`), `threats[]` (`minItems: 1`, `uniqueItems: true`).
- Per-entry fields (`AVD-T01`–`AVD-T99` namespace; seeded `AVD-T01`–`AVD-T18`):
  - `id`: `^AVD-T\d{2}$` (unique semantic ID; never reused). `check_contracts.py` enforces uniqueness across all entries.
  - `status`: `"active" | "retired"` (tombstone support so retired IDs preserve lineage without breaking consumers).
  - `title`: concise threat class name.
  - `layer`: enum of 5 kill-chain layers (`identity-broker | rdp-boundary | host-os-execution | fslogix-data | control-plane-ai`).
  - `lasrLayers[]`: mapped layers from `references/lasr.yaml` (`minItems: 1`, `uniqueItems: true`).
  - `mitreAttack[]`: ATT&CK technique IDs (e.g., `T1078.004`, `T1550.001`; `uniqueItems: true`).
  - `aztIds[]`: optional `microsoft/Azure-Threat-Research-Matrix` `AZT*` IDs (`uniqueItems: true`).
  - `appliesTo[]`: `avd-pooled | avd-personal | win365 | hybrid` (`minItems: 1`, `uniqueItems: true`).
  - `cloudParity`: object splitting Azure-plane and Graph-plane keys — required keys `commercial`, `azure-usgov`, `m365-gcch`, `dod` — using the 5-state capability taxonomy from [near-zero-security-validation.md](knowledge/getting-started/near-zero-security-validation.md) (`Documented | Verified | Partial | Unsupported | Unknown`) plus explicit `N/A` where a control does not apply to that plane, and `secretTopSecretNote` fixed to `"not publicly documented — verify with Microsoft account team"` unless an authoritative public citation exists.
  - `evidenceLinks[]`: dated volatile evidence records (`type`: `cve | kev | msrc | dart | learn | upstream-pr`, `id`, `url` constrained to `^https://` with **no userinfo**, `addedUtc`, `summary`).
  - **`controls[]` array** (`minItems: 1`, `uniqueItems: true`, unique `controlId` per threat — replacing singular `prevent` so multi-control threats such as `AVD-T05`, `T09`, `T15`, `T17`, and `T18` carry accurate per-control attributes):
    - `controlId`: `^[A-Za-z0-9._-]+$` (`maxLength: 64`).
    - `applicability`: `"all" | "prod-only" | "pooled-only" | "hub-peered-only"`.
    - `waivable`: `boolean`.
    - `enforcementPath`: `"upstream-param" | "planes-overlay" | "block" | "waiver-or-block"`.
    - `enforcementState`: `"enforced" | "report-only" | "advisory"`.
    - `defaultEnabled`: `boolean`.
    - `targetRef`: canonical parameter, overlay path, or policy target reference.
    - **Schema & validator invariants:**
      - Controls with `waivable: false` **MUST NOT** use `enforcementPath: "waiver-or-block"`; hard-floor controls use `enforcementPath: "block"` (or `"upstream-param"` / `"planes-overlay"` paired with `waivable: false`).
      - Controls with `enforcementState: "report-only"` (e.g., `AVD-T01` CA Report-Only) **MUST NOT** count as `defaultEnabled: true` or pass enforcement checks.
      - `isLab: true` exemptions are modeled as `applicability: "prod-only"` (e.g., `AVD-T17` immutable RSV backups), never as silent overrides of a hard floor.
  - `assess`: object `{ c11Paths[], c34CheckIds[], maesterIds[], psruleIds[] }`.
  - `detect`: object `{ sources[], kqlRefs[], canaryTier }`.
  - `contain`: object `{ l1: string | null, l2Playbook: "P1" | "P2" | "P3" | null, l3Checklist: string | null, localCheck: string | null }` (read-only `P4` maps to `l3Checklist`, never to `S2`-gated write playbooks; `AVD-T18` maps to `localCheck` + human pin-hold, never `P3`).
  - `proofByCloud`: object keyed by `commercial`, `azure-usgov`, `m365-gcch`, `dod`. Each profile holds `{ status: "static_verified" | "lab_verified" | "not_assessed", ciRef?, testRef?, proofManifestRef?, observationRef?, federalAvdSha?, missionLzSha?, landingZoneSha?, osImageRef?, sampleCount?, negativeControlPassed?, verifiedUtc?, reverifyAfterDays? }`:
    - `static_verified` requires non-empty verifiable `ciRef` and `testRef`.
    - `lab_verified` requires `observationRef` matching `^observations/[a-z0-9][a-z0-9._-]{0,120}\.yaml$` (verified by `check_contracts.py` as an existing non-symlink file inside `observations/` whose `threatId` and `cloud` match the entry), `proofManifestRef` (or multi-target SHAs: `federalAvdSha`, `missionLzSha`, `landingZoneSha`, `osImageRef`), `sampleCount >= 5` (**repeatability evidence**; coverage unit defined per control/profile in the observation file), `negativeControlPassed: true`, `verifiedUtc`, and `reverifyAfterDays` bounded `1..365`.
    - **Recorded proof vs. derived freshness:** `status` records historical verification; consumers derive `evidenceFreshness` (`"current" | "expired"`) at evaluation time from `verifiedUtc + reverifyAfterDays` and upstream SHA/OS pin drift.
    - **Parity-proof coupling:** `cloudParity[cloud] == "Verified"` is allowed **only** when `proofByCloud[cloud].status == "lab_verified"` **and** derived freshness is `"current"`.
    - `not_assessed` is the required default for every cloud profile until qualifying evidence exists.

#### Environment Resolution Table (Split Azure vs. Graph Planes)

Never infer `graphCloud` solely from `deploy-config/v2` `cloud: usgov`. Consumers require explicit `graphCloud` or fail closed to `"unknown"` on all Graph/Entra/Intune checks:

| `deploy-config/v2` `cloud` | Explicit `azureCloud` | Explicit `graphCloud` | Allowed Resolution Behavior |
| :--- | :--- | :--- | :--- |
| `commercial` | `commercial` | `commercial` (or `none`) | Evaluate Azure + Graph checks against `commercial` profiles |
| `usgov` | `azure-usgov` | `m365-gcch` | Evaluate Azure checks against `azure-usgov`; Graph checks against `m365-gcch` |
| `usgov` | `azure-usgov` | *(omitted / unset)* | Evaluate Azure checks against `azure-usgov`; **fail closed to `"unknown"`** for all Graph/Entra/Intune checks |
| *(explicit override)* | `azure-dod` | `m365-dod` | Evaluate Azure checks against `azure-dod`; Graph checks against `m365-dod` |
| *(Secret / Top Secret)* | `not_supported` | `not_supported` | Fail closed with `"not publicly documented — verify with Microsoft account team"` |

#### Normative 6-State `C38` `cloudParity` → 3-State `C26` Conversion Table

| `C38` `cloudParity[plane]` | `C26` Capability Value | Automated Write / Gate Behavior |
| :--- | :--- | :--- |
| `Verified` | `true` | Allowed (only when `proofByCloud` is `lab_verified` and `current`) |
| `Unsupported` | `false` | Blocked (unsupported in target plane) |
| `Documented` | `"unknown"` | Fail-closed for automated writes; manual review required |
| `Partial` | `"unknown"` | Fail-closed for automated writes; manual review required |
| `Unknown` | `"unknown"` | Fail-closed for automated writes; manual review required |
| `N/A` | *(skipped)* | Control plane not applicable to this workload/profile |

#### 3.1.1 Normative `C39` Field Inventory (`contracts/schemas/threat-triage.schema.json`)

- **Ownership boundary:** `avd-assess` owns the `C39` schema (`avd-threat-triage/v1`). **`avd-swarm` emits `C39`** triage outputs. `avd-current-state` emits `C11`/`C34` only and **never** emits `C39`.
- **Root object (`additionalProperties: false`):**
  - `schema`: `"avd-threat-triage/v1"`
  - `version`: SemVer string
  - `generatedUtc`: ISO-8601 UTC timestamp
  - `c38Version`: pinned `C38` version
  - `c38Sha256`: 64-hex SHA-256 of pinned `C38` file
  - `environment`: `{ azureCloud: "commercial" | "azure-usgov" | "azure-dod", graphCloud: "commercial" | "m365-gcch" | "m365-dod" | "none" }`
  - `sourceSnapshots`: `{ c11Ref?: string, c34Ref?: string, collectedUtc?: string, collectionStatus: "collected_empty" | "collected_nonempty" | "not_collected" | "incomplete" | "stale" | "unsupported" }`
  - `findings[]`: array of finding objects (`additionalProperties: false`):
    - `findingId`: unique deterministic ID
    - `threatId`: `^AVD-T\d{2}$`
    - `controlId`: matching `C38` `controls[].controlId`
    - `status`: `"affected" | "mitigated" | "waived" | "expired_waiver" | "blocked" | "not_applicable" | "insufficient_evidence"`
    - `evidenceFreshness`: `"current" | "expired" | "none"`
    - `waiverStatus`: `"none" | "active" | "expired" | "invalid"`
    - `recommendedTier`: `"L1" | "L2-P1" | "L2-P2" | "L2-P3" | "L3-P4" | "human-pin-hold" | "none"`
    - `blockedReason?`: optional deterministic reason string when `status == "blocked"` or `"insufficient_evidence"`
- **Private vs. public note:** Detailed per-control waiver statuses (`{ controlId, threatId, issuedUtc, expiresUtc, status }`) stay strictly inside authorized private `C39` assessments (omitting `approvedBy` and free-text `reason`). Public outputs emit aggregate counts only (§4.1).

### 3.2 Seed Catalog: 18 Durable AVD & Windows 365 Threat Classes

All 18 rows seed **every** `proofByCloud` profile as `not_assessed` in Wave 1A; promotion to `static_verified` occurs only after Wave 1B / Wave 2 / Wave 3 CI gates execute and attach `ciRef` + `testRef`. Multi-control threats (`AVD-T05`, `T09`, `T15`, `T17`, `T18`) decompose into distinct items inside `controls[]`.

| ID | Kill-Chain Layer | Threat Class | Default `controls[]` Path (`waivable` / state) | Primary `contain` Tier | Initial `proofByCloud` |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `AVD-T01` | `identity-broker` | AiTM / session token theft & Conditional Access bypass (Windows App vs. web client) | `planes-overlay` (`planes/entra/` CA Report-Only + break-glass; `true` / `report-only`, not `defaultEnabled`) | `L3` (read-only `P4` checklist) | `not_assessed` |
| `AVD-T02` | `identity-broker` | Device Code Flow & legacy auth phishing | `planes-overlay` (`planes/entra/` DART CAP 7; `true` / `enforced`) | `L3` (read-only `P4` checklist) | `not_assessed` |
| `AVD-T03` | `identity-broker` | Overprivileged Entra App / SP persistence (~60-min bearer token, CAE `cp1` bypass) | `planes-overlay` (delegated least-privilege scopes; zero app-only secrets; `true` / `enforced`) | `L3` (read-only `P4` 90-min hold) | `not_assessed` |
| `AVD-T04` | `identity-broker` | Host-pool registration token leakage & rogue session-host join | `upstream-param` (short-lived token; rotate post-deploy; `true` / `enforced`) | `L2` (`P2` composite: rotate + drain) | `not_assessed` |
| `AVD-T05` | `rdp-boundary` | RDP client, server, or Shortpath protocol CVEs | Multi-control: `upstream-param` Private Link (`hub-peered-only`; `true`) + patch ring (`all`; `true`) | `L2` (`P2` drain cohort) | `not_assessed` |
| `AVD-T06` | `rdp-boundary` | Clipboard, drive, USB, or printer redirection pivot & exfiltration | `planes-overlay` (`planes/intune/` pooled restrict redirection; `pooled-only`; `true` / `enforced`) | `L2` (`P1` RDP lockdown) | `not_assessed` |
| `AVD-T07` | `rdp-boundary` | RemoteApp breakout to full shell / Explorer | `planes-overlay` (`planes/intune/` shell/AppLocker restrictions; `true` / `enforced`) | `L1` (single-host) + `L2` (`P3` proposed) | `not_assessed` |
| `AVD-T08` | `rdp-boundary` | Screen capture & watermarking data leakage | `planes-overlay` (`planes/intune/` screen capture protection ON; `true` / `enforced`) | `L2` (`P1`) | `not_assessed` |
| `AVD-T09` | `host-os-execution` | Pooled multi-session local privilege escalation (`SYSTEM` cross-user session/token compromise) | Multi-control: no local admin (`pooled-only`; `true`) + Trusted Launch (`all`; `true`) | `L1` (single-host) + `L2` (`P2`) | `not_assessed` |
| `AVD-T10` | `host-os-execution` | Unconstrained script / LOLBin execution (missing WDAC / AppLocker / ASR) | `planes-overlay` (`planes/intune/` WDAC/ASR ring; `true` / `enforced`) | `L1` (single-host) + `L2` (`P3` proposed) | `not_assessed` |
| `AVD-T11` | `host-os-execution` | Session-host VM Managed Identity & IMDS (`169.254.169.254`) token harvesting | `block` (zero RBAC on session-host MI; L1 IMDS block flagged for lab verify; **`false`** / `enforced`) | `L1` (single-host IMDS block) | `not_assessed` |
| `AVD-T12` | `host-os-execution` | Intra-subnet east-west lateral movement & unrestricted outbound C2 egress | `planes-overlay` (**canonical `planes/security/`** `denySessionHostEastWest = true`, hub FW or allowlist; `true` / `enforced`) | `L1` (quarantine NSG) | `not_assessed` |
| `AVD-T13` | `host-os-execution` | OS security baseline regression / AVD incompatibility (e.g., Win11 Administrator Protection) | `planes-overlay` (`planes/intune/` explicit baseline exclusion; `true` / `enforced`) | `L2` (`P3` proposed drift revert) | `not_assessed` |
| `AVD-T14` | `fslogix-data` | Cross-user FSLogix profile share ACL & VHDX theft | `upstream-param` (per-user Creator Owner NTFS/SMB ACLs; `true` / `enforced`) | `L3` (read-only `P4` checklist; separate human snapshot step) | `not_assessed` |
| `AVD-T15` | `fslogix-data` | Storage account key, SAS, or Entra Kerberos abuse | Multi-control: `storagePublicNetworkAccess: "Disabled"` + `allowSharedKeyAccess = false` where supported (`upstream-param`; `true`) | `L3` (read-only `P4` key/SP rotation) | `not_assessed` |
| `AVD-T16` | `fslogix-data` | Antivirus `.vhd`/`.vhdx` exclusion payload staging | `planes-overlay` (narrow extensions only + guest telemetry; `true` / `enforced`) | `L1` (single-host) + `L3` (`P4`) | `not_assessed` |
| `AVD-T17` | `control-plane-ai` | Cloud control-plane persistence (Automation, Bastion, Run Command, Arc, Billing/Tenant Root RBAC, Tier 0 commingling) | Multi-control: `block` Tier 0 RG separation (`all`; **`false`**) + `block` immutable RSV backups (`prod-only`; **`false`**, so `isLab` is applicability) | `L3` (read-only `P4` DART Control audit) | `not_assessed` |
| `AVD-T18` | `control-plane-ai` | Upstream IaC default regression & agentic prompt-injection / repo smuggling | Multi-control: `block` digest pins + `planes-overlay` invariant gate + local stdlib hygiene check (`all`; **`false`** / `enforced`) | Human release/pin-hold + local stdlib hygiene check (no `P3`) | `not_assessed` |

---

## 4. Wave 1B — Secure-by-Default Front Door & `securityWaivers[]` (`avd-assess` → `avd-landing-zone`)

Adopters must consciously opt *out* of a security control, never remember to opt *in*.

### 4.1 `deploy-config/v2` Canonical Ownership, Schema Budget & Waiver Hygiene

Verified current schema state (`2026-12-29`):

- `site/deploy/deploy-config.schema.json`: `maxProperties: 80`, **75 / 80** top-level properties used.
- `site/deploy/deploy-checkpoint.schema.json` (`$defs.deployConfig`): `maxProperties: 80`, **75 / 80** top-level properties used.

Per [ADR 0078](knowledge/decisions/0078-reframe-avd-landing-zone-as-ai-assisted-avd-win365-front-door.md), the canonical `deploy-config/v2` update lands in **`avd-assess` first**, adding **1** optional top-level property — `securityWaivers` (`76 / 80` properties, avoiding an [ADR 0067](knowledge/decisions/0067-caf-naming-tagging-and-governance-bindings.md) `v3` promotion). Hash-locked copies are vendored in lockstep into `avd-ops/site/deploy/deploy-config.schema.json` and `avd-ops/site/deploy/deploy-checkpoint.schema.json` (`$defs.deployConfig`), including `$ref` resolution verification, in the same cross-repo pin bump.

```json
"securityWaivers": {
  "type": "array",
  "maxItems": 25,
  "uniqueItems": true,
  "items": {
    "type": "object",
    "additionalProperties": false,
    "maxProperties": 6,
    "required": ["controlId", "threatId", "reason", "issuedUtc", "expiresUtc", "approvedBy"],
    "properties": {
      "controlId": { "type": "string", "maxLength": 64, "pattern": "^[A-Za-z0-9._-]+$" },
      "threatId": { "type": "string", "maxLength": 16, "pattern": "^AVD-T\\d{2}$" },
      "reason": { "type": "string", "minLength": 12, "maxLength": 240, "pattern": "^[^\\x00-\\x1f\\x7f-\\x9f\\u200b-\\u200f\\u202a-\\u202e\\u2066-\\u2069\\ufeff]{12,240}$" },
      "issuedUtc": { "$ref": "#/$defs/isoUtcTimestamp" },
      "expiresUtc": { "$ref": "#/$defs/isoUtcTimestamp" },
      "approvedBy": { "type": "string", "maxLength": 64, "pattern": "^[a-z0-9][a-z0-9._-]{1,63}$" }
    }
  }
}
```

- **Smuggling & whitespace hardening:** The JSON Schema `reason` pattern aligns with `$defs.tagValueSafe` inside `FederalAvdDeploy.psm1`'s `$script:SupportedSchemaKeywords` subset (BMP escapes only). Preflight validation additionally requires at least one non-whitespace character (`\S`) and rejects `U+00AD`, `U+034F`, `U+061C`, `U+2028`, `U+2029`, `U+2060–U+2064`, `U+FE00–U+FE0F`, `U+FFF9–U+FFFB`, `U+FFFD`, `U+E0000–U+E007F`, and `U+E0100–U+E01EF` (aligning with `scripts/ops/check_hygiene.py`).
- **Handle-restricted source waivers (not guaranteed PII-free):** `@` is disallowed in `approvedBy` to reject emails/UPNs and accept role handles only (e.g., `security-lead`, `platform-owner`). Because regex cannot guarantee free-text `reason` or dot-separated handles (such as `john.smith`) are PII-free, this spec treats waivers as **handle-restricted source waivers with aggregate-only public projection**.
- **Duplicate, calendar-date, `issuedUtc`, and `180d` window checks:** Preflight rejects duplicate `(controlId, threatId)` pairs, performs strict calendar-date parsing on **both** `issuedUtc` and `expiresUtc` (rejecting impossible dates such as `2026-99-99` or `2026-02-30`), enforces `issuedUtc <= now <= expiresUtc` and `expiresUtc - issuedUtc <= 180` days (preventing silent indefinite renewal without re-issuance), and verifies matching `controlId`/`threatId` in vendored `C38`.
- **Non-waivable floor, binding & checkpoint resume:** Preflight rejects any waiver targeting a control with `C38` `controls[].waivable == false`. Active waivers bind normatively to the enclosing `deploy-config/v2` (`targetSubscriptionId` + `cloud`) plus an external local approval record. Every **`deploy-checkpoint` resume** re-validates waiver expiry, non-waivable floor, and `(targetSubscriptionId, cloud)` scope; post-deploy drift checks flag lapsed waivers whose target control remains weakened. Committed preset files MUST NOT ship pre-populated `securityWaivers[]`. AI skills, agents, and MCP tools are strictly forbidden from authoring or pre-filling `securityWaivers[]`. Whenever a waiver toggles a metered control, preflight requires `written-cost-estimate/v2` re-evaluation (including `caf-audit-retention-gate`).
- **`isLab: true` carve-outs bound to sandbox allowlist:** `isLab: true` must bind to an approved sandbox subscription allowlist/tag and is surfaced explicitly in `C11`/`C34`. Three existing disposable-lab exemptions remain explicit without requiring a `securityWaivers[]` entry: `deploy-config.schema.json` `keyVaultEnablePurgeProtection: false` (when `isLab: true`), `FederalAvdDeploy.psm1` `auditRetentionDays <= 31`, and disabling locked immutable RSV retention in ephemeral labs (`AVD-T17` `applicability: "prod-only"`). All other security defaults (`denySessionHostEastWest`, pooled RDP redirection restrictions, Trusted Launch, zero-RBAC session-host MI, Tier 0 RG separation) are never exempted by `isLab: true`.
- **ARM tag capacity limit (no full waiver tuples in tags):** Azure ARM limits tag values to **256 characters**, so 25 full waiver tuples cannot fit in one ARM tag and date-only strings lose `expiresUtc` time-of-day precision. Instead, `avd-current-state` reads full waiver inventories authoritatively from local `--deploy-config` (never committed). Optional ARM/RG metadata tags carry at most bounded count/digest markers (`avd-security-waivers-count`, `avd-security-waivers-sha256`, both `<= 256` chars), protected by Azure Policy deny-modify where supported against tag forgery.
- **Public vs. private waiver projection:** Public outputs (`public-redacted` `C11`/`C34`, `avd-ops.dev/security.html`) emit **aggregate counts only** (`activeWaiverCount`, `expiredWaiverCount`) — zero per-control weakness map. Detailed `{ controlId, threatId, issuedUtc, expiresUtc, status }` tuples stay strictly inside authorized private assessment/triage tiers (`C39`), still omitting `approvedBy` and free-text `reason` to satisfy `C11`'s zero-names/IDs rule, ADR 0067 §4's presence-only rule, and `C24` redaction boundaries.

### 4.2 3-Step No-Fork Ladder Over Pinned Upstream Deployers

When enforcing any `C38` control against pinned `Azure/FederalAVD` or `Azure/missionlz`:

1. **Step 1 — Native upstream parameter:** Pass the hardened value directly via the emitted `.parameters.json` whenever the pinned upstream exposes the parameter.
2. **Step 2 — `planes/` overlay + upstream PR:** When an upstream template omits or weakens a control that can be applied non-destructively post-deploy (e.g., Intune Settings Catalog, Conditional Access Report-Only, NSG overlay rules, diagnostic settings), enforce it inside `avd-landing-zone/planes/` and open an upstream issue/PR to fix the default at source. Because [ADR 0078](knowledge/decisions/0078-reframe-avd-landing-zone-as-ai-assisted-avd-win365-front-door.md) freezes legacy `avd-landing-zone/bicep/modules/network.bicep` for deletion, `denySessionHostEastWest = true` (`AVD-T12`) has **one canonical owner: `avd-landing-zone/planes/security/`** (noting the upstream NSG redeploy overwrite window, mitigated by a post-deploy drift check).
3. **Step 3 — Dated `securityWaivers[]` or block:** For unpatchable upstream-only gaps (e.g., an internal resource property hard-coded inside upstream Bicep with no parameter and no overlay override), fail closed at preflight unless a valid, unexpired, waivable `securityWaivers[]` entry is present. **Never fork or edit upstream Bicep locally.**

### 4.3 Concrete Control-to-Surface Invariant Gate, Coverage Summary & Verification State Model

Offline CI runs deterministic Pester/Python assertions over **real `deploy-config/v2` enums** (`cloud: commercial | usgov`; `path: poc | standard | automated`; `isLab: true | false`), using **shared Python/PowerShell/JS conformance fixtures** across `avd-assess`, `avd-landing-zone`, and `avd-ops` (complementing `PSRule.Rules.Azure`). Lockstep consumer compatibility verifies `deploy-config/v2` (`76/80` properties) and `$ref` resolution inside `deploy-checkpoint.schema.json` (`$defs.deployConfig`).

#### Threat-to-Gate Coverage Summary

| Gate Layer | Covered Threat IDs | What Is Verified |
| :--- | :--- | :--- |
| **Offline `deploy-config/v2` & upstream params (`$0` CI)** | `AVD-T04`, `T05`, `T09`, `T14`, `T15`, `T17` (Tier 0 + `prod-only` RSV params), `T18` (digest pins + local stdlib hygiene check) | `storagePublicNetworkAccess: "Disabled"`, `keyVaultEnablePurgeProtection: true` when `isLab: false`, `defaultRouting`/hub FW presets, `auditRetentionDays` floor (`isLab` carve-out explicit), `securityWaivers[]` schema/calendar-date/`issuedUtc`/`<= 180d`/duplicates/non-waivable/`cloud`+sub binding, `C38` `cloudParity` fail-closed blocks |
| **Offline `planes/` overlay payloads (`$0` CI)** | `AVD-T01` (`report-only`), `T02`, `T03`, `T06`, `T07`, `T08`, `T10`, `T12` (`planes/security/`), `T13`, `T16` | `planes/security/` `denySessionHostEastWest = true` (`AVD-T12`), `planes/intune/` pooled RDP redirection, screen capture, WDAC/ASR, and baseline-exclusion payloads, `planes/entra/` CA Report-Only & DART CAP 7 |
| **Live post-deploy verification only** | `AVD-T01`–`T03`, `T11`, `T12` (drift post-redeploy), `T14`, `T15`, `T17` (live RG commingling) | Live read-only `avd-current-state` `C11`/`C34` + Maester + `PSRule.Rules.Azure` + NSG post-deploy drift check |

#### Deployment Verification State Model

Static preflight passing never equals live enforcement. Every deployment tracks an explicit state progression:

`configuration_validated` → `deployment_in_progress` → `deployed_pending_verification` → `verified` | `verification_failed` | `verification_unavailable`

---

## 5. Wave 2 — 0-Token AVD Threat Radar (`avd-assess/tools/threat_radar.py`)

### 5.1 Execution Model, Three-Job CI Split & Non-Evicting State

- **Portable stdlib-only Python 3.11+ CLI** (`avd-assess/tools/threat_radar.py`, zero third-party packages per Guardrail 6) so any adopter can run `python3 tools/threat_radar.py` locally with zero GitHub Actions dependency ([ADR 0032](knowledge/decisions/0032-decouple-adopter-operations-from-github-actions.md)).
- **Triggers & schedule (avoiding POSIX OR pitfall):** Strictly `schedule` and `workflow_dispatch` on the default branch (`main`) only. Because GitHub Actions evaluates cron day-of-month and day-of-week using **POSIX OR** semantics (so `9-15 * 3` fires every Wednesday *or* every day 9–15, ~115x/yr), schedule **weekly Monday UTC (`0 13 * * 1`) plus weekly Wednesday UTC (`0 13 * * 3`)** (at most 104 runs/yr, or fewer if Wednesday runs guard immediately). On Wednesday runs, a deterministic Python guard checks `utc_date == second_tuesday + 1 day` and exits early as a no-op on non-Patch-Tuesday+1d Wednesdays.
- **Canonical three-job CI isolation:**
  1. **`read-state` job (`permissions: { contents: read }`, `timeout-minutes: 5`):** Reads prior radar state JSON from the dedicated orphan `threat-radar-state` branch (never `actions/cache`, whose 7-day unused eviction causes duplicate issue storms on weekly runs) — or via `actions: read` for a prior artifact — validates state JSON schema and `<= 512 KB` size cap from default-branch runs only, and uploads it as a short-lived job artifact. Zero write rights.
  2. **`fetch-and-filter` job (`permissions: {}`, `timeout-minutes: 5`, `concurrency` group):** Exports zero `GITHUB_TOKEN` and zero write scopes. Polls allowlisted public feeds using HTTP `ETag`/`If-None-Match` (unauthenticated for public `api.github.com`; if an optional read-only token is ever configured for rate limits, document the secret-scope trade-off and strip `Authorization` cross-host), filters and sanitizes all fields, emits explicit outcome status (`healthy_no_change` | `healthy_with_change` | `feed_error`), and uploads the validated delta + next-state artifact. Seeds state silently on cold-start without an issue flood.
  3. **`publish-and-checkpoint` job (`permissions: { issues: write, contents: write }` scoped to the orphan `threat-radar-state` branch, `timeout-minutes: 5`):** Contains zero external feed-fetching code. Reads only the validated sanitized artifact:
     - On `healthy_with_change`: updates the single rolling `threat-radar` issue (capping active delta body at **`<= 60,000` chars** with an explicit truncation marker pointing to durable state history — no conflicting rollover issues) and checkpoints state.
     - On `healthy_no_change`: skips state branch push (if using artifacts instead of an orphan branch, renews heartbeat before the 90-day expiry window).
     - On `feed_error` or missed dead-man's-switch run: opens or updates a dedicated **`radar-unhealthy`** issue with the failing feed name and HTTP/parse category (never raw response bodies).
     - **60-day workflow auto-disable keepalive:** Document GitHub Actions' automatic disable of scheduled workflows after 60 days without repository commits (periodic keepalive check or manual re-enable reminder).

### 5.2 Structured Tier-1 Feeds (v1)

| Feed | Endpoint / Source | Deterministic Filter Rule |
| :--- | :--- | :--- |
| **CISA KEV** | `www.cisa.gov` KEV JSON (optional `raw.githubusercontent.com/cisagov/kev-data/develop/` mirror) | `vendorProject == "Microsoft"` AND AVD/W365-relevant product/description/CWE match with **word-boundary matching** for `RDS`/`RDP` (avoiding substring false positives): `Azure Virtual Desktop`, `WVD`, `Remote Desktop`, `\bRDS\b`, `\bRDP\b`, `Windows 365`, `Win365`, `FSLogix`, `Entra`, `Kerberos`, `Hyper-V`, `Intune`, `PowerShell`, `WinRM`, `Azure Monitor Agent`, or multi-session kernel/LPE CWEs (bare `"Windows"` and `"Edge"` excluded; recall fixture tests required for CLFS/Win32k LPEs under `AVD-T09`) |
| **MSRC Security Updates** | `https://api.msrc.microsoft.com/cvrf/v3.0/` (CVRF + CSAF) | Latest monthly release + out-of-band deltas filtered to AVD, Windows App, `\bRDS\b`/`\bRDP\b`, FSLogix, Windows 11/Server multi-session LPE (including CLFS/Win32k), Azure Monitor Agent, Kerberos, Entra, Intune, PowerShell, WinRM |
| **Microsoft Learn Pin Drift** | `api.github.com` / `learn.microsoft.com` `git_commit_id` vs. `avd-assess/references/*.yaml` | Flags changed upstream commit SHA on `avd-security-guide` and linked AVD/W365/FSLogix/DART references *(verify Windows 365 docs GitHub repo path explicitly before Wave 2 rather than assuming `MicrosoftDocs/azure-docs`)* |
| **Upstream Deployer Diffs** | `api.github.com` releases/commit metadata for `Azure/FederalAVD`, `Azure/missionlz`, `maester365/maester` | Matches release notes/changed paths touching NSGs, RDP properties, Private Link, Trusted Launch, RBAC, Key Vault, Intune, or Conditional Access |
| **Microsoft Security / DART RSS** | Official Microsoft Security & AVD TechCommunity RSS | Title + URL metadata only; keyword match on AVD, W365, Entra, service principal persistence, Automation, Bastion, Arc, agentic intrusions |

Wave 2 unit tests MUST verify precision and recall against pinned historical KEV and MSRC fixtures (including CLFS/Win32k LPE recall and `\bRDS\b`/`\bRDP\b` boundary precision) so noisy terms do not return.

### 5.3 Exact `(host, path-prefix)` Allowlist, Redirect Guard & Sanitization

- **Explicit canonical source manifest allowlist pairs (no brace shorthand, never bare hostnames):**
  - `("api.msrc.microsoft.com", "/cvrf/v3.0/")`
  - `("api.msrc.microsoft.com", "/csaf/v3/")` *(only if CSAF endpoint is enabled after path verification)*
  - `("www.cisa.gov", "/sites/default/files/feeds/known_exploited_vulnerabilities.json")`
  - `("raw.githubusercontent.com", "/cisagov/kev-data/develop/known_exploited_vulnerabilities.json")` *(optional mirror)*
  - `("api.github.com", "/repos/Azure/FederalAVD/")`
  - `("api.github.com", "/repos/Azure/missionlz/")`
  - `("api.github.com", "/repos/maester365/maester/")`
  - `("api.github.com", "/repos/MicrosoftDocs/azure-docs/")` *(AVD docs; verify separate Windows 365 docs repo path before Wave 2)*
  - `("learn.microsoft.com", "/en-us/azure/virtual-desktop/")`
  - `("learn.microsoft.com", "/en-us/windows-365/")`
  - `("www.microsoft.com", "/en-us/security/blog/feed/")`
  - Exact verified AVD TechCommunity RSS feed path (pinned in Wave 2 manifest).
- **URL normalization & per-hop HTTPS redirect guard:** Disable default `urllib` auto-redirects; **normalize URL paths before prefix checks** (reject `..`, `%2e%2e`, `//`, fragments/userinfo, IP literals, and non-443 ports); allow at most `3` hops re-validating every hop against HTTPS only and the `(host, path-prefix)` allowlist; strip `Authorization` headers cross-host; enforce `15s` socket timeout and response byte caps (`<= 10 MB` KEV/MSRC JSON — **verify `10 MB` against large Patch Tuesday bundles and surface any overflow as `feed_error`, never silent truncation**; `<= 1 MB` RSS/GitHub API).
- **Full-field untrusted-text sanitization:** HTML-entity-decode before stripping; **truncate before escaping** so escape sequences are never split mid-entity (`title <= 160`, `summary`/`notes <= 240`, `changedPaths <= 120` each, max `10` paths); strip control chars, bare CR, and all hygiene-banned characters aligned 1:1 with `scripts/ops/check_hygiene.py` (`U+00AD`, `U+034F`, `U+061C`, `U+200B–U+200F`, `U+202A–U+202E`, `U+2060–U+2064`, `U+2066–U+2069`, `U+FE00–U+FE0F`, `U+FEFF`, `U+FFFD`, `U+FFF9–U+FFFB`, `U+E0000–U+E007F`, `U+E0100–U+E01EF`, plus line/paragraph separators `U+2028`/`U+2029`); neutralize HTML tags, Markdown reference-link definitions, code fences, headings, link/image syntax, `#123` and `org/repo#1` GitHub autolinks, and `@mentions`.
- **Zero auto-mutation:** Never auto-open PRs, never auto-edit `C38` or schemas, and never feed raw external feed bodies into any write-capable LLM agent. Operator triage flow on the single rolling `threat-radar` issue: *Ignore* → *Update `C38`* → *Harden default (`avd-landing-zone` / upstream PR)* → *Add check (`avd-current-state` / Maester)* → *Update `avd-swarm` playbook*.

---

## 6. Wave 3 — L1 Hold, Read-Only `P4`, `C39` Triage & `S2`-Gated `P1`–`P3`

### 6.1 L1 Containment Hold, IMDS Verification, Read-Only `P4` & Cost Inheritance

Automatic, zero-LLM L1 containment remains **strictly bounded** to [ADR 0047](knowledge/decisions/0047-defensible-avd-architecture-and-preauthorized-l1-containment.md):

- Single session host per run (`max 1 quarantined host`, `minAvailableHosts` floor, per-pool L1 rate limit), dual correlated signals from distinct categories (`Host`, `Network`, `Canary`) matching the same strict canonical ARM VM ID within 15 minutes, and quarantine NSG blocking `Internet` and `VirtualNetwork`.
- **IMDS (`AVD-T11`) NSG blocking — requires lab verification:** Microsoft Learn carries dual guidance stating both that hypervisor-level IMDS (`169.254.169.254`) is unaffected by most NSG rules *and* defining the `AzurePlatformIMDS` service tag where explicit deny rules can interfere with connectivity. Before claiming `AVD-T11` NSG blocking is enforced, verify `AzurePlatformIMDS` vs. literal `169.254.169.254/32` in a Class B lab drill; prepare a guest Windows Firewall rule via Run Command as fallback **while preserving Azure WireServer `168.63.129.16`**.
- **Separate network-isolation timer from drain/forensic-hold timer:** Do not fail open by auto-reconnecting a dual-signal compromised host to `VirtualNetwork` after 15 minutes without verified false-positive clearing criteria or human release. Default target behavior retains the quarantine NSG until human release or verified clearing (keeping `allowNewSession = false`), while preserving **ADR 0047 amendment scope** explicitly if changing ADR 0047's existing 15-minute auto-revert default.
- **Read-only `P4` (L3 DART `4582026` / Entra checklist emission) ships alongside L1:** Pure deterministic emission (zero Azure/Graph writes, zero `S2` write-gate wait) inside `avd-landing-zone/planes/security/scripts/Invoke-AvdHostContainment.ps1` (and `Invoke-AvdGhostTrapSnapShut.ps1`), emitting an injection-escaped operator checklist covering `revokeSignInSessions`, 90-min App/SP deactivation hold, separate human FSLogix snapshot preservation, Storage key/SAS rotation, Billing/Tenant Root/Automation/Bastion/Arc persistence audit, CAP 6/7/8 pointers, and Tier 0 clean-room rebuild.
- **Explicit prohibition:** Never expand zero-LLM L1 to pool-wide or tenant-wide actions (RDP lockdown, registration token rotation, Intune policy push, Entra revocations), because noisy or spoofed attacker triggers could self-DoS an entire host pool.
- **Inherited L1 & Ghost Trap meters ([aof-defensible-architecture-spec.md](aof-defensible-architecture-spec.md) §2.1 & §3):** Autoscale standby-replacement startup is not blocked by `avd-scaling-exclude=true`; quarantined hosts bill during the `<= 7d` `avd-quarantine-hold-expires-utc` hold; Automation Basic gives 500 free job-min/mo (1-min rounding; `MonthlyJobMinutesBudget = 400` is a **target** until a TBD Phase 2 external dedup receiver exists); and **Ghost Trap is classified as a separately funded feature class** (`S10 LRS` `$5.888/mo` or `E10 LRS` `$9.60/mo` + `$0.91/mo` mount + dedicated isolated LA workspace + snapshots + Mode A Entra P1/P2), exceeding `lab`'s `$1.00/mo` ceiling even deallocated. Phase 2 dedup receiver meters and Mode A Entra P1/P2 remain gated behind `go batch`.

### 6.2 `avd-swarm` Integration (`C39` Triage + `S2`-Gated `P1`–`P3`, Zero New Security MCP Tools)

Using the vendored SHA-256-pinned `C38` bundle (`contracts/PINS.json`), extend existing specialists (`readiness`, `hosts-and-cloudpcs`, `intune-policy`, `users-and-access`) and `remediate/` while keeping `avd-swarm`'s existing MCP allowlist (**11 tools today; 12 once ADR 0074 Wave 3 `avd_workload_model` lands — zero additional security MCP tools added**):

1. **Deterministic Read-Only Threat-to-Estate Impact Triage (`C39` `avd-threat-triage/v1`):**
   - Separate contract from published `C24` (`avd-remediation-plan/v1`); **emitted by `avd-swarm`**. Correlates a selected `AVD-Txx` ID, CVE, or KEV ID against redacted `C11`/`C34` estate facts, authorized private waiver status, and canonical 3-state `C26` cloud parity (fail-closed when `plan.cloud` / `graphCloud` is missing or capability is `false`/`"unknown"`).
   - **Raw-capture firewall:** Never passes raw guest event logs, Ghost Trap contents, or unredacted external feed bodies into LLM context (`"don't look directly into the trap"`).
2. **Three Human-Approved L2 `C9` Write Playbooks (`P1`–`P3`)** — gated behind all existing `avd-swarm` `S2` unfreeze prerequisites (Prompt Shields `enforce`, digest-pinned images, egress allowlist proxy, required reviewers on `environment: approve` or Cloud Shell/ITSM approval on GitHub Free, durable state store, immutable audit sink, `dataLossGuard`, and owner-only kill switch):
   - **Secret-handling invariant:** `registrationInfo.token` is **strictly barred** from `C9` rollback snapshots, audit sinks, logs, and MCP/LLM responses (`P2` stores only `expirationTime` + rotation status; `P1` stores only prior `customRdpProperty` scalar string).
   - **Separate runtime identities:** Distinct least-privilege identities per tier/playbook (`L1`, `P1`, `P2`, `P3`).

| Playbook | Reversibility & Status | Target Threats | Least-Privilege Authority (Honest Limits) | Runtime & Rollback Guards |
| :--- | :--- | :--- | :--- | :--- |
| **`P1` — Emergency RDP Lockdown** | Reversible (`S2`-gated) | `AVD-T06`, `AVD-T08` | **Host-pool-RG/resource-scoped** custom ARM role (`hostPools/read`, `hostPools/write`; zero delete/RBAC/KV/Storage rights). **Azure RBAC cannot scope `hostPools/write` to `customRdpProperty` alone** — property restriction is enforced in application code. | Allowlisted patch payload, post-write diff check + auto-revert on unexpected field changes, Activity Log alert on out-of-band writes from that identity, ARM ETag/concurrency check, `maxPoolsPerRun <= 3`, optional `revertAfterHours` TTL, `rollback_failed` incident escalation |
| **`P2` — Reg-Token Rotate & Cohort Drain** | **Composite** (drain reversible; **token rotation irreversible**; `S2`-gated) | `AVD-T04`, `AVD-T05`, `AVD-T09` | Host-pool / session-host-RG custom ARM role (`hostPools/read`, `hostPools/write`, `hostPools/sessionHosts/read`, `hostPools/sessionHosts/write`; zero VM delete/RBAC/KV/Storage rights) | `maxDrainCount = floor(healthyActiveHosts * maxDrainedFraction)` (`maxDrainedFraction <= 0.25`; returns **`insufficient_capacity`** on 1–3 host pools unless explicit 1-host operator override honors `minAvailableHosts`), bounded `maxDrainHours` TTL + auto-shutdown check, explicit `dataLossGuard` for active FSLogix sessions, partial-failure state machine (rotated token never restored), post-rotation read-back invalidation check |
| **`P3` — Intune Hardening / Drift Revert** | **Proposed pending Graph/Intune authorization feasibility proof** | `AVD-T07`, `AVD-T10`, `AVD-T13` *(no `AVD-T18`)* | App-only `DeviceManagementConfiguration.ReadWrite.All` is **tenant-wide and not scoped by Intune RBAC Scope Tags**. Prefer **human-delegated execution** or a verified constrained authorization model before unfreezing. | ADR 0078 Intune assignment-filter verification before write, mandatory Ring-0 soak `>= 24h`, quantitative abort/revert thresholds; captures prior policy assignment snapshot |

- **Offline Eval Gate:** Add synthetic regression cases for `C39` triage accuracy, `C26` fail-closed cloud/Graph blocking, waiver expiration detection, `P1` unexpected-property diff revert, `P2` `floor()` capacity math, `registrationInfo.token` redaction, and prompt-injection escaping in `avd-swarm`'s `scripts/agentops_eval.py` (`avd-swarm-eval-results/v1`, `$0` offline).

---

## 7. Wave 4 — Two-Tier Proof, Feasibility/Teardown, Site Lockfile & Cost/Meter Summary

### 7.1 Spend Gate, Bounded Cost Ceiling, Teardown Outcomes & `lab_verified` Validity

Never collapse `not_assessed`, `unknown`, or `static_verified` into `lab_verified` or a headline pass percentage ([near-zero-security-validation.md](knowledge/getting-started/near-zero-security-validation.md)):

- **`static_verified` (Tier A — `$0` mandatory CI):** Schema validation, rendered preset/overlay invariants, `C11`/`C34` aggregate-only public waiver fixture checks, and `avd-swarm` `agentops_eval.py` regression pass with required `ciRef` + `testRef`.
- **`lab_verified` (Tier B — periodic gated Class B sandbox drill):**
  - **Spend gate & bounded cost ceiling:** Requires `written-cost-estimate/v2`, explicit owner approval **`go batch <id> $<total> <estimate-sha256>`** (where `<estimate-sha256>` covers the full structured estimate), and an explicit bounded ceiling summing every component rather than a single hourly multiplier ([sandbox-batches.md](knowledge/concepts/sandbox-batches.md) §0):
    `approvedMaximum = runtimeCharges + boundedConsumptionCharges + fixedCharges + residualRetentionCharges + replacementCapacityCharges + teardownReserve`
    Pair with pre-armed automated deadline teardown (Layer 3 `aa-avdbm-runs` per [ADR 0066](knowledge/decisions/0066-avd-benchmark-sandbox-runner-and-fleet-kit.md)) plus synchronous CLI teardown fallback, per-batch/monthly dollar caps, and **provisional 3-day Cost Management settlement** (final reconciliation on invoice) recorded against `standing-cost-ledger.json` / `-KeepRunning <until>`.
  - **Pre-queue feasibility gate ([sandbox-batches.md](knowledge/concepts/sandbox-batches.md) §0):** Live regional SKU/vCPU quota check, Retail Prices API grounding (30-day `canApproveGoBatch=false` staleness gate — **enforced on `usgov` pinned snapshot fallback as well** per [ADR 0013](knowledge/decisions/0013-azure-us-government-and-gcc-high-support.md)), `activityLogAlertCeiling < 80/100`, isolated LA workspace `dailyQuotaGb` (**verify exact SKU/region minimum `0.02` vs. `~0.023 GB` before Wave 4**; mark any cap-hit run as **`inconclusive`**, never `"undetected"`), and explicit `Paid-only`/`Metered` detection-stack budgeting whenever running `Stratus Red Team` (Foundational CSPM raises zero threat alerts).
  - **Teardown safeguards & outcome classification ([aof-defensible-architecture-spec.md](aof-defensible-architecture-spec.md) §4 & [near-zero-siem-spec.md](near-zero-siem-spec.md) §3.4):** (1) Step 0 sole-copy/`-DiscardLastCopy` + external backup SHA-256 + egress disclosure; (2) KV/HSM soft-delete purge (`enablePurgeProtection = true` reserves names 7–90d); (3) dependency delete order (VNet before NSGs; clear `avd-quarantine-hold=true` and active Ghost Trap runs first); (4) Entra device/canary-user/CA cleanup; (5) no immutable-retention locks in ephemeral labs; and (6) explicit cancellation of recurring M365/Entra P1/P2 trials (7-day MCA refund window). Classify every torn-down resource as one of: **`deleted` | `soft-deleted` | `retained-by-policy` | `residual-billable` | `unexpected-leftover` | `verification-unavailable`** so purge-protected KV/HSM items are tracked accurately without breaking the teardown falsifier.
  - **Validity criteria:** Minimum sample count **`N >= 5`** (repeatability evidence; coverage unit defined per control/profile), positive + benign negative/control tests (`negativeControlPassed: true`), multi-target pinned provenance (`proofManifestRef` / `federalAvdSha`, `missionLzSha`, `landingZoneSha`, `osImageRef`), and `reverifyAfterDays` (`1..365`) invalidation triggers when OS or upstream pins bump.
  - **Sovereign drill caveat:** `Stratus Red Team` is `Unsupported` in `usgov` — Commercial drills never prove Azure Government, M365 GCC High, or DoD detections.
- **`not_assessed`:** Default state for every `proofByCloud` profile lacking qualifying evidence, surfaced transparently.

### 7.2 Public Visibility (`avd-ops/site/security.html`)

Extend `scripts/site/build-security.mjs` (and its zero-network single-file offline bundle `dist/avd-ops-security-review.html`) to render a **Threat Register Matrix** from pinned `site/data/threat-register.json` + `site/data/threat-register.lock.json` (SHA-256 pinned to `avd-assess`, mirroring `site/data/security-review.lock.json`, verified in `tests/site.test.mjs`). `build-security.mjs` enforces `^https://` with **no userinfo** on every rendered `evidenceLinks[].url`, emits `rel="noopener noreferrer"` on external `href` attributes, and displays explicit **`as-of` / build-provenance metadata** (`c38Version`, `c38Sha256`, `generatedUtc`) on both `site/security.html` and `dist/avd-ops-security-review.html`. Display threat ID, kill-chain layer, 4-profile `cloudParity`, `controls[]`/`assess`/`contain` mapping, and per-cloud `proofByCloud` — with zero fabricated scores and **aggregate-only waiver counts** if estate rollups are ever shown.

### 7.3 Cost & Meter Summary

| Wave | Runtime / Mechanism | CI / Tooling Cost | Deployed-Control / Prerequisite Meter Disclosures |
| :--- | :--- | :--- | :--- |
| **Wave 1A** | `avd-assess` `C38` / `C39` schemas + JSON | `$0.00/mo` | Pure JSON Schema Draft 2020-12 + repo CI validators (documented dev deps) |
| **Wave 1B** | Offline invariant gate + `deploy-config/v2` `securityWaivers` | `$0.00/mo` | **Deployed controls carry separate meters:** `AVD-T01`–`T03` (Entra P1/P2, Workload ID Premium — `Paid-only`), `AVD-T05` (Private Link + Private DNS — `Metered`), `AVD-T07`/`T10`/`T13`/`T16` (Intune — `Paid-only`; AMA/LA + `>50%` DCR drop fees — `Metered`), `AVD-T12` (Hub FW + peering per-GB — `Metered`), `AVD-T17` (immutable RSV locks — `Metered`, `prod-only`) |
| **Wave 2** | `tools/threat_radar.py` (local or 3-job GitHub Actions schedule) | `$0.00/mo` public | Public feeds; private forks are subject to Decision 0026 caps (`2,000 min/mo`, `500 MB` artifacts — **plan assumptions**, verify against current GitHub billing tier) |
| **Wave 3** | `C39` triage + `P4` checklist + `P1`–`P3` playbooks + offline evals | `$0.00/mo` offline | **`S2` prerequisite meters:** Prompt Shields F0 (`<= 150` 1,000-char records/day local pacing budget derived from Microsoft's `5,000` free transactions/month, `5 RPS` F0 grant; **separate `429` quota DoS cliff from `403` auth failure**; explicit owner approval required before any paid S0 transition), Foundry ACR Basic/compute (`~$7/mo` over core), egress proxy, durable state, immutable audit sink, ADR 0043 `$3/day` / `$40/mo` caps; `MonthlyJobMinutesBudget = 400` target pending Phase 2 dedup receiver; Ghost Trap is a **separately funded feature class**; **`P2` billing risk:** autoscale standby-replacement VM startup when drained hosts stay drained on rollback |
| **Wave 4** | Class B sandbox drills (`Atomic`/`Stratus`) | **Metered (ephemeral)** | Blocked without `written-cost-estimate/v2` + `go batch <id> $<total> <estimate-sha256>` + bounded component ceiling + pre-armed teardown + outcome classification + funded detection stack for `Stratus Red Team` |

---

## 8. Phased Rollout, Cross-Repo PR Order & Falsifiers

| Wave | Target Repo(s) | Deliverable | Key Falsifier (Proves Wave Failed / Needs Rework) |
| :--- | :--- | :--- | :--- |
| **Wave 0** | `avd-ops` | This spec + ADR `0079` + `credits.json` update (post 1× internal red-team + 1× cold Copilot+Claude panel & owner approval) | Validation/site test fails or owner rejects a core invariant |
| **Wave 1A** | `avd-assess` | `C38` (`threat-register.schema.json` with `controls[]`, split cloud/Graph resolution, `C38`→`C26` table, multi-target `proofByCloud`), `C39` (`threat-triage.schema.json`), seeded `AVD-T01`–`T18` (all `not_assessed`), `check_contracts.py` uniqueness/path/match/https-no-userinfo checks, SemVer tag | Any entry lacks split `cloudParity`, uses `waivable: false` with `waiver-or-block`, marks `report-only` as `defaultEnabled`, uses `lab_verified` without matching `observationRef`/manifest, or fails Draft 2020-12 |
| **Wave 1B** | `avd-assess`, `avd-ops`, `avd-landing-zone`, `avd-current-state` | Canonical `deploy-config/v2` in `avd-assess` (`76/80` incl. `issuedUtc`) → hash-locked `avd-ops/site/deploy/`, canonical `planes/security/` `denySessionHostEastWest`, shared conformance fixtures, checkpoint resume re-validation, aggregate-only public `C11`/`C34` waiver counts + local `--deploy-config` read | Any preset passes CI with permissive pooled RDP, missing east-west deny, non-waivable bypass, duplicate/expired/over-180d waiver, `@` in `approvedBy`, `isLab` outside sandbox allowlist, public per-control waiver leak, or full waivers stuffed into a 256-char ARM tag |
| **Wave 2** | `avd-assess` | `tools/threat_radar.py`, historical KEV/MSRC precision/recall tests (CLFS/Win32k + `\bRDS\b`/`\bRDP\b`), 3-job CI split (`read-state` → `fetch-and-filter` `permissions: {}` → `publish-and-checkpoint`), `radar-unhealthy` signal, Mon/Wed cron + Python Patch-Tuesday+1d guard, `<= 60,000`-char rolling issue window | Radar leaks `GITHUB_TOKEN`, allows non-allowlisted/unnormalized URL or redirect, triggers POSIX OR runaway runs, truncates MSRC silently instead of `feed_error`, fails hostile feed/autolink sanitization, hits 7d cache eviction, opens duplicates, or auto-edits schemas |
| **Wave 3** | `avd-swarm`, `avd-landing-zone` | Vendored `C38`, `avd-swarm`-emitted `C39` triage, IMDS lab-verify flag + separated L1 clearing rule, read-only `P4` alongside L1, `S2`-gated `P1` (app-enforced property guard), `P2` (composite + `floor()` math), `P3` (pending Graph/Intune auth feasibility proof; no `AVD-T18`), `agentops_eval.py` cases | No increase over tool count at merge (11 today; 12 only after ADR 0074 Wave 3 lands); missing `plan.cloud`/`graphCloud` passes write gate; raw trap log enters LLM prompt; `registrationInfo.token` enters snapshot/log/LLM; `P3` unfreezes with tenant-wide app-only write scope |
| **Wave 4** | `avd-assess`, `avd-ops` | Periodic gated Class B drills (`N >= 5` + negative control, `observations/*.yaml`), bounded component cost ceiling, teardown outcome classification, `site/data/threat-register.json` + lockfile hash test, `site/security.html` + offline bundle with `as-of`/provenance + `rel="noopener noreferrer"` | Any `lab_verified` lacks valid `N >= 5`/control/multi-target SHA observation, Commercial claims Gov proof, cap-hit LA run reports `"undetected"` instead of `"inconclusive"`, `build-security.mjs` allows non-`https://`/userinfo href, or an `unexpected-leftover` / untracked `residual-billable` resource remains |

### 8.1 Cross-Repo Pin & Consumer Lockstep Appendix

Propagate schema and register changes strictly in topological order so no consumer drifts from canonical definitions:

1. **`avd-assess` (source of truth):** Merge `C38`, `C39`, and `deploy-config/v2` (`76/80` with `issuedUtc`) → tag SemVer release → record exact commit SHA and file SHA-256 digests.
2. **`avd-ops` (lockstep vendor):** Bump `site/deploy/deploy-config.schema.json`, `site/deploy/deploy-checkpoint.schema.json` (`$defs.deployConfig`, verifying `$ref` resolution), `site/data/threat-register.json`, and `site/data/threat-register.lock.json` in one PR.
3. **`avd-landing-zone`:** Bump `contracts/PINS.json` to the `avd-assess` tag; enforce `C38` invariants, `securityWaivers[]` preflight + checkpoint-resume checks, and canonical `planes/security/` overlay.
4. **`avd-current-state`:** Bump `contracts/PINS.json`; read local `--deploy-config` waivers, expose `isLab`, and emit `C11`/`C34` only (aggregate counts in `public-redacted`).
5. **`avd-swarm`:** Bump `contracts/PINS.json`; emit `C39` triage against `C11`/`C34` + `C26` conversion, enforce Prompt Shields F0 `429`/`403` split, and keep MCP allowlist unchanged.
