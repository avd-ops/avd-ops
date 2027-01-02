# Technical Specification: Evidence and Swarm Learning-Capture Skills

Status: accepted (`2026-12-29`; architecture spec for [Decision 0091](knowledge/decisions/0091-evidence-and-swarm-learn-skills.md); renumbered from duplicate `0079`; revised after 1 internal 3-lens red-team + 1 cold external xAI Grok review).

> Community research project. Use at your own risk. No warranty. Built on personal time for research and learning; not affiliated with, endorsed by, or supported by the author's employer or Microsoft. Test in a dedicated lab subscription and tenant first.

This specification defines the human-invoked **learning-capture skills** across [`avd-assess`](knowledge/repos/avd-assess.md), [`avd-benchmark`](knowledge/repos/avd-benchmark.md), and [`avd-swarm`](knowledge/repos/avd-swarm.md), plus the 9th read-only `learn` MCP Prompt in `avd-swarm-mcp`. It complements [Decision 0039](knowledge/decisions/0039-avd-assess-self-maintenance-loop.md) (`avd-assess` bounded deterministic maintenance), [Decision 0041](knowledge/decisions/0041-platform-agnostic-dual-ended-benchmark.md) (dual-ended benchmark `C25`), [Decision 0056](knowledge/decisions/0056-ci-policy-reforms-and-staged-repo-consolidation.md) (post-fold KB location in `avd-ops`), [Decision 0057](knowledge/decisions/0057-m365-copilot-tier1-integration.md) (`avd-swarm-mcp` boundaries), and [Decision 0059](knowledge/decisions/0059-formal-validation-mathematics-and-reproducibility.md) (formal validation math and `N = 7` default paired floor).

---

## 1. Purpose, Scope, and Non-Negotiable Invariants

1. **Human-invoked capture, not autonomous self-modification.** Both `evidence-learn` and `swarm-learn` are invoked explicitly by an operator after a completed benchmark run, lab finding, resolved triage incident, or operator correction. Neither runs on a schedule, merges PRs, or modifies live Azure resources. Every durable change lands on a branch via PR merged by the repository owner (CODEOWNERS / branch protection enforced for all learn paths, not only protected-path edits).
2. **Offline deterministic preflights (`$0`); host-LLM skill invocations disclosed.** The deterministic Python preflight helpers execute strictly offline with zero Azure ARM, Resource Graph, Microsoft Graph, or LLM API calls (`$0` API cost). The sole permitted network call is a single read-only GitHub `gh repo view` visibility check when routing to `$AVD_PRIVATE_REPO` (all other `gh` write subcommands are forbidden inside skills/preflights). Because Azure Cloud Shell carries ambient Azure credentials, run preflights with Azure env vars unset. Invoking the skills themselves inside an interactive agent session consumes host-LLM tokens or included Copilot Chat limits.
3. **Zero cross-repo auto-edits or remote issue/PR writes.** Each skill writes only inside its own repository (or writes a sanitized handoff stub locally under `handoff/` / stdout for the operator to review and open manually in the sibling repository). No skill calls `gh issue create`, `gh pr create`, or pushes to a sibling repository.
4. **Fail-closed public-safety firewall (`$AVD_PRIVATE_REPO` trust anchor).** Default every capture to **blocked**; permit a public write only when every field matches an explicit public schema and passes the shared NFKC-normalized leak scanner (bodies, filenames, branch name, commit message, PR title/body). Free-text lab/incident notes containing host names, FQDNs, Azure resource IDs, UPN-like labels, tenant/subscription/object IDs, emails, IPs (including mapped/integer/octal forms), secrets, or private operational notes are treated as estate data and blocked from public repos. Secrets (SAS, bearer, GitHub tokens, private keys, connection strings, storage keys) are forbidden in **both** public and private repos. When `swarm-learn` routes estate-specific output to `$AVD_PRIVATE_REPO`, `preflight_swarm_learn.py` MUST:
   - Validate `$AVD_PRIVATE_REPO` matches `^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$` (no leading `-`, no URLs/whitespace).
   - Verify `GH_HOST` is unset/`github.com` (or explicitly pinned).
   - Invoke `gh repo view --json nameWithOwner,id,visibility,isFork,viewerPermission -- <owner/repo>` via `subprocess.run(..., shell=False)`.
   - Parse strict JSON as a single object and assert: `data["visibility"] == "PRIVATE"`, case-folded `data["nameWithOwner"] == pinned_repo`, `data["isFork"] is False`, and `data["viewerPermission"] in {"ADMIN", "MAINTAIN"}` (rejecting `PUBLIC`, `INTERNAL`, forks, contractor repos, substrings, errors, or malformed JSON).
   - Bind to the destination checkout's canonical symlink-free `git remote get-url origin` and re-run the check immediately before push (TOCTOU protection, recording node `id` and content SHA-256 in the PR body).
