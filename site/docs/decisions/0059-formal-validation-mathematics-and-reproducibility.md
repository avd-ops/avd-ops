---
title: "0059. Adopt formal validation mathematics and offline internal verification as a primary requirement"
summary: ""
topic: "decisions"
status: "accepted"
canonical: https://avd-ops.dev/docs/decisions/0059-formal-validation-mathematics-and-reproducibility.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/decisions/0059-formal-validation-mathematics-and-reproducibility.md
---

# 0059. Adopt formal validation mathematics and offline internal verification as a primary requirement

Standardize validation math around one canonical spec, exact paired inference, and a pure-stdlib offline verifier.

## Context and Problem Statement

An audit of `avd-assess` and `avd-ops` on 2026-12-22 found prose-only thresholds, discarded A/B pairing, drifted constants, and self-declared verdicts that contradicted reported metrics.

With `47` observations (`0` `measured`, `0` `replicated`), `13` gold-standard entries (`0` `gold`), and `1` `C25` pilot record (`bm-20261222-insights-observational-d2asv6.json`) at the 2026-12-22 audit baseline, academic rigor requires anyone to be able to verify claims mathematically offline before the corpus grows. The audit revealed incompatible sample floors (`N >= 5` unpaired in `research-design.md` vs. `N >= 6` paired with Holm in `avd-benchmark-v2-spec.md`), unreachable Holm-Bonferroni thresholds at `N = 6` (`p_min = 2^(1-6) = 0.03125 > 0.025`), Tukey-hinge vs. HF-7 IQR mismatches, `twin.py` constant drift (`100 ms` ideal RTT used as hard fail, hardcoded `30 s` logon fail, `sessionsPerVcpuTested` instead of `maxPassingSessionsPerVcpu`), and hidden contract checks invisible to `diff_bundle.py`. How should `avd-ops` formalize validation mathematics without over-engineering ahead of replicated data?

**2026-12-26 snapshot reconciliation (`avd-assess` `v5.4.0` / `4a4d60d6`):** Reconciled against `standards.lock.json` (`324` references, `1,231` claims, `56` observations [`31` `extends`, `15` `not-yet-tested`, `9` `agrees`, `1` `disagrees`; `25` `design`, `16` `operational`, `15` `none`, `0` `measured`; `40` `none`, `16` `single`, `0` `replicated`], `55` gaps, `205` dimensions, `23` pillars, `42` endpoints, `74` checks, `25` routes, `22` methods, `1,663` total atlas items, `13` gold-standards [`9` `candidate`, `4` `baseline`, `0` `gold`], and `3` `C25` pilot records [`2` observational, `1` synthetic, `0` paired comparisons, `0` replicated]).

## Considered Options

Three options were weighed.

- **Option 1 — Status quo with ad-hoc bug fixes:** Patch individual scripts without a unified math specification, pre-registration reconciliation, or standalone verifier. Leaves spec divergence and self-graded verdicts intact.
- **Option 2 — Full 4-layer framework immediately (`math.json` registry, `math:` citation primitive, PowerShell port, public interactive portal):** High upfront complexity and maintenance cost while the corpus has `0` replicated groups and `0` measured observations.
- **Option 3 — Phased canonical math spec, minimal pure-stdlib verifier, and one coordinated `v2` contract bump:** Fix bugs and drift immediately in Phase 1 (`docs/math-spec.md`, pure-stdlib `tools/verify_math.py`, redacted `sandbox`/`lab` run-summary packaging, dated `research-design.md` amendment), then batch all breaking schema updates (`n`, `quantileMethod`, `batchId`, `lifecycleAttestation`, `telemetryIntegrity`, `insufficient` verdict, nullable `coverage`, `predicates.json`) into one deliberate Phase 2 `v2` release.

## Decision Outcome

Chosen option: "Option 3 — Phased canonical math spec, minimal pure-stdlib verifier, and one coordinated `v2` contract bump".

