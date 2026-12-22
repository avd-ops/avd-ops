---
title: "0035. Un-retire avd-benchmark and formalize research boundaries"
summary: ""
topic: "decisions"
status: "accepted"
canonical: https://avd-ops.dev/docs/decisions/0035-unretire-avd-benchmark-and-formalize-research-boundaries.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/decisions/0035-unretire-avd-benchmark-and-formalize-research-boundaries.md
---

# 0035. Un-retire avd-benchmark and formalize research boundaries

Reinstate `avd-benchmark` as the active Tier 1 `C25` benchmark harness and formalize the `docs/thesis/` wording and `source: estate` privacy rules.

## Context and Problem Statement

[Decision 0034](0034-consolidate-control-planes-and-park-layers.md) retired `avd-benchmark` read-only after soak, leaving `C25` execution without a harness owner and research boundaries outside `decisions/`.

Retiring `avd-benchmark` outright left `C25` (`avd-benchmark-result/v1`) execution without an active harness owner, risking load-test code leaking into read-only `avd-current-state` or `avd-landing-zone`. At the same time, [Guardrail 7](https://github.com/avd-ops/avd-ops/blob/main/docs/guardrails.md#7-every-decision-and-lesson-goes-into-the-kb) and [When a guardrail gets in the way](https://github.com/avd-ops/avd-ops/blob/main/docs/guardrails.md#when-a-guardrail-gets-in-the-way) require policy exceptions and privacy floors—such as the `docs/thesis/` scholarly prior-art exception and `source: estate` small-cell quarantine—to live in a formal decision record rather than only in prose or workflow rules.

## Considered Options

Two options were weighed.

- **Un-retire `avd-benchmark` and record the research/estate guardrails in Decision 0035:** Re-open `avd-ops/avd-benchmark` as an active `assess`-layer repository (`C25` harness and `avd-ops.app/benchmark/`), keep upper-layer agents (`avd-swarm`, `avd-remediate`, `0030`, `0031`) parked under Decision 0034, and formalize the research wording and estate-privacy rules here.
- **Keep `avd-benchmark` archived and fold `Invoke-AvdBenchmark.ps1` into `avd-landing-zone`:** Reduces repo count by one, but mixes synthetic workload generation (`diskspd`, logon storms, FlaUI RPA) into the deployment orchestrator and breaks the clean OpenBenchmarking separation established in [Decision 0011](0011-avd-benchmark-and-assess-corpus.md).

## Decision Outcome

Chosen option: **"Un-retire `avd-benchmark` and record the research/estate guardrails in Decision 0035"**.

Why: Operationalizes the harness boundary in [Decision 0011](0011-avd-benchmark-and-assess-corpus.md) (`avd-assess` owns profiles/corpus; `avd-benchmark` runs Tier 1 probes with [Decision 0021](0021-euc-score-byo-output-adapter.md) `euc-score-byo` compatibility while `avd-current-state` stays strictly read-only) behind explicit `go batch` spend gates, and closes the Guardrail 7 gap on research boundaries.

### 1. Scope amendment to Decision 0034

- **`avd-benchmark` reinstated with spend and rollback gates:** Un-archived on GitHub and restored to [repos.json](https://github.com/avd-ops/avd-ops/blob/main/repos.json), [roadmap.json](https://github.com/avd-ops/avd-ops/blob/main/roadmap.json), [platform-release.json](https://github.com/avd-ops/avd-ops/blob/main/platform-release.json), and `avd-ops.dev` (`avd-ops.app/benchmark/`). Both provisioned lab modes and `-Mode ExistingHostPool` require `-SandboxBatchApproval "go batch <id> $<total>"` covering compute wakeups, storage I/O and snapshots, Log Analytics ingestion, and NAT egress; if `avd-benchmark` blocks Half A core deploy/drift/recovery proof runs, it reverts to archived read-only status.
- **Upper layers remain parked or deprecated:** `avd-swarm`, `avd-remediate`, `avd-servicenow`, `avd-aws`, `avd-gcp`, and `avd-azure` remain parked until Half A core proof-gate runs pass; [Decision 0030](0030-bounded-rsi-loop.md) and [Decision 0031](0031-digital-twin-architecture.md) remain `status: deprecated` and require a new MADR rather than unfreezing.
- **Standalone planes still prove before folding:** Per Decision 0034, standalone pinned control-plane runs execute before folded `avd-landing-zone/planes/` integration runs.

### 2. Formalized research and estate-evidence guardrails (Guardrail 7)

- **Scoped `docs/thesis/` wording exception:** Under [When a guardrail gets in the way](https://github.com/avd-ops/avd-ops/blob/main/docs/guardrails.md#when-a-guardrail-gets-in-the-way), offline research manuscripts in `docs/thesis/` (never published to `site/`) may cite established third-party VDI systems neutrally as scholarly prior art in prose, with no feature-comparison tables or vendor endorsements. `site/` continues banning partner names and HCL tooling (`tests/site.test.mjs`), and private repo names listed in `repos.json` (`banned`) stay forbidden everywhere including `docs/thesis/`.
- **`source: estate` quarantine and $k$-anonymity floor:** Real-estate `C11` and `C25` records enforce the small-cell floor (minimum `sampleHostsBand: "3-9"` and `sampleSessionsBand: "10-25"`, refusing `"1-2"`) and stay in maintainer-only offline quarantine—blocked from `avd-ops` and `avd-assess` by CI checks and excluded from `field-validated`—until $\ge 5$ unlinkable distinct estates exist with verified consent, a concrete retention TTL / consent-withdrawal purge rule (explicit `-DiscardLastCopy` rollback), and explicit $k \ge 3$ / $l \ge 2$ validation across all 7 quasi-identifiers (`vmSku`, `osImage`, `profileStorageSku`, `profileAuth`, `networkEgress`, `sampleHostsBand`, `sampleSessionsBand`) plus outcome metrics.

### Consequences

- Good, because `avd-benchmark` resumes cleanly without muddying `avd-current-state` or `avd-landing-zone`.
- Good, because all active research exceptions and privacy floors are now anchored in `docs/knowledge/decisions/`.
- Bad, because one additional active repository (`avd-benchmark`) remains in release-train and sandbox-batch tracking.

## More Information

Related decisions and research protocol:

- Amends [Decision 0034: Consolidate control planes, keep Terraform as the enterprise IaC path, and park premature layers](0034-consolidate-control-planes-and-park-layers.md).
- Restores the harness split of [Decision 0011: Split the benchmark platform between avd-assess and avd-benchmark](0011-avd-benchmark-and-assess-corpus.md).
- Preserves `euc-score-byo` compatibility in [Decision 0021: Allow EUC Score as a named BYO output-adapter provenance](0021-euc-score-byo-output-adapter.md).
- Operationalized in [Pre-registered research design and experimental protocol](https://github.com/avd-ops/avd-ops/blob/main/docs/thesis/research-design.md).
- Priority hold lifted (while retaining `go batch` spend gates and `source: estate` quarantine) by [Decision 0052: Prioritize avd-benchmark and align with Azure/FederalAVD](0052-prioritize-avd-benchmark-and-align-with-federalavd.md).