5. **Portable stdlib-only Python (`Guardrail 6`) & Centralize-First reuse (`Guardrail 8`).** Both preflight helpers (`scripts/preflight_evidence_learn.py` in `avd-assess`, `scripts/preflight_swarm_learn.py` in `avd-swarm`) use Python standard library only. Rather than duplicating regex scanners across repos, reuse/extend `avd-ops/scripts/ops/scan_issue_leaks.py` (stdlib, adding IPv6/canonical IP, GitHub token, private key, FQDN, resource ID, non-ASCII, and smuggling-character checks) as the shared contract baseline — recording any vendored snapshot pin per ADR 0046 §1.
6. **Unicode smuggling, comment-directive, and release-declaration guards (ADR 0039).** Reject Unicode bidi controls, zero-width chars, Unicode Tag smuggling (`U+E0000–U+E007F`), mid-file BOMs, C0/C1 control chars (outside `\n`/`\t`), and HTML/Markdown comment override directives across drafted files, handoff stubs, and PR bodies; strip ANSI/control sequences before printing Capture Previews. Normalize CRLF and strip invisible characters before checking PR text, rejecting `BREAKING:` / `NOT-BREAKING:` tokens anywhere in generated PR text (including inside blockquotes or with spaces/mixed case before `:`) via one shared check aligned with ADR 0039 / `assess-self-maintenance-spec.md` §1.5.
7. **Hash-bound 1-screen Capture Preview & size caps.** Neither skill writes target files until its preflight prints a compact 1-screen preview (target paths, classification, dedup/merge-base append-only status, leak-scan verdict, ADR 0039/0059 readiness or protected-path escalations, estimated Actions/ACA/LLM cost where relevant, verification commands) and emits a SHA-256 preview nonce bound to the exact staged payload bytes. A second confirm step (requiring an explicit interactive TTY confirmation passing `--confirm-sha256 <nonce>` — never auto-answered by the drafting agent) authorizes the write, followed by re-running preflight post-write before commit. Cap individual new files at `64 KiB` and total added bytes per learn PR (e.g., `256 KiB`; binary/raw-log dumps rejected).

---

## 2. Repo Ownership and Topology (Co-Located by Lane)

Skills live in the repository owning each schema, validator, and review gate, following the Agent Skills (`agentskills.io`, Apache-2.0) layout (`.claude/skills/<name>/SKILL.md` plus optional scripts/references).

| Repository | Skill / Surface | Role | Path Protection Note |
| :--- | :--- | :--- | :--- |
| `avd-assess` | `.claude/skills/evidence-learn/` + `scripts/preflight_evidence_learn.py` | Canonical evidence-library learning skill (`C25` for `platform == "avd"`, `observations/`, `gaps/`, `references/`). | Standard PR with `check_all.py`, `audit_hygiene.py`, `build_bundle.py --check`, `diff_bundle.py --history`, `tools/verify_math.py`. |
| `avd-benchmark` | `.claude/skills/benchmark-learn/SKILL.md` | Thin export-handoff pointer (mirroring only the thin-pointer `SKILL.md` pattern — not routing sandbox runs to superseded `avd-landing-zone` scripts per ADR 0066). Verifies `Test-AvdBenchmarkResult` (`scripts/AvdBenchmark.psm1`), blocks non-AVD `C25` exports (incl. Win365 `ExternalAttach`), emits a 1-line passive `lifecycleAttestation` closeout status, and hands the path + digest to `evidence-learn`. | Zero duplicated `avd-assess` schema logic; `evidence-learn` independently recomputes the SHA-256 digest on the opened file handle. |
| `avd-swarm` | `.claude/skills/swarm-learn/` + `scripts/preflight_swarm_learn.py` + `avd-swarm-mcp` 9th Prompt (`learn`) | Canonical operational capture skill (append-only `evals/`, new read-only manual `runbooks/`, escalated protected-path proposals) and read-only MCP Prompt. | **Verified gap (Step 3 prereq):** live `governance/protected-paths.yml` (`baeb3d68`) protects `.claude/**` but currently **omits** `mcp_server/**` and `spikes/**`. Step 3 must add `mcp_server/**` (and `spikes/s1a/agent_api/mcp_tool_server.py` if still used) to `protected-paths.yml` *before* shipping the `learn` prompt. Invoking `swarm-learn` never edits any protected path. |
| `avd-ops` | ADR 0079, `docs/learn-skills-spec.md`, `docs/knowledge/sources/learn-skills-prior-art.md`, `docs/knowledge/agents/README.md` | Platform governance record, prior-art record, and **sole canonical public operational KB sink (`avd-ops/docs/knowledge/`)**. | `avd-second-brain` is archived (ADR 0056) and forbidden; `avd-ops/brain/knowledge/` is **not** a second public learn sink. |

---

## 3. `evidence-learn` Design (`avd-assess` + `avd-benchmark` Pointer)

### 3.1 Accepted Inputs

