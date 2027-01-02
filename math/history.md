# `math/` History & Release Log

Append-only log of publications, verifier upgrades, Lean 4 formalizations, and mathematical corrections inside `math/`.

## 2027-01-01 — Initial collection launch & `M01` (`verified-numeric`)

- Created top-level `math/` collection with scoped licensing (`CC BY-SA 4.0` prose/derivations/tables/figures; `MIT` for `catalog.yaml`, `schema/`, `verify.py`, `lean/`, code snippets, and shell commands), Draft 2020-12 catalog schema (`math/schema/catalog.schema.json`), generator/validator (`scripts/math/build_math.py`), and generated `math/CONTENTS.md`.
- Adopted [Decision 0089](../docs/knowledge/decisions/0089-math-research-collection-and-blog-series.md) establishing the collection, verification tiers, and **The Math of AVD Operations** blog series (build-time KaTeX-to-HTML5 MathML, zero runtime JS).
- Published **`M01`** ([`001-small-n-exact-validation/paper.md`](001-small-n-exact-validation/paper.md)) at tier `verified-numeric`, backed by pure-stdlib [`verify.py`](001-small-n-exact-validation/verify.py) and an optional Lean 4 formalization slot ([`lean/README.md`](001-small-n-exact-validation/lean/README.md)).
- Registered planned foundational notes (`M02`–`M04`) and open problems (`O01`–`O02`) in [`catalog.yaml`](catalog.yaml).
- Published inaugural blog post [`docs/blog/2027-01-01-math-of-avd-operations-small-n-validation.md`](../docs/blog/2027-01-01-math-of-avd-operations-small-n-validation.md).

## 2027-01-01 — `M02` published (`verified-numeric`)

- Published **`M02`** ([`002-deterministic-design-interrogation-csp/paper.md`](002-deterministic-design-interrogation-csp/paper.md)) at tier `verified-numeric`, backed by pure-stdlib [`verify.py`](002-deterministic-design-interrogation-csp/verify.py) and reserved Lean 4 formalization slot ([`lean/README.md`](002-deterministic-design-interrogation-csp/lean/README.md)).
- Formalizes Kleene $K_3$ monotonicity, acyclic guard stratification, GAC fixed-point confluence, uncapped $K_3 \subsetneq \text{GAC} \subsetneq \text{Sat}$ separation and $K_3 \parallel \text{GAC}_{a \le 4, M \le 256}$ incomparability witnesses, `QuickXPlain`/`FastDiag` duality and joint-vs-single-variable repair counterexample, lexicographic termination bounds, exact 1D Provisioned v1 fixed-floor cost subadditivity, governance contract boundaries, and frozen-vs-live `T6` calibration reconciliation.
- Published companion blog post [`docs/blog/2027-01-01-math-of-avd-operations-design-interrogation-csp.md`](../docs/blog/2027-01-01-math-of-avd-operations-design-interrogation-csp.md) (Part 2).

## 2027-01-02 — `M03` published (`verified-numeric`)

- Published **`M03`** ([`003-ux-bounded-finops-crossover-geometry/paper.md`](003-ux-bounded-finops-crossover-geometry/paper.md)) at tier `verified-numeric`, backed by pure-stdlib [`verify.py`](003-ux-bounded-finops-crossover-geometry/verify.py) and reserved Lean 4 formalization slot ([`lean/README.md`](003-ux-bounded-finops-crossover-geometry/lean/README.md)).
- Formalizes UX-bounded sizing headroom (`u_target = 0.80 < 0.85` projected-ratio margin), AHUB break-even invariance on covered usage (`0 <= A <= 730H`) and partial min-active floor dominance, 24-hour autoscale sandwich bounds and non-cascading ramp-up lead hours (`1654.0h` actual defaults vs. `1210.0h` zero-floor + ramp), exact rational Ephemeral OS disk crossovers (`9855/53` and `19710/127` hrs/mo), Provisioned v2 `5x` guardrail integer minimality and ceiled ray kinks (`G = 1000, 1653, 2202, 2502, 4096`), `FOR`-amortized AVD vs. Windows 365 crossovers (AHUB + non-AHUB, `N* = 41 / 54` Enterprise, Flex Dedicated `109` at `220h` and `202 first / 214..225 reversal / 226 permanent` at `730h`), 4D UX-gated Pareto dominance and alphabetical tie-break fragility, exact `ROUND_HALF_UP` vs. `ROUND_HALF_EVEN` vs. IEEE-754 float witnesses, and concrete implementation-vs-spec deltas.
- Published companion blog post [`docs/blog/2027-01-02-math-of-avd-operations-ux-bounded-finops-crossover.md`](../docs/blog/2027-01-02-math-of-avd-operations-ux-bounded-finops-crossover.md) (Part 3).
