# Organizational Second Brain Architecture Across `avd-ops`, `avd-assess`, and Adopter Vaults

- **Status:** Accepted (Phase 1 active under [Decision 0049](knowledge/decisions/0049-organizational-second-brain-architecture.md); `avd-second-brain` runtime tooling remains frozen under [Decision 0034](knowledge/decisions/0034-consolidate-control-planes-and-park-layers.md) until Half A clears)
- **Date:** 2026-12-20
- **Scope:** Three complementary angles: `avd-ops` (public project brain) + `avd-assess` (public community SOT map) + `avd-private` (private adopter estate brain)

> Personal research project. Provided "as is", without warranty of any kind. Not affiliated with, endorsed by, or supported by the author's employer, Liquidware, ServiceNow, or Microsoft.

This specification stitches together the project's existing knowledge systems (`2ndbrain` Markdown KB, `avd-assess` citation graph, `avd-current-state` sensors, `avd-ops` docs graph, and the adopter `avd-private` estate vault) into one coherent implementation of Meta's **Organizational Second Brain** architecture across **three distinct scopes** — without adding databases, vector stores, or opaque LLM memory.

---

## 1. Vision and Three-Angle Four-Pillar Mapping

Meta's organizational second brain separates **what an organization knows** (structured, human-auditable Git files) from **how agents and engineers reason** (composable recipes), **how correctness is proven** (automated regression evaluations), and **how tribal expertise compounds** (a closed feedback loop).

In `avd-ops`, the exact same four pillars operate across **three angles**:

```text
  External SOT (Microsoft Learn, Review Checklists, WAF, FinOps, GitHub specs)
                                      │
                           pin & summarize (no copy)
                                      ▼
       ┌─────────────────────────────────────────────────────────────┐
       │  Angle 2: avd-assess (Public Community Domain Brain)        │
       │  Pinned SOT map: ref:/obs:/gap:, routing.yaml, recipes/,    │
       │  llms.txt, method.json, C11/C15/C19-C35 contracts           │
       └──────────────────────────────┬──────────────────────────────┘
                                      │ pinned bundles & contracts
                                      ▼
  ┌──────────────────────────┐        ┌──────────────────────────────────────┐
  │ Angle 1: avd-ops         │ govern │ Angle 3: avd-private (Private Vault) │
  │ (Public Project Brain)   ├───────►│ Tenant memory: snapshots, drift/,    │
  │ ADRs, L0 KB/pin graphs,  │        │ health-history/, routing.yaml,       │
  │ docs/brain/, guardrails  │◄───────┤ recipes/, ADRs, lessons/, runbooks/  │
  └──────────────────────────┘ promote└──────────────────────────────────────┘
     (public-safe PRs only)     (redacted obs:/known-errors PRs -> avd-assess
                                 and avd-second-brain)
```