1. **Structured `C25` (`avd-benchmark-result/v2`) artifact** with `platform == "avd"`, validated by `Test-AvdBenchmarkResult` in `avd-benchmark` (via `benchmark-learn`).
2. **Neutral `euc-benchmark-run/v2` artifact:** Projected into `C25` **only** when `platform == "avd"`. Non-AVD platforms (`windows365`, `citrix-daas`, `omnissa-horizon`, `parallels-ras`, `local`, `x-*`) are hard-blocked from `C25` `evidence/**/*.json`; non-`ExternalAttach` notes may be reviewed only as explicit non-`C25` `lab-finding` drafts where permitted. Windows 365 `ExternalAttach` is **excluded across all lanes and targets** (`evidence/`, `observations/`, `gaps/`, and handoff stubs) until a later ADR explicitly names destination paths.
3. **Raw lab/sandbox post-mortem notes or upstream documentation discoveries** mapped to an existing `ref:`, `obs:`, or `gap:` identifier with a concrete, falsifiable reproduction note (treated as estate data and blocked from public repos unless every field passes the public schema + leak scanner).

### 3.2 Write-Set Matrix (ADR 0039 & ADR 0059 Aligned)

| Category | Exact Paths | Allowed Action & Hard Constraints |
| :--- | :--- | :--- |
| **May draft (after preview + confirm)** | `evidence/**/*.json` | `C25` only; `platform == "avd"` only; `source != "estate"` AND `source != "fixture"` (quarantine enforced); Windows 365 `ExternalAttach` hard-blocked everywhere; explicit ordered `sampleSessionsBand` enum rank check (estate minimum `"10-25"`, never lexicographic `"3-9" > "10-25"`; sandbox/lab runs record `n` / `quantileMethod` / right-censoring per ADR 0059 rather than misapplying estate privacy bands); checks `batchId`, `lifecycleAttestation`, `telemetryIntegrity` (`kql-tdigest`), `predicatesSha256`; dedups recursively across `evidence/**/*.json` on `runRecordRef`, recomputed `rawArtifactSha256`, `pairedBaselineId`, and a canonical normalized payload SHA-256. |
| **May draft (after preview + confirm)** | `observations/*.yaml` | Must cite `ref:`/`gap:` and carry a falsifiable repro note (no `agrees`/`disagrees` verdicts against `gap:` claims). **Two-PR rule for `evidenceKind: measured`:** PR 1 merges `evidence/**/*.json` to the default branch to mint an immutable 40-hex commit SHA; PR 2 pins `observations/*.yaml` to `https://github.com/avd-ops/avd-assess/blob/<40-hex>/evidence/...` (verified ancestor of the default branch matching in-repo bytes) — deferred for ADR 0039 Optimize claims until C1/C2, metric mapping, multiplicity plan, and replicated cells exist. |
| **May draft (after preview + confirm)** | `gaps/*.md` | Updates or new gap entries. **Gap retirement** requires citing a non-deprecated published `ref:` claim (never unpinned notes or `agrees`/`disagrees` against a `gap:`). |
| **May draft (after preview + confirm)** | `references/*.yaml` | Own-words summary only; zero copied vendor text; no unlicensed code. Any edit to `pin`, `read`, or `archive` **fails closed** unless an explicit human re-read attestation flag/marker is supplied (aligned with `tests/check_endpoints.py`). |
| **Regenerated outputs only** | `index.json`, `map.json`, `benchmarks/corpus.json` | Hand edits **hard-fail**. Changes allowed only when `preflight_evidence_learn.py` invokes `scripts/build_index.py` and `scripts/build_benchmarks.py` and the diff matches their output. |
| **Strictly report-only (NEVER edited)** | `gold-standards.yaml`, `baselines.yaml`, `method.json`, `contracts/fact-register.json`, `endpoints.yaml` (`readAt`), `tests/wording.json`, `scripts/**`, `tests/**`, `.github/**` | Explicit hard-fail in preflight (including `scripts/**` so a capture cannot modify its own enforcer). Skill prints a read-only readiness summary aligned with **ADR 0059** (default `N = 7` paired runs, `N = 8` for tie-resilient `m <= 3` Holm, `N = 6` single-primary zero-tie budget trials; ACM v1.1 independent-team/independent-setup PR attestation notes; `>= 5` records / `>= 3` `batchId`s / unique hashes / `lifecycleAttestation` machine checks). |

### 3.3 Deterministic Preflight (`scripts/preflight_evidence_learn.py`)

Stdlib-only script invoked before writing (and re-run post-write before commit) in `avd-assess`:

1. **Input classification & independent digest check:** Detects `c25-artifact`, `euc-v2`, or `lab-finding`. Recomputes `rawArtifactSha256` (lowercase hex SHA-256) directly from the opened no-follow file handle and **refuses** on mismatch, missing file, or caller-only hash.
2. **Quarantine, platform, band, math & dedup gates:**
   - Rejects `source: estate` and `source: fixture` in public `evidence/**/*.json`.
   - Rejects non-AVD `C25` exports (`platform != "avd"`), and rejects Windows 365 `ExternalAttach` across **all** targets (`evidence/`, `observations/`, `gaps/`, handoff stubs).
   - Evaluates `sampleSessionsBand` with an explicit ordered enum map (`{"1-2": 0, "3-9": 1, "10-25": 2, "25-50": 3, "50+": 4}`, rejecting missing/unknown values); distinguishes estate privacy floors (`>= "10-25"`, `sampleHostsBand >= "3-9"`) from sandbox/lab ADR 0059 statistical floors (`n`, `quantileMethod`, right-censoring).
   - Checks ADR 0059 integrity fields (`batchId`, `lifecycleAttestation`, `telemetryIntegrity`, `predicatesSha256`).
   - Dedup-scans `evidence/**/*.json` recursively on `runRecordRef`, recomputed `rawArtifactSha256`, `pairedBaselineId`, and canonical normalized JSON payload SHA-256.
