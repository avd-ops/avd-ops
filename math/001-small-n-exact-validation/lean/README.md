# Lean 4 Formalization Slot — `M01`

This directory reserves the optional Lean 4 formalization path for **`M01`** (`001-small-n-exact-validation`).

No `.lean` files are committed yet; `M01` currently stands at verification tier **`verified-numeric`** (see [`../verify.py`](../verify.py)). Upgrading `M01` to **`machine-checked-lean`** requires kernel-checking the target lemmas below in Lean 4 with zero `sorry` axioms and adding a CI verification job.

## Target lemmas for future formalization

1. **Exact sign-flip floor:** For $N \ge 1$ and $z$ exact zero differences ($0 \le z < N$), the minimum attainable two-sided sign-flip permutation $p$-value equals $2^{z + 1 - N}$.
2. **Subset-Mean Contiguity Theorem:** For any $N \ge 1$, $d \in \mathbb{R}^N$, and $\alpha \in (0, 1/2]$, under $T(s, \delta) = \left|\sum_{i=1}^N s_i(d_i - \delta)\right|$, for all $\delta < \bar{d}$ we have $p_{\text{two-sided}}(\delta) = 2^{1-N}\bigl(1 + \#\{S \neq \emptyset : \bar{d}_S \le \delta\}\bigr)$. Consequently the exact acceptance set $\{\delta \in \mathbb{R} : p_{\text{two-sided}}(\delta) > \alpha\}$ is unbounded when $k_\alpha = \lfloor \alpha \cdot 2^{N-1} \rfloor = 0$ and equals the single closed contiguous interval $[m_{(k_\alpha)}, m_{(2^N - k_\alpha)}]$ when $k_\alpha \ge 1$.
3. **Holm–Bonferroni non-attainability at $N = 6$:** At $\alpha = 1/20$, for any $m \ge 2$, $2^{1-6} = 1/32 > 1/(20m)$, whereas $N = 7$ achieves $m_{\max} = 3$ and $N = 8$ achieves $m_{\max} = 3$ under one zero tie ($z = 1$).
4. **Exact integer HF-7 censoring identifiability:** For $n \ge 1$, $q_{\text{num}} \in \{0,\dots,100\}$, and $0 \le m_{\text{censored}} \le n$, the highest index read by `exact-hf7` is strictly less than $n - m_{\text{censored}}$ iff $\lfloor ((n-1)q_{\text{num}} + 99)/100 \rfloor < n - m_{\text{censored}}$.
5. **Parity-tight Bessel-corrected Popoviciu bound:** For $x_1, \dots, x_n \in [a, b]$ ($n \ge 2$), the sample variance satisfies $s^2 \le \frac{(b-a)^2}{4}\cdot \frac{n}{n-1}$ ($n$ even) and $s^2 \le \frac{(b-a)^2}{4}\cdot \frac{n+1}{n}$ ($n$ odd).
6. **Three-state Kleene `K3` algebra:** `combine_all` and `combine_any` form a distributive De Morgan lattice over `{agrees, insufficient, disagrees}` with involution `negate_state`.
