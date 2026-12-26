# Technical Specification: `avd-assess` Bounded Self-Maintenance Loop

Status: draft (2026-12-13; revised after Fable + Claude red-team review of [Decision 0039](knowledge/decisions/0039-avd-assess-self-maintenance-loop.md); implementation gated on prerequisite `C1`/`C2` PR and maintainer sign-off).

> Personal project, not for production, as is, not affiliated with the author's employer or Microsoft.

This specification defines the bounded **self-maintenance loop** for [`avd-assess`](knowledge/repos/avd-assess.md), scoped strictly to the foundation methodology layer. [Decision 0030](knowledge/decisions/0030-bounded-rsi-loop.md) (Estate Loop, `C35` Ring 0/1/2 promotion, `avd-swarm`), [Decision 0031](knowledge/decisions/0031-digital-twin-architecture.md) (Digital Twin), and `avd-remediate` remain `deprecated`/parked per [Decision 0034](knowledge/decisions/0034-consolidate-control-planes-and-park-layers.md) and [Decision 0035](knowledge/decisions/0035-unretire-avd-benchmark-and-formalize-research-boundaries.md).

Following adversarial red-team review (`2026-12-13`, Section 7):
- **Phase 1 (this spec + Decision `0039`)** covers a **100% deterministic Expand reporter/stub PR**, a **report-only Prune scanner**, and an **informational `C21` weight-sensitivity table**.
- **Phase 1B / 1C extensions ([`assess-rsi-signal-hardening-spec.md`](assess-rsi-signal-hardening-spec.md))** harden Phase 1 with attested cross-run drift-transition state (`avd-assess-pin-drift-state/v1`), four-job workflow privilege separation, upstream GitHub repository health checks (archived/renamed/disabled/license), and policy-scoped PR fallback resilience (with gap-driven discovery deferred to Phase 1C).
- **Optimize automation** (`gold-standards.yaml` promotions, `observations/` generation, threshold/baseline calibration) is **deferred to a post-Half-B MADR** until prerequisite hardening (`C1`–`C3`), a human-authored metric mapping, and replicated `C25` corpus runs exist.
- **Multi-vendor / brownfield expansion** remains excluded until [Decision 0034](knowledge/decisions/0034-consolidate-control-planes-and-park-layers.md) Half A and both [Decision 0036](knowledge/decisions/0036-relax-vendor-and-greenfield-stance-for-research.md) preconditions complete.

---

## 1. Non-negotiable invariants

1. **Methodology only, zero live Azure or vendor calls (`avd-assess/CLAUDE.md`).**
   Nothing in `avd-assess` authenticates to Azure ARM, Resource Graph, Microsoft Graph, or any third-party VDI control plane, executes live probes, or implements a `C21` rule evaluator (`avd-current-state` owns evaluation). Read-only HTTP activity in scheduled maintenance is restricted to `scripts/check_pins.py`'s existing primary-source targets (`learn.microsoft.com`, `github.com`, `raw.githubusercontent.com`, `api.github.com`, `archive.org` availability lookups) inside a network-isolated fetch job—never using `--archive-save` in unattended maintenance.
2. **A model never decides an outcome or merges (`avd-assess/CLAUDE.md`, `research-design.md` §8).**
   Phase 1 runs **100% deterministically** with zero LLM calls and zero LLM secrets in GitHub Actions. Automated workflows emit structured `TODO:` stubs and deterministic reports; humans fill in prose, re-read upstream pages, and merge PRs. Nothing pushes to `main`, moves consumer `PINS.json` files, or pushes `v*` tags (`release.yml` owner-only ruleset).
3. **Strict bot write-set (`references/`, `dimensions.yaml`, `gaps/` only).**
   Automated maintenance PRs may add or edit candidate stub entries only inside `references/*.yaml`, `dimensions.yaml`, and `gaps/*.md` (plus regenerated `index.json`/`map.json` when applicable). Bots **never** edit `pin`, `read`, `archive`, `endpoints.yaml` (`readAt`), `gold-standards.yaml` (`standing`), `method.json`, `contracts/fact-register.json` (`version` or facts), `scripts/`, `tests/`, `tools/`, or `.github/`. Enforced by a CI path-allowlist check before PR creation.