3. **Anti-slop / grounding gate:** Rejects `lab-finding` drafts lacking a mapped `ref:`/`obs:`/`gap:` ID or falsifiable repro note; blocks `agrees`/`disagrees` against `gap:` claims; blocks gap retirements lacking a non-deprecated published `ref:` claim; blocks `references/*.yaml` `pin`/`read`/`archive` diffs lacking explicit human re-read attestation.
4. **Shared leak, smuggling & banned-word scan:** Uses the hardened stdlib leak scanner (NFKC normalization, canonical IPv4/IPv6/mapped/integer/octal, GUIDs, emails, FQDNs, Azure resource IDs, UPNs, SAS/bearer/GitHub tokens/private keys/connection strings/storage keys, local paths, non-ASCII/`ALLOWED_DOMAINS` (`assess.avd-ops.dev`), Unicode bidi/zero-width/Tag `U+E0000–U+E007F`/C0-C1/mid-file BOM/HTML-comment overrides, `repos.json` banned terms, and dynamic `tests/wording.json` load) across file bodies, filenames, branch name, commit message, and PR title/body.
5. **Write-set & declaration-injection hard-fail:** Rejects any target outside the allowed write set — explicitly including **`scripts/**`**, `tests/**`, `.github/**`, `gold-standards.yaml`, `baselines.yaml`, `method.json`, `contracts/fact-register.json`, `endpoints.yaml`, and hand edits to `index.json`/`map.json`/`benchmarks/corpus.json` — and rejects `BREAKING:`/`NOT-BREAKING:` tokens anywhere in generated PR text after CRLF/invisible-char normalization.
6. **Hash-bound 1-screen Capture Preview + verification checklist:** Prints target paths, recomputed hash, dedup verdict, leak-scan status, ADR 0059 paired-floor readiness report, passive `lifecycleAttestation` closeout line, preview confirmation nonce (`--confirm-sha256`), and required post-write checks: `check_evidence.py`, `build_index.py`, `build_benchmarks.py`, `audit_hygiene.py`, `tools/verify_math.py`, `scripts/bundle/build_bundle.py --check`, `tools/diff_bundle.py --history`, and `check_all.py`.

### 3.4 `benchmark-learn` Thin Pointer (`avd-benchmark`)

`avd-benchmark/.claude/skills/benchmark-learn/SKILL.md` contains no duplicate schema parser or `avd-assess` write logic. It:
1. Confirms the candidate result passes `Test-AvdBenchmarkResult` (`scripts/AvdBenchmark.psm1`).
2. Blocks Windows 365 `ExternalAttach` and any `platform != "avd"` bundle from `C25` export (routing non-`ExternalAttach` notes only as raw `lab-finding` candidates if otherwise public-safe).
3. Prints a 1-line passive teardown closeout status read strictly from the local artifact's `lifecycleAttestation` field (or a static checklist reminder if absent — zero Azure calls or teardown mutations).
4. Hands the validated JSON path and SHA-256 digest to `avd-assess/.claude/skills/evidence-learn/`, where `preflight_evidence_learn.py` independently recomputes the hash.

---

## 4. `swarm-learn` Design (`avd-swarm` + `avd-swarm-mcp`)

### 4.1 Accepted Inputs

1. Resolved triage or incident sessions (with observed root cause and verified outcome).
2. Operator corrections or false-positive dismissals.
3. Voice/UX (`buddy-voice.yml`) or RAG grounding misses.
4. Post-mortem diagnostic runbook gaps.

### 4.2 Write-Set Matrix (`governance/protected-paths.yml` & `runbook.py` Aligned)

> **Human-PR boundary note:** Live `avd-swarm/scripts/check_agent_pr.py` (L81–L83) returns `[]` unless the PR/commit author matches `governance/protected-paths.yml` `agents:` (`avd-swarm-improve[bot]`, `avd-swarm-scribe[bot]`). It does **not** guard human-authored `swarm-learn` PRs; enforcement comes from `preflight_swarm_learn.py`, CI checks, and CODEOWNERS/branch protection.

