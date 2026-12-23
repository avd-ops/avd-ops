# Research thesis program index (`docs/thesis/`)

> Personal project, not for production, as is, not affiliated with the author's employer or Microsoft.
> Every thesis states claims the project intends to test; a
> listed hypothesis is not a proven result unless its empirical record says so.

`docs/thesis/` holds multiple independently pre-registered research programs so new theses can be
defined, registered, and validated without modifying earlier locked pre-registrations. Each
manuscript stays off the published `avd-ops.dev` site (enforced by `tests/site.test.mjs`), and
[theses.yaml](theses.yaml) is the machine-readable registry validated offline by
`scripts/kb/test_theses.py`.

## Registered programs

| Program | ID | Title | Domain | Status | Locked date | Manuscript | Protocol / ADR |
|---|---|---|---|---|---|---|---|
| Program 01 | `T1` | Foundation: deploy and assess on one scale | `platform-engineering` | `pre-registered` | `2026-12-10` | [thesis.md](thesis.md) | [research-design.md](research-design.md) |
| Program 01 | `T2` | Map: one traceable map of the upstream AVD world | `platform-engineering` | `pre-registered` | `2026-12-10` | [thesis.md](thesis.md) | [research-design.md](research-design.md) |
| Program 01 | `T3` | Intelligence: self-healing and self-improving with human oversight | `platform-engineering` | `pre-registered` | `2026-12-10` | [thesis.md](thesis.md) | [T3-protocol.md](T3-protocol.md), [research-design.md](research-design.md) |
| Program 02 | `T4` | Composable design philosophies for Azure Virtual Desktop: an extensible profile schema over one shared non-negotiable floor (v2) | `design-methodology` | `pre-registered` | `2026-12-22` | [T4-dual-track-avd-design.md](T4-dual-track-avd-design.md) | [T4-calibration-sweep.md](T4-calibration-sweep.md), [ADR 0058](../knowledge/decisions/0058-dual-track-avd-design-and-research-framework.md) |
| Program 03 | `T5` | De-paywalling AVD migration delivery: a near-zero, deterministic, composable factory | `platform-engineering` | `pre-registered` | `2026-12-23` | [T5-near-zero-avd-migration-factory.md](T5-near-zero-avd-migration-factory.md) | [T5-simulation-results.md](T5-simulation-results.md), [ADR 0063](../knowledge/decisions/0063-open-source-near-zero-avd-migration-factory.md) |
| Program 04 | `T6` | Deterministic design interrogation for Azure Virtual Desktop: zero-LLM constraint satisfaction for architecture alignment and migration intake | `design-methodology` | `pre-registered` | `2026-12-23` | [T6-deterministic-avd-design-interrogation.md](T6-deterministic-avd-design-interrogation.md) | [T6-calibration-sweep.md](T6-calibration-sweep.md), [ADR 0062](../knowledge/decisions/0062-deterministic-design-interrogation-engine.md) |
| Program 05 | `T7` | Empirical AVD performance, right-sizing, and UX-bounded FinOps | `benchmarking` | `proposed` | `—` | [T7-empirical-performance-and-rightsizing.md](T7-empirical-performance-and-rightsizing.md) | [ADR 0035](../knowledge/decisions/0035-unretire-avd-benchmark-and-formalize-research-boundaries.md), [ADR 0041](../knowledge/decisions/0041-platform-agnostic-dual-ended-benchmark.md), [ADR 0059](../knowledge/decisions/0059-formal-validation-mathematics-and-reproducibility.md) |

Program 01 ([thesis.md](thesis.md) and [research-design.md](research-design.md)) is **frozen** at
its `2026-12-10` lock; subsequent scope updates (such as ADRs 0051–0053) are recorded only as
append-only amendment blocks.

## Lifecycle states

Every thesis entry in [theses.yaml](theses.yaml) carries one lifecycle status:

- `proposed` — working definition and draft hypotheses open for review (`lockedDate: null`).
- `pre-registered` — hypotheses, measures, falsifiers, and starting priors frozen prior to data
  collection (`lockedDate: YYYY-MM-DD` required).
- `active` — experiments, sweeps, or corpus runs are underway against the locked baseline.
- `supported` — pre-registered targets met with recorded evidence across required replications.
- `partially-supported` — some hypotheses met or thresholds revised via recorded observation.
- `falsified` — empirical evidence triggered one or more pre-registered falsifiers.

## Amendments and threshold priors

- **Append-only amendments:** Never rewrite locked hypothesis text, falsifiers, or target numbers
  in a `pre-registered` manuscript. Add a dated amendment note linking the decision or observation
  that changed scope or interpretation.
- **Calibrated threshold priors:** Quantitative starting thresholds (for example `FOR <= 5%`, calibrated from `15%`, or
  `EAR_E5 >= 80%` in `T4`) are marked `standing: prior` until empirical sweeps or settled runs
  support promoting, refining, or retiring them through a reviewed pull request.

## Adding a new thesis

1. Copy [template.md](template.md) to `docs/thesis/T<n>-<short-slug>.md` with `status: proposed`.
2. Add an entry to [theses.yaml](theses.yaml) with a unique ID (`T<n>`), `domain`, `status`,
   `file`, `hypotheses`, and optional `protocol`, `adr`, and `thresholdPriors`.
3. Pair the thesis with a decision record under `docs/knowledge/decisions/` when it governs repo
   contracts or methodology, and add matching topic rows in [docs/research/tracker.md](../research/tracker.md).
4. Run `py -3 -m unittest discover -s scripts/kb` and `node --test "tests/*.test.mjs"` before
   opening a pull request.