4. **Privilege-separated two-job workflow boundary.**
   Every scheduled workflow separates: (a) a **fetch/analyze job** (`permissions: {}`, network read-only, no write tokens, no secrets) that emits a schema-validated JSON report artifact, and (b) a **network-free propose job** (`permissions: contents: write, pull-requests: write, issues: write`) that consumes only the validated JSON artifact using pinned actions and strict input sanitization. `pull_request_target` and `push`-triggered write jobs are prohibited.
5. **Release-declaration and attestation boundary (`tools/diff_bundle.py`, `release.yml`).**
   - Bot PR bodies MUST NEVER contain any line starting (after whitespace) with `BREAKING:` or `NOT-BREAKING:`, preventing unintended bump escalation or downgrade in `release.yml:85-96` / `diff_bundle.py:246-256`. Any embedded `diff_bundle.py` output MUST be prefixed (e.g., `> `) and unit-tested.
   - Bots NEVER write `pin`, `read`, `archive`, or `readAt`; moving a Learn pin or `endpoints.yaml` `readAt` remains a human re-read attestation (`tests/check_endpoints.py`). Draft PRs listing moved pins are explicitly documented to fail `check_endpoints.py` until a human re-reads the page and updates `pin` / `read` / `readAt` together (the explicit exception to check-green on unfinished pin-move drafts).
6. **Pre-implementation prerequisite (`C1`–`C2` estate & circularity hardening).**
   Before Phase 1 workflows are enabled—and before any future Optimize MADR—a dedicated prerequisite PR in `avd-assess` must close the estate quarantine (`0035` §2) and `gold` circularity gaps documented in Section 2 and Section 7.

---

## 2. Verified baseline audit: automated today vs. manual or missing

Verified against `avd-assess` (`origin/main` at `8c4bf36`, tags through `v4.3.0`, 2026-12-13):

- **Corpus & map scale:** `1,093` claims across `269` `references/*.yaml` files (`check_method.py` reports `1,362` IDs because it adds the `269` top-level `ref:<id>` keys); `47` `observations/*.yaml` (`24` `extends`, `18` both `extends` and `design`, `6` `extends` and `operational`, `15` `not-yet-tested`/`none`, `7` `agrees`, `1` `disagrees`, `0` `measured`, `0` `replicated`); `49` `gaps/*.md` (`50` files including `README.md`); `190` `dimensions.yaml` rows across `22` pillars (`13` `gap` rows, `review-plan` empty, `72` `avd-landing-zone` parameters = `58` mapped + `14` `notDimensions`); `70` checks in `method.json` (`v10`, `46` `gap` / `24` `warn`); `309` facts in `contracts/fact-register.json` (`v1`: `193` `built`, `110` `specified`, `6` `proposed`); `42` endpoints in `endpoints.yaml` (`3` lists, `4` `readAt` pins); `13` `gold-standards.yaml` entries (`9` `candidate`, `4` `baseline`, `0` `gold`, `1` `history[]` demotion on `rtt-to-region`); `7` benchmark profiles (`0` active corpus records; `10` quarantined `source: fixture` files in `tests/fixtures/evidence/legacy-c25/`); `17` checks in `scripts/check_all.py`; `29` banned vendor names in `tests/wording.json` across `580` tracked files (`563` text files scanned by `tests/check_wording.py`); `130` pinned `Azure/review-checklists` items; published releases on GitHub up through `v4.3.0` (`avd-current-state` `assess/PINS.json` pins `v4.3.0`).