| Category | Destination / Paths | Allowed Action & Hard Constraints |
| :--- | :--- | :--- |
| **Direct safe target (PR in `avd-swarm`)** | `evals/agents/**`, `evals/rag/**`, `evals/voice/**` (excluding `evals/baselines/**` and `evals/voice/stance_cases.yml`) | **Strictly append-only vs. default-branch merge-base (`origin/main`).** Preflight rejects `M/D/R/C/T` statuses on existing files, duplicate case IDs, edits to runners/thresholds/fixtures/baselines, and requires proof that new regression cases fail on merge-base and pass on candidate. Per-case byte cap enforced (no binaries/raw logs; `spikes/s1a/evals/**` stays untouched). |
| **Direct safe target (PR in `avd-swarm`)** | `runbooks/<known-agent>/<single-segment>.md` *(new files only)* | **Existing runbooks are completely frozen (including body text).** New files must pass `realpath` confinement under `runbooks/<agent>/` for an agent already in `governance/allowlists/` (rejecting `..`, symlinks, junctions, ADS, UNC, extra segments). Must set `trigger: {manual: true, runMode: read-only}` (`schedule`/`alert` additions escalate as protected-path proposals alongside `templates/workflows/runbooks.yml`). `expect[].onFail` defaults to 0-token `report` (`investigate` requires explicit preview confirmation). May reference **only** existing `governance/allowlists/<agent>.yml` tools and `catalog/kql/catalog.yml` entries with explicit `tablePlan: analytics` and `maxScanGb` ceiling (`basic`, `auxiliary`, or missing `tablePlan` rejected — `check_runbooks.py` does not currently validate these). Forbids `proposes:`, enforces per-new-runbook `budget.tokensUsd` ceiling (e.g., `$0.50` matching `runbooks/hosts/agent-unhealthy.md`), and prints aggregate daily scheduled `tokensUsd` total. |
| **Canonical public KB handoff (local stub only)** | Local `handoff/` draft targeting **`avd-ops/docs/knowledge/`** | Sole canonical public KB sink. Written locally (never `gh issue create` / `gh pr create`), built from an allowlisted field set (no raw source prose copied), and leak-scanned before display. `avd-second-brain` and `avd-ops/brain/knowledge/` are forbidden sinks. |
| **Estate-specific private route** | `$AVD_PRIVATE_REPO` | Permitted **only** after §1.4's strict pinned-owner JSON verification (`visibility == "PRIVATE"`, `isFork is False`, `viewerPermission in {"ADMIN","MAINTAIN"}`, `git remote` binding, pre-push re-check). Secrets still forbidden. |
| **Escalated protected-path proposal (NEVER edited)** | `governance/**`, `catalog/kql/**`, `catalog/actions/**`, `remediate/**`, `gate/**`, `gateway/**`, `mcp_server/**` *(Step 3 prereq to add)*, `spikes/**` *(Step 3 prereq to add)*, `runner/**`, `adapters/**`, `buddy/**`, `contracts/**`, `notifications/**`, `observer/**`, `.claude/**`, `.github/**`, `templates/**`, `evals/baselines/**`, `evals/voice/stance_cases.yml`, `scripts/check_*.py`, `scripts/check-no-ids.sh`, `scripts/public-ids.txt`, `scripts/tests/**`, `scripts/voice_check.py`, `CLAUDE.md`, `AGENTS.md`, `GEMINI.md`, `CODEOWNERS`, `LICENSE` | Emits a separate flagged local proposal artifact for maintainer review. Never bundled into a routine `swarm-learn` PR. |

### 4.3 Anti-Slop Gate & Deterministic Preflight (`scripts/preflight_swarm_learn.py`)

Stdlib-only script invoked before writing (and re-run post-write before commit) in `avd-swarm`:

1. **Signal-quality & `pure-kb-lesson` gate:** Requires an observed failure/correction **plus** at least one append-only `evals/` regression case (with recorded pre-fix-fail / post-fix-pass delta). `pure-kb-lesson` (`no-eval`) is allowed **strictly** for `avd-ops/docs/knowledge/` handoff-only captures (never alongside `runbooks/` or `evals/`), requires a closed justification enum (`upstream-doc-fact` | `architecture-convention` | `operator-glossary` | `cost-note`) plus a minimum rationale length (e.g., `>= 40` chars), and prints prominently in the Capture Preview.
2. **Authoritative `protected-paths.yml` sidecar (no partial YAML parser):** Reads a checked-in JSON sidecar generated from `governance/protected-paths.yml` by CI using `yaml.safe_load` — failing closed if the sidecar is missing or its SHA-256 disagrees with a fresh CI-parser hash. Never ships a hand-rolled YAML subset parser. Matches normalized POSIX `realpath` paths case-folded (rejecting symlinks, junctions, ADS, UNC).
3. **Merge-base append-only `evals/` check:** Diffs against the default-branch merge-base (`origin/main`), rejecting `M/D/R/C/T` on existing files, duplicate case IDs, edits to `evals/baselines/**` / `evals/voice/stance_cases.yml` / runners / thresholds, binaries, and oversized cases.
4. **Fail-closed runbook check:** Rejects edits to any existing runbook (front matter or body), malformed/duplicate-key front matter, `trigger.runMode != "read-only"`, `schedule`/`alert` triggers, `proposes:`, non-`analytics` or missing-`tablePlan`/`maxScanGb` KQL IDs, unallowlisted tools, and `budget.tokensUsd` exceeding the per-new-runbook ceiling. Defers final structural checks to `scripts/check_runbooks.py` and `scripts/check_timelock.py`.
5. **Shared leak, smuggling & GUID parity scan:** Reuses the shared stdlib leak scanner (§1.5–§1.6) alongside `scripts/check-no-ids.sh` parity (noting `check-no-ids.sh` scans **GUIDs only** against `scripts/public-ids.txt`, so the shared scanner covers emails, canonical IPs, FQDNs, resource IDs, tokens, secrets, smuggling chars, and `repos.json` banned terms).
6. **Pinned `$AVD_PRIVATE_REPO` trust-anchor check:** Enforces §1.4 (strict JSON object parsing, `nameWithOwner`, `id`, `visibility == "PRIVATE"`, `isFork is False`, `viewerPermission`, `GH_HOST`, `git remote` binding, pre-push re-check).
7. **Hash-bound 1-screen Capture Preview:** Prints direct targets, `evals/` append/delta status (or `pure-kb-lesson` line), escalated proposals, public/private verdict, estimated Actions/ACA/LLM cost (plus aggregate daily `tokensUsd`), leak/declaration checks, `--confirm-sha256` nonce, and post-write checks: `scripts/check_runbooks.py`, `scripts/check-no-ids.sh`, `scripts/check_agent_pr.py`, `scripts/check_timelock.py`, `scripts/voice_check.py`, and unit tests.

