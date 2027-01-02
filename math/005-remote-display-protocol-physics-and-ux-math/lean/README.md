# Lean 4 Formalization Slot — `M05`

This directory reserves the optional Lean 4 formalization path for **`M05`** (`005-remote-display-protocol-physics-and-ux-math`).

No `.lean` files are committed yet; `M05` currently stands at verification tier **`verified-numeric`** (see [`../verify.py`](../verify.py)). Upgrading `M05` to **`machine-checked-lean`** requires kernel-checking the target lemmas below in Lean 4 with zero `sorry` axioms and adding a CI verification job.

## Target lemmas for future formalization

1. **Silica-fiber RTT monotonicity and positivity:** For $D > 0$, $\sigma \ge 1$, and $n_g \ge 1$, $\text{RTT}_{\min}(D, \sigma) = \frac{2 \sigma D n_g}{c}$ is strictly increasing in $D$, $\sigma$, and $n_g$, and strictly exceeds the vacuum bound $\frac{2 D}{c}$.
2. **Gilbert–Elliott stationary invariance & classic-Gilbert clean-run formula:** For $p_{GB}, p_{BG} \in (0, 1)$, $\pi = \left(\frac{p_{BG}}{p_{GB}+p_{BG}}, \frac{p_{GB}}{p_{GB}+p_{BG}}\right)$ satisfies $\pi T = \pi$, and under $(h_G, h_B) = (0, 1)$, $P_{\text{clean}}(k) = \pi_G (1 - p_{GB})^{k-1}$ for all $k \ge 1$.
3. **Burst-Correlation Paradox (matched-mean inequality):** For fixed $\bar{p} \in (0, 1)$ and $k \ge 2$, a classic Gilbert channel with $p_{BG} < 1 - \bar{p}$ (positive burst correlation, $p_{GB} = \frac{\bar{p}\, p_{BG}}{1 - \bar{p}} < \bar{p}$) satisfies $P_{\text{stall}}^{\text{GE}}(k) < P_{\text{stall}}^{\text{i.i.d.}}(k)$.
4. **Rational cadence variance characterization:** For positive integers $f_s, f_d$, the periodic sequence $\Delta_k = \lfloor (k+1) f_d / f_s \rfloor - \lfloor k f_d / f_s \rfloor$ over $k \in \{0, \dots, P-1\}$ ($P = f_s / \gcd(f_s, f_d)$) has mean $f_d / f_s$ and zero variance iff $f_s \mid f_d$.
5. **Exponential jitter-buffer inversion:** For $\mu_J > 0$ and $\epsilon \in (0, 1)$, $b^*(\epsilon) = \mu_J \ln(1/\epsilon)$ uniquely solves $e^{-b / \mu_J} = \epsilon$.
6. **Selection-bias inequality for omitted `Good` intervals (unsuppressed case):** When $p_U = 0$, $0 < p_G < 1$, and $\mathbb{E}[E \mid \text{Good}] < \mathbb{E}[E \mid \text{logged}]$, we have $\mathbb{E}[E \mid \text{logged}] - \mathbb{E}[E] = p_G\,(\mathbb{E}[E \mid \text{logged}] - \mathbb{E}[E \mid \text{Good}]) > 0$.
