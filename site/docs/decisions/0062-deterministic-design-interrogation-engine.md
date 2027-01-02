---
title: "0062. Adopt a zero-LLM deterministic design interrogation engine for assessment intake and migration waves"
summary: ""
topic: "decisions"
status: "accepted"
canonical: https://avd-ops.dev/docs/decisions/0062-deterministic-design-interrogation-engine.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/decisions/0062-deterministic-design-interrogation-engine.md
---

# 0062. Adopt a zero-LLM deterministic design interrogation engine for assessment intake and migration waves

Extend [Decision 0061](0061-scoped-design-analysis-methodology-and-constraint-engine.md) with a zero-LLM interrogation engine and additive `avd-assess` schemas for intake and migration waves.

## Context and Problem Statement

[Decision 0061](0061-scoped-design-analysis-methodology-and-constraint-engine.md) defined three scopes and a flat `constraints.yaml` table, leaving interactive intake and conflict handling unspecified.

Static flat questionnaires force operators to translate business needs into AVD jargon, omit adversarial conflict detection, and invite completion bias. Conversely, unconstrained LLM interviews introduce non-reproducibility, silent coercion of `unknown` facts into implicit defaults, citation drift, and incompatibility with sovereign or offline environments. How should `avd-ops` implement interactive requirement elicitation for both `avd-assess` Stage 3 and future Migration Factory (`C28 -> C29 <- C30`) wave planning?

## Considered Options

Three options were weighed.

- **Option 1 — Static flat questionnaire:** Keep flat checklists mapped to `C19`. Simple to host, but fails to prune irrelevant branches, fails to detect multi-variable contradictions interactively, and forces jargon misclassification onto stakeholders.
- **Option 2 — Unconstrained LLM interview:** Prompt a frontier LLM to "grill" the operator and emit `C19` JSON. Fluent over free text, but non-reproducible, prone to silent default coercion and citation drift, and unusable in offline, air-gapped, or sovereign-cloud sessions.
- **Option 3 — Zero-LLM deterministic interrogation engine + optional subordinated redacted pre-filler:** Run a declarative Dynamic CSP solver (`interrogation-questions.yaml` + `interrogation-aggregates.yaml` compiled alongside `constraints.yaml` v1 into an external-hash-pinned `interrogation-pack.json`) with tri-state existential satisfiability, Strong Kleene `K3` blocker accounting, `QuickXPlain`/`FastDiag`, persona bifurcation (`sigma`), and RFC 8785 JCS parity across Python stdlib and static browser ES modules. Keep any LLM strictly out-of-core as an untrusted, scrubbed, human-confirmed front-end translator.

## Decision Outcome

Chosen option: **"Option 3 — Zero-LLM deterministic interrogation engine + optional subordinated redacted pre-filler"**.

Why: It reuses [Decision 0061](0061-scoped-design-analysis-methodology-and-constraint-engine.md)'s flat `constraints.yaml` rule table without breaking existing `avd-assess-constraints/v1` or `avd-intake/v1` consumers, runs offline with zero API spend or credentials, and guarantees every conflict, repair proposal, deduction, and exit state traces deterministically to pinned citations. The full specification lives in [docs/deterministic-design-interrogation-spec.md](https://github.com/avd-ops/avd-ops/blob/main/docs/deterministic-design-interrogation-spec.md).

Key rules adopted:

