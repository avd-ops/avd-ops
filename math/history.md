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

## 2027-01-02 — `M05` published (`verified-numeric`)

- Published **`M05`** ([`005-remote-display-protocol-physics-and-ux-math/paper.md`](005-remote-display-protocol-physics-and-ux-math/paper.md)) at tier `verified-numeric`, backed by pure-stdlib [`verify.py`](005-remote-display-protocol-physics-and-ux-math/verify.py) and reserved Lean 4 formalization slot ([`lean/README.md`](005-remote-display-protocol-physics-and-ux-math/lean/README.md)).
- Formalizes SMF-28-class silica-fiber RTT floors (nominal $n_g = 1.4677$ near 1310 nm), capture quantization and L3 payload serialization, BDP and Mathis TCP Reno-style ceilings (incl. delayed-ACK Table 1 constants and tunnel MSS drop), Gilbert–Elliott burst-loss correlation paradox, non-monotonic `RS(12, 10)` integer burst-length failure peak (`89.11x` worse than i.i.d. at $L_B = 4$), RGB24 bitrates and `4:4:4`/`4:2:2`/`4:2:0` chroma ratios, unpaced I-frame drain times, delayed-integrator phase margins, rational cadence judder variance, unshifted exponential jitter-buffer Pareto inversion, and `WVDConnectionGraphicsDataPreview` selection bias (incl. rate-cap mass $p_U$).
- Published companion blog posts [`docs/blog/2027-01-02-math-of-avd-operations-remote-protocol-physics-and-ux.md`](../docs/blog/2027-01-02-math-of-avd-operations-remote-protocol-physics-and-ux.md) (Part 3) and [`docs/blog/2027-01-02-remote-display-protocols-landscape.md`](../docs/blog/2027-01-02-remote-display-protocols-landscape.md).