---

## 5. Cross-Lane Handoff and `avd-swarm-mcp` 9th Read-Only Prompt (`learn`)

### 5.1 Cross-Lane Detection (Local Allowlisted Stubs Only)

- `evidence-learn` flags operational symptoms (agent health silence, KQL anomalies, runbook misses) as a local `handoff/` stub for `avd-swarm`.
- `swarm-learn` flags sizing/density observations, benchmark metric gaps, or vendor-doc discrepancies as a local `handoff/` stub for `avd-assess`.
- Handoff stubs are constructed strictly from an **allowlisted field set** (never copying raw source prose), run through the §1.4/§1.6 fail-closed scanner (reject-and-block, never redact-and-send), and never invoke cross-repo writes or `gh issue/pr create`.

### 5.2 `avd-swarm-mcp` Extension — 9th Read-Only MCP Prompt (`learn`)

- **Tool surface remains frozen:** Live `avd-swarm/docs/mcp-server-spec.md` §4 defines a **12-tool positive allowlist** (expanded from 11 by `avd_workload_model` per ADR 0074 Wave 3; ADR 0057 / `agents/README.md` noted 11 pre-Wave-3). That allowlist remains strictly frozen — zero new tools, zero repo/git writes, zero Azure/ARM/LA/`avd_evidence_query_metered` calls.
- **Prompt catalog expands from 8 to 9:** Add `learn` alongside `assess`, `deploy`, `triage`, `benchmark`, `optimize`, `redteam`, `cost`, and `why`. `/halt` remains intentionally excluded.
- **Strict argument schema (`additionalProperties: false`, zero unframed free text):**
  - `lane`: required enum `["evidence", "swarm", "both"]`.
  - `source_kind`: required enum `["benchmark-run", "triage-incident", "operator-correction", "lab-finding"]`.
  - `target_id`: optional string matching dot-free `^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$` (rejects leading `-` flag injection, `.`/`..`, Windows reserved names `CON`/`PRN`/`AUX`/`NUL`/`COM1–9`/`LPT1–9`, paths, whitespace, control chars, bidi/zero-width; passed only as an argv element if echoed in CLI examples).
- **Auth, context, metering & protocol conformance:**
  - Bound to `avd-swarm/docs/mcp-server-spec.md` §3 caller/OAuth matrix (`interactive-harness` `azp`/`appid`, `isPerson: false`, `Mcp.Tools.Harness.Read` or `Mcp.Tools.ReadWrite`) and kill-switch HTTP status codes (`403` / `halt-agents`, `503` / fail-closed `halt-all` or unreadable flag; `run` and `halt-actions` return the static checklist only). Because Mode A treats callers as `interactive-harness` (`isPerson: false`), the prompt is marked **manual-operator-only** guidance and performs zero writes.
  - **Static checklist only (default context empty):** Returns a static, bounded (`maxBytes` cap, e.g., `16 KiB`) capture checklist and local skill invocation template — **zero** repo-file echoing, triage transcripts, or estate data. Any future context extension requires an allowlisted schema, `(tid, oid)` ownership check, `egress.py` redaction/HMAC scrubbing, and Ghost Trap exclusion (`avd-security-canary=true`, ADR 0047).
  - Honors dual-revision MCP protocol rules: stateless `2026-07-28` primary (`Mcp-Method: prompts/get`, lowercase `=?base64?...?=` `Mcp-Name` matching `learn`, `resultType: "complete"`, `cacheScope: "private"`, `ttlMs: 0`) plus legacy `2025-11-25` / `2025-06-18`, with Mode B per-`oid` and per-`(oid, prompt)` rate limits.
  - Strips NFKC anomalies, bidi/zero-width chars, Unicode Tag smuggling (`U+E0000–U+E007F`), and C0/C1 controls, and escapes delimiter tags inside `<untrusted_avd_data nonce="<hex>">...</untrusted_avd_data nonce="<hex>">`.