- **Additive Phase 2 packaging (`arity <= 3` preserved):** Keep local CSP rules in `constraints.yaml` (`avd-assess-constraints/v1`, `arity <= 3`) unchanged; add `interrogation-questions.yaml`, `interrogation-aggregates.yaml` (`constraintKind: global-aggregate`), normative JSON Schemas (`interrogation-questions`, `interrogation-pack`, `interrogation-bundle`), and pure-stdlib `tools/interrogate.py` in `avd-assess`.
- **Tri-state SAT oracle & Strong Kleene `K3`:** `exists_completion` returns `SAT | UNSAT | UNKNOWN` (bounded by per-call and global timeouts); meta-state variables (`unknown`/`undecided`) remain unconstrained over standard domains in `Sat()`, only `UNSAT` invokes `QuickXPlain` (MUS) / priority `FastDiag` (MCS, relaxing `C_prior` before `C_confirmed`), and `UNKNOWN` exits immediately to `incomplete`. Repairs never coerce variables to `unknown`/`undecided`.
- **Observed immutability & cohort splitting:** In Mode A, `observed` (`C11`) facts are pinned immutably in `B_bg`, separate from `declared` (`C19`) intents. Break probes split heterogeneous subsets via `sigma` with joint cross-cohort aggregate checks and a three-valued cost guard (`positive | non-positive | unknown`) where missing/stale rates trigger `conditional` `tension` rather than silently suppressing warnings.
- **Exact packing & pilot amendments:** Amend `avd-assess/gaps/scale-and-sharding.md` from `1.20x` to exact `1.25x` (`1 / 0.80`) for the 80% storage packing ceiling, and adopt the contradiction-free pilot sizing formula `wave00Size = min(N, min(250, max(5, ceil(0.03 * N))))`.
- **RFC 8785 (JCS) parity & browser hardening:** Compile a single `interrogation-pack.json` with external build-pinned SHA-256 verified via WebCrypto before `JSON.parse()`, SRI on browser ES modules, strict CSP, `textContent`-only DOM rendering, volatile storage, and RFC 8785 JCS canonicalization (no Unicode pre-normalization; safe-integer bounds `|n| <= 2^53 - 1`).
- **Disclosure-risk reduction:** Exported bundles suppress `<10`-user cohorts across all paths, strip exact headcounts/salts/quotes/IDs, enforce `additionalProperties: false` + runtime redaction, and avoid claiming a mathematical zero-PII guarantee.
- **13-gate CI verification:** Cover pack freshness, base satisfiability, persona reachability, directed guard acyclicity, claim bijection, no `standing: prior` in `B_bg`, tri-state `UNKNOWN` propagation, multi-pass GAC fixed point, priority `FastDiag`, joint cross-cohort/HDD storage limits, RFC 8785 JCS parity, runtime redaction, `observed-c11` immutability, `wave-00` boundaries, LLM isolation, and browser security checks.

### Consequences

- Good, because `avd-assess` Stage 3 intake and future Migration Factory wave compilation share one deterministic, zero-LLM, offline-verifiable core.
- Good, because keeping `interrogation-questions.yaml` and `interrogation-aggregates.yaml` additive avoids breaking existing `constraints.yaml` v1 and `intake.schema.json` v1 consumers.
- Good, because missing or stale retail rates and solver timeouts fail closed (`unknown` tension / `incomplete` exit) instead of silently emitting bogus alignments or zero-dollar estimates.
- Bad, because adding a pack compiler, stdlib solver, and 13-gate CI suite expands `avd-assess`'s test surface (mitigated by keeping everything pure Python 3 stdlib plus optional Node.js parity check).
- Bad, because unmodeled legacy application quirks ("unknown unknowns") remain outside any finite rule base and require human review of emitted Discovery Blockers.

## More Information

Links to the companion specification and related decisions.

- Specification: [docs/deterministic-design-interrogation-spec.md](https://github.com/avd-ops/avd-ops/blob/main/docs/deterministic-design-interrogation-spec.md).
- Formal math note (`M02`): [math/002-deterministic-design-interrogation-csp/paper.md](https://github.com/avd-ops/avd-ops/blob/main/math/002-deterministic-design-interrogation-csp/paper.md).
- Extended decision: [0061](0061-scoped-design-analysis-methodology-and-constraint-engine.md).
- Validation math & reproducibility: [0059](0059-formal-validation-mathematics-and-reproducibility.md).
- Related decision: [0058](0058-dual-track-avd-design-and-research-framework.md).
