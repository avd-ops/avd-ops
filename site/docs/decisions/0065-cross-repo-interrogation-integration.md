---
title: "0065. Formalize cross-repo interrogation contracts, waiver semantics, and single wave-plan ownership"
summary: ""
topic: "decisions"
status: "accepted"
canonical: https://avd-ops.dev/docs/decisions/0065-cross-repo-interrogation-integration.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/decisions/0065-cross-repo-interrogation-integration.md
---

# 0065. Formalize cross-repo interrogation contracts, waiver semantics, and single wave-plan ownership

Amend ADRs 0056, 0061, and 0062 with split fingerprints, fail-closed waivers, separated provenance, C19 v2 parity, single wave-plan ownership, and Python-to-JS workbench conformance.

## Context and Problem Statement

Wiring the [Decision 0062](0062-deterministic-design-interrogation-engine.md) interrogation engine across repositories exposed seven schema, privacy, and ownership mismatches.

An adversarial two-round design review (2026-12-24) and direct code inspection across `avd-ops` (`migration-factory/`, `brain/`), `avd-assess`, `avd-current-state`, and folded `avd-second-brain` identified seven cross-repo defects:

1. One overloaded `trackFingerprint` name conflated ruleset identity (`ruleSetSha256`), interrogation design intent (`designFingerprint`), and PowerShell assessment scope (`assessmentScopeDigest`), while `AvdAssess.psm1` used `ConvertTo-Json -Compress` instead of RFC 8785 JCS.
2. Redacted `C19 avd-intake/v2` waivers made `approvedOn` and `approverRole` optional without enforcing fail-closed expiry checks in `AvdAssess.psm1` or deterministic evaluation in `avdmf/core/join.py`.
3. Three distinct pseudonym spaces (`8`-hex `C11`/`C19 v1`, `4..12` alnum `bundle`/`C19 v2`, and `16`-hex HMAC `C36`) lacked explicit boundary rules, while `AvdInterrogation.psm1` and `interrogate-core.mjs` silently dropped non-`8`-hex `cohortId` decisions.
4. `avd-interrogation-bundle/v1` mixed origin, confirmation, and epistemic state in one `provenance` string, risking confusion between declared `C19` answers and observed `C11` facts downstream in `C36 estate_rag`.
5. Integer `suppressedSmallCohortCount`, missing `visibleIds` filtering in JS, and `v1` downgrade paths weakened `<10` cohort suppression, while consumers (`avd-current-state`, `migration-factory`) lacked an explicit `v1 -> v2` re-pin sequence.
6. Second-brain capture boundaries between enriched `C21`, raw bundles, session files containing `evidenceSaltHex`, and human decision registers were unspecified, and `avd-second-brain` had already folded into `avd-ops/brain/` per [Decision 0056](0056-ci-policy-reforms-and-staged-repo-consolidation.md).
7. `thirdPartySubstitutes` vs. `controlSubstitutes` risked `EAR_E5` double-counting, two independent `avd-wave-plan/v1` compilers existed (`compile_wave_plan.py` vs. `avdmf/core/waves.py`), and the Mode B browser workbench (`site/interrogate/interrogate-ui.mjs`) passed `localConstraints = []` and hardcoded `costGuardOutcome: 'unknown'`.

How should `avd-ops` lock these cross-repo contracts without breaking pinned `v1` consumers, inflating `C36` provenance, or duplicating solver and wave-planning authority?

## Considered Options

Three integration options were weighed.

- **Option 1 — Point-patch consumers on `C19 v1` and accept bundle ingress in collectors:** Keep `avd-current-state` and `migration-factory` on `v1`, add `-InterrogationBundlePath` to `avd_current_state_facts.ps1`, and unify pseudonym regexes. Leaks `<10` bands via `v1`, duplicates validation paths in a read-only collector, and creates re-identification links across boundaries.
- **Option 2 — Strip Mode B solving from the browser and freeze `C36` integration:** Demote `site/interrogate/` to a passive viewer and block all interrogation metadata from `estate_rag`. Avoids JS drift, but abandons interactive browser interrogation and leaves `C21` findings without design fingerprint or `inputProvenance` traceability.
- **Option 3 — Harden cross-repo contracts, pin `C19 v2` parity on `-IntakePath`, unify wave-plan ownership in `migration-factory`, and enforce Python-to-JS conformance:** Split fingerprints with shared RFC 8785 JCS vectors, fail closed on waivers, separate `source` and `confirmed`, enforce `<10` suppression and `v1 -> v2` re-pin order, capture only enriched `C21` in `avd-ops/brain/estate_rag`, keep `avd_current_state_facts.ps1` on `-IntakePath`, designate `avdmf/core/waves.py` as single owner of `avd-wave-plan/v1`, and gate Mode B JS solving against shared golden transcripts.

