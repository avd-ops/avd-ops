---
title: "0087. Keep the upstream map a graph with search on top, and wire blog and deterministic intake to it"
summary: ""
topic: "decisions"
status: "accepted"
canonical: https://avd-ops.dev/docs/decisions/0087-upstream-map-graph-search-and-blog-sot.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/decisions/0087-upstream-map-graph-search-and-blog-sot.md
---

# 0087. Keep the upstream map a graph with search on top, and wire blog and deterministic intake to it

Keep `avd-toolkit/standards/` as the citation graph for checks, blog research, and deterministic intake, using search only as a cited helper without adding a third search tool or graph database.

## Context and Problem Statement

Merged report [assess-map-graph-vs-rag.md](https://github.com/avd-ops/avd-ops/blob/main/docs/assess-map-graph-vs-rag.md) found hybrid search misses 39% of true map links, while pin drift, blog research, and intake checks have diverged.

In `avd-toolkit/standards/` (baseline `fb8e558`), hiding existing map links and ranking 1,305 claims across the 195 source-backed rows (of 205 total rows) yielded top-10 recall of 55% BM25, 57% `BAAI/bge-small-en-v1.5`, and 61% reciprocal rank fusion (RRF), recovering all true links for only 43 of 195 rows. The same report documented 9 concrete gaps across `avd-toolkit/standards/` and `avd-ops/brain/estate_rag/`:

- **Freshness gaps:** `avd-toolkit` lacked a restored weekly `pins.yml` workflow after [Decision 0084](0084-consolidate-org-to-three-active-repos-and-archive-vault.md) consolidation, `standards/tests/check_pins_workflow.py` skipped when missing, and 2 Microsoft Learn pins drifted (`avd-service-limits`, `nat-gateway`).
- **Baseline drift:** All 10 pinned `caf-avd-*` references are `deprecated: true` and redirect upstream (while 9 `waf-*` references remain `deprecated: false`), leaving `H2.2` without a stable CAF denominator.
- **Tier 1 pin honesty:** `brain/estate_rag/tier1/tier1-pins.json` carried repeating-byte placeholder SHA-256 digests (`0101...`, `0202...`, `0303...`, `1111...`) for unimported packages while executing a stdlib concept-hash embedder.
- **Blog SOT gap:** `.claude/skills/avd-ops-blog-fact-check/SKILL.md` and `.github/instructions/docs-kb.instructions.md` still pointed at archived `avd-assess` and did not require querying the graph before external research or writing newly verified findings back.
- **Deterministic intake gap:** `interrogation-pack.json` compiles from `constraints.yaml`, `interrogation-aggregates.yaml`, `interrogation-questions.yaml`, and `use-cases.yaml`, but nothing checked it against `deprecated: true` refs (`q-pool-type` still cites deprecated `ref:caf-avd-assess#persona-to-host-pool`), `dimensions.yaml` (80 `intake` dimensions vs 22 questions), unbound constraint fields (14 of 32), or `C19 avd-intake/v2` scope mapping coverage.

Number `0086` is reserved by open PR `avd-ops#607`; this record takes `0087` and lands directly as `accepted` following maintainer in-session approval.

## Considered Options

Three options were evaluated using [assess-map-graph-vs-rag.md](https://github.com/avd-ops/avd-ops/blob/main/docs/assess-map-graph-vs-rag.md) and an internal 3-lens red-team review.

- **Option 1 — Replace the graph with RAG or a vector store:** Simplifies ingest, but loses deterministic ID provenance and misses 39% of true links in top-10 RRF retrieval. Rejected.
- **Option 2 — Introduce a graph database (e.g., Neo4j) or a third search engine:** Adds operational, licensing, and hosting complexity beyond the `$0`/offline constraint while the entire corpus fits cleanly in flat YAML/JSON (~1,305 claims, 205 rows). Rejected.
- **Option 3 — Keep the graph as the record, improve existing search as a helper, and wire blog and deterministic intake into the graph SOT (chosen):** Preserves deterministic provenance, adds zero new search tools or graph databases, restores mechanical freshness and intake scorecards in `avd-toolkit`, and makes `avd-ops/brain/estate_rag/` pins honest.

## Decision Outcome

Adopt Option 3 under six binding rules, an append-only `H2.2` thesis amendment, honest stdlib Tier 1 pins, and phased repeatability verification gates.

### Binding Architecture Rules

Six rules govern how checks, search tools, blog posts, and deterministic intake interact with `avd-toolkit/standards/`:

1. **Graph by ID for deterministic outputs:** Any check, score, build setting, or generated rule pack reads `avd-toolkit/standards/` by explicit ID (`ref:`, `obs:`, `gap:`, `dim:`) — never from a search result (Phase 2 adds a static import guard).
2. **Cited search or honest abstention:** Any answer surfaced by search cites a supporting `ref:`, `obs:`, `gap:`, or `dim:` ID that exists in the pinned map, or explicitly states nothing was found.
3. **Human PR review for new links:** Search may propose a candidate link, claim, or observation, but a human reviews it in a pull request before it counts as part of the graph.
4. **Two search tools only:** Improve the two existing search tools — `avd-toolkit/standards/tools/assess_query.py` and `avd-ops/brain/estate_rag/` — without adding a third search tool or a graph database.
5. **Bidirectional blog-to-graph SOT:** Before running fresh external research for any deep-dive or landscape post in `docs/blog/`, authors query `avd-toolkit/standards/` (`assess_query.py`, `index.json`, `references/`, `observations/`, `gaps/`) to reuse already-pinned claims. Every newly verified Microsoft Learn or GitHub citation, contradiction pair, sovereign-cloud boundary, empirical finding, or unverified gap discovered during drafting or fact-checking is written back into `avd-toolkit/standards/` via a companion PR (or tracked issue when deferred). Deep-dive posts may declare optional inline-array `standardsRefs` front matter (syntax-validated and existence-checked against the pinned `site/data/standards/index.json` snapshot via `loadValidStandardsIds()` and `validateStandardsRefsExist()` in `scripts/site/build-blog.mjs` and `tests/blog.test.mjs`, rejecting unknown and deprecated IDs).
6. **Deterministic Design Intake wiring and mechanical scorecard:** Building on [Decision 0062](0062-deterministic-design-interrogation-engine.md) and [Decision 0065](0065-cross-repo-interrogation-integration.md), `interrogation-pack.json` compiles strictly from pinned `avd-toolkit/standards/` records with zero broken claims and zero newly deprecated citations. `standards/scripts/audit_intake_health.py` runs in `check_all.py` and weekly `pins.yml` (reporting to `avd-toolkit#1`) to fail closed on missing or newly deprecated pack citations and mechanically report bound constraint fields (`18/32` baseline), `dimensions.yaml` intake coverage (`80` intake dimensions), `C19 avd-intake/v2` scope mapping gaps, `use-cases.yaml` persona parity, and `retailRateSnapshot` freshness.

### `H2.2` Yardstick Amendment

Because all 10 `caf-avd-*` references are `deprecated: true` and redirect upstream (while 9 `waf-*` references remain `deprecated: false`), the locked `WAF AVD + CAF AVD` denominator in [thesis.md](https://github.com/avd-ops/avd-ops/blob/main/docs/thesis/thesis.md) (§3 H2.2, §8, §10) and [research-design.md](https://github.com/avd-ops/avd-ops/blob/main/docs/thesis/research-design.md) (§1 H2.2) is amended via append-only dated blockquote (preserving locked bodies verbatim) to use versioned, SHA-256-hashed external corpora already pinned in `avd-toolkit/standards/references/`:

- **AVD Review Checklist** (`review-checklists-avd`, 130 items)
- **Microsoft APRL AVD advisories** (active-only snapshot pinned at commit SHA excluding upstream-disabled items: 4 active items in `aprl-desktop-virtualization` + 23 active items in `aprl-specialized-avd` = **27 active items**, frozen by manifest hash so later upstream disables cannot silently shrink the denominator)

Checklist and APRL coverage percentages are reported **separately** (never pooled) to disclose APRL's Reliability-only scope and `0/27` baseline coverage, alongside legacy CAF status until Phase 2 freezes the hashed manifest. See matching amendment in [research-design.md](https://github.com/avd-ops/avd-ops/blob/main/docs/thesis/research-design.md).

### Honest Tier 1 Pins (`brain/estate_rag/`)

`brain/estate_rag/tier1/tier1-pins.json` drops repeating-byte placeholder hashes (`0101...`, `0202...`, `0303...`, `1111...`), sets top-level `backendKind: "stdlib-concept-hash"` and `status: "experimental-stdlib-placeholder"` with `packages: []` (leaving C36 `$defs.tier1Config` `models[0]` strictly unchanged at its 8 allowed keys), and binds `artifactSha256` to a canonical, OS-independent digest over `embed_text_stdlib()` parameters, weights, token regex, `DEFAULT_MIN_COSINE`, `dimensions`, and `_CONCEPT_CLUSTERS`. `verify_tier1_supply_chain()` rejects 1/2/4/8-char repeating and ascending `0123456789abcdef`x4 placeholder digests, validates `backendKind` against a closed enum (`stdlib-concept-hash`, `onnx-sqlite-vec`), enforces `packages == []` for `stdlib-concept-hash`, enforces **non-empty** `packages` with full lockfile coverage for `onnx-sqlite-vec`, and recomputes `embeddingConfigSha256`. The C36 v1 `engineTier` wire enum (`tier-1-onnx-vec`) remains backward-compatible and emits warning `TIER1_STDLIB_EMBEDDER` documenting the active stdlib backend.

### Phase 1 Deliverables and Phase 2 Repeatability Gates

Phase 1 ships as two `$0`-spend PRs — **PR A (`avd-ops`)** (this ADR, thesis amendments, blog-to-graph SOT wiring, and honest Tier 1 pins) and **PR B (`avd-toolkit`)** (exact-pinned `standards/requirements.txt`, restored 4-job privilege-separated weekly `.github/workflows/pins.yml` with top-level `permissions: {}`, zero `pull_request_target`, ephemeral push auth, and sanitized reporting targeting `avd-toolkit#1`, fail-closed `check_pins_workflow.py`, monorepo script hardening, `audit_intake_health.py`, and refreshing drifted `avd-service-limits` and `nat-gateway` pins).

Repeatability gates (§5.1 delivered in Phase 1; §5.2–§5.5 and intake closure in Phase 2):

- **§5.1 Deterministic builds (Phase 1 delivered; hash-lock optional in Phase 2):** Exact-pinned `standards/requirements.txt` (`PyYAML==6.0.5`, `jsonschema==4.26.0`) and byte-identical double-build bundle SHA-256 verification ship in PR B; transitive `--require-hashes` locking is tracked for Phase 2.
- **§5.2 Reader agreement:** Any 30-row cold cross-family AI pass is strictly a **pilot packet sanity check** (not a confirmatory inter-rater pass, due to shared Learn training data), constrained to prepaid subscription quota with zero PAYG spend (no PAYG fallback without a separate owner-approved PR). Human confirmatory IRR aligns with [Decision 0059](0059-formal-validation-mathematics-and-reproducibility.md) using Krippendorff's alpha: ordinal alpha for ordered `L0`–`L3` levels, and set-distance (MASI/Jaccard) or nominal/binary per-pair alpha for closed multi-label map links, with reported 95% confidence intervals.
- **§5.3 Fixed-corpus coverage:** Materialize the hashed H2.2 corpus manifest (active-only disabled-item policy + dedup crosswalk), replace the 23 retired CAF map citations (including `q-pool-type`), align the 55 FederalAVD rows / 56 checks, and link the 33 unlinked checks and 36 readable rows.
- **§5.4 Weekly drift cadence:** `pins.yml` surfaces upstream drift within 7 days on `avd-toolkit#1` with `retention-days: 35` baseline artifacts and ISO-week-rotated archive checks.
- **§5.5 Search reliability:** Separate answerable recall and negative counts; expand `brain/estate_rag` negative-only abstention tests from 5 to **>= 59 independent in-domain AVD unanswerable queries** (Phase 2 Track C ships 64 in-domain queries with **0 false answers** across `tier-0-fts5`, `tier-0-linear`, and `tier-1-onnx-vec` for an exact one-sided 95% Clopper-Pearson upper bound of `4.57% < 5%`, aligning `query.py` OR/linear fallback to `_TOKEN_RE` token overlap and deduplicating single-cluster amplification in `tier1_vec.py` `search_vec_sidecar()` without regressing `25/25` answerable recall; 300 with 0 false answers targets `< 1%`).
- **Intake closure (Phase 2):** Bind the 14 unbound `constraints.yaml` fields in `interrogation-questions.yaml`, reconcile `C19 avd-intake/v2` scope mappings, unify `use-cases.yaml` personas and `retailRateSnapshot` with `avd-inspect`'s pricing catalog, repoint `avd-inspect`'s `../avd-assess/tools/interrogate.py` parity probe to `../avd-toolkit/standards/tools/interrogate.py`, add an automated pack-sync script, and ship end-to-end `C11 -> C19 v2 -> C21 / deploy-config/v2` golden scenarios.

## Consequences

This decision keeps deterministic provenance strict and closes freshness and honesty gaps without new infrastructure or spend.

- **Positive:** Checks, builds, blog facts, and deterministic intake share one versioned citation graph (`avd-toolkit/standards/`), eliminating duplicate research and silent prose-only drift.
- **Positive:** Honest Tier 1 pins remove misleading placeholder digests while preserving `$0` offline CI and C36 v1 wire compatibility.
- **Positive:** Weekly `pins.yml` + `audit_intake_health.py` turn drift, missing claims, deprecated pack citations, and unbound intake fields into automated signals on `avd-toolkit#1`.
- **Negative / trade-off:** Writers must run a graph-first lookup and file a companion `avd-toolkit` PR (or issue) when new facts are verified during blog drafting.
- **Negative / trade-off:** `standardsRefs` existence checking in `avd-ops` validates against the pinned `site/data/standards/index.json` snapshot, which must be refreshed via `build-standards.mjs --pin` after `avd-toolkit/standards/` updates (the legacy `q-pool-type` grandfather carve-out was retired once `avd-toolkit#44` replaced all 23 CAF citations).

## Verification

Run offline checks in both repositories (plus the live pin check for the two refreshed Learn refs) before merge and keep weekly `pins.yml` reporting green on `avd-toolkit#1`.

- **`avd-ops` (PR A):** `py -3 .claude/skills/avd-ops-pr-ship/scripts/pr_preflight.py --fix`, `py -3 scripts/kb/validate.py`, `py -3 -m unittest discover -s scripts/kb`, `py -3 -m unittest discover -s brain/estate_rag/tests`, `node --test "tests/*.test.mjs"`, and `py -3 scripts/ops/test_workflow_skills.py`.
- **`avd-toolkit` (PR B, offline):** `cd standards && py -3 scripts/check_all.py` (including fail-closed `tests/check_pins_workflow.py` and `scripts/audit_intake_health.py`), `py -3 scripts/bundle/build_bundle.py --check`, double-build SHA-256 identity check, and `py -3 workbench/scripts/check_workflows.py --public .github/workflows/pins.yml .github/workflows/ci-gate.yml .github/workflows/release-standards.yml`.
- **`avd-toolkit` (PR B, live pin check):** `check_pins.learn_one_detailed` returning `unchanged` / `ok` for `avd-service-limits` and `nat-gateway`.
