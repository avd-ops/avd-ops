---
title: "0039. Bounded self-maintenance loop for avd-assess"
summary: ""
topic: "decisions"
status: "accepted"
canonical: https://avd-ops.dev/docs/decisions/0039-avd-assess-self-maintenance-loop.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/decisions/0039-avd-assess-self-maintenance-loop.md
---

# 0039. Bounded self-maintenance loop for avd-assess

Operate a deterministic, human-gated expand-and-prune reporter for `avd-assess` while keeping Decisions 0030 and 0031 deprecated and deferring corpus optimization.

## Context and Problem Statement

`avd-assess` checks pin drift, validates evidence intake, and aggregates `C25` benchmarks, but lacks deterministic maintenance reporting across its methodology files.

Today, `avd-assess` runs weekly upstream checks (`scripts/check_pins.py`), turns accepted evidence issues into pull requests (`scripts/evidence_issue.py`), and aggregates `C25` records (`scripts/build_benchmarks.py`). However, surfacing unpinned checklist IDs and new landing-zone parameters as bounded stub PRs, scanning the complete citation graph for orphan or superseded gaps, and computing `C21` weight-sensitivity summaries remain manual. At the same time, [Decision 0030](0030-bounded-rsi-loop.md) and [Decision 0031](0031-digital-twin-architecture.md) remain `deprecated`, [Decision 0034](0034-consolidate-control-planes-and-park-layers.md) Half A and Half B proof/benchmark gates are still ahead (`corpus.json` holds `0` records), and [Decision 0036](0036-relax-vendor-and-greenfield-stance-for-research.md) gates multi-vendor `avd-assess` changes behind Half A and red-teamed specs. How should `avd-assess` automate bounded methodology maintenance without reviving `0030`/`0031`, adding live Azure or LLM execution, or weakening human attestation and privacy gates?

## Considered Options

Three options were weighed.

- **Un-deprecate Decision 0030 (`bounded-rsi-loop`) and launch full expand/optimize/prune auto-PRs with LLM drafting:** Reopens parked `avd-swarm` and Digital Twin layers before `0034` Half A clears, violates `0035` §1, adds secrets to workflows reading untrusted external text, and fails adversarial review without replicated `C25` corpus data.
- **Keep `avd-assess` maintenance strictly manual on top of existing `pins.yml` issues:** Preserves current safety, but leaves unpinned checklist IDs unlisted (`check_pins.py` prints only a count), leaves `C1`/`C2` quarantine and circularity fixes unspecified, and leaves citation-graph hygiene ad-hoc.
- **Scope a deterministic, two-stage `avd-assess` maintenance loop (`0039`) with Phase 1 expand-stub + report-only prune and deferred optimize:** Supersedes only the `avd-assess` methodology half of `0030` while keeping `0030` (Estate Loop, `avd-swarm`, `C35` Ring 0/1/2) and `0031` deprecated, enforces strict prerequisite fixes before automation runs, and caps Phase 1 to deterministic data-only stub PRs and reports.

## Decision Outcome

Chosen option: "Scope a deterministic, two-stage avd-assess maintenance loop (0039) with Phase 1 expand-stub + report-only prune and deferred optimize".

Why: Red-team review (`2026-12-13`, Fable + Claude) established that `avd-assess`'s `estate` quarantine (`0035` §2), `gold` circularity guards (`check_method.py`), and `C25` corpus inputs (`0` records) are not yet ready for autonomous optimization PRs, whereas a deterministic, network-isolated expand-stub and report-only prune loop provides immediate hygiene with zero LLM secrets and intact human attestations.

### 1. Relation to Decision 0030, Decision 0034, and Decision 0036

- **Scoped replacement of `0030`'s platform loop for `avd-assess`:** Per [Decision 0035](0035-unretire-avd-benchmark-and-formalize-research-boundaries.md) §1, [Decision 0030](0030-bounded-rsi-loop.md) and [Decision 0031](0031-digital-twin-architecture.md) remain `status: deprecated`, and `avd-swarm`, `avd-remediate`, and `C35` Ring 0/1/2 estate promotion remain parked. This record replaces only the `avd-assess` methodology maintenance concept (`0030` Platform Loop) because offline repository checks in `avd-assess` carry zero Azure mutation risk and directly support Half A/H2.2/H2.3 checklist coverage without unfreezing execution layers.
- **Multi-vendor expansion stays gated (`0036` §2):** No `--multi-vendor` flags, `avd-hcl` watches, or `tests/wording.json` changes ship under `0039`; multi-vendor expansion waits until [Decision 0034](0034-consolidate-control-planes-and-park-layers.md) Half A clears and both `0036` specifications receive maintainer approval.

### 2. Staged Phase 1 scope (Expand, Prune, Informational Scoring) and Deferred Optimize