## Decision Outcome

Chosen option: "Option 3 — Harden cross-repo contracts, pin `C19 v2` parity on `-IntakePath`, unify wave-plan ownership in `migration-factory`, and enforce Python-to-JS conformance".

Why: Preserving one clean `-IntakePath` seam in `avd-current-state`, one authoritative `avd-wave-plan/v1` compiler in `avd-ops/migration-factory`, and one enriched `C21` ingress in `avd-ops/brain/estate_rag` eliminates dual control planes while fixing all seven panel findings. The full contract specification lives in [docs/deterministic-design-interrogation-spec.md §9](https://github.com/avd-ops/avd-ops/blob/main/docs/deterministic-design-interrogation-spec.md#9-cross-repo-integration-contracts-r1r4-proposed-adr-0065).

### 1. Fingerprint split, fail-closed waivers, and pseudonym boundaries

- **Three distinct hashes (`^sha256:[0-9a-f]{64}$`):** Separate `ruleSetSha256` (raw `interrogation-pack.json` bytes), `designFingerprint` (JCS over visible exported projection `{"activeWaivers", "resolvedScopeVectors"}` excluding suppressed `<10` cohorts and hidden-scope waivers, never relabeled from `v1` `trackFingerprint`), and `assessmentScopeDigest` (PowerShell RFC 8785 JCS `ConvertTo-AvdJcsJson` over `{scopes, waivers}` in `C21`), verified byte-for-byte against shared `interrogation-jcs-vectors.json` across Python (`scripts/interrogation/interrogate.py` `jcs_dumps`, rejecting `NaN`/`Infinity`, integers or integral floats outside IEEE-754 `MAX_SAFE_INT`, and lone UTF-16 surrogates), Node.js, and PowerShell. Keep `avd-interrogation-bundle/v1` intact and introduce additive `avd-interrogation-bundle/v2`.
- **Fail-closed waivers without unsigned `expired: bool`:** Waivers in `C19 v2`, `AvdAssess.psm1`, `interrogate.py`, `interrogate-core.mjs`, and `avdmf/core/join.py` remain inactive/informational unless valid `approvedOn`, authorized `approverRole`, `expiryDays`, and `evidenceHash` are all present and `approvedOn <= evaluationDate <= approvedOn + expiryDays` (failing closed on future approvals or date/integer overflows). `migration-factory` threads one explicit `evaluation_date` (defaulting deterministically to `intake["answeredOn"]`) across `join`, `analyze`, `design`, `waves`, and `verify`, re-joining whenever cached `estate-model.json` differs.
- **Boundary-scoped pseudonyms and `C11` vs. greenfield `v2` reconciliation:** Keep `8`-hex (`C11`/`C19 v1`/`C21`), `4..12` alnum (`bundle`/`C19 v2`), and `16`-hex HMAC (`C36` `security.py`) isolated with zero cross-boundary mapping tables. Map `est.*` -> `estate`, `sub.*` -> `stampId`, and `hp.*` -> `cohortId` when emitting `scopeDeclarations[]`; use `C11`'s `8`-hex IDs when preloading a `C11` snapshot into Mode A/B interrogation so `C19 v2` joins cleanly to `C11`, while unmatched greenfield `[0-9a-z]{4,12}` `scopeId` entries in `AvdAssess.psm1` emit explicit warnings and fail closed without entering `C21`. Reject lossy non-`8`-hex `v1` conversions loudly without `-AllowLossyV1`.

### 2. Provenance separation, `<10` suppression, and `avd-ops/brain/` capture

- **Separate `source` and `confirmed`:** `avd-interrogation-bundle/v2` replaces flat `provenance` with `source` (`observed-c11 | human | prior | gac-deduced | llm-proposed`) and `confirmed` (`boolean`), enforcing `confirmed: true` on `observed-c11`, `gac-deduced`, and any exported `llm-proposed` entry while keeping `unknown`/`undecided` strictly in `blockers[]`.
- **`<10` differencing protection & four-step `v1 -> v2` re-pin order:** Replace integer `suppressedSmallCohortCount` with boolean `hasSuppressedSmallCohorts`, filter `decisions`/`conflicts`/`blockers` to `visibleIds`, apply single-remaining-cell complementary suppression, refuse `v2 -> v1` downgrades whenever `<10` cohorts are suppressed or non-`8`-hex IDs exist, and roll out re-pins in strict order: `avd-assess` -> `avd-current-state` -> `avd-ops/migration-factory` -> `avd-ops/brain`.
- **Enriched `C21`-only `estate_rag` capture (`avd-ops/brain/`):** `C36` ingests interrogation fingerprints, `reason`, `interrogation_status`, `cost_guard_outcome`, and per-finding `inputProvenance` (`observed | declared-confirmed | declared-prior | mixed`, failing closed on empty/ambiguous `facts`) exclusively through `C15_FIELD_ALLOWLIST['C21']`, enforced by `CHECK (provenance = 'observed')` on `facts_c11`, `scope_kind` + `finding_subjects_c21` multi-subject isolation (preventing `hostPoolId = NULL` count inflation), `dbSchemaVersion >= 2` read gates, and `UNVERIFIED_C11_INPUT` / `RAW_INTERROGATION_ARTIFACT` ingestion guards. Raw `interrogation-bundle.json`, `avd-interrogation-session/v1` (cryptographic salt), `intake.json`, and raw `decision-register.md` are strictly excluded from `estate_rag`; human vault decision registers are filed as `decisions/ADR-NNNN-interrogation.md` (with `provenance: declared` front matter from `_templates/decision-register.md`).

### 3. `-IntakePath` parity, `avd-wave-plan/v1` ownership, and Mode B conformance

- **Single `-IntakePath` seam & substitute deduplication:** Field-by-field parity confirms `C19 avd-intake/v2` carries every input `C21` needs (`interrogate.py --out-intake` emits `avd-intake/v2`, feeding both reconciled `deploy-config/v1` compilers: `compile_deploy_config.py` and `ConvertFrom-AvdIntakeToDeployConfig.ps1`); `avd_current_state_facts.ps1` does not add `-InterrogationBundlePath`. Map `thirdPartySubstitutes` (`siem`, `edr`, `dlp`, `identity-governance`, `alert-paging`) explicitly to `controlSubstitutes` with `est-*`/all-`sub-*` scope precedence and `HashSet[string]` control-ID deduplication to eliminate `EAR_E5` double-counting, pin `interrogation-pack.json` SHA-256 in `contracts/PINS.json`, and exclude `tools/interrogate_llm_prefill.py` from all cross-repo contracts.
- **Single `avd-wave-plan/v1` owner:** Designate `avd-ops/migration-factory` (`avdmf/core/waves.py` and `avdmf/core/analyze.py`) as solely authoritative for `avd-wave-plan/v1`, multi-pool Gate 1–3 classification, estate-wide `wave-00` scoping, and Path 1–5 profile-path selection (moving `avd-wave-plan/v1` and `avd-intake/v2` into `PINNED_SCHEMAS` in `core/contracts.py`). Scope `avd-assess/tools/compile_wave_plan.py` strictly as a non-authoritative `wave00_size` and single-pool no-waiver fixture oracle (`check_mode_b.py`), noting it differs from authoritative `waves.py`/`analyze.py` on multi-pool `hybrid-rds-vdi` conditions (`path-1` vs. `path-3`, per-pool vs. estate-wide `wave-00`, and `ad-ds` `Remediate First` vs. `Ready (EntraOnly)`).
- **Mode B workbench & Python-to-JS conformance:** Fix `avd-current-state/site/interrogate/` (`interrogate-core.mjs`, `interrogate-ui.mjs`, `index.html`) to compile `localConstraints`, execute live GAC/SAT/FastDiag/`evaluateCostGuard`, and export `C19 avd-intake/v2`, enforced in CI by shared golden conformance transcripts (`interrogation-conformance-transcripts.json`).

### Consequences

- Good, because `ruleSetSha256`, `designFingerprint`, and `assessmentScopeDigest` become unambiguous and byte-verified across Python, Node.js, and Windows PowerShell 5.1/7+.
- Good, because `C36 estate_rag` enforces observed-vs-declared separation at the SQLite schema and MCP view layers without ever exposing session salts or raw bundles.
- Good, because `migration-factory` owns `avd-wave-plan/v1` cleanly and Mode B browser interrogation cannot silently drift from the Python CLI.
- Bad, because rolling `avd-interrogation-bundle/v2` and `avd-intake/v2` requires executing the four-step consumer re-pin order across three repositories without merging pre-release PRs out of order.
- Bad, because empirical `T6` / `C25` calibration remains deferred (`standing: prior` stays in `class: tension`).

## More Information

Links to the integration specification and related decisions.

- Integration specification: [docs/deterministic-design-interrogation-spec.md §9](https://github.com/avd-ops/avd-ops/blob/main/docs/deterministic-design-interrogation-spec.md#9-cross-repo-integration-contracts-r1r4-proposed-adr-0065).
- Extended decisions: [0056](0056-ci-policy-reforms-and-staged-repo-consolidation.md), [0061](0061-scoped-design-analysis-methodology-and-constraint-engine.md), and [0062](0062-deterministic-design-interrogation-engine.md).
- Related decision: [0063](0063-open-source-near-zero-avd-migration-factory.md).