| Axis | Automated today in `avd-assess` | Verified gaps / defects found by red team | Phase 1 disposition under `0039` |
|---|---|---|---|
| **1. Self-Expanding** | • `scripts/check_pins.py` + `.github/workflows/pins.yml` (weekly) checks Learn `git_commit_id`, GitHub paths, `bicep/main.bicep` params vs. `dimensions.yaml`, `Azure/review-checklists` IDs, and missing archives.<br>• `scripts/evidence_issue.py` + `.github/workflows/evidence-intake.yml` converts `accepted`+`evidence` `avd-assess-evidence/v1` issues into PRs. | • **`check_pins.py:109-111` fails open as drift on missing meta tags:** Missing `<meta name="git_commit_id">` evaluates `"" != pin` and reports drift instead of `fail` ("Could not check").<br>• **`check_pins.py:250` prints only a count** of unpinned checklist items (`not yet pinned: N`), not the IDs.<br>• **`evidence_issue.py:29,61`** accepts only `avd-assess-evidence/v1` IDs (not `C25` `bm-*` or `C11`); C25 schemas are closed, and unknown legacy metric names are the only unmapped valid-schema case.<br>• **`tests/wording.json`** still bans `29` vendor names until post-Half-A `0036` PR lands. | **In Phase 1 (deterministic):**<br>• Fix `check_pins.py` to fail closed on missing meta tag + emit structured JSON (`--json`) listing exact unpinned checklist IDs and `bicep` params.<br>• Open at most **1** repo-wide weekly rollup PR (`<= 10` items) with `TODO:` stubs for new checklist items / `bicep` params; report moved Learn pins & `endpoints.yaml` `readAt` checklists in the drift issue without touching `pin`/`read`/`readAt`.<br>• Keep `evidence_issue.py` refusing unknown legacy metrics with a fixed-text comment.<br>• Multi-vendor / `avd-hcl` / `signatures/` watches **excluded** (`0036` gate). |
| **2. Self-Optimizing** | • `scripts/build_benchmarks.py` aggregates `evidence/*/*.json` (`C25`) and computes run-level Welch's $t$, `df`, bootstrap 95% CI, Hedges' $g$, and Cliff's $\delta$.<br>• `tests/check_scoring.py` checks synthetic `C21` invariants.<br>• `tests/check_method.py:246-256` checks `gold` against `observations/*.yaml`. | • **`C1` Estate quarantine missing (`check_evidence.py:61-63,157-162,196-204`; `build_benchmarks.py:83-84`):** Public `evidence/` currently accepts `source: estate` with `consent: true` and `sampleSessionsBand: "3-9"` (missing `"10-25"` floor), allows self-declared `field-validated` at `replications >= 3` or `estate`, lacks `runRecordRef`/`rawArtifactSha256` on `estate`, and counts record `id`s (`>= 3`) instead of unlinkable estates (`>= 5` + $k$/$l$).<br>• **`C2` Circularity gap (`check_method.py:19,105-108,246-256`; `build_benchmarks.py:77-79,270-279`):** `gold` checks YAML fields rather than `corpus.json`; `MEASURED_EVIDENCE_URL` doesn't require repo-pinned `evidence/`; duplicate `runRecordRef`s or `rawArtifactSha256`s or single-batch slices aren't refused.<br>• **`C3` Undeclared optimize rules & multiplicity:** `gold-standards.yaml` lacks numeric bounds/comparators/C25 keys; `40` simultaneous CIs at $n=5$ yield high uncorrected false-positive rates.<br>• **`H3` No evaluator in `avd-assess`:** `tests/fixtures/scoring/` doesn't exist and `avd-assess` must not re-implement `avd-current-state`'s rule engine. | **Prerequisites (`C1`/`C2`) in separate PR first; Optimize PRs deferred:**<br>• Phase 1 adds only an **informational** weight-sensitivity table (`[1,2,3]`, `[1,3,9]`, `[1,1,1]`) over existing synthetic vectors in `tests/check_scoring.py` (no PRs, no `method.json` edits, no fixture curation).<br>• All corpus-to-`gold-standards.yaml` / `observations/` / baseline proposals wait for a separate **post-Half-B MADR** after `C1`/`C2` land, a checked human metric-mapping file exists, and `research-design.md` §3 pre-registers decision rules & multiplicity controls. |
| **3. Self-Pruning** | • `tools/diff_bundle.py` computes bundle bumps, enforces the 30-day `--history` deprecation gate, and checks `fact-register.json` `version` bumps.<br>• `scripts/build_index.py` parses `<!-- deprecated: ... -->` in `gaps/*.md`. | • **Current tree counts (`H4`):** `34` of `309` facts (`15` built, `13` specified, `6` proposed) aren't cited in `method.json`/`dimensions.yaml` (many are consumed externally); `144` of `1,093` claims appear uncited unless `gaps/*.md` (`39` claims), `security-review.yaml`, and `benchmarks/profiles.yaml` are included; `136` `proposed:` tokens (`60` distinct) have no creation date.<br>• `check_method.py:167-168` couples `fact-register.json` `version` to `method.json` `factRegister` (`diff_bundle.py:219-221`).<br>• Without `--history`, `diff_bundle.py:273-274` only warns.<br>• `check_pins.py:102,117` skip `deprecated` references. | **In Phase 1 (report-only):**<br>• Run a deterministic full-graph citation & hygiene scanner (`scripts/audit_hygiene.py`, covering `gaps/*.md`, `security-review.yaml`, and `benchmarks/profiles.yaml` too) and append candidate gap retirements, unreferenced claims/facts, and fixture-size metrics to the weekly issue report only.<br>• Bot **never** edits `fact-register.json`, bumps `version`, removes IDs, marks `deprecated`, or deletes fixtures. |

