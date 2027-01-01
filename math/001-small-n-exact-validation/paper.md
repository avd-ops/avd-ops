# M01 — Small-N Exact Validation Math: Sign-Flip Inference, Holm Attainability, Censoring, and Three-State Logic

- **ID:** `M01`
- **Track:** Foundational
- **Verification tier:** `verified-numeric` (see [`verify.py`](verify.py); Lean 4 slot in [`lean/README.md`](lean/README.md))
- **Published:** `2027-01-01`
- **License:** Prose, proofs, derivations, and tables under [CC BY-SA 4.0](../LICENSE); `verify.py` and code snippets under [MIT](../../LICENSE).
- **Source spec:** [`docs/formal-validation-math-spec.md`](../../docs/formal-validation-math-spec.md) and [Decision 0059](../../docs/knowledge/decisions/0059-formal-validation-mathematics-and-reproducibility.md) (companion blog post: [Part 1](../../docs/blog/2027-01-01-math-of-avd-operations-small-n-validation.md)).

> Community research project, not for production, as is; not affiliated with the author's employer or Microsoft.
> Every identity, table cell, and counterexample in this note is verified offline by pure-stdlib [`verify.py`](verify.py). Numeric verification establishes internal mathematical consistency; it does not substitute for empirical cloud replication or Lean 4 formal proof checking.

## Abstract

Cloud infrastructure benchmarks operate in an expensive, small-sample regime: deploying isolated Azure Virtual Desktop (AVD) labs across independent batches costs real money, so confirmatory paired studies commonly involve $N \in \{5, 6, 7, 8, 9, 10\}$ run pairs rather than hundreds of samples. Standard asymptotic heuristics—normal-approximation confidence intervals, percentile bootstraps, population variance bounds, and floating-point censoring tests—break down systematically at this scale.

This note formalizes the seven mathematical components adopted in [Decision 0059](../../docs/knowledge/decisions/0059-formal-validation-mathematics-and-reproducibility.md):

1. Exact `fractions.Fraction` paired sign-flip permutation testing for a constant additive shift $\delta$.
2. Exact permutation-inversion confidence intervals—including a proof of the **Subset-Mean Contiguity Theorem**, showing that the unstudentized sum-statistic inversion set is *always* a single closed contiguous interval with an $O(2^N \log 2^N)$ endpoint formula.
3. Exact sample-size versus Holm–Bonferroni attainability floors for $N = 5 \dots 10$ (with zero ties and one zero tie).
4. Exact integer Hyndman–Fan Type 7 (`exact-hf7`) quantiles with zero-remainder short-circuiting and right-censoring identifiability (exposing the $n = 20$ IEEE-754 trap).
5. Parity-tight Bessel-corrected Popoviciu variance/SD bounds on $[a, b]$.
6. Exact one-sided Clopper–Pearson pass-rate lower bounds via binomial tail inversion.
7. Three-state Kleene `K3` predicate aggregation algebra and zero-variance Spearman correlation handling.

---

## 1. Exact Paired Sign-Flip Permutation Inference

Suppose an interleaved, randomized `AB`/`BA` benchmark collects $N$ independent 1-to-1 run pairs ($1 \le N \le 12$), forming paired differences

$$d_i = y_{T,i} - y_{B,i} \in \mathbb{Q}, \qquad i = 1, \dots, N.$$

To guarantee unit invariance (e.g., comparing latency in seconds versus milliseconds with zero absolute $\epsilon$ tolerance) and cross-language bit-exactness with no PRNG state, all paired differences are represented as exact rationals (`fractions.Fraction`).

Under the **sharp constant additive shift model** $d_i = \delta + e_i$ with sign-symmetric errors $e_i$ induced by randomized assignment within pairs, the exact two-sided permutation $p$-value using the unstudentized sum statistic $T(s, \delta) = \left|\sum_{i=1}^N s_i(d_i - \delta)\right|$ is

$$p_{\text{two-sided}}(\delta) = \frac{1}{2^N} \sum_{s \in \{-1, +1\}^N} \mathbf{1}\!\left(\left|\sum_{i=1}^{N} s_i(d_i - \delta)\right| \ge \left|\sum_{i=1}^{N} (d_i - \delta)\right|\right).$$

At $\delta = 0$, this tests the sharp null $H_0: d_i \stackrel{d}{=} -d_i$ for all $i$. It is **not** a test of the weak null that a heterogeneous population mean difference equals $\delta$ when pair-level treatment effects vary materially.

