# T5 Offline Simulation Baseline (`$0`, Pre-Lock)

- **Thesis:** [T5: De-paywalling AVD migration delivery](T5-near-zero-avd-migration-factory.md) (`status: proposed`, unlocked)
- **Companion ADR:** [ADR 0063](../knowledge/decisions/0063-open-source-near-zero-avd-migration-factory.md)
- **Harness:** `migration-factory/src/avdmf/core/t5_simulator.py` (`PYTHONPATH=src py -3 -m avdmf.cli t5-eval`)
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
| **H5.4** Layer A re-identification red-team | `20` estates (`1k..25k` users), `465` cohorts `>= 10` (`64` `<10` suppressed) | Baseline (`k >= 10` only): `99.14%` unique (`min k = 1`). Hardened (drop rare apps `<3`, bi-weekly bucket, `10-100`/`100+` band): `83.87%` unique (`-15.27 pp`, `min k = 1`, `100.0%` cohorts retained) | No measurable risk, or mitigation breaks usability | **Strong negative/cautionary finding:** `k >= 10` cohort sizing alone leaves `99.14%` of cohorts uniquely linkable across `C27+C28+C29`. Even dropping rare apps and coarsening timing/size leaves `83.87%` unique because `(region, biweek, band, common_apps)` still creates `144` cells over `~23` cohorts per estate |

## 2. Two concrete lessons caught by running the simulator

1. **Contract-locked dual-run inversion (`H5.3` / Gap 3):** When a fixed source obligation has a hard `contractEndWeek` and **target variable cost exceeds source variable cost** (e.g., `$40/u/mo` target vs `$20/u/mo` source), stalling a wave inside the locked contract window yields a **negative** short-run `stallCostOfDelayUsd` (`-$13,846.15` in the initial unit test) because it delays activating the higher target compute bill while the lease burns either way. By contrast, open-ended obligations (month-to-month leases or support contracts that retire only after dependent waves complete) create strictly positive cost-of-delay (up to `$2.24M` in `ent-15k`). Both regimes are now covered by unit tests.
2. **Pseudonymity is not unlinkability (`H5.4`):** Cross-joining even coarsened `C27`+`C28`+`C29` fields fails `k`-anonymity (`min k = 1`, `83.87%` unique) at typical enterprise cohort counts. This empirically validates the ADR 0062 rule against claiming "zero-PII" guarantees and motivates stripping app/timing quasi-identifiers completely from shared `C29` exports (and rotating pseudonym keys between engagements).

## 3. Reproducing this baseline

```powershell
Set-Location migration-factory
$env:PYTHONPATH = "src"
py -3 -m avdmf.cli t5-eval
```

All outputs are deterministic and pass `avdmf.core.redact_guard.assert_clean_payload`.