---

## 3. Prerequisite hardening PR (`avd-assess`, before enabling automation)

The following defects must be fixed in a separate human-reviewed `avd-assess` PR (and noted in `research-design.md` §3 for the `>= 3` vs `>= 5` pre-registration deviation) **before** any scheduled Phase 1 workflow merges:

1. **Enforce the `0035` estate quarantine (`C1`):**
   - Update `scripts/check_evidence.py`: refuse all `source: estate` `C25` records in public `evidence/` until an explicit maintainer-signed quarantine-clearance file exists; enforce `sampleSessionsBand != "1-2"` AND `!= "3-9"` (minimum `"10-25"`) on both `C25` and legacy `avd-assess-evidence/v1`; remove the self-declared `maturity: field-validated` and `replications >= 3` acceptance branches (`check_evidence.py:61-63`).
   - Update `scripts/build_benchmarks.py`: `_group_maturity()` must never return `"field-validated"` from public record counts (`estate_count >= 3`); `"field-validated"` requires an attested offline-quarantine clearance record confirming `>= 5` unlinkable distinct estates and $k \ge 3$ / $l \ge 2$ validation across all 7 quasi-identifiers.
2. **Enforce anti-circularity & independent replication (`C2`, `M4`):**
   - Update `scripts/build_benchmarks.py` and `scripts/check_evidence.py`: refuse duplicate `runRecordRef` or duplicate `rawArtifactSha256` within a group, and require `replicated` cells to span `>= 3` distinct `C17` batch/deployment identifiers across the `>= 5` runs.
   - Update `tests/check_method.py`: derive `gold` eligibility directly from `benchmarks/corpus.json` group maturity (`replicated` or `field-validated`) for the linked metric/cell (once a human-authored metric mapping exists), require `evidenceKind: measured` links to point to `https://github.com/avd-ops/avd-assess/blob/<40-hex>/evidence/...`, and keep `gold` blocked on any `disagrees` observation (`deprecated` observations excluded cleanly).
3. **Fix `check_pins.py` fail-closed & checklist listing (`H2`, `Q3`):**
   - In `scripts/check_pins.py:107-113` (`learn_one`), return `("fail", ...)` when `<meta name="git_commit_id">` is missing instead of comparing `"" != pin` and reporting drift; add a unit test in `tests/check_pin_check.py`.
   - Update `checklist_drift()` (`check_pins.py:210-216,250`) to emit the list of unpinned `Azure/review-checklists` IDs (never GUIDs) and add `--json <path>` output for the two-job workflow boundary.
4. **Informational sensitivity check (`H3`):**
   - Add an optional `--sensitivity` output mode to `tests/check_scoring.py` printing pillar scores and Spearman rank correlation across `[1,2,3]`, `[1,3,9]`, and `[1,1,1]` weightings over its existing synthetic outcome vectors (leaving `check_all.py` behavior unchanged).

---

## 4. Phase 1 architecture, triggers, and PR budget

### 4.1 Triggers (`T1`–`T3`)

