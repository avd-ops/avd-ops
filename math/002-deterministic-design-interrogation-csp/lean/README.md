# Lean 4 Formalization Slot — `M02`

This directory reserves the optional Lean 4 formalization path for **`M02`** (`002-deterministic-design-interrogation-csp`).

No `.lean` files are committed yet; `M02` currently stands at verification tier **`verified-numeric`** (see [`../verify.py`](../verify.py)). Upgrading `M02` to **`machine-checked-lean`** requires kernel-checking the target lemmas below in Lean 4 with zero `sorry` axioms and adding a CI verification job.

## Target lemmas for future formalization

1. **`k3_monotone`:** Under the Kleene information order $\mathbf{U} \sqsubseteq \mathbf{F}$, $\mathbf{U} \sqsubseteq \mathbf{T}$, the $K_3$ connectives $(\neg, \land, \lor, \to)$ are monotone, and any definite output ($\mathbf{F}$ or $\mathbf{T}$) is invariant under refinement.
2. **`gac_gfp_confluent`:** On a finite product lattice $\prod_{v \in V} 2^{D_{\text{std}}(v)}$, iterating deflationary monotone domain-revision operators reaches the unique greatest common fixed point independent of rule ordering in at most $\sum_v |D^{(0)}(v)|$ removals.
3. **`gac_sound`:** Every satisfying global assignment lies inside the GAC fixed point $D^*$; hence an empty domain implies global unsatisfiability and a singleton domain forces that variable's value in every completion.
4. **`qx_mus_minimal`:** Given consistent background $B_{\text{bg}}$ and inconsistent $B_{\text{bg}} \cup C$, `QuickXPlain` returns an inclusion-minimal unsatisfiable subset of $C$.
5. **`fd_mcs_priority`:** Given consistent $B_{\text{bg}}$ and ordered $C = [C_{\text{prior}}, C_{\text{confirmed}}]$, `FastDiag` returns a minimal correction subset $\Delta$ satisfying $\Delta \subseteq C_{\text{prior}}$ whenever $B_{\text{bg}} \cup C_{\text{confirmed}}$ is consistent.
6. **`floor_ceiling_subadditive`:** For **integer** $H_{\min} \ge 1$, $H(u) = \max(H_{\min}, \lceil u(1+h)/\rho \rceil)$, and 1D continuous-GiB $S(u) = \max(S_{\min}, u \cdot p_{\text{eff}})$ ($S_{\min} \ge 0$), every split $a, b \ge 1$ satisfies $0 \le H(a) + H(b) - H(a+b) \le H_{\min}$, $0 \le S(a) + S(b) - S(a+b) \le S_{\min}$, and $S(a) + S(b) - S(a+b) = 0$ whenever $\min(a, b) \ge \lceil S_{\min} / p_{\text{eff}} \rceil$.
7. **`wave00_monotone`:** For integer $N \ge 1$, $\min(N, \min(250, \max(5, \lfloor (3N + 99)/100 \rfloor)))$ is non-decreasing and matches the exact breakpoints $N \in \{1..5, 6..166, 167..8300, \ge 8301\}$.