| Pillar | Angle 1: `avd-ops` Project Brain (Public) | Angle 2: `avd-assess` Community SOT Map (Public) | Angle 3: Adopter `avd-private` Estate Brain (Private) |
|---|---|---|---|
| **1. Knowledge System** — *Position files* | Platform ADRs (`docs/knowledge/decisions/`), [guardrails](guardrails.md), governance specs | `methods/*.md`, `dimensions.yaml`, `gold-standards.yaml`, `baselines.yaml`, `security-review.yaml`, `endpoints.yaml`, `observations/*.yaml` | Estate ADRs (`decisions/ADR-*.md`), runbooks (`runbooks/`), accepted target state (`config/`), future `lifecycle/<env>.json` (`C18`) and `raid/raid.json` (`C36`) |
| **1. Knowledge System** — *Taxonomy & vocabulary* | [glossary](knowledge/concepts/glossary.md), `repos.json`, `docs/knowledge/schema/*.json` | `contracts/fact-register.json` (`C15`), `pillars.yaml`, `use-cases.yaml`, `contracts/cloud-environments.json` (`C26`), `gaps/*.md` | `glossary.md`, environment slugs (`environments/<env>/`), canonical dataset keys (`C1`, `C11`, `C21`) |
| **1. Knowledge System** — *Routing indexes* | `docs/brain/routing.yaml`, `llms.txt`, `site/docs/graph.json` | `routing.yaml` (intent -> `ref:`/`obs:`/`gap:` SOT map), `llms.txt`, `index.json`, `map.json` | `routing.yaml` (estate intent -> ADRs, environment docs, recipes, gateway checks) |
| **1. Knowledge System** — *Gateway files* | `scripts/kb/validate.py`, `graph_health.py`, `pin_graph.py`, `capture_check.py`, `family-check.mjs` | `method.json`, `contracts/` schemas + fail-open rules, `scripts/check_routing.py`, `audit_hygiene.py`, `check_evidence.py`, `tests/check_wording.py` | `scripts/check_vault_health.py`, leak scanners, blast-radius/reachability checks (`family-graph/v1`), promotion privacy firewall |
| **2. Reasoning Pipeline** — *Recipes* | `docs/brain/recipes/*.md` (vault setup, ADR+KB update, pin audit) | `recipes/*.md` (assess readiness, rightsize pool, security review, triage symptom to SOT, contribute SOT/observation) | `recipes/*.md` (daily triage, incident diagnosis, pre-change blast radius, promote lesson) |
| **3. Evaluation & Regression** — *Knowledge as software* | `validate.py`, `graph_health.py --check-routing`, `pin_graph.py`, `build-docs.mjs`, `tests/graph-health.test.mjs`, `docs/brain/evals/routing-golden.json` | `scripts/check_all.py` (19 checks including `tests/check_routing.py`, `evals/routing-golden.json`, `check_method.py`, `check_contracts.py`, `check_wording.py`, `check_bundle.py`) | `check_vault_health.py`, Pester tests for inventory/drift and estate graph provenance, promotion schema/privacy tests |
| **4. Self-Improvement Loop** — *Compounding memory* | `kb-curator`, `kb-freshness`, `kb-capture`, `pin_graph.py`, reviewed PRs | Weekly `pins.yml` + `audit_hygiene.py` (Decision 0039) + `evidence/` intake PRs (`C25`) + community `obs:` PRs | Daily snapshots -> count-delta `drift/` + `health-history/` -> `lessons/`, `decisions/`, `runbooks/` -> upward redacted `promote:` PRs to `avd-assess` and `avd-second-brain` |

Key invariant across all three angles: **models propose, deterministic gateways check, people approve, and Git is the only place knowledge becomes policy.**

---

## 2. Unified Information Graph (L0 / L1 / L2 Privacy Layers)

Rather than storing tenant topology in public schemas or flattening rich relationships into isolated Markdown folders, the family uses one typed node/edge model (`family-graph/v1`: nodes with `id`, `kind`, `label`, `source`; edges with `from`, `to`, `kind`, mandatory `source` provenance) stratified into three privacy layers:

| Layer | Contains | Built From | Storage Rule |
|---|---|---|---|
| **L0 — Public family & SOT graph** | `avd-ops` KB pages/decisions, `avd-assess` SOT citation graph (`ref:`, `obs:`, `gap:`, `C15`, `routing.yaml`), cross-repo `PINS.json` / `FOUNDATION-PINS.json` edges | Public repos at pinned commits (`docs/knowledge/`, `docs/brain/`, `avd-assess`, `repos.json` pin manifests) | Public CI checks and artifacts (`graph_health.py`, `pin_graph.py`, `audit_hygiene.py`, `check_routing.py`, `graph-health.mjs`) |
| **L1 — Private estate metadata** | Environments, daily snapshots, count-delta `drift/`, `health-history/`, findings, redacted `C11`/`C21`/`C24`, `routing.yaml`, `recipes/`, ADRs, lessons, runbooks, and `family-graph/v1` summaries | Adopter's `avd-private` vault and redacted `avd-current-state` outputs | Inside adopter's private `avd-private` repo only; never committed to any public repo |
| **L2 — Ephemeral live topology** | Full ARM/resource dependencies, RBAC role assignments, federated identities, session host to FSLogix share edges for blast-radius and root-cause traversal | Full `avd-current-state` collector/`rebuild/` package + live read-only RBAC/Graph reads | Ephemeral in-memory analysis at decision time; never weakens `C11`'s count-only privacy guarantee |

### Provenance over Heuristics

