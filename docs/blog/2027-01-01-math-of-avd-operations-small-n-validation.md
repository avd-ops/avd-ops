---
title: "The Math of AVD Operations, Part 1: Why Small-N Cloud Benchmarks Need Exact Math"
date: "2027-01-01"
summary: "Launching our open math/ research collection and blog series with M01: exact rational sign-flip tests, a Subset-Mean Contiguity Theorem, Holm-Bonferroni floors, integer censoring, and three-state logic."
author: "Nick Prignano"
writtenBy: "Gemini"
assistedBy: ["Grok"]
category: "Math"
tags: ["math", "validation", "statistics", "reproducibility"]
repos: ["avd-ops", "avd-toolkit"]
series: "The Math of AVD Operations"
seriesPart: "1"
mathNote: "math/001-small-n-exact-validation"
mathStatus: "verified-numeric"
---
# The Math of AVD Operations, Part 1: Why Small-N Cloud Benchmarks Need Exact Math

Most statistical rules of thumb assume you can collect hundreds of cheap samples. In Azure Virtual Desktop (AVD) lab benchmarking, every run pair spins up ephemeral session hosts, storage, and networking—so real confirmatory trials often run at $N = 6, 7,$ or $8$ pairs.

At that scale, asymptotic normal intervals, percentile bootstraps, and floating-point shortcuts fail quietly. Today we are launching a top-level [`math/`](https://github.com/avd-ops/avd-ops/tree/main/math) research collection (inspired by open repositories like `openai/math`) and this companion blog series, **The Math of AVD Operations**, rendered directly to zero-JS HTML5 MathML at build time.

## Plain-language abstract

This note replaces bell-curve shortcuts with exact arithmetic so small, expensive Azure Virtual Desktop lab tests give repeatable, honest answers.

- **What the math does:** Takes the before-and-after difference from each A/B test pair, flips the plus/minus signs in every possible way, and counts how often random chance looks at least as extreme as your real result—using exact fractions instead of random sampling or floating-point rounding.
- **Why it matters:** Anyone running the checker on the same lab data gets the exact same verdict down to the last digit, and when you have too few runs to prove a real difference (such as 5 pairs), the math refuses to call a noisy fluke "significant."
- **What it does not replace:** Clean lab hygiene—you still have to run A/B pairs under the same host, image, and time-of-day conditions to control Azure noise.

## What lives in `math/`

Every published `verified-numeric` or `machine-checked-lean` note pairs human-readable proofs with an offline pure-stdlib Python verifier run in CI (`proof-sketch` and `open-problem` entries explicitly omit a verifier until promoted).

Rather than mixing conjectures with settled proofs, [`math/catalog.yaml`](https://github.com/avd-ops/avd-ops/blob/main/math/catalog.yaml) tracks both **foundational notes** (`M01`–`M04`) and **open problems** (`O01`–`O02`), each stamped with an explicit verification tier:

- `machine-checked-lean` — key lemmas kernel-checked in Lean 4 with zero `sorry` axioms (optional `lean/` slots are reserved for future upgrades).
- `verified-numeric` — all tables, identities, witnesses, and edge cases independently recomputed by a pure-stdlib `verify.py` script in CI.
- `proof-sketch` — analytical argument with explicit assumptions, awaiting full numeric or symbolic checking.
- `open-problem` — formal statement and candidate bounds without a completed proof.

Authored prose, proofs, tables, and figures in `math/` carry a **CC BY-SA 4.0** notice (`math/LICENSE`), while `catalog.yaml`, schemas, `verify.py`, `lean/`, and code snippets remain **MIT**. Locked thesis pre-registrations stay frozen in `docs/thesis/` and are cited read-only.

### Series roadmap

| ID | Track | Topic | Status |
|---|---|---|---|
| `M01` | Foundational | Small-$N$ exact validation math (ADR 0059) | `published` (`verified-numeric`) |
| `M02` | Foundational | Deterministic design interrogation as a dynamic CSP (`T6`) | `planned` (`proof-sketch`) |
| `M03` | Foundational | UX-bounded FinOps & AVD vs. Windows 365 crossover geometry (`T7`) | `planned` (`proof-sketch`) |
| `M04` | Foundational | Digital twin headroom & small-cohort privacy bounds (`T4`/`T5`) | `planned` (`proof-sketch`) |
| `O01` | Open problem | Stochastic logon-storm queueing & autoscale warm-pool bounds | `planned` (`open-problem`) |
| `O02` | Open problem | Deterministic canary-lure detection & leakage bounds (ADR 0085) | `planned` (`open-problem`) |

## M01: Exact paired sign-flip inference without PRNGs

For $N$ randomized `AB`/`BA` run pairs ($1 \le N \le 12$), exact rational enumeration eliminates unit-scaling bugs and RNG drift.

Representing paired differences $d_i = y_{T,i} - y_{B,i}$ with Python's `fractions.Fraction` makes comparisons bit-identical whether latencies are stored in seconds or milliseconds. Under a constant additive shift $\delta$ and sign-symmetric errors, the exact two-sided permutation $p$-value is:

$$p_{\text{two-sided}}(\delta) = \frac{1}{2^N} \sum_{s \in \{-1, +1\}^N} \mathbf{1}\!\left(\left|\sum_{i=1}^{N} s_i(d_i - \delta)\right| \ge \left|\sum_{i=1}^{N} (d_i - \delta)\right|\right)$$

With $z$ exact zero differences ($d_i = 0$, $0 \le z < N$), flipping any zero leaves the sum unchanged, so the smallest attainable two-sided $p$-value is:

$$p_{\min}(N, z) = 2^{1 - (N - z)}$$

That single exponent explains why our sample-size floor moved from $N = 5$ to $N = 7$ (or $N = 8$ for tie-resilient multi-endpoint tests) at $\alpha = 0.05$:

| Paired runs $N$ | $p_{\min}$ ($z = 0$) | $p_{\min}$ ($z = 1$) | Max Holm $m$ ($z = 0$) | Max Holm $m$ ($z = 1$) | 1-sided 95% LB ($k = N$) |
|---:|---:|---:|---:|---:|---:|
| 5 | `1/16` (0.062500) | `1/8` (0.125000) | 0 | 0 | 0.5493 |
| 6 | `1/32` (0.031250) | `1/16` (0.062500) | 1 | 0 | 0.6070 |
| **7** | **`1/64` (0.015625)** | **`1/32` (0.031250)** | **3** | **1** | **0.6518** |
| **8** | **`1/128` (0.007812)** | **`1/64` (0.015625)** | **6** | **3** | **0.6877** |
| 9 | `1/256` (0.003906) | `1/128` (0.007812) | 12 | 6 | 0.7169 |
| 10 | `1/512` (0.001953) | `1/256` (0.003906) | 25 | 12 | 0.7411 |

At $N = 5$, even five unanimous positive differences give $p_{\min} = 0.0625 > 0.05$, so the 95% inversion confidence interval is unbounded ($\mathbb{R}$). At $N = 6$, Holm–Bonferroni for $m \ge 2$ endpoints requires $p_{(1)} \le 0.025$, which is unreachable because $1/32 = 0.03125 > 0.025$. And at $N = 7$ with a single zero tie, $p_{\min} = 4/128 = 0.03125$, which survives an unadjusted primary endpoint ($m = 1$) but fails a 3-endpoint Holm family ($3 \times 4/128 = 0.09375$). Protecting $m = 3$ against one tie takes $N = 8$ ($3 \times 4/256 = 0.046875 \le 0.05$). Note that live `N = 6` runs still require `3 + 2*N` provisioned runs across `>= 3` `C17` batches and explicit `go batch <id> $<total>` approval with `T+3d` reconciliation (`docs/formal-validation-math-spec.md` §1.2), so expanding a torn-down `N = 6` batch re-incurs fixed/stepped meters.

## What writing `verify.py` immediately caught

Trying to construct a non-contiguous inversion CI witness for `M01` turned up a clean theorem we did not expect to prove today.

Our earlier draft specification (`docs/formal-validation-math-spec.md` §3.3 item 2) noted defensively that discrete permutation-inversion confidence sets can be non-contiguous, and told implementations to report the convex hull if that ever happens. That is true for *studentized* permutation $t$-statistics—so keeping the guard is harmless—but when we tried to construct a non-contiguous example for the **unstudentized** sum statistic $T(s, \delta)$ at $N = 6$, every candidate came back contiguous.

The reason turns out to be a 5-line proof ([`M01` §2.2](https://github.com/avd-ops/avd-ops/blob/main/math/001-small-n-exact-validation/paper.md)). Map each sign vector $s$ to the flipped subset $S = \{i : s_i = -1\}$. Whenever $\delta < \bar{d}$, the condition $|T - 2\sum_{i \in S}(d_i - \delta)| \ge T$ splits into two **strictly disjoint** events ($\sum_{i \in S}(d_i - \delta) \le 0$ or its complement), so:

$$p_{\text{two-sided}}(\delta) = 2^{1-N}\Bigl(1 + \#\bigl\{S \neq \emptyset : \bar{d}_S \le \delta\bigr\}\Bigr)$$

As $\delta$ increases toward $\bar{d}$, the count of non-empty subsets with mean $\bar{d}_S \le \delta$ can only go up. Symmetrically, for $\delta > \bar{d}$, $p_{\text{two-sided}}(\delta)$ can only go down. Therefore, for **every** $N \ge 1$, **every** data vector $d \in \mathbb{R}^N$, and **every** $\alpha \in (0, 1/2]$ with $k_\alpha = \lfloor \alpha \cdot 2^{N-1} \rfloor \ge 1$, the exact acceptance set is **always a single closed contiguous interval**:

$$C_{1-\alpha}(d) = \bigl[\, m_{(k_\alpha)},\; m_{(2^N - k_\alpha)} \,\bigr]$$

over the $2^N - 1$ sorted non-empty subset means. That gives an exact $O(2^N \log 2^N)$ endpoint formula instead of scanning $O(2^{2N})$ critical roots—and immediately shows why $N = 6$ at $\alpha = 0.05$ ($k_{0.05} = 1$) always returns $[\min d_i, \max d_i]$, while at $N = 7$ ($k_{0.05} = 3$) the vector $(1, 2, 3, 4, 5, 6, 7)$ yields $[2, 6]$ and the skewed vector $(0, 0, 0, 1, 1, 1, 1000)$ yields $[0, 1001/2]$.

## Three more small-sample traps `M01` closes

Exact integer arithmetic, parity-aware variance bounds, and three-valued logic eliminate silent bugs before data grows.

### 1. The $n = 20$ IEEE-754 right-censoring trap

In binary64 floating point, `1.0 - 0.95` evaluates to `0.0500000000000000444...`, which is strictly greater than `1 / 20 = 0.05`. A naive check testing $m_{\text{censored}} / n < 1 - q$ falsely declares `p95` identifiable when 1 out of 20 steps timed out at $+\infty$.

Under exact integer Hyndman–Fan Type 7 (`exact-hf7`), quantile $q_{\text{num}} \in \{0, \dots, 100\}$ is identifiable iff the highest index touched stays below the first censored slot:

$$\left\lfloor \frac{(n - 1)\, q_{\text{num}} + 99}{100} \right\rfloor < n - m_{\text{censored}}$$

At $n = 20, m_{\text{censored}} = 1, q_{\text{num}} = 95$, the left side is $\lfloor 1904/100 \rfloor = 19$, and $19 < 19$ is **false** (censored). At $n = 21$, $h_{\text{num}} = 20 \times 95 = 1900$ has remainder $r = 0$, so `exact-hf7` short-circuits straight to finite $x_{(19)}$ without touching $x_{(20)} = +\infty$ (avoiding `0 * (+inf) = NaN`).

### 2. Parity-tight Bessel-corrected Popoviciu bound

The textbook inequality $s \le R/2$ ($R = \max - \min$) holds for *population* SD, not Bessel-corrected sample SD ($n - 1$ denominator). For $n \ge 2$, the tight upper bound depends on parity:

$$0 \le s \le \frac{R}{2} \cdot \begin{cases} \sqrt{\dfrac{n}{n-1}} & n \text{ even,} \\[8pt] \sqrt{\dfrac{n+1}{n}} & n \text{ odd.} \end{cases}$$

### 3. Clopper–Pearson, Kleene `K3`, and zero-variance Spearman

- **Exact one-sided Clopper–Pearson pass-rate lower bound:** Solves $\Pr(\operatorname{Binomial}(N, \pi_{\text{LB}}) \ge k) = \alpha$ (at $k = N$, $\pi_{\text{LB}} = 0.05^{1/N}$).
- **Three-state predicate algebra (`K3`):** Evaluates compound checks over `agrees`, `insufficient`, and `disagrees` (`all`: `disagrees` $>$ `insufficient` $>$ `agrees`; `any`: `agrees` $>$ `insufficient` $>$ `disagrees`), keeping ineligible telemetry from collapsing into pass or fail.
- **Zero-variance Spearman:** Returns `None` instead of `1.0` when either rank vector has zero variance.

## Reproduce it offline

`verify.py` uses pure Python 3.10+ standard library modules with zero network calls and zero third-party packages; `scripts/math/build_math.py` additionally uses `pyyaml` and `jsonschema` from `scripts/kb/requirements.txt`. Paste into Azure Cloud Shell (PowerShell) to clone and run both offline:

```powershell
if (-not (Test-Path ~/avd-ops)) { git clone https://github.com/avd-ops/avd-ops.git ~/avd-ops }
Set-Location ~/avd-ops; git checkout -q main; git pull -q --ff-only
python3 math/001-small-n-exact-validation/verify.py
python3 -m pip install -q -r scripts/kb/requirements.txt
python3 scripts/math/build_math.py --check
```

Next up in the series: **`M02`**, formalizing deterministic AVD design interrogation (`T6`) as a zero-LLM dynamic constraint satisfaction problem. Read the full paper in [`math/001-small-n-exact-validation/paper.md`](https://github.com/avd-ops/avd-ops/blob/main/math/001-small-n-exact-validation/paper.md) and browse the full roadmap in [`math/CONTENTS.md`](https://github.com/avd-ops/avd-ops/blob/main/math/CONTENTS.md).
