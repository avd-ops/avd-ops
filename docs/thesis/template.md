# T<n>: Short title of the thesis

- **Program:** Program <NN>
- **Status:** `proposed` (`proposed` | `pre-registered` | `active` | `supported` | `partially-supported` | `falsified`)
- **Domain:** `<platform-engineering | design-methodology | benchmarking | security | finops | agentic-ops>`
- **Locked date:** `null` (set to `YYYY-MM-DD` when moving to `pre-registered`)
- **Companion ADR:** [ADR NNNN](../knowledge/decisions/NNNN-short-slug.md)
- **Registry entry:** [theses.yaml](theses.yaml) (`T<n>`)

> Personal project, not for production, as is, not affiliated with the author's employer,
> Liquidware, ServiceNow or Microsoft. This document states claims the project intends to test. A
> claim listed here is not a claim that the project has already proven it.

## 1. Abstract and thesis statement

State the core claim in one concise paragraph, naming what is being compared or bounded and why
existing guidance leaves the question open.

## 2. Conceptual model and mathematical definitions

Define axes, invariants, formulas, denominators, exclusions, and explicit anti-patterns. Mark
every uncalibrated quantitative cutoff as `standing: prior` rather than settled truth.

## 3. Hypotheses

Every hypothesis names a measurable outcome, a falsifier, and a target or starting prior.

| ID | Hypothesis | Measure | Falsifier | Target / Prior |
|---|---|---|---|---|
| H<n>.1 | Short statement | Metric or check | Condition that disproves it | Threshold or `standing: prior` |

## 4. Threshold calibration and validation protocol

Describe how starting priors are stress-tested before promotion (offline sensitivity sweeps,
convergent validity checks, empirical calibration runs, and the reviewed-PR promotion rule).

## 5. Protocol card

| ID | Unit of analysis | Factor and levels | Held constant | Primary outcome | Sample size / stopping rule | Falsifier |
|---|---|---|---|---|---|---|
| H<n>.1 | What one observation is | Manipulated variable | Controlled inputs | Outcome metric | `N` and stop rule | Disconfirming result |

## 6. Evidence and repo lane ownership

List which repository owns each artifact (for example `avd-ops` for thesis/ADR, `avd-assess` for
citations/schemas, `avd-current-state` for collection, `avd-benchmark` for empirical `C25` runs),
the spend/teardown gate for any live run (`go batch <id> $<total>`), and current evidence status.

## Amendments

Append dated amendment notes here after `lockedDate` without rewriting locked text above.