| Trigger | Event & Schedule | Job 1: Read-Only Fetch / Analyze (`permissions: {}`) | Job 2: Network-Free Propose (`contents: write`, `pull-requests: write`, `issues: write`) |
|---|---|---|---|
| **T1. Weekly Pin & Hygiene Loop** | `schedule` (`cron: '17 6 * * 1'`) + `workflow_dispatch` | Runs `scripts/check_pins.py --archive --json drift.json --write-report report.md` + `scripts/audit_hygiene.py --json hygiene.json --append-report report.md`. Uploads `drift.json`, `hygiene.json`, and `report.md` as workflow artifacts. | Validates `drift.json` & `hygiene.json` against strict JSON Schemas; updates the single `Pin drift report` issue; runs `scripts/propose_expand.py --from-json drift.json --max-items 10` (offline) to open/refresh the single allowed stub PR when new unpinned checklist IDs exist. |
| **T2. Evidence Intake (Refusal-Only Unmapped Metric Notice)** | `issues: [labeled]` (`accepted` + `evidence` in `evidence-intake.yml`) | Runs existing `scripts/evidence_issue.py` + `scripts/check_all.py` (no `pull_request` trigger; no fork PR token exposure). | On known `metric ... isn't in the gold-standard registry` refusal, posts a fixed-text comment naming only the pattern-constrained `[a-z0-9-]+` metric ID and linking `gaps/evidence-intake.md`—**never** opens an `EXTRA_METRICS` PR. |
| **T3. Manual Scoring Sensitivity Check** | `workflow_dispatch` only | Runs `python3 tests/check_scoring.py --sensitivity` + `python3 scripts/build_benchmarks.py --check`. | Prints informational sensitivity table to workflow summary; opens **no** PRs and edits **no** files. |

### 4.2 PR budget & branch concurrency controls (`M5`, `H6`)

- **Strict cap:** At most **1 open maintenance PR** (`maintain/expand-rollup`) and **1 tracking issue** (`Pin drift report`) across the entire repository, plus `<= 10` new items per PR.
- **No overwriting human review (`H6`):** Before updating `maintain/expand-rollup`, Job 2 verifies that the remote branch has zero commits not authored by `github-actions[bot]` and zero pending/approved reviews. If a human has committed to the branch (e.g., filling `TODO:` text or moving pins/reviews), the bot **aborts branch push**, posts a comment on the PR/issue, and leaves the human commits untouched.
- **CI execution & merge safety (`H6`):** Job 2 runs `python3 scripts/check_all.py`, `python3 scripts/bundle/build_bundle.py --check`, and `tools/diff_bundle.py --history ...` locally before pushing. Because `GITHUB_TOKEN` PRs do not trigger `pull_request` workflows (`check.yml`), maintainers trigger `workflow_dispatch` on `check.yml` (or close/reopen the PR) so the 3-OS PowerShell Pester matrix runs as a required status check, and merge using `--match-head-commit` (confirming `check` is marked required in repository branch rulesets).

---

## 5. Phase 1 deterministic scripts & gates

### 5.1 Self-Expanding (`scripts/propose_expand.py`)

- **Allowed inputs:** Only schema-validated `drift.json` from Job 1 (Learn moved page IDs/dates, unpinned `Azure/review-checklists` short IDs + pillar/severity/Learn URL, new `avd-landing-zone/bicep/main.bicep` `param` names). Raw HTML/Markdown bodies from fetched pages are **never** persisted to artifacts, logs, or prompts.
- **Allowed writes (`references/`, `dimensions.yaml`, `gaps/` only):**
  - For up to `10` unpinned `review-checklists-avd` short IDs: append stub claim objects (`id: <ID>`, `says: "TODO: summarize <ID> in our own words"`, `kind: guidance`) only if the human-owned `review-checklists-avd.yaml` pin already matches head (or report in the drift issue when the checklist file itself needs pin review).
  - For new `avd-landing-zone` `param` names: because `tests/check_dimensions.py:121-126` requires `landingZone` params on rows to exist in `landingZone.parameters`, new `bicep` parameters at `main` HEAD stay **report-only in `Pin drift report`** for paired human `landingZone.commit` + `dimensions.yaml` updates.
  - Regenerates `index.json` / `map.json` via `scripts/build_index.py` if data files changed.
- **Forbidden writes:** Never modifies `pin`, `read`, `archive`, or `endpoints.yaml` `readAt` (`H2`), never touches `tests/wording.json` or adds third-party vendor names (`H7`), and never edits `contracts/fact-register.json`.

### 5.2 Self-Pruning (`scripts/audit_hygiene.py` — report-only in Phase 1)

Scans the **complete** repository citation graph and appends a `## Hygiene and pruning candidates` section to `report.md` (no PRs opened in Phase 1):