**Resource bound (fail-closed):** Exact enumeration visits $2^N$ sign vectors ($2^{12} = 4096$ at $N = 12$). For $N > 12$, the specification fails closed rather than silently switching to an unpinned PRNG fallback.

### Unit invariance

Scaling every difference by any nonzero rational $c \in \mathbb{Q} \setminus \{0\}$ multiplies both sides of the indicator inequality by $|c| > 0$, leaving every single indicator unchanged. In [`verify.py`](verify.py), scaling a 7-pair vector from seconds to milliseconds (`* 1000`) yields the identical exact fraction $1/64$.

---

## 2. Exact Inversion Confidence Sets & the Subset-Mean Contiguity Theorem

The level-$(1-\alpha)$ permutation-inversion confidence set for the constant additive shift $\delta$ is

$$C_{1-\alpha}(d) = \left\{\delta \in \mathbb{R} : p_{\text{two-sided}}(\delta) > \alpha\right\}.$$

### 2.1 Unboundedness at $N = 5$ ($\alpha = 0.05$)

For any $d \in \mathbb{R}^N$, the global sign vectors $s = (+1,\dots,+1)$ and $s = (-1,\dots,-1)$ always tie the observed statistic, so $p_{\text{two-sided}}(\delta) \ge 2 / 2^N = 2^{1-N}$ for all $\delta \in \mathbb{R}$.

At $N = 5$ and $\alpha = 0.05$:

$$p_{\min} = 2^{1-5} = \frac{1}{16} = 0.0625 > 0.05.$$

Hence **no** shift $\delta \in \mathbb{R}$ is ever rejected, so $C_{0.95}(d) = (-\infty, +\infty)$ regardless of how extreme or monotone the observed differences are. Implementations must emit `inversionCi95: null` (`unbounded-insufficient-N`).

### 2.2 Theorem (Subset-Mean Contiguity Theorem)

