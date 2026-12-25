---
title: "avd-assess"
summary: "Foundation, what it should be: an open AVD assessment methodology across all five control planes that links pinned published sources and adds what real runs observed"
topic: "repos"
status: "verified"
canonical: https://avd-ops.dev/docs/repos/avd-assess.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/repos/avd-assess.md
---

# avd-assess

What an estate should be, and why: the map and the dictionary every other repo reads across all five control planes.

An open methodology for assessing Azure Virtual Desktop estates across Azure, Entra ID, Intune, Microsoft 365 and Power Platform: what to collect, how to judge it, what good looks like and how to score it ([decision 0010](../decisions/0010-expand-assess-and-current-state-across-five-control-planes.md)), plus the benchmark profile definitions and public evidence corpus for the benchmark platform (proposed [decision 0041](../decisions/0041-platform-agnostic-dual-ended-benchmark.md)). It is a research index, not a tool.

> **Naming note:** `avd-assess` owns the standards, methods, maps, and shared contracts (`avd-ops.dev/standards/`) with zero Azure or Graph calls. The interactive **`/assess/`** portal and **`/status/`** dashboard live in [avd-current-state](avd-current-state.md).

The repo is the source of truth: [avd-ops/avd-assess](https://github.com/avd-ops/avd-assess). This page says where it fits.

## What it does

Methods across every pillar and control plane, each step pinned to a published source or to what our own runs saw. It never calls Azure or Graph.

- Core and control-plane methods: collection, assessment, targets and benchmarks, scoring, sample check, remediation, plus dedicated methods for Entra ID (`entra.md`), Intune (`intune.md`), Microsoft 365 (`m365.md`), Power Platform (`power-platform.md`), security, network, reliability, FinOps and remote protocols.
- Every step cites a pinned published source (`ref:`), what our own runs observed about it (`obs:`), or method written only where nothing exists (`gap:`).
- It stores a claim ID and one line in its own words, never a source's text, and rolls check outcomes up into Well-Architected pillar scores (primary) and per-plane scores and coverage (secondary).
- Every check and C24 remediation hint carries its `plane` (`azure`, `entra`, `intune`, `m365`, `power-platform`) so findings map directly to the control-plane repo that fixes them, including FinOps checks for pooled and personal scaling plans, cost allocation tags, budgets wired to action groups, and Azure Advisor unattached-disk and right-size findings alongside licensing and commitment intake fields.
- Nothing in it calls Azure, Microsoft Graph or Power Platform, or runs a probe.
- Its `evidence/<profile.id>/<id>.json` intake pipeline and `benchmarks/corpus.json` hold the Contract C25 (`avd-benchmark-result/v1`) schema and aggregator for the seven benchmark profiles (currently `1` redacted observational record from live proof, `bm-20261222-insights-observational-d2asv6.json`; paired with the live 3-runtime assessment proof across `v4.6.0` / `avd-current-state` `v1.3.0`, the repository is now `proven`).

- It serves as the **public community organizational second brain** ([concept](../concepts/organizational-second-brain.md), [decision 0049](../decisions/0049-organizational-second-brain-architecture.md)): mapping engineers and agents directly to pinned Source-of-Truth (SOT) references wherever they live via `routing.yaml`, composable `recipes/`, golden `evals/routing-golden.json`, `llms.txt`, and `tests/check_routing.py`.
- Starting in `v4.7.0`, its release bundle includes pure-stdlib offline citation-integrity and query helpers (`tools/verify_sot_claims.py`, `tools/ingest_pin_status.py`, `tools/assess_query.py`), canonical `C26` claim bindings (`contracts/c26-bindings.json`), additive 3-state `C26` fields, presence-based `clouds` scope (`scripts/clouds_scope.py`), the Azure US Government endpoint map (`endpoints-usgov.json`), compiled routing export (`routing.json`), centralized outbound HTTP/SSRF policy (`scripts/http_policy.py`), and fork-safe two-job Layer A PR pin verification (`.github/workflows/verify-pins-pr.yml`).
- It holds the security review map across all 11 public repos: what each repo does for security, the pinned file that does or proves it, how strong that evidence is, what the operator still owns and the gaps. avd-ops renders it at a pinned commit on the [security review page](https://avd-ops.dev/security.html) and never keeps its own copy of a claim.
- avd-ops renders its methods, sources, maps, and claims as the **AVD Reference Atlas** on the [standards library](https://avd-ops.dev/standards/) (`4a4d60d`, same commit pin as the [security review page](https://avd-ops.dev/security.html)):
  - **Task-first routing and tables:** opens with `25` task/symptom entry cards generated from `routing.yaml`, followed by the `205`-row Dimension Atlas and `42`-row Endpoint Matrix answering `Decision -> Official SOT pin -> Field reality (obs:) -> Automated check -> IaC parameter`, above the `22` method essays.
  - **Instant client-side search and facets:** filters all `1,663` indexed records (`1,231` claims, `205` dimensions, `56` observations, `55` gaps, `42` endpoints, `74` checks) offline from `library.json` + `map.json` by Pillar, Control Plane, Cloud, Standing (`validated`, `observed`, `disputed`, `gap`), and Track.
  - **Docs vs. Field Reality, SOT Changelog, and 1-click issues:** dedicated [field reality view](https://avd-ops.dev/standards/field-reality.html) (`disagrees` / `extends`), [upstream SOT changelog](https://avd-ops.dev/standards/changes.html) with RSS (`changes.xml`), and 1-click `Report drift`, `Add lab observation`, and `Flag a gap` issue links back to `avd-ops/avd-assess`. Most sources are Microsoft Learn pages whose pin records the version read (`git_commit_id`), so readers verify live Learn text directly.

## How it fits

The other repos run its methods and cite it. It depends on none of them.

- [avd-current-state](avd-current-state.md) runs its methods from pinned copies it carries; [avd-landing-zone](avd-landing-zone.md) and the five control-plane repos ([avd-entra](avd-landing-zone.md), [avd-intune](avd-landing-zone.md), [avd-m365](avd-landing-zone.md), [avd-azure](avd-landing-zone.md), [avd-power-platform](avd-landing-zone.md)) are how an estate gets to the target it describes.
- [avd-second-brain](avd-second-brain.md) cites it and owns the schemas its results use.

## Read more in the repo

The repo has the full detail. Start here:

- [README and the methods](https://github.com/avd-ops/avd-assess/blob/main/README.md)
- Offline citation-integrity verification and guarantees: [docs/validation-math.md](https://github.com/avd-ops/avd-assess/blob/main/docs/validation-math.md) and [sot-claim-verification-spec.md](https://github.com/avd-ops/avd-ops/blob/main/docs/sot-claim-verification-spec.md)
- Proposed validation math standard: [Decision 0059](../decisions/0059-formal-validation-mathematics-and-reproducibility.md) and [formal-validation-math-spec.md](https://github.com/avd-ops/avd-ops/blob/main/docs/formal-validation-math-spec.md)