Every edge in L0, L1, and L2 carries a `source` pointer to the file, field, commit, or API read that proves it:

- `avd-assess` `routing.yaml` and `recipes/*.md` `sot_references` (`ref:`, `obs:`, `gap:`) and `method_checks` (`asm-*`) are verified directly against `index.json` and `method.json` by `scripts/check_routing.py` inside `scripts/check_all.py`.
- `decision-rule -> reads -> fact-field` edges in estate graphs MUST be derived from `avd-assess/method.json` (`checks[].facts[]`) when available, never silently regex-guessed from check IDs. Any temporary fallback heuristic must tag its edge source with `?inferred=true`.
- `repo -> pins -> source-repo` edges in `pin_graph.py` record exact manifest path, pinned commit, and pin lag against the upstream repo's local `HEAD` when checked out.
- `page -> links -> page` edges in `graph_health.py` surface orphans, unreachable pages, dead ends, top hubs, and non-decision guidance linking to superseded or deprecated decisions.

---

## 3. Canonical Adopter `avd-private` Vault Layout & Hygiene Rules

Adopter private companion repositories (`avd-private`, bootstrapped by `scripts/ops/Initialize-AvdPrivateRepo.ps1`) follow this canonical layout whether the vault lives under `vault/` (default for new repos) or at the repo root (detected automatically when `.brain/state.json` exists at the root):

```text
avd-private/
├── README.md
├── .gitignore                        # excludes *.key, .brain/facts.key, *.tfvars, *.tfstate, .env
├── runs/                             # C17 run journals, manifests, teardown proof
├── config/                           # private *.bicepparam, *.tfvars, policy exports
├── swarm/                            # optional avd-swarm config and runbooks (when unfrozen)
└── vault/                            # (or repo root when .brain/state.json is at root)
    ├── .brain/state.json             # ingest state
    ├── routing.yaml                  # deterministic intent -> position/recipe/gateway map
    ├── recipes/                      # composable reasoning workflows
    │   ├── README.md
    │   ├── daily-triage.md
    │   ├── diagnose-incident.md
    │   ├── pre-change-blast-radius.md
    │   └── promote-lesson.md
    ├── scripts/
    │   └── check_vault_health.py     # stdlib-only link, drift/, inbox/, routing, orphan check
    ├── glossary.md                   # estate-specific terms and acronyms
    ├── inbox/                        # HUMAN-ONLY quick-capture queue (emptied via /capture)
    ├── decisions/                    # ADR-NNNN-*.md (with future lifecycle-id link to C18)
    ├── runbooks/                     # repeatable remediation steps (resolves-checks frontmatter)
    ├── lessons/                      # real-run lessons with optional redacted promote: header
    ├── environments/
    │   └── <env>/
    │       ├── README.md             # generated status block + owners, purpose, known quirks
    │       ├── timeline.md           # ordered run/snapshot timeline
    │       ├── findings.md           # open/resolved FAIL & WARN findings
    │       ├── daily-health.md       # latest rolling health narrative
    │       ├── health-history/       # dated daily health archives (YYYY-MM-DD.md)
    │       ├── snapshots/            # condensed inventory & validation snapshots
    │       └── drift/                # snapshot-to-snapshot delta reports (always exists)
    ├── facts/                        # (Phase 2) filed C11 redacted snapshots
    ├── lifecycle/                    # (Phase 2) C18 why-records linked to ADRs via lifecycle-id
    └── raid/                         # (Phase 2) C36 avd-raid-log/v1 (reserved; see below)
```

### Vault Hygiene Rules

1. **`inbox/` stays human-only.** Automated daily health archives MUST go to `environments/<env>/health-history/YYYY-MM-DD.md`, never `inbox/`. `check_vault_health.py` fails when automated `health-*.md` files appear in `inbox/`.
2. **`drift/` always exists and never clobbers findings.** Every environment maintains a `drift/` directory so overview links resolve cleanly, and lightweight snapshot jobs emit count-delta drift files whenever counts change between consecutive snapshots. Snapshot writers MUST preserve existing open `FAIL`/`WARN` counts from `findings.md` and the latest validation run from `.brain/state.json`.
3. **One upward promotion bridge.** Lessons ready for public contribution carry a redacted `promote:` front-matter block checked for forbidden patterns (raw GUIDs, SAS tokens, IPs, emails, private repo names, internal batch IDs) before opening PRs to `avd-assess/observations/` or `avd-second-brain/docs/knowledge/troubleshooting/known-errors.yaml`.
4. **Zero-Actions default.** Following [Decision 0032](knowledge/decisions/0032-decouple-adopter-operations-from-github-actions.md), all core vault checks (`check_vault_health.py`, `Initialize-AvdPrivateRepo.ps1`) run locally or in Cloud Shell with zero required GitHub Actions minutes.

