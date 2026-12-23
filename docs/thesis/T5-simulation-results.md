# T5 Offline Simulation Baseline (`$0`, Pre-Registration Lock)

- **Thesis:** [T5: De-paywalling AVD migration delivery](T5-near-zero-avd-migration-factory.md) (`status: pre-registered`, locked `2026-12-23`)
- **Companion ADR:** [ADR 0063](../knowledge/decisions/0063-open-source-near-zero-avd-migration-factory.md)
- **Harness:** `migration-factory/src/avdmf/core/t5_simulator.py` (`PYTHONPATH=src py -3 -m avdmf.cli t5-eval`)
- **Shared-export hardening:** `migration-factory/src/avdmf/core/delivery.py` (`harden_shared_c29_export`, `avdmf.cli export-shared-waves`)
- **Date run:** `2026-12-23`
- **Cloud spend:** `$0` (100% offline deterministic synthetic simulation)

> Personal project, not for production, as is, not affiliated with the author's employer,
> Liquidware, ServiceNow or Microsoft. **Internal-validity scope:** A synthetic simulator proves
> mechanical consistency and boundary behavior, **not** empirical real-world effectiveness.
> External validity requires retrospective replays from real migrations before promoting `T5`
> beyond `partially-supported`.

## 1. Summary of measured offline results

| Hypothesis | Protocol run | Measured result | Falsifier check | Preliminary reading |
|---|---|---|---|---|
| **H5.2** Gate quality | `4` sizes (`1k, 5k, 10k, 25k`) × `25` seeds = `100` estates (`700` unsafe, `200` valid scenarios) | `ungated-binpack`: `0.0%` catch / `0.0%` false-block; `manual-caf-checklist` (stochastic priors): `38.0%` catch / `11.5%` false-block; `gated-factory`: `100.0%` catch / `0.0%` false-block | Catch `<=` baseline or false-block `> 20%` | Internal-consistency pass; **caveat:** `100%/0%` is expected because the same deterministic gate rules evaluate seeded conditions they model; real-world efficacy remains untested |
| **H5.3** Dual-run FinOps | `40` scenarios (`2` estate profiles × `5` fixed ratios `0.20..0.80` × `4` stalls `0, 4, 8, 12 wk`) | `stepMedianApePct`: `1.24%` vs `linearMedianApePct`: `18.09%` (`+16.85 pp` improvement); max stall cost-of-delay: `$2,235,461.54` | Median APE improvement `< 10 pp` over linear baseline | Passes `>= 10 pp` improvement threshold (`+16.85 pp`). Note: median linear APE (`18.09%`) sits below the illustrative `> 25%` note because low-fixed-ratio scenarios dilute the median; high-fixed-ratio stalls diverge much more sharply |
| **H5.4** Layer A re-identification red-team | `20` estates (`1k..25k` users), `465` cohorts `>= 10` (`64` `<10` suppressed) | **Baseline** (`k_users >= 10` only): `99.14%` unique (`min k = 1`). **Tier 1 coarsened** (drop rare apps `<3`, bi-weekly bucket, `10-100`/`100+` band): `83.87%` unique (`-15.27 pp`, `min k = 1`, `100.0%` retained). **Tier 2 stripped + `min_cohort_k = 3`** (app lists stripped, `macroGeo`/`ring`/`sizeBand`, hierarchical generalization + fail-closed suppression): `0.0%` unique (`-99.14 pp` vs baseline, `min k = 3`, `452` exported, `62` generalized, `13` suppressed for `k < 3`, `97.2%` utility retained) | No measurable risk, or mitigation fails `min k >= 3` / breaks usability | **Both negative and positive results recorded:** `k_users >= 10` and mild coarsening both fail `k`-anonymity (`99.14%` and `83.87%` unique, `min k = 1`). Only stripping app/timing quasi-identifiers plus enforcing `min_cohort_k = 3` reaches `0.0%` uniqueness and `min k = 3` (at a `2.8%` cohort-suppression and `13.3%` generalization trade-off, plus per-export pseudonym salt rotation) |

## 2. Two concrete lessons caught by running the simulator

1. **Contract-locked dual-run inversion (`H5.3` / Gap 3):** When a fixed source obligation has a hard `contractEndWeek` and **target variable cost exceeds source variable cost** (e.g., `$40/u/mo` target vs `$20/u/mo` source), stalling a wave inside the locked contract window yields a **negative** short-run `stallCostOfDelayUsd` (`-$13,846.15` in the initial unit test) because it delays activating the higher target compute bill while the lease burns either way. By contrast, open-ended obligations (month-to-month leases or support contracts that retire only after dependent waves complete) create strictly positive cost-of-delay (up to `$2.24M` in `ent-15k`). Both regimes are now covered by unit tests.
2. **Pseudonymity is not unlinkability (`H5.4`):** Cross-joining even mildly coarsened `C27`+`C28`+`C29` fields fails `k`-anonymity (`min k = 1`, `83.87%` unique) at typical enterprise cohort counts. Stripping high-entropy quasi-identifiers completely, rotating `estate`/`engagement` pseudonyms with a fresh per-export salt, and enforcing cohort-level `min_cohort_k = 3` via hierarchical generalization and fail-closed suppression (`harden_shared_c29_export`, `avd-wave-plan-shared-export/v1`) eliminates uniqueness (`0.0%`, `min k = 3`) while retaining `97.2%` of eligible cohorts (`13` suppressed, `62` generalized out of `465`).

## 3. Reproducing this baseline

```powershell
Set-Location migration-factory
$env:PYTHONPATH = "src"
py -3 -m avdmf.cli t5-eval
py -3 -m avdmf.cli export-shared-waves --engagement ./run/engagement --out ./run/shared-waves.json --min-cohort-k 3 --min-users 10
```

All outputs are deterministic (with explicit salt for testing) and pass `avdmf.core.redact_guard.assert_clean_payload`.