Why: An external 2-round multi-lab design review panel, a 3-lens Round 1 red-team, and an independent Round 3 external red-team converged on fixing real statistical, pairing, drift, and schema-visibility defects first while deferring heavy registry/portal machinery until real replicated data exists. The full specification lives in [`docs/formal-validation-math-spec.md`](https://github.com/avd-ops/avd-ops/blob/main/docs/formal-validation-math-spec.md).

Key rules adopted:

- **Honest verification guarantee:** Frame offline verification as **internally verifiable** over packaged run summaries (`sandbox`/`lab` `evidence/*.json`, excluding `source: estate`); raw guest/KQL telemetry remains hash-referenced outside the bundle.
- **One authoritative confirmatory design:** Strict 1-to-1 paired runs using exact `fractions.Fraction` sign-flip permutation for constant additive shift (unit-invariant, zero PRNG), paired with its matched inversion confidence set (`N >= 6`). Default confirmatory floor is **`N = 7` pairs** (`m <= 3` Holm with 0 ties; survives 1 zero tie on `m = 1` primary); **`N = 8`** when a 3-endpoint Holm family must survive 1 zero tie; **`N = 6`** strictly for single-primary zero-tie budget trials. Aligning with ACM Artifact Review and Badging v1.1 (2020) without implying an ACM-awarded badge: **`repeatable`** = same team, same experimental setup; **`reproducible`** = different independent team, same experimental setup/artifacts (BYO `ExternalAttach`); **`replicated`** = different independent team, different/independent experimental setup/implementation. Independent-team and independent-setup checks are explicit maintainer PR-attestation gates (never local-salt hashes in `verify_math.py`); machine-verifiable sufficiency checks cover `>= 5` records, `>= 3` `batchId`s, unique `runRecordRef`/`rawArtifactSha256`, and `lifecycleAttestation`.
- **Stage 0 non-breaking `v2` & Sigstore continuity (2026-12-26 alignment):** Keep `avd-benchmark-result/v2` (`avd-assess` `v5.x`) strictly non-breaking in Stage 0 (deferring enum expansion to Stage 2.5 `/v3` / `v6.0.0`) and preserve `avd-ops/avd-assess` Sigstore OIDC continuity under Decisions [0008](0008-code-signing.md) and [0056](0056-ci-policy-reforms-and-staged-repo-consolidation.md).
- **No hidden contract narrowing:** Newly required fields (`n`, `quantileMethod`, `batchId`), enum additions (`insufficient`), and type changes (`coverage` nullable) land together in JSON Schema as a single SemVer MAJOR (`v2`) release under `avd-assess/docs/distribution-spec.md` §6, never hidden inside Python validators.
- **Privacy honesty:** Drop formal `k >= 3` / `l >= 2` privacy-guarantee claims at `N = 5` estates; keep `source: estate` records offline-quarantined by policy with banded sizes only.
- **Cut / deferred:** Cut small-`N` bootstrap CIs, exact-Gamma Hedges' `g`, Glass's `Delta`, Cliff's `delta` gate, and Gwet's AC2 gate; defer `math.json` / `math:` primitive, PowerShell parity port, TOST, and interactive portal until replicated data warrants them.

### Consequences

- Good, because mathematical rules, rounding tolerances, censoring (`exact-hf7` integer short-circuit), and predicate pinning are unambiguous and independently verifiable offline with Python stdlib only.
- Good, because batching breaking contract changes into one `v2` release avoids repeated downstream `PINS.json` churn while only one pilot record exists.
- Bad, because raising default confirmatory paired runs from `N = 5` to `N = 7` (or `N = 8` for tie-resilient 3-endpoint Holm) increases marginal sandbox compute spend (exact pricing remains gated by `go batch <id> $<total>`).
- Bad, because `N > 12` exact sign-flip enumeration fails closed until a deterministic SHA-256-seeded Monte Carlo fallback is specified in a future release.

## More Information

Links to the companion specification, pre-registered design, and related decisions.

- Specification: [docs/formal-validation-math-spec.md](https://github.com/avd-ops/avd-ops/blob/main/docs/formal-validation-math-spec.md)
- Research collection & blog series: [Decision 0088](0088-math-research-collection-and-blog-series.md) (`M01` in [`math/001-small-n-exact-validation/paper.md`](https://github.com/avd-ops/avd-ops/blob/main/math/001-small-n-exact-validation/paper.md))
- Pre-registered protocol (amended 2026-12-22): [docs/thesis/research-design.md](https://github.com/avd-ops/avd-ops/blob/main/docs/thesis/research-design.md)
- Related repo: [avd-assess](../repos/avd-assess.md)
- Supersedes statistical defaults in [Decision 0041](0041-platform-agnostic-dual-ended-benchmark.md) where conflicted (paired `N >= 6` Holm attainability, constant-shift sign-flip estimand, exact integer censoring).
- Preserves CI/release boundaries in [Decision 0056](0056-ci-policy-reforms-and-staged-repo-consolidation.md) and research scope in [Decision 0058](0058-dual-track-avd-design-and-research-framework.md).