- **Phase 1 — Self-Expanding (deterministic stub PR, capped):** Fix `check_pins.py` to fail closed on missing `<meta name="git_commit_id">` tags and list exact unpinned `Azure/review-checklists` IDs. A read-only fetch/analyze job passes schema-validated JSON to a network-free propose job that opens at most **one** open maintenance PR (`<= 10` new items per run) adding `TODO:` claim/dimension stubs inside `references/`, `dimensions.yaml`, and `gaps/` only. The bot **never** writes `pin`, `read`, `archive`, or `readAt`, never executes LLMs in Actions, never auto-opens PRs from untrusted `evidence_issue.py` submissions (unmapped metrics remain refused with a fixed-text comment), and never refreshes a branch containing human commits.
- **Phase 1 — Self-Pruning (report-only):** Scan the full citation graph (`dimensions.yaml`, `methods/*.md`, `method.json`, `baselines.yaml`, `use-cases.yaml`, `endpoints.yaml`, `observations/*.yaml`, `gold-standards.yaml`, `gaps/*.md`, `security-review.yaml`, `benchmarks/profiles.yaml`) and emit candidate deprecations, unreferenced claims/facts, and fixture-audit summaries in the weekly report issue—never deleting files, editing `contracts/fact-register.json`, bumping `version`, or marking `deprecated:` automatically.
- **Phase 1 — Informational Scoring Sensitivity:** Report an informational weight-sensitivity table (`[1,2,3]`, `[1,3,9]`, `[1,1,1]`) over existing synthetic vectors in `tests/check_scoring.py` with zero automated `method.json` weight/severity PRs and no rule engine inside `avd-assess` (`C21` empirical discrimination stays in `avd-current-state` against Half A `H1.5` runs).
- **Optimize Axis (Deferred to post-Half-B MADR):** Automated `gold-standards.yaml` promotions, `observations/*.yaml` (`evidenceKind: measured`) drafts, and corpus-based calibrations are **not** authorized under `0039`. They require a follow-up MADR after: (a) prerequisite `C1`/`C2` fixes land in `avd-assess`, (b) a human-authored metric-mapping file and pre-registered multiplicity plan (`research-design.md` §3) exist, and (c) Half B produces `replicated` (`>= 5` distinct `C17` run batches) cells in `benchmarks/corpus.json`.

### 3. Mandatory prerequisites and release-safety gates

- **Prerequisite `C1`/`C2` hardening PR in `avd-assess`:** Refuse `source: estate` `C25` submissions in `check_evidence.py` until an offline quarantine clearance record exists, enforce `"10-25"` minimum session bands, remove self-declared `field-validated` and `>= 3` shortcuts (`check_evidence.py` and `build_benchmarks.py`), derive `gold` eligibility from `corpus.json` rather than YAML self-declarations, and refuse duplicate `runRecordRef` / `rawArtifactSha256` within a group.
- **Strict write-set and release-declaration firewall:** Bot jobs may touch only `references/`, `dimensions.yaml`, and `gaps/` (never `scripts/`, `tests/`, `tools/`, `contracts/`, `.github/`, `standing`, or `version`). Bot PR bodies MUST NEVER contain lines starting with `BREAKING:` or `NOT-BREAKING:` (`tools/diff_bundle.py` prefixes diff output with `> `), and PR-time `diff_bundle.py` checks run with `--history` against the latest attested release (`v4.3.0`+ series).

### Consequences

- Good, because Phase 1 delivers concrete `check_pins.py` fail-closed reliability, bounded checklist/parameter stubs, and full-graph hygiene reports without LLM secrets, circular self-promotion, or release-declaration injection.
- Good, because fixing the `0035` estate quarantine and `gold` circularity gaps (`C1`/`C2`) becomes an explicit prerequisite before any empirical corpus enters `avd-assess`.
- Bad, because automated `gold-standards.yaml` and threshold optimization wait until a separate post-Half-B MADR once replicated `C25` corpus runs exist.

## More Information

Red-team-hardened technical specification and related governance decisions.

- Technical specification (revised 2026-12-13 after Fable + Claude red-team review): [assess-self-maintenance-spec.md](https://github.com/avd-ops/avd-ops/blob/main/docs/assess-self-maintenance-spec.md).
- Kept `deprecated` / parked by [Decision 0034](0034-consolidate-control-planes-and-park-layers.md) and [Decision 0035](0035-unretire-avd-benchmark-and-formalize-research-boundaries.md): [Decision 0030](0030-bounded-rsi-loop.md) and [Decision 0031](0031-digital-twin-architecture.md).
- CI security gates and SBOM automation (ADR `0038`): [Decision 0038](0038-ci-security-gates-and-sbom-automation.md).
- Multi-vendor and brownfield research scope (gated behind Half A): [Decision 0036](0036-relax-vendor-and-greenfield-stance-for-research.md).
- Research protocol and anti-circularity rules: [research-design.md](https://github.com/avd-ops/avd-ops/blob/main/docs/thesis/research-design.md).
- Repository overview: [avd-assess](../repos/avd-assess.md).