---

## 6. Prior Art and Upstream Validation

Checked `2026-12-29` across `agentskills`, `anthropics`, `modelcontextprotocol`, `microsoft`, `github`, and `avd-ops` KB (`scripts/kb/prior_art.py`) for repo-native agent learning-capture skills (`SKILL.md` + stdlib preflight) and read-only MCP Prompts. See [learn-skills-prior-art.md](knowledge/sources/learn-skills-prior-art.md).

| Source / Repo | License | Freshness / Spec | Verdict | Impact on Design |
| :--- | :--- | :--- | :--- | :--- |
| `agentskills/agentskills` (`agentskills.io`) | Apache-2.0 | `2026-11-04` | Adopt | Standard directory layout (`SKILL.md`, `scripts/`, `references/`) and YAML frontmatter (`name`, `description`, `compatibility`) portable across coding agents |
| `modelcontextprotocol/modelcontextprotocol` | Standard spec reference (no code copied) | `2026-07-28` stateless primary (`2025-11-25`/`2025-06-18` legacy) | Interop | Wire contract for `avd-swarm-mcp`'s 9th read-only `learn` MCP Prompt (`prompts/get`, `Mcp-Method`/`Mcp-Name`, kill-switch enforced) |
| `nickprignano/2ndbrain` | Apache-2.0 | Adopted in `credits.json` | Adopt | Existing KB format, `scripts/kb/` validators, and `kb-capture` hooks reused for public KB lessons |
| `microsoft/skills` & `microsoft/azure-skills` | MIT | `2026-12-28` / `2026-12-29` | Reference / Interop | Official Azure SDK/scenario skills; no AVD `C25` evidence quarantine or `avd-swarm` protected-path runbook/eval governance |
| `microsoft/SkillOpt` | MIT | `2026-12-29` | Watch / Borrow Pattern | Trajectory-driven text-space optimizer; automated self-modification excluded under ADR 0039/0053 |
| `github/awesome-copilot` & `anthropics/claude-plugins-official` | MIT / Apache-2.0 | `2026-12-29` / `2026-12-25` | Borrow Pattern | Packaging conventions for repo-hosted `.claude/skills/` and cross-harness discovery |
| `rohitg00/pro-workflow` | No `LICENSE` | `2026-12-27` | Exclude (License) | Excluded per licensing guardrail; zero code or text copied |

- **Why Build?** No active permissive upstream combines `avd-assess`'s ADR 0039/0059 `C25`/`source: estate` quarantine and report-only `gold-standards.yaml` gates with `avd-swarm`'s `protected-paths.yml` escalation, merge-base append-only `evals/` capture, pinned `$AVD_PRIVATE_REPO` visibility firewall, and kill-switch-enforced MCP Prompt (`learn`).
- **Re-check Trigger:** Agent Skills spec major bump, MCP specification revision beyond `2026-07-28`, ADR 0039 post-Half-B Optimize MADR, or `> 30` days plus a new runtime/automation surface.

---

## 7. Staged Rollout, Rollback, and Verification Matrix

Step 3 preflight verifies ADR 0079 is `accepted` and Step 2's preflight/tests are merged on `avd-assess` default branch before enabling cross-lane handoffs.

| Step | Repo(s) | Deliverables | Required Verification | Rollback / Quarantine |
| :--- | :--- | :--- | :--- | :--- |
| **Step 1 (this spec)** | `avd-ops` | ADR 0079 (`proposed`), `docs/learn-skills-spec.md`, `docs/knowledge/sources/learn-skills-prior-art.md`, `docs/knowledge/agents/README.md`, `credits.json`. | 1 internal 3-lens red-team (`model="pro"`) + 1 cold external Grok review (done); `node scripts/site/apply-shell.mjs`, `build-credits.mjs`, `kb/build.py`, `build-docs.mjs`, `kb/validate.py`, `unittest discover -s scripts/kb`, `scripts/ops/check_hygiene.py`, `node --test "tests/*.test.mjs"`. Pause for owner approval. | Revert Step 1 PR; zero runtime impact. |
| **Step 2** | `avd-assess` + `avd-benchmark` | `avd-assess/.claude/skills/evidence-learn/SKILL.md` + stdlib `scripts/preflight_evidence_learn.py` + unit tests; `avd-benchmark/.claude/skills/benchmark-learn/SKILL.md` pointer. | Positive + negative tests: `source: estate`/`fixture`, `platform != "avd"`, Win365 `ExternalAttach` across ALL targets, ordered `sampleSessionsBand` (`"3-9" < "10-25"`), recomputed `rawArtifactSha256` mismatch, recursive `evidence/**/*.json` + `pairedBaselineId` + canonical-hash dedup, `scripts/**` + `gold-standards.yaml` hard-fail, `references/` attestation refusal, smuggling/IP/FQDN/GUID/token/banned-word leaks, `BREAKING:` injection, `build_bundle.py --check`, `diff_bundle.py --history`, `tools/verify_math.py`, `check_all.py`, `audit_hygiene.py`. | Remove skill/preflight PR; quarantine bad `evidence/` records via `history[]`/`diff_bundle.py` (never rewrite merged commit SHAs). |
| **Step 3** | `avd-swarm` | Prereq PR adding `mcp_server/**` + `spikes/**` to `governance/protected-paths.yml` + CI-generated JSON sidecar; `swarm-learn` skill + `scripts/preflight_swarm_learn.py` + tests; 9th `learn` MCP Prompt + conformance tests; `docs/mcp-server-spec.md` update (8 -> 9 prompts). | Tests: missing/stale sidecar fail-closed, merge-base append-only `evals/` (`M/D/R/C/T`, dup ID, baselines/stance_cases excluded, red->green delta), existing runbook body edit refusal, `realpath`/traversal/Windows reserved names, `trigger.runMode: read-only`, `manual: true`, `onFail`, `tablePlan: analytics` + `maxScanGb`, `budget.tokensUsd` ceiling, `pure-kb-lesson` restriction, pinned `$AVD_PRIVATE_REPO` JSON object/`isFork`/`viewerPermission`/remote/pre-push checks, `check_runbooks.py`, `check-no-ids.sh`, `check_agent_pr.py`, `check_timelock.py`, `voice_check.py`; MCP tests for frozen 12-tool allowlist, HTTP `403`/`503` kill switch, dot-free `target_id`, static checklist + `maxBytes`, `2026-07-28` headers + nonce escaping. | Revert `learn` prompt entry (restores 8 prompts); for leaked/bad append-only `evals/` entries, mark quarantined via tombstone status field and rotate/purge history if a secret leaked. |

