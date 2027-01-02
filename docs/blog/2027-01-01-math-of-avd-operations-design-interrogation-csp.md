---
title: "The Math of AVD Operations, Part 2: Deterministic Design Interrogation as a Dynamic CSP"
date: "2027-01-01"
summary: "Formalizing AVD architecture intake (T6) as a zero-LLM dynamic CSP: Kleene K3 monotonicity, GAC vs. exact SAT separation, QuickXPlain/FastDiag priority repair, and fixed-floor cost subadditivity."
author: "Nick Prignano"
writtenBy: "Gemini"
assistedBy: ["Grok"]
category: "Math"
tags: ["math", "csp", "interrogation", "architecture", "reproducibility"]
repos: ["avd-ops", "avd-inspect", "avd-toolkit"]
series: "The Math of AVD Operations"
seriesPart: "2"
mathNote: "math/002-deterministic-design-interrogation-csp"
mathStatus: "verified-numeric"
---
# The Math of AVD Operations, Part 2: Deterministic Design Interrogation as a Dynamic CSP

Interactive architecture intake breaks under free-form LLM prompts: answers drift, `unknown` facts silently become defaults, and air-gapped teams cannot run it.

Decisions [0061](https://avd-ops.dev/docs/decisions/0061-scoped-design-analysis-methodology-and-constraint-engine.html) and [0062](https://avd-ops.dev/docs/decisions/0062-deterministic-design-interrogation-engine.html) replace open-ended prompting with a zero-LLM Dynamic Constraint Satisfaction Problem (DCSP) solver over three scopes (`est-*`, `sub-*`, `hp-*`). In [`M02`](https://github.com/avd-ops/avd-ops/blob/main/math/002-deterministic-design-interrogation-csp/paper.md), we formalize its proofs, check every witness offline with pure-stdlib Python, and reconcile the locked `T6` calibration sweep with live `scripts/interrogation/interrogate.py`.

> **Update (January 2, 2027):** Merged [PR #637](https://github.com/avd-ops/avd-ops/pull/637) hardened `scripts/interrogation/interrogate.py`, `constraints.yaml`, and `pricing.py` against ADRs 0061, 0062, 0065, and 0074 and updated `M02` `paper.md` §7; the January 1 derivations below remain intact, and the post-hardening reconciliation is logged in Corrections and updates below.

## Plain-language abstract

This note replaces free-form AI prompts with deterministic logic so identical AVD intake answers always produce the same checks, conflict explanations, and cost warnings.

- **What the math does:** Tracks `unknown` answers explicitly without guessing defaults, propagates platform rules to catch hidden contradictions early, isolates the smallest set of choices causing a conflict, and proves how splitting users across extra host pools adds fixed host and storage minimums.
- **Why it matters:** The intake engine runs completely offline with zero LLM drift, preserves confirmed decisions before relaxing guesses, and proves exact split-pool cost floors instead of relying on rules of thumb.
- **What it does not replace:** Live Azure validation or full bill-of-materials pricing—it checks logical feasibility and core host/storage floors before you spend money deploying.

## Why Strong Kleene (`K3`) beats default coercion

Keeping `unknown` and `undecided` outside platform domains prevents silent assumptions without stalling irrelevant branches.

Every variable $v \in V$ ranges over finite platform options $D_{\text{std}}(v)$, while epistemic meta-states $E = \{\text{unknown}, \text{undecided}\}$ map to $\mathbf{U}$ in Strong Kleene ($K_3$) logic. Strict atomic comparisons return $\mathbf{U}$ whenever an operand is missing or in $E$, while compound connectives short-circuit on definite values:

$$\mathbf{F} \land_{K_3} \mathbf{U} = \mathbf{F}, \qquad \mathbf{T} \lor_{K_3} \mathbf{U} = \mathbf{T}, \qquad \mathbf{F} \to_{K_3} \mathbf{U} = \mathbf{T}$$

Under the Kleene information order $\mathbf{U} \sqsubseteq \mathbf{F}$ and $\mathbf{U} \sqsubseteq \mathbf{T}$, every $K_3$ formula is monotone. Once a question guard evaluates to $\mathbf{F}$, no later answer can revive it. Contrast this with Bochvar ($B_3$) logic, where $\mathbf{F} \land_{B_3} \mathbf{U} = \mathbf{U}$ would force operators to answer irrelevant follow-up questions simply because an unrelated variable is still `unknown`.

## Why local checks miss hidden conflicts—and GAC still isn't complete

Uncapped GAC strictly dominates local $K_3$ and sits strictly below exact `Sat()`, while local $K_3$ and arity-capped $\text{GAC}_{a \le 4, M \le 256}$ are incomparable.

Iterating generalized arc consistency (GAC) over the finite product lattice $\prod_v 2^{D_{\text{std}}(v)}$ is deflationary and monotone, so it always terminates in at most $\sum_v |D^{(0)}(v)|$ removals at the unique greatest fixed point independent of rule ordering. Three minimal witnesses tell the exact story:

- **`unknown`-mediated conflict ($K_3 \not\supseteq \text{GAC}$):** With `externalB2B = true`, `joinType = unknown`, and `profileAuth = ad-ds-smb`, local $K_3$ evaluates both hard rules to $\mathbf{U}$ (no alarm). GAC eliminates both values of `joinType` (`hybrid-entra-joined` and `entra-joined`) and immediately proves `UNSAT`.
- **Odd inequality cycle $C_3$ ($\text{GAC} \subsetneq \text{Sat}$):** Three binary variables $x_1, x_2, x_3 \in \{0, 1\}$ with $x_1 \ne x_2$, $x_2 \ne x_3$, and $x_3 \ne x_1$ have valid local partners on every edge—even uncapped GAC deletes zero values, while exact `Sat()` proves `0/8` satisfying assignments.
- **Arity-5 singleton nogood ($\text{GAC}_{a \le 4} \not\supseteq K_3$):** On singleton domains $D^{(0)}(v_i) = \{1\}$, local $K_3$ evaluates an arity-5 forbidden rule $\bigwedge_{i=0}^4 (v_i = 1)$ to $\mathbf{T}$ (conflict detected) and both uncapped GAC and `Sat()` reject it—yet `max_arity = 4` GAC skips the rule.

Operationally, interactive question count is $O(k \cdot |Q|)$ per monotonic pass across $k$ cohorts, and each bounded-arity GAC pass is polynomial for fixed $(a_{\max} = 4, M_{\max} = 256)$. Exact `Sat()` decides an NP-complete feasibility problem (failing closed via `node_budget` $\to$ `UNKNOWN` $\to$ `incomplete`), while `QuickXPlain` and `FastDiag` are worst-case exponential in consistency checks.

## Explaining contradictions with `QuickXPlain` and `FastDiag`

Separating immutable `observed` facts from defeasible priors and confirmed choices lets diagnosis relax guesses before commitments.

Given consistent background $B_{\text{bg}}$ and $m = |C_{\text{user}}|$ ordered assertions $C_{\text{user}} = [C_{\text{prior}}, C_{\text{confirmed}}]$ (least-preferred first):

- **`QuickXPlain`** extracts a Minimal Unsatisfiable Subset (MUS) of size $k = |U|$ in at most $2k \lceil \log_2(m/k) \rceil + 2k + 2$ oracle calls (including initial $B_{\text{bg}}$-only and $B_{\text{bg}} \cup C_{\text{user}}$ checks).
- **`FastDiag`** extracts the anti-lexicographically preferred Minimal Correction Subset (MCS) $\Delta$. Whenever `Sat(B_bg, C_confirmed) = SAT`, $\Delta \subseteq C_{\text{prior}}$—confirmed decisions stay untouched.
- **Reiter hitting-set duality:** Every MCS intersects every MUS ($\Delta \cap U \ne \emptyset$).

One subtle trap surfaced by `M02`: **retraction is not replacement**. Testing replacement values from $D_{\text{std}}(v)$ *one variable at a time* guarantees zero coercion to `unknown`, but is not jointly sound when $|\Delta| \ge 2$. Over $x, y \in \{0, 1, 2\}$ with allowed pairs strictly $\{(1, 2), (2, 1)\}$ and user input $[(x, 0), (y, 0)]$, single-variable checks offer $1$ and $2$ for *both* $x$ and $y$—yet picking $(1, 1)$ or $(2, 2)$ simultaneously is `UNSAT`. Spec §3.3 filters joint tuples up to `256` combinations; beyond that product cap, joint soundness requires failing closed to `incomplete`.

## The Fixed-Floor Subadditivity Theorem behind split-pool costs

Splitting a pooled cohort of $u$ users into $a + b = u$ never saves compute or storage under fixed pool minimums—and storage penalties vanish completely past a tiny threshold.

Define host and storage floors with headroom $h$, density $\rho$, **integer** minimum host floor $H_{\min} \ge 1$, effective profile size $p_{\text{eff}} = p_{\text{raw}} / (1 - \gamma)$, and **single-dimension continuous-GiB** Provisioned v1 minimum storage floor $S_{\min} \ge 0$:

$$H(u) = \max\!\left(H_{\min},\ \left\lceil \frac{u(1+h)}{\rho} \right\rceil\right), \qquad S(u) = \max\!\left(S_{\min},\ u \cdot p_{\text{eff}}\right)$$

For every non-trivial split $a, b \ge 1$, the extra hosts and storage obey:

$$0 \le H(a) + H(b) - H(a+b) \le H_{\min}, \qquad 0 \le S(a) + S(b) - S(a+b) \le S_{\min}$$

Even sharper: for 1D continuous-GiB Provisioned v1, whenever $\min(a, b) \ge u_S^* = \lceil S_{\min} / p_{\text{eff}} \rceil$, the storage penalty $\Delta S$ is **identically zero**. Under `T6` `H6.4` (`centralus-2026-12-22`, $30$ GiB raw profiles at $0.80$ packing $\implies p_{\text{eff}} = 37.5$ GiB, `Premium Files v1` $100$ GiB floor):

$$u_S^* = \left\lceil \frac{100}{37.5} \right\rceil = 3 \text{ users}$$

That explains Sweep 4B (`N = 200`, `Standard_D8ads_v5` **`ahbHourly`** at `$0.466/hr` $\times$ `220` hr/mo = `$102.52`/host-mo; runtime default `windowsPaygHourly` is `$0.834/hr` = `$183.48`/host-mo, `1.79x` higher, per the pinned snapshot [`data/pricing/retail-catalog.snapshot.json`](https://github.com/avd-ops/avd-ops/blob/main/data/pricing/retail-catalog.snapshot.json) and [`docs/thesis/T6-calibration-sweep.md`](https://github.com/avd-ops/avd-ops/blob/main/docs/thesis/T6-calibration-sweep.md)): for `u_sub` in `{5, 10, 15, 25}`, `100%` of the `+$205.04/mo` AHUB penalty (`+$366.96/mo` PAYG) is the 2-host compute floor (`Storage Δ = $0.00`); for `{40, 64}`, `100%` of the `+$102.52/mo` AHUB penalty (`+$183.48/mo` PAYG) is a single ceiling-rounded host (`Storage Δ = $0.00`). Only at `u_sub = 2` does v1 storage trigger—an exact rational $25 \times \$0.181 = \$4.525$/mo (`$4.52` under IEEE-754 binary64 rounding). Provisioned v2 3-dimension billing (SSD/HDD IOPS and throughput floors), discrete quota rounding, and standing/isolation meters (Private Endpoint, DNS, NAT/Firewall, Log Analytics, Sentinel, `P10_LRS` OS disks, 730h compute) are scoped separately in [`paper.md`](https://github.com/avd-ops/avd-ops/blob/main/math/002-deterministic-design-interrogation-csp/paper.md).

## Fail-closed governance contracts

Pilot sizing, waivers, `<10` cohort suppression, and canonical hashing all rely on exact integer or UTF-16BE definitions.

- **`wave-00` pilot sizing:** $\text{wave00Size}(N) = \min(N, \min(250, \max(5, \lceil 3N/100 \rceil)))$ breaks cleanly at $N \in \{1..5, 6..166, 167..8300, \ge 8301\}$ (at $N = 8300$ the pilot is `249`, hitting `250` at `8301`).
- **Fail-closed waivers (`ADR 0065`):** Active only on strict `YYYY-MM-DD`, valid role, expiry enum, SHA-256 evidence hash, non-overflowing date addition, and `approvedOn <= evaluationDate <= approvedOn + expiryDays` using deterministic `evaluationDate = intake.answeredOn` (schema guard against omission/drift, not malicious backdating).
- **Complementary `<10` suppression:** When any cohort is `< 10`, withholding at least **two** cohorts (dropping the smallest visible cohort if only one cell was `< 10`, or blanking all if $\le 1$ remains visible) closes exact-`N` single-cell differencing (disclosure-risk reduction, not formal privacy).
- **RFC 8785 JCS sorting:** Output is UTF-8 with object keys sorted by UTF-16BE code units, not code points—so `U+10000` (`D8 00 DC 00`) precedes `U+E000` (`E0 00`)—layered with `avd-ops`'s `|n| <= 2^53 - 1` safe-integer guard.

## Frozen `T6` sweep vs. live `interrogate.py`

Adding two hard rules between the frozen `T6` calibration simulator and `scripts/interrogation/constraints.yaml` shifted median question counts while preserving verified GAC soundness.

| Unknown rate | Frozen `T6` (`21` hard rules) — IG / MRV / static | Live `interrogate.py` (`23` hard rules) — IG / MRV / static |
|---|---|---|
| `0%` | `21.0` / `21.5` / `28.0` (`34.4%` reduction vs `32`) | `18.0` / `19.0` / `22.0` (`43.8%` reduction vs `32`) |
| `20%` | `23.5` / `24.0` / `30.0` | `20.0` / `21.0` / `24.0` |
| `40%` | `26.0` / `26.0` / `30.0` | `23.5` / `24.0` / `25.5` |
| GAC deductions verified | `788 / 788` | `457 / 457` |

Live `run_h64_sweep` (`ahbHourly`) reproduces Sweep 4B (`7` cells) identically and matches Sweep 4A (`42` cells, `30.8%–42.6%` savings at $f = 0.50$ and `66.9%–83.7%` at $f \le 0.10$ strictly against the all-personal fallback) on splits, all-personal totals, and savings percentages—with three exact `.xx5` cells differing by `$0.01/mo` in `splitMo` from binary64 rounding (`(100, 0.02)`, `(500, 0.02)`, `(1000, 0.15)`). Following [PR #637](https://github.com/avd-ops/avd-ops/pull/637) (which resolved joint `<= 256` tuple repair, `SatBudgetExceededError` propagation to `incomplete`, Provisioned v2 SSD/HDD `aggregateRules` ceilings, `<10` complementary suppression, `ADR 0065` `designFingerprint`, fail-closed waiver/UTC freshness checks, and Provisioned v2 cost-guard billing), the remaining intentional scope boundaries (`max_arity = 4` via `scp-mobile-byod-mam` vs. ADR `0061`/`0062`'s `<= 3`, and `run_interrogation` `ahub_eligible_attested=False` vs. `run_h64_sweep` `True`) are itemized in [`paper.md`](https://github.com/avd-ops/avd-ops/blob/main/math/002-deterministic-design-interrogation-csp/paper.md).

## Reproduce the checks

`verify.py` runs fully offline using pure Python 3.10+ stdlib; cloning the repo and installing `pyyaml`/`jsonschema` for `build_math.py --check` require network access:

```powershell
if (-not (Test-Path ~/avd-ops)) { git clone https://github.com/avd-ops/avd-ops.git ~/avd-ops }
Set-Location ~/avd-ops; git checkout -q main; git pull -q --ff-only
python3 math/002-deterministic-design-interrogation-csp/verify.py
python3 -m pip install -q -r scripts/kb/requirements.txt
python3 scripts/math/build_math.py --check
```

Next up in the series: **`M03`**, characterizing UX-bounded FinOps cost surfaces and AVD vs. Windows 365 duty-cycle crossover geometry (`T7`). Read the full paper in [`math/002-deterministic-design-interrogation-csp/paper.md`](https://github.com/avd-ops/avd-ops/blob/main/math/002-deterministic-design-interrogation-csp/paper.md) and browse the full roadmap in [`math/CONTENTS.md`](https://github.com/avd-ops/avd-ops/blob/main/math/CONTENTS.md).

## Corrections and updates

Material factual fixes and implementation reconciliations applied after initial publication are logged below.

- **January 2, 2027 ([PR #637](https://github.com/avd-ops/avd-ops/pull/637)):** Reconciled the post-hardening delta summary after PR #637 updated `interrogate.py`, `constraints.yaml` (`10` `aggregateRules` covering Provisioned v2 SSD/HDD data/throughput and SSD uncached/cached metadata IOPS ceilings), and `pricing.py` (joint `<= 256` tuple repair, `UNKNOWN` propagation to `incomplete`, `<10` complementary suppression, `ADR 0065` `designFingerprint`, fail-closed waiver/UTC freshness checks, and `storage_tier` Provisioned v2 cost-guard billing), leaving `max_arity = 4` (`scp-mobile-byod-mam`) and the `ahub_eligible_attested` defaults as the remaining intentional scope boundaries in `paper.md` §7.