1. **Gap retirement candidates:** `gaps/*.md` and `dimensions.yaml` `standing: gap` rows where an existing non-deprecated `ref:` claim (`kind: published | prior`) covers the same `dimension` or `metric`.
2. **Full-graph uncited claims & facts:** Scans `dimensions.yaml`, `methods/*.md`, `method.json`, `baselines.yaml`, `use-cases.yaml`, `endpoints.yaml`, `observations/*.yaml`, `gold-standards.yaml`, `gaps/*.md`, `security-review.yaml`, and `benchmarks/profiles.yaml`. Lists uncited `references/` claims and uncited `fact-register.json` facts strictly as informational inventory (explicitly noting external family consumers may still read `C15` facts).
3. **Deprecated / contradicted cross-links:** `method.json` checks citing `deprecated` claims, `gold-standards.yaml` entries whose `claim` has a non-deprecated `disagrees` observation or `deprecated` reference, and `proposed:*` tokens in `dimensions.yaml` (using git-history introduction dates rather than guessing age).
4. **Fixture inventory:** File count and byte footprint of `tests/fixtures/` (`legacy-c25/`, `bundle/`, `evidence/`).

---

## 6. PR body format & `tools/diff_bundle.py` integration (`H1`, `M7`)

Because `avd-assess` already has attested GitHub releases (`v3.1.0`–`v4.3.0`, `M7`), Phase 1 PR generation always downloads and verifies the latest attested release bundle (`gh release download` + `gh attestation verify`) plus prior release bundles (`history/`), builds the candidate bundle from the PR tree, and runs:

```bash
python3 -I tools/diff_bundle.py "history/$prev" out/bundle --history history --json out/bump.json
```

If `history` is unavailable or `diff_bundle.py` exits non-zero (e.g., missing deprecation window), the workflow **fails closed** instead of downgrading to a warning (`H4`).

**Declaration-injection check (`H1`):**
- Every line of `diff_bundle.py` output embedded in the PR body MUST be prefixed with `> ` (blockquote) and stripped of any leading `BREAKING:` / `NOT-BREAKING:` tokens.
- A unit test asserts that no generated bot PR body matches `(?m)^\s*(BREAKING|NOT-BREAKING):`.
- **PR body sections:**
  1. `### Scope & Trigger` (`expand` deterministic stubs, workflow run URL, input JSON artifact SHA-256).
  2. `### Write-Set Verification` (git diff `--name-only` confirming changes reside strictly inside `references/`, `dimensions.yaml`, `gaps/`, and generated `index.json`/`map.json`).
  3. `### Bundle Impact (diff_bundle.py --history)` (computed SemVer bump and prefixed findings; human reviewer separately adds any `BREAKING:` / `NOT-BREAKING:` lines if needed).
  4. `### Checks` (`python3 scripts/check_all.py` + `python3 scripts/bundle/build_bundle.py --check` results, plus reminder to trigger `check.yml` via `workflow_dispatch` / close-reopen before merge).

*(Note: `.github/workflows/kb-capture.yml` exempts `github-actions[bot]`; enforcing the data-only write-set in Section 1.3 prevents bot PRs from touching code without relying on `kb-capture`.)*

---

## 7. Red-team review history & resolved sign-off gates

### 7.1 Adversarial review (Fable + Claude, 2026-12-13)

Reviewed `docs/0038-assess-self-maintenance` (`4f2b180`) against `avd-assess` `main` (`8c4bf36`). All **3 Critical**, **7 High**, **7 Medium**, and **3 Low** findings are folded into [Decision 0039](knowledge/decisions/0039-avd-assess-self-maintenance-loop.md) and Sections 1–6 above:

- **C1 (Estate quarantine missing + `>= 3` / record-ID counting):** Moved to mandatory pre-implementation PR (§3.1) blocking `source: estate` `C25` records, enforcing `"10-25"` minimum session bands, removing self-declared `field-validated`, and blocking `build_benchmarks.py` from computing `field-validated` from public record counts.
- **C2 (Circular `gold` YAML check + unverified `runRecordRef`s):** Moved to mandatory pre-implementation PR (§3.2) requiring corpus-backed `gold` eligibility, repo-pinned `evidence/` links, duplicate `runRecordRef`/`rawArtifactSha256` rejection, and `>= 3` distinct `C17` batches; automated Optimize PRs deferred out of `0039`.
- **C3 (Undeclared optimize rules & 40-test multiplicity):** Removed the 15% rule, `|cliffsDelta| >= 0.33` PR trigger, and baseline calibration from `0039`; deferred all optimization triggers to a post-Half-B MADR backed by a human metric mapping and pre-registered `research-design.md` §3 multiplicity plan.
- **H1 (`BREAKING:` / `NOT-BREAKING:` injection in `release.yml`):** Banned both prefixes from bot PR bodies, prefixed diff output (`> `), and added a generator test (§1.5, §6).
- **H2 (`pin`/`read`/`readAt` attestation bypass + `check_pins.py` fail-open on missing meta):** Bot forbidden from editing `pin`, `read`, `archive`, or `readAt`; `learn_one` fixed to return `fail` on missing `git_commit_id` (§1.5, §3.3).
- **H3 (`C21` discrimination audit creating a second validator or self-referential fixture set):** Removed `tests/fixtures/scoring/`, rule evaluation, and weight/severity PRs; narrowed to an informational `--sensitivity` table over existing synthetic vectors (§2, §3.4).
- **H4 (Premature prune breaking external consumers + missing `--history`):** Narrowed Phase 1 Prune to report-only over the complete citation graph (including `gaps/*.md`, `security-review.yaml`, `benchmarks/profiles.yaml`) and mandated `--history` on PR-time `diff_bundle.py` (§5.2, §6).
- **H5 (Write tokens + LLM secrets near untrusted inputs):** Eliminated all LLM calls/secrets in Actions, removed `pull_request` write triggers, and split fetch (`permissions: {}`) from propose (§1.2, §1.4, §4.1).
- **H6 (`--force-with-lease` overwriting human commits + `check.yml` gap):** Bot aborts if human commits or reviews exist on the branch, merges use `--match-head-commit`, and `workflow_dispatch` / close-reopen + required `check` status are documented (§4.2).
- **H7 (`0030`/`0034`/`0036` gating):** Clarified `0039`'s relation to `0030`/`0034` and removed `T4` / `--multi-vendor` flags completely (§1, `0039` §1).
- **M1–M7 & L1–L3:** Kept `evidence_issue.py` refusing unknown legacy metrics with fixed-text comments (`M1`); dropped runtime copy-detector/LLM diff claims (`M2`); renumbered `0038` -> `0039` (`M3`); required `>= 3` distinct `C17` batches (`M4`); enforced 1 open PR + 1 issue + 10-item cap (`M5`); enforced data-only write-set independent of `kb-capture` bot exemption (`M6`); used `v4.3.0`+ `--history` baseline (`M7`); fixed `check_pins.py` network/read-only rules (`L1`), CLI names (`L2`), Section 2 verified numbers, and non-deprecated `disagrees` wording (`L3`).

### 7.2 Resolved sign-off decisions (ready for maintainer confirmation)

1. **LLM boundary:** Phase 1 is 100% deterministic (`TODO:` placeholders); zero LLM calls or secrets in Actions.
2. **`evidence_issue.py` unmapped metrics:** Keep refusing; emit a fixed-text comment naming only `[a-z0-9-]+` metric IDs and `gaps/evidence-intake.md`.
3. **Checklist rollup scope:** One weekly PR, hard cap `10` items, IDs only, `TODO:` claim stubs only (requires `check_pins.py` to list unpinned IDs first).
4. **`endpoints.yaml` cadence:** Pin and `readAt` continue moving together by human PR only; bot never writes `pin`, `read`, or `readAt`.
5. **Diff baseline:** Diff against the latest attested GitHub release (`v4.3.0`+) with `--history`, failing closed if history is missing, with all diff output `> `-prefixed and zero declaration tokens.

### 7.3 Pre-implementation gates (must pass before workflow code)

- Maintainer approves [Decision 0039](knowledge/decisions/0039-avd-assess-self-maintenance-loop.md) and this specification.
- Separate `avd-assess` prerequisite PR (§3) lands, plus the `research-design.md` §3 note documenting the `>= 3` to `>= 5` pre-registration fix.
- `check` workflow is verified as a required status check on `avd-assess` `main`.
- `scripts/propose_expand.py` and `scripts/audit_hygiene.py` pass offline unit tests (declaration refusal, write-set allowlist, and human-commit abort).