---

## 8. Red-Team Review History (`2026-12-29`, 1+1 Cap Complete)

Reviewed Step 1 drafts via **1** internal 3-lens `red-team-workflow` (`model="pro"`, 20 deduplicated items: `0 CRITICAL, 12 HIGH, 5 MEDIUM, 3 LOW`) and **1** independent cold external xAI Grok review (`grok-4.7`, `2 CRITICAL, 10 HIGH, 7 MEDIUM, 3 LOW`; `tool_calls: 0`). Key verified fixes folded into §§1–7 above:

- **Live `avd-swarm` repo gaps confirmed:** `governance/protected-paths.yml` (`baeb3d68`) omits `mcp_server/**` and `spikes/**` (added as Step 3 prereq); `runner/avd_runner/runbook.py` (`9b41fdfb`) defines `RUN_MODES = ("read-only", "propose")` and `ON_FAIL = ("investigate", "report")` (fixed from conflated `runMode: investigate|report`); `check_agent_pr.py` returns `[]` for human-authored PRs; `check-no-ids.sh` checks GUIDs only; `check_runbooks.py` does not check `tablePlan`/`maxScanGb`.
- **Public-safety & `$AVD_PRIVATE_REPO` hardening:** Fixed `gh repo view --json` object shape (`visibility == "PRIVATE"`), added `nameWithOwner`/`id`/`isFork`/`viewerPermission`/`GH_HOST`/`git remote` binding + pre-push re-check, expanded shared leak scanner baseline (`scan_issue_leaks.py`) with canonical IP/FQDN/resource ID/GitHub token/private key/Unicode smuggling/comment/ANSI checks, and rejected `BREAKING:`/`NOT-BREAKING:` tokens anywhere after normalization.
- **Evidence & math rigor:** Added explicit ordered `sampleSessionsBand` enum rank check (fixing lexicographic `"3-9" > "10-25"`), `platform == "avd"` gate + Win365 `ExternalAttach` block across all targets, recomputed `rawArtifactSha256`, recursive `evidence/**/*.json` + canonical hash dedup, explicit `scripts/**` hard-fail, two-PR `evidenceKind: measured` pinning, ADR 0059 `N = 7`/`N = 8`/`N = 6` + integrity fields + `tools/verify_math.py`, and `references/` attestation refusal.
- **Operational/cost & MCP hardening:** Restricted routine `swarm-learn` runbooks to `trigger: {manual: true, runMode: read-only}` with `onFail: report` default, `tablePlan: analytics`, `maxScanGb`, and `budget.tokensUsd` ceiling; required CI-generated `protected-paths.yml` JSON sidecar (no partial YAML parser), merge-base append-only `evals/` + `evals/baselines/**`/`stance_cases.yml` exclusion, `pure-kb-lesson` scoping, sole canonical `avd-ops/docs/knowledge/` sink, local `handoff/` stubs, hash-bound preview confirmation, per-file byte caps, passive `lifecycleAttestation`, rollback/quarantine plans, dot-free `target_id`, static-checklist-only `learn` prompt with HTTP `403`/`503` + `maxBytes` + rate limits, `disclaimer.json` phrasing, and reconciled `12`-tool MCP allowlist note.
- **Noted cross-repo follow-up (outside Step 1 scope):** `docs/knowledge/agents/README.md` line 86 still mentions ADR 0057's pre-Wave-3 `11-tool allowlist`; Step 1 notes the `11 -> 12` evolution in `learn-skills-spec.md` and ADR 0079 without rewriting historical ADR 0057 prose.
