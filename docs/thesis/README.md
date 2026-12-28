# Research thesis program index (`docs/thesis/`)

> Personal project, not for production, as is, not affiliated with the author's employer or Microsoft.
> Every thesis states claims the project intends to test; a
> listed hypothesis is not a proven result unless its empirical record says so.
>
> **License:** Authored prose, tables, and figures in `docs/thesis/` are licensed under **CC BY-SA 4.0** effective 2026-12-27 ([`LICENSE`](LICENSE)); `theses.yaml`, embedded code snippets, and shell commands remain MIT ([`../../LICENSE`](../../LICENSE)). Brand marks remain governed by [`../../TRADEMARKS.md`](../../TRADEMARKS.md).

`docs/thesis/` holds multiple independently pre-registered research programs so new theses can be
defined, registered, and validated without modifying earlier locked pre-registrations. Each
manuscript stays off the published `avd-ops.dev` site (enforced by `tests/site.test.mjs`), and
[theses.yaml](theses.yaml) is the machine-readable registry validated offline by
`scripts/kb/test_theses.py`.

## Registered programs

| Program | ID | Title | Domain | Status | Execution (2026-12-24) | Locked date | Manuscript | Protocol / ADR |
|---|---|---|---|---|---|---|---|---|
| Program 01 | `T1` | Foundation: deploy and assess on one scale | `platform-engineering` | `pre-registered` | `active` | `2026-12-10` | [thesis.md](thesis.md) | [research-design.md](research-design.md) |
| Program 01 | `T2` | Map: one traceable map of the upstream AVD world | `platform-engineering` | `pre-registered` | `active-deliverable` | `2026-12-10` | [thesis.md](thesis.md) | [research-design.md](research-design.md) |
| Program 01 | `T3` | Intelligence: self-healing and self-improving with human oversight | `platform-engineering` | `pre-registered` | `parked` | `2026-12-10` | [thesis.md](thesis.md) | [T3-protocol.md](T3-protocol.md), [research-design.md](research-design.md) |
| Program 02 | `T4` | Composable design philosophies for Azure Virtual Desktop: an extensible profile schema over one shared non-negotiable floor (v2) | `design-methodology` | `pre-registered` | `bundled-fixture` | `2026-12-22` | [T4-dual-track-avd-design.md](T4-dual-track-avd-design.md) | [T4-calibration-sweep.md](T4-calibration-sweep.md), [ADR 0058](../knowledge/decisions/0058-dual-track-avd-design-and-research-framework.md) |
| Program 03 | `T5` | De-paywalling AVD migration delivery: a near-zero, deterministic, composable factory | `platform-engineering` | `pre-registered` | `parked` | `2026-12-23` | [T5-near-zero-avd-migration-factory.md](T5-near-zero-avd-migration-factory.md) | [T5-simulation-results.md](T5-simulation-results.md), [ADR 0063](../knowledge/decisions/0063-open-source-near-zero-avd-migration-factory.md) |
| Program 04 | `T6` | Deterministic design interrogation for Azure Virtual Desktop: zero-LLM constraint satisfaction for architecture alignment and migration intake | `design-methodology` | `pre-registered` | `active` | `2026-12-23` | [T6-deterministic-avd-design-interrogation.md](T6-deterministic-avd-design-interrogation.md) | [T6-calibration-sweep.md](T6-calibration-sweep.md), [ADR 0062](../knowledge/decisions/0062-deterministic-design-interrogation-engine.md) |
| Program 05 | `T7` | Empirical AVD performance, right-sizing, and UX-bounded FinOps | `benchmarking` | `proposed` | `gated-active` | `—` | [T7-empirical-performance-and-rightsizing.md](T7-empirical-performance-and-rightsizing.md) | [ADR 0035](../knowledge/decisions/0035-unretire-avd-benchmark-and-formalize-research-boundaries.md), [ADR 0041](../knowledge/decisions/0041-platform-agnostic-dual-ended-benchmark.md), [ADR 0059](../knowledge/decisions/0059-formal-validation-mathematics-and-reproducibility.md), [ADR 0060](../knowledge/decisions/0060-windows-user-digital-twin-workload-track.md) |

Program 01 ([thesis.md](thesis.md) and [research-design.md](research-design.md)) is **frozen** at
its `2026-12-10` lock; subsequent scope updates (such as ADRs 0051–0053) are recorded only as
append-only amendment blocks.

## Portfolio consolidation and 6-month execution plan (2026-12-24)

Following a cross-family panel review of solo-maintainer bandwidth and empirical dependencies, all
locked pre-registrations (`T1`–`T6`) remain preserved verbatim while execution over the next 6
months (`2026-12-24` window) concentrates on three zero-human-study tracks:

- **Active tracks:**
  1. **`T1` (+ `T2` `H2.3`/`H2.6` as explicit deliverables):** First 3 consecutive live traced
     `Invoke-FederalAvdDeploy.ps1` deploy → `C11`/`C21` assess → teardown runs (`H1.1`, `H1.3`).
     `T2` pin freshness (`H2.3`) and corpus-backed disagreement (`H2.6`) are recorded directly in
     the `T1`/`T7` run plans rather than run as an isolated track.
  2. **`T6` (offline deterministic runtime slice only):** Build `interrogate.py`, run `H6.1`/`H6.4`
     solver checks using **`T4` bundled as the fixture/profile layer** under a shared Design
     Methodology umbrella, and implement the thin `C19` → `deploy-config/v1` compiler.
  3. **`T7` (`gated-active`):** Complete the offline parametric sweep now; piggyback live `C25`
     benchmark runs onto `FederalAVD` lab pools only **after** `T1` clears its 3-run gate.
- **Unnumbered Integration Capstone (no `T8` thesis ID yet):** The project's founding vision —
  LLM-fronted end-to-end greenfield AVD design → governed deploy → verify with the adopter as sole
  human-in-the-loop (`T6` → `T2` contracts → `T1` harness under `T3` HITL gate) — stays anchored in
  Topic 30 / Post `P06` ([tracker.md](../research/tracker.md)). It pulls forward into months 3–6 only
  after `T1` clears its 3-run gate; no `T8` thesis ID is registered unless it earns a distinct
  testable claim.
- **Explicitly parked evaluations (locked pre-registrations preserved intact):** `T5` empirical
  migration thesis (deterministic factory and `$0` simulation retained as an open engineering
  artifact), `T3` Pillar A (`RQ4` `N >= 30` inter-rater study and live autonomy drills; Pillar B
  `C36` Estate RAG remains verified offline), `T6` human/expert studies (`H6.2`, `H6.3`, `H6.5`),
  `T4` `H4.4` paired live UX-tax runs, `T1` `H1.4` outside replication, and `T2` `H2.5`.
- **Month-2 flip premise / execution gate:** `Invoke-FederalAvdDeploy.ps1` must complete 3
  consecutive traced greenfield deploy-and-teardown runs with zero manual intervention within the
  spend gate by month 2. If **false**, pivot to offline-only work (`T6`/`T4` runtime, harness
  repair, `T3` offline gate) and defer live `T7` and the capstone; if **true early**, pull the
  capstone vertical slice forward into months 3–6.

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