> **Theorem.** Let $N \ge 1$, $d = (d_1, \dots, d_N) \in \mathbb{R}^N$, and $\alpha \in (0, \tfrac{1}{2}]$. Let $\bar{d} = \frac{1}{N}\sum_{i=1}^N d_i$, and for each non-empty subset $S \subseteq \{1,\dots,N\}$ let $\bar{d}_S = \frac{1}{|S|}\sum_{i \in S} d_i$ denote its subset mean. Sort all $2^N - 1$ non-empty subset means (with multiplicity) as $m_{(1)} \le m_{(2)} \le \dots \le m_{(2^N - 1)}$, and set $k_\alpha = \lfloor \alpha \cdot 2^{N-1} \rfloor$.
>
> 1. For every $\delta < \bar{d}$,
>    $$p_{\text{two-sided}}(\delta) = 2^{1-N}\Bigl(1 + \#\bigl\{S \neq \emptyset : \bar{d}_S \le \delta\bigr\}\Bigr).$$
> 2. If $k_\alpha = 0$ (i.e., $2^{1-N} > \alpha$), then $C_{1-\alpha}(d) = \mathbb{R}$ (unbounded).
> 3. If $k_\alpha \ge 1$, then $C_{1-\alpha}(d)$ is **always a single closed contiguous interval**:
>    $$C_{1-\alpha}(d) = \bigl[\, m_{(k_\alpha)},\; m_{(2^N - k_\alpha)} \,\bigr].$$

**Proof.** Let $v_i = d_i - \delta$ and $T = \sum_{i=1}^N v_i = N(\bar{d} - \delta)$. Biject each sign vector $s \in \{-1, +1\}^N$ with the flipped subset $S = \{i : s_i = -1\}$. Then

$$\sum_{i=1}^N s_i v_i = T - 2 \sum_{i \in S} v_i.$$

Assume $\delta < \bar{d}$, so $T > 0$. The event $\bigl|T - 2\sum_{i\in S} v_i\bigr| \ge T$ holds if and only if either

$$T - 2\sum_{i\in S} v_i \ge T \;\Longleftrightarrow\; \sum_{i\in S} v_i \le 0,$$

or

$$T - 2\sum_{i\in S} v_i \le -T \;\Longleftrightarrow\; \sum_{i\in S} v_i \ge T \;\Longleftrightarrow\; \sum_{i\notin S} v_i \le 0.$$

These two events are **strictly disjoint**: if both held simultaneously, then $T = \sum_{i\in S} v_i + \sum_{i\notin S} v_i \le 0$, contradicting $T > 0$. By the complement bijection $S \mapsto S^c$, both events have equal cardinality. Since $S = \emptyset$ always satisfies $\sum_{i\in \emptyset} v_i = 0 \le 0$, and for $S \neq \emptyset$ we have $\sum_{i\in S} (d_i - \delta) \le 0 \iff \bar{d}_S \le \delta$,

$$\#\bigl\{s : \bigl|\textstyle\sum s_i v_i\bigr| \ge T\bigr\} = 2\Bigl(1 + \#\bigl\{S \neq \emptyset : \bar{d}_S \le \delta\bigr\}\Bigr).$$

Dividing by $2^N$ establishes (1).

For (2), $p_{\text{two-sided}}(\delta) \ge 2^{1-N} > \alpha$ for all $\delta$, so nothing is rejected.

For (3), let $k_\alpha = \lfloor \alpha \cdot 2^{N-1} \rfloor \ge 1$. For $\delta < \bar{d}$,

$$p_{\text{two-sided}}(\delta) > \alpha \;\Longleftrightarrow\; 1 + \#\{S \neq \emptyset : \bar{d}_S \le \delta\} > \alpha \cdot 2^{N-1} \;\Longleftrightarrow\; \#\{S \neq \emptyset : \bar{d}_S \le \delta\} \ge k_\alpha \;\Longleftrightarrow\; \delta \ge m_{(k_\alpha)},$$

using the fact that $\#\{S \neq \emptyset : \bar{d}_S \le \delta\}$ is an integer. At $\delta = \bar{d}$, $T = 0$ so $p_{\text{two-sided}}(\bar{d}) = 1 > \alpha$. Moreover, every proper complementary pair $\{S, S^c\}$ satisfies $\min(\bar{d}_S, \bar{d}_{S^c}) \le \bar{d} \le \max(\bar{d}_S, \bar{d}_{S^c})$, so at least $2^{N-1} - 1$ non-empty subsets satisfy $\bar{d}_S \le \bar{d}$. Since $\alpha \le \tfrac{1}{2}$ and $k_\alpha \ge 1$ imply $N \ge 2$ and $k_\alpha \le 2^{N-2} \le 2^{N-1} - 1$, we have $m_{(k_\alpha)} \le \bar{d}$ always.

By symmetry under $d \mapsto -d$, for $\delta > \bar{d}$ the acceptance condition is $\delta \le m_{(2^N - k_\alpha)}$ with $\bar{d} \le m_{(2^N - k_\alpha)}$. Taking the union over $\delta < \bar{d}$, $\delta = \bar{d}$, and $\delta > \bar{d}$ gives $C_{1-\alpha}(d) = [m_{(k_\alpha)}, m_{(2^N - k_\alpha)}]$. $\square$

### 2.3 Corollaries & Relationship to `docs/formal-validation-math-spec.md`

1. **$O(2^N \log 2^N)$ exact algorithm:** Computing the CI endpoints requires sorting the $2^N - 1$ non-empty subset means rather than scanning $O(2^{2N})$ pairwise roots of linear equations.
2. **Exact $N = 6$ interval:** At $N = 6$ and $\alpha = 0.05$, $k_{0.05} = \lfloor 32 / 20 \rfloor = 1$, so the exact 95% inversion CI is **always the full sample range** $[m_{(1)}, m_{(63)}] = [\min_i d_i, \max_i d_i]$.
3. **Why `docs/formal-validation-math-spec.md` §3.3 item 2 kept a convex-hull guard:** The companion specification notes that non-contiguity is *"possible in discrete permutation inversion"* and mandates returning the conservative convex hull with `ciContiguous: false` if it ever occurs. That remains true for *studentized* sign-flip $t$-statistics (where the denominator changes with $\delta$), and keeping the defensive guard is harmless—while this theorem proves that for the **unstudentized** sum statistic $T(s, \delta)$ actually specified in ADR 0059, non-contiguity is impossible.
4. **Verified $N = 7$ examples:** With $k_{0.05} = \lfloor 64/20 \rfloor = 3$:
   - For $d = (1, 2, 3, 4, 5, 6, 7)$, the 3 smallest subset means are $\{1\} \to 1$, $\{1,2\} \to 3/2$, $\{2\} \to 2$, giving $C_{0.95}(d) = [2, 6]$.
   - For the heavily skewed sample $d = (0, 0, 0, 1, 1, 1, 1000)$, $C_{0.95}(d) = [0, 1001/2]$.

[`verify.py`](verify.py) confirms exact agreement between `exact_subset_mean_ci` and a brute-force critical-point root scan across 6 diverse test vectors (skewed, tied, all-equal, negative, and monotone), verifying `p(lo) > 0.05`, `p(hi) > 0.05`, `p(lo - eps) <= 0.05`, and `p(hi + eps) <= 0.05`.

---

## 3. Sample-Size vs. Holm–Bonferroni Attainability Floors

If $z$ pairs yield exact zero differences ($d_i = 0$, $0 \le z < N$), flipping any subset of those $z$ coordinates leaves $|\sum s_i d_i|$ invariant. Together with global sign reversal ($\times 2$), at least $2^{z+1}$ sign vectors tie the observed maximum, yielding the exact minimum attainable two-sided $p$-value:

$$p_{\min}(N, z) = \frac{2^{z+1}}{2^N} = 2^{1 - (N - z)}.$$

For a pre-registered family of $m$ endpoints sorted $p_{(1)} \le \dots \le p_{(m)}$, the Holm–Bonferroni step-down adjusted $p$-values are

$$p^{\text{adj}}_{(j)} = \min\!\left(1,\; \max_{k \le j}\,(m - k + 1)\, p_{(k)}\right).$$

Rejecting at least one hypothesis at family-wise error rate $\alpha = 0.05$ requires $p_{\min}(N, z) \le \alpha / m$, so the largest attainable Holm family size is

$$m_{\max}(N, z) = \left\lfloor \frac{\alpha}{p_{\min}(N, z)} \right\rfloor.$$

| Paired runs $N$ | $p_{\min}$ ($z=0$) | $p_{\min}$ ($z=1$) | $m_{\max}$ ($z=0$) | $m_{\max}$ ($z=1$) | Exact median sign-CI coverage *(descriptive)* | 1-sided 95% pass-rate LB ($k=N$) | Operational rule |
|---:|---:|---:|---:|---:|---:|---:|---|
| 5 | `1/16` (0.062500) | `1/8` (0.125000) | 0 | 0 | 93.75% | 0.5493 | Descriptive only (CI unbounded) |
| 6 | `1/32` (0.031250) | `1/16` (0.062500) | 1 | 0 | 96.88% | 0.6070 | Budget primary only (`m = 1`, zero ties) |
| **7** | **`1/64` (0.015625)** | **`1/32` (0.031250)** | **3** | **1** | **98.44%** | **0.6518** | **Default confirmatory floor** |
| **8** | **`1/128` (0.007812)** | **`1/64` (0.015625)** | **6** | **3** | **99.22%** | **0.6877** | **Tie-resilient multi-endpoint floor** |
| 9 | `1/256` (0.003906) | `1/128` (0.007812) | 12 | 6 | 99.61% | 0.7169 | Full secondary family eligible |
| 10 | `1/512` (0.001953) | `1/256` (0.003906) | 25 | 12 | 99.80% | 0.7411 | Full secondary family eligible |

Two operational consequences follow directly:

- **$N = 6$ fails any $m \ge 2$ family:** $m = 2$ requires $p_{(1)} \le 0.025$, which is unreachable since $p_{\min}(6, 0) = 1/32 = 0.03125 > 0.025$.
- **$N = 7$ survives 1 zero tie only for $m = 1$:** For $m = 3$ with $z = 1$, $p^{\text{adj}}_{(1)} = 3 \times 4/128 = 12/128 = 0.09375 > 0.05$. Protecting a 3-endpoint Holm family against one zero tie requires **$N = 8$**, where $3 \times 4/256 = 12/256 = 0.046875 \le 0.05$.

Every exact rational cell ($p_{\min}$ fractions, $m_{\max}$) in this table is computed and asserted exactly in [`verify.py`](verify.py); decimal and percentage columns are rounded display values derived from the exact formulas. The descriptive exact median sign-CI column equals $1 - 2^{1-N}$ (the exact binomial coverage of the order-statistic interval $[d_{(1)}, d_{(N)}]$ under continuous symmetric i.i.d. sampling around the median, with zero point mass at the median; an atom at the median increases true coverage strictly above $1 - 2^{1-N}$).

**Cost & teardown note (`docs/formal-validation-math-spec.md` §1.2):** Total provisioned runs follow `3 + 2*N` across `>= 3` distinct `C17` batches, where fixed/stepped meters (`100 GiB` `Premium_ZRS`, `4 TiB` ANF if tested, NAT Gateway/Private Link, Recovery Services Vault, Log Analytics, and `1.5x` crash-TTL ceilings) are re-incurred if an `N = 6` trial must be expanded after teardown. Every live cloud batch remains gated by explicit `go batch <id> $<total>` approval and `T+3d` reconciliation.

---

## 4. Exact Integer `exact-hf7` Quantiles & Right-Censoring Identifiability

Given sorted observations $x_{(0)} \le \dots \le x_{(n-1)}$ ($n \ge 1$) and integer percentile $q_{\text{num}} \in \{0, \dots, 100\}$ ($q = q_{\text{num}}/100$), define in pure integer arithmetic:

$$h_{\text{num}} = (n - 1)\, q_{\text{num}}, \qquad k = \left\lfloor \frac{h_{\text{num}}}{100} \right\rfloor, \qquad r = h_{\text{num}} \bmod 100.$$

- **Zero-remainder short-circuit:** When $r = 0$, return $x_{(k)}$ directly **without reading $x_{(k+1)}$**. This prevents IEEE-754 `0.0 * (+inf) = NaN` when right-censored timeouts are ordered at $+\infty$.
- **Linear interpolation ($r > 0$):** Require both $x_{(k)}$ and $x_{(k+1)}$ finite and return $x_{(k)} + \frac{r}{100}(x_{(k+1)} - x_{(k)})$.

With $m_{\text{censored}}$ timed-out steps placed at $+\infty$ (occupying indices $n - m_{\text{censored}}, \dots, n - 1$), quantile $q_{\text{num}}$ is point-identifiable iff the highest order-statistic index read by `exact-hf7` is strictly below the first censored slot:

$$\left\lfloor \frac{(n - 1)\, q_{\text{num}} + 99}{100} \right\rfloor < n - m_{\text{censored}}.$$

### The $n = 20$ vs. $n = 21$ IEEE-754 trap ($q_{\text{num}} = 95, m_{\text{censored}} = 1$)

Naive code checking the floating-point condition $m_{\text{censored}} / n < 1 - q$ fails at $n = 20, q = 0.95$ because in binary64 arithmetic, `1.0 - 0.95 = 0.0500000000000000444... > 1/20 = 0.05`, falsely declaring `p95` identifiable.

The exact integer condition gets both boundary values right:

- **$n = 20, m_{\text{censored}} = 1, q_{\text{num}} = 95$:** $\lfloor (19 \times 95 + 99)/100 \rfloor = \lfloor 1904/100 \rfloor = 19$, and $n - m_{\text{censored}} = 19$. Since $19 < 19$ is **false**, `p95` is censored ($h = 18.05$ reads censored slot $x_{(19)} = +\infty$).
- **$n = 21, m_{\text{censored}} = 1, q_{\text{num}} = 95$:** $h_{\text{num}} = 20 \times 95 = 1900$, so $k = 19, r = 0$, and $\lfloor 1999/100 \rfloor = 19 < 20$ is **true**. The short-circuit returns finite $x_{(19)}$ without touching $x_{(20)} = +\infty$.

---

## 5. Parity-Tight Bessel-Corrected Popoviciu Bound

The classical Popoviciu inequality $s \le R/2$ (where $R = \max - \min = b - a$) applies to the **population** standard deviation $\sigma$ (denominator $n$). Applying it blindly to the **Bessel-corrected sample standard deviation** $s$ (denominator $n - 1$) falsely rejects valid small samples: for example, $x = (0, 1)$ has $R = 1$, $R/2 = 0.5$, yet $s = \sqrt{1/2} \approx 0.7071$.

For any $x_1, \dots, x_n \in [a, b]$ with $n \ge 2$ and $R = b - a$, maximizing $\sum_{i=1}^n (x_i - \bar{x})^2$ places every observation at an extreme endpoint $a$ or $b$ (by convexity of variance in each coordinate). With $p$ copies of $a$ and $n - p$ copies of $b$,

$$\sum_{i=1}^n (x_i - \bar{x})^2 = R^2 \frac{p(n-p)}{n}.$$

Maximizing $p(n-p)$ over integers $p \in \{0, \dots, n\}$ chooses $p = n/2$ (even $n$) or $p = (n \pm 1)/2$ (odd $n$). Dividing by $n - 1$ and taking square roots yields the exact parity-tight bound:

$$0 \le s \le \frac{R}{2} \cdot \begin{cases} \sqrt{\dfrac{n}{n-1}} & n \text{ even,} \\[8pt] \sqrt{\dfrac{n+1}{n}} & n \text{ odd.} \end{cases}$$

When comparing against published rounded summaries, validators add the per-unit rounding tolerance $\tau_u$. [`verify.py`](verify.py) confirms exact equality (within $10^{-12}$) on extremal $\{0,1\}$ vectors for even $n \in \{2, 4, 6, 8, 10, 12\}$ and odd $n \in \{3, 5, 7, 9, 11\}$, plus an affine-scaled vector on $[12.5, 47.5]$.

---

## 6. Exact One-Sided Clopper–Pearson Pass-Rate Lower Bound

For threshold claims on per-run tail quantiles (e.g., `rttMs.p95 <= 150 ms`), each independent run contributes one Bernoulli outcome $X_i = \mathbf{1}[\text{p95}_i \le 150]$, totaling $k$ passes out of $N$ runs.

The exact one-sided $(1-\alpha)$ lower confidence bound $\pi_{\text{LB}}$ on the true pass probability $\pi$ solves

$$\Pr\!\bigl(\operatorname{Binomial}(N, \pi_{\text{LB}}) \ge k\bigr) = \alpha \quad (k \ge 1),$$

with the boundary convention $\pi_{\text{LB}} = 0$ for $k = 0$ (where the upper-tail probability is identically $1$ for all $\pi \in [0, 1]$), equivalently expressed via the regularized incomplete beta inverse:

- If $k = 0$: $\pi_{\text{LB}} = 0$.
- If $k = N$: $\pi_{\text{LB}} = \alpha^{1/N}$ (for $\alpha = 0.05$: `0.5493` at $N=5$, `0.6070` at $N=6$, `0.6518` at $N=7$, `0.6877` at $N=8$).
- If $0 < k < N$: $\pi_{\text{LB}} = \operatorname{Beta}^{-1}(\alpha;\, k,\, N - k + 1)$, solved deterministically in pure stdlib via bisection over the exact binomial upper tail.

---

## 7. Three-State Predicate Algebra & Zero-Variance Spearman

### 7.1 Kleene `K3` Predicate Lattice

Individual quantitative predicates evaluate to one of three states: `agrees` (true), `disagrees` (false), or `insufficient` (ineligible due to sample size, window duration, censoring, or missing telemetry integrity). Compound claims combine predicates using Kleene strong three-valued logic (`K3`):

- **`all` (conjunction):** `disagrees` $>$ `insufficient` $>$ `agrees`.
- **`any` (disjunction):** `agrees` $>$ `insufficient` $>$ `disagrees`.
- **Negation:** swaps `agrees` $\leftrightarrow$ `disagrees` and fixes `insufficient`.

`verify.py` exhaustively checks commutativity, associativity, distributivity, De Morgan duality, involution, and identity/absorbing laws across all $3^2 = 9$ pairs and $3^3 = 27$ triples.

### 7.2 Zero-Variance Spearman Correlation

Given vectors $x, y$ with length $\ge 2$, Spearman rank correlation computes Pearson correlation on average-tie ranks $r(x), r(y)$. When either vector is constant, the denominator $\sqrt{\sum (r_i(x) - \bar{r}_x)^2 \sum (r_i(y) - \bar{r}_y)^2} = 0$. Earlier code in `avd-assess/scripts/check_scoring.py` returned `1.0` on `den == 0`, silently turning degenerate sensitivity sweeps into false "perfect rank agreement." The canonical rule returns **`None`** (undefined), which [`verify.py`](verify.py) asserts for constant-$x$, constant-$y$, and doubly constant inputs alongside exact $+1.0$ and $-1.0$ checks on monotone vectors.

---

## 8. Epistemic Limits & Scope

- **Internal consistency only:** `verify.py` verifies exact mathematical identities, closed-form theorems, table cells, and finite witnesses offline. It does **not** prove empirical Azure performance claims or replace raw telemetry collection.
- **No Lean 4 kernel proof yet:** Status is `verified-numeric`. Target lemmas for a future `machine-checked-lean` upgrade live in [`lean/README.md`](lean/README.md).
- **Constant-shift assumption:** Sign-flip testing and its inversion CI are exact for a constant additive shift $\delta$ across randomized pairs, not for heterogeneous population-mean nulls.
- **Hard $N \le 12$ cap:** Larger paired studies fail closed until a deterministic SHA-256-seeded Monte Carlo fallback is formally specified.

## Reproducing checks offline

```powershell
py -3 math/001-small-n-exact-validation/verify.py
py -3 scripts/math/build_math.py --check
```