### Contract Numbering: Resolving the `C25` Collision

Earlier planning docs in `avd-second-brain` provisionally used `C25` for `avd-raid-log/v1`, while `avd-assess/contracts/` already assigned **`C25`** to `avd-benchmark-result/v1`. To eliminate ambiguity:

- **`C25`** remains **`avd-benchmark-result/v1`** (authoritative in `avd-assess/contracts/`).
- **`C36`** is reserved for **`avd-raid-log/v1`** (the estate-wide Risks, Assumptions, Issues, Dependencies, and Actions register linked by ID to `C18` lifecycle records). No schema lands until `avd-second-brain` unfreezes in Phase 2.

---

## 4. Phased Rollout (Respecting Decisions 0034 and 0039)

### Phase 1 — Active Now (Zero Unfreeze of Parked Repos)

- **Angle 1 (`avd-ops`):** Publish this spec and [Decision 0049](knowledge/decisions/0049-organizational-second-brain-architecture.md); dogfood `docs/brain/` (`routing.yaml`, `recipes/`, `evals/routing-golden.json`); ship centralized L0 `scripts/kb/graph_health.py` and `scripts/kb/pin_graph.py` (per [Decision 0046](knowledge/decisions/0046-centralized-script-and-report-guardrails.md)); upgrade `scripts/ops/Initialize-AvdPrivateRepo.ps1`.
- **Angle 2 (`avd-assess`):** Ship community SOT `routing.yaml`, 5 composable `recipes/`, `evals/routing-golden.json`, `llms.txt`, and `scripts/check_routing.py` (`tests/check_routing.py` wired into `scripts/check_all.py`) with zero changes to `avd-assess-bundle/v1`.
- **Angle 3 (Adopter `avd-private`):** Prove the full adopter vault layout live in the maintainer's private sandbox companion repo (human-only `inbox/`, count-delta `drift/`, preserved findings/validation state, `method.json`-backed `EstateGraph`, `routing.yaml`, `recipes/`, and `check_vault_health.py` in CI).

### Phase 2 — After Half A Clears and `avd-second-brain` Unfreezes

- Port `graph_health.py` into the shared `2ndbrain` template and `avd-second-brain` (`docs/knowledge/`).
- Extend `avd-second-brain/vault/avd_second_brain.ps1` to ingest `C11`, `C21`, `C24`, and `C18` alongside `C1` and `C35`.
- Author the **`C36` `avd-raid-log/v1`** schema and link vault ADRs via `lifecycle-id`.
- Consolidate lightweight daily Azure snapshots onto `avd-current-state`'s `-Mode Summary` / `-Light` producer.
- Wire `pin_graph.py` into scheduled cross-repo hygiene reporting once all active repos align their pin manifests.

---

## 5. Prior Art and Credits

- **Meta Engineering — Organizational Second Brain:** Separating structured, human-auditable knowledge files (position files, taxonomy, routing indexes, gateway files) from composable reasoning recipes, automated regression evaluations, and compounding feedback loops.
- **2ndbrain KB Format ([Decision 0001](knowledge/decisions/0001-adopt-the-2ndbrain-format.md)):** Plain-Markdown, front-matter, MADR 4, zero-LLM CI maintenance loops.
- **Decision 0039 ([Bounded Self-Maintenance for `avd-assess`](knowledge/decisions/0039-avd-assess-self-maintenance-loop.md)):** Deterministic citation-graph hygiene (`audit_hygiene.py`) and human-gated expansion PRs.
- **Obsidian / plain-Markdown estate vaults:** Git-versioned private memory readable directly by humans and coding agents without proprietary lock-in.
