# M03 — UX-Bounded FinOps and AVD vs. Windows 365 Crossover Geometry

- **ID:** `M03`
- **Track:** Foundational
- **Verification tier:** `verified-numeric` (see [`verify.py`](verify.py); Lean 4 slot reserved in [`lean/README.md`](lean/README.md))
- **Published:** `2027-01-02`
- **License:** Prose, derivations, tables, and figures under CC BY-SA 4.0; code snippets, `verify.py`, and `lean/` under MIT ([`../LICENSE`](../LICENSE)).
- **Source specs & code:** [`docs/thesis/T7-empirical-performance-and-rightsizing.md`](../../docs/thesis/T7-empirical-performance-and-rightsizing.md) (`T7`), [`docs/thesis/T7-crossover-sweep.md`](../../docs/thesis/T7-crossover-sweep.md), [`docs/workload-assessment-and-cost-modeling-spec.md`](../../docs/workload-assessment-and-cost-modeling-spec.md), [Decision 0074](../../docs/knowledge/decisions/0074-unified-workload-assessment-rightsizing-cost-modeling-and-placement.md), [`scripts/finops/t7_crossover_sim.py`](../../scripts/finops/t7_crossover_sim.py), [`scripts/sizing_cost_engine/`](../../scripts/sizing_cost_engine/), pinned snapshot [`data/pricing/retail-catalog.snapshot.json`](../../data/pricing/retail-catalog.snapshot.json) (`commercial:centralus`, `2026-12-28`, `211761` bytes, `sha256: de0b315f71cc8f07a250cec6534339ec63eaa51d3442852ad09b7509e478bfb1`), and companion blog post [Part 3](../../docs/blog/2027-01-02-math-of-avd-operations-ux-bounded-finops-crossover.md).

> Community research project, not for production, as is; not affiliated with the author's employer or Microsoft.
> Offline runs incur no live Azure spend (`$0.00`). All numeric results are parametric models pinned to dated public retail list meters; live `C25` UX knees, `H7.2`/`H7.3` paired trials, and settled `C17` invoices remain pending.

## Abstract

Cost comparisons between Azure Virtual Desktop (AVD) and Windows 365 routinely break because teams optimize raw monthly spend without user-experience constraints, mix Azure Hybrid Benefit (AHUB) with Windows-included PAYG meters, hide standing landing-zone overhead (`FOR`), or apply single-dimension storage pricing to three-dimension Azure Files Provisioned v2 bills. This note formalizes the discrete and piecewise-linear geometry implemented in `scripts/sizing_cost_engine/` and `scripts/finops/t7_crossover_sim.py`:

1. Multi-resource UX-bounded host sizing (`sizing.py`) with a guaranteed 5-point projected-utilization margin below the `cpu-tight` / `memory-tight` projected-ratio ceilings (`ux_gate.py`).
2. Commitment break-even duty cycles (`tco.py`, Sweep 1), proving **strict AHUB invariance** on covered usage $0 \le A \le 730H$, partial min-active floor dominance, and proving why exact unrounded `Decimal` comparisons are required to eliminate 2-dp rounding drift in `riTrapDetected`.
3. The discrete 24-hour autoscale duty-cycle operator (`autoscale.py`) with non-cascading ramp-up lead hours and sandwich bounds.
4. Piecewise-linear delivery crossovers across Pooled AVD, Personal AVD, Windows 365 Enterprise, and Windows 365 Flex Dedicated (Sweep 2), including `FOR` amortization, sawtooth reversals (`N = 214..225`), non-AHUB (`windowsPaygHourly`) shifts, and active-hour Defender P2 billing.
5. Exact rational Ephemeral vs. Managed OS disk crossovers (Sweep 3a, with `select_os_disk` gating and residual-meter caveats) and integer minimality of the Azure Files Provisioned v2 `5×` recommendation guardrail (Sweep 3b).
6. Four-dimensional UX-gated Pareto dominance (`placement.py`), exact `ROUND_HALF_UP` decimal contracts versus IEEE-754 binary64 off-midpoint artifacts (`canonical.py`), and `k = 10` complementary suppression.
7. An implementation-vs-spec audit reconciling concrete deltas across `t7_crossover_sim.py`, `sizing_cost_engine/`, `T7`, and ADR 0074.

---

## 1. UX-Bounded Capacity Feasible Set and Headroom Margin

Let a candidate multi-session VM SKU $s$ have integer vCPUs $v(s) \ge 1$, memory $M(s) > M_{\text{os}}$ (with `DEFAULT_OS_OVERHEAD_GIB` $M_{\text{os}} = 3.0\text{ GiB}$), GPU count $g(s) \ge 0$, VRAM $V(s) \ge 0$, and per-VM NVIDIA GRID entitlement cap $G_{\max}(s)$ (per VM, never multiplied by $g(s)$). Given target utilization $u \in (0, 1]$ (`DEFAULT_U_TARGET` $u = 0.80$), positive per-user demands $(c_{95}, m_{99})$, total named users $N \ge 0$, and peak concurrent users $P \ge 0$, `size_vm_sku` computes:

$$\rho(s) = \min\!\left(\left\lfloor \frac{v(s)\,u}{c_{95}} \right\rfloor,\ \left\lfloor \frac{(M(s) - M_{\text{os}})\,u}{m_{99}} \right\rfloor,\ \rho_{\text{gpu}}(s),\ \rho_{\text{emp}}(s)\right)$$

where absent optional terms take $+\infty$:

- When GPU is required (with $v_{\text{user}} > 0$): if $G_{\max}(s) \le 0$, `size_vm_sku` fails closed (`valid = False`, `eliminatedRuleId = "gpu-grid-25-user-cap"`); otherwise $\rho_{\text{gpu}}(s) = \min(G_{\max}(s), \lfloor V(s)/v_{\text{user}} \rfloor)$ (`grid-entitlement` when $G_{\max}(s) < \lfloor V(s)/v_{\text{user}} \rfloor$, else `gpu`).
- $\rho_{\text{emp}}(s)$ takes `c25-empirical` (`floor(v(s) * c25_max_passing_sessions_per_vcpu)`) if present, else `guidance` (`floor(v(s) * guidance_max_users_per_vcpu)`), else $+\infty$.

Ties resolve deterministically by `("grid-entitlement", "gpu", "c25-empirical", "memory", "cpu", "guidance")`. CPU-only multi-session SKUs enforce $v(s) \le 32$ (`cpu-multisession-32-vcpu-cap`); allowlisted GPU SKUs are exempt.

For $\rho(s) \ge 1$ and $P \ge 1$, with base hosts $B = \lceil P / \rho(s) \rceil$:

- **`poc` / `single-host`:** $H_{\text{poc}}(P) = \max(1, B)$ (zero storm buffer).
- **Production default:** $H_{\text{prod}}(P) = \max\!\bigl(2,\; B + \max(1, \lceil 0.10 B \rceil)\bigr)$.
- **Personal 1:1 (excluded from Proposition 1):** overrides $\rho = 1$ and $H_{\text{pers}}(N) = N$.
- **Sharding ceilings:** `pools_required` $= \max(\lceil H/150 \rceil, \lceil P/2500 \rceil)$ and `stamps_required` $= \max(\lceil H/400 \rceil, \lceil N/5000 \rceil)$.

Meanwhile, `ux_gate.py` sets `uxGateBlocked = True` (`downsizeStatus = "deferred-pending-ux-fix"`) whenever **any** supplied trigger fires (optional `None` inputs are skipped rather than treated as failures):

1. `logon-hot`: $\text{logon}_{P95} > 45.0\text{ s}$.
2. `input-delay-hot`: $\text{inputDelay}_{P95} > 100.0\text{ ms}$.
3. `memory-tight`: $\rho_{\text{proj}} m_{99} / (M - M_{\text{os}}) > 0.85$ (or $M \le M_{\text{os}}$) **or** observed host RAM $P_{99} > 85.0\%$.
4. `cpu-tight`: $\rho_{\text{proj}} c_{95} / v > 0.85$ (or $v \le 0$) **or** observed host CPU $P_{95} > 85.0\%$.
5. `storage-storm-clip`: $\text{IOPS}_{\text{storm}} / \text{IOPS}_{\max} > 0.80$ (or $\text{IOPS}_{\max} \le 0$) — note `80%`, distinct from the `85%` CPU/RAM ceiling.
6. `insufficient-telemetry`: `measurement_gate_passed is False` (`None` does not trigger).

**Proposition 1 (Monotonicity and 5-Point Projected-Utilization Margin).** *For multi-session SKUs with $v(s) \ge 1$, $M(s) > M_{\text{os}}$, $c_{95}, m_{99} > 0$, $v_{\text{user}} > 0$ (when GPU is required), fixed empirical/guidance density coefficients, and $u = 0.80$ (excluding the Personal 1:1 override): (a) $\rho(s)$ is weakly increasing in $(v(s), M(s))$ and weakly decreasing in $(c_{95}, m_{99})$; (b) whenever $\rho(s) \ge 1$,*

$$\frac{\rho(s)\,c_{95}}{v(s)} \le 0.80 < 0.85, \qquad \frac{\rho(s)\,m_{99}}{M(s) - M_{\text{os}}} \le 0.80 < 0.85.$$

*Hence setting $\rho_{\text{proj}} = \rho(s)$ clears the **projected-utilization sub-clauses** of `cpu-tight` and `memory-tight` with at least a $5$-percentage-point margin. This does **not** guarantee `uxGateBlocked = False`, because observed $P_{95}$/$P_{99}$, logon, input-delay, storage-storm-clip, or telemetry gates can still trigger.*

*Proof.* Every active branch in $\rho(s)$ is either constant in $(v, M, c_{95}, m_{99})$ ($\rho_{\text{gpu}}$) or weakly increasing in $(v, M)$ and weakly decreasing in $(c_{95}, m_{99})$ ($\lfloor v u / c_{95} \rfloor$, $\lfloor (M - M_{\text{os}}) u / m_{99} \rfloor$, and empirical/guidance floors linear in $v$); the pointwise minimum preserves monotonicity. By definition of $\rho(s)$, $\rho(s) \le v(s) u / c_{95}$ and $\rho(s) \le (M(s) - M_{\text{os}}) u / m_{99}$; multiplying by $c_{95}/v(s) > 0$ and $m_{99}/(M(s) - M_{\text{os}}) > 0$ yields both bounds at $u = 0.80 < 0.85$. $\square$

Verified across `125` synthetic cells (`measurement_gate_passed = True`), GPU GRID override (`25`), storm buffers, and all `6` triggers in `suite_1_ux_sizing_and_gate`. Note that fleet-level SKU feasibility also checks `aggregate_regional_quota` (`sizing.py`), and `Standard_D8as_v6`, `Standard_D8as_v5`, and `Standard_D8ads_v6` consume three distinct `quotaFamily` pools.

---

## 2. Commitment Break-Even and AHUB Invariance Theorem

Annualized cost modeling uses $T_0 = 730$ hours/month (`8760` hrs/yr for 1-yr RI, `26280` hrs/3yr for 3-yr RI; `744` hrs/mo is reserved strictly for the `written-cost-estimate/v2` lab ceiling gate, so a 31-day month is `1.92%` higher than `730h`). For a pool of $H \ge 1$ hosts running covered usage $A \in [0, W]$ where $W = T_0 H$ and fleet duty cycle $\eta = A / W$, let $w_{\text{ahb}} > 0$ (`ahbHourly`), $w_{\text{win}} \ge w_{\text{ahb}}$ (`windowsPaygHourly`), $\delta_w = w_{\text{win}} - w_{\text{ahb}} \ge 0$ (failing closed with `"rate-inversion"` if $\delta_w < 0$), and $c_{\text{comm}} \ge 0$ (independent of AHUB).

Let $I \in \{0, 1\}$ denote `not ahub_eligible_attested`. `compute_five_models` (`tco.py`) prices PAYG and full-fleet commitment as:

$$C_{\text{PAYG}}(A; I) = A\,(w_{\text{ahb}} + I\,\delta_w), \qquad C_{\text{comm}}(A; I) = W c_{\text{comm}} + I\,A\,\delta_w.$$

**Theorem 1 (AHUB Break-Even Invariance and RI Trap).** *For every $H \ge 1$, $w_{\text{win}} \ge w_{\text{ahb}} > 0$, $c_{\text{comm}} \ge 0$, $I \in \{0, 1\}$, and $0 \le A \le W$, define $\eta^* = c_{\text{comm}} / w_{\text{ahb}}$ and $h^* = T_0 \eta^*$. Then:*

$$C_{\text{comm}}(A; I) - C_{\text{PAYG}}(A; I) = w_{\text{ahb}}\,(W \eta^* - A)$$

*which is strictly independent of both $I$ and $\delta_w$. Thus $C_{\text{comm}} < C_{\text{PAYG}} \iff \eta > \eta^*$ (with a feasible strict win existing iff $\eta^* < 1$; if $h^* \ge T_0$, the trap fires for every feasible $\eta < 1$). While break-even hours are invariant, the monthly bill at the break-even root shifts with $I$: $A^*(w_{\text{ahb}} + I\delta_w)$.*

*Proof.* Subtracting cancels $I A \delta_w$ identically, leaving $W c_{\text{comm}} - A w_{\text{ahb}} = w_{\text{ahb}} W (\eta^* - \eta)$. Since $w_{\text{ahb}} W > 0$, the sign equals $\operatorname{sgn}(\eta^* - \eta)$. $\square$

*Engine rounding nuance (`H4`, resolved):* Comparing unrounded `duty_cycle_pct` against 2-dp-rounded `breakEvenUtilizationPct` (`round_usd`) misclassifies `riTrapDetected` within a `±0.005` percentage-point band across all 8 priced RI pairs in `commercial:centralus` (e.g., `Standard_D8as_v6` `ri3y`: exact `33.661878%` → `33.66%`, so `duty = 33.660939%` gave a false negative; `Standard_D2as_v6` `ri1y`: exact `51.979430%` → `51.98%`, so `duty = 51.979715%` gave a false positive), verified in `suite_2_commitment_breakeven_and_ahub`. `tco.py` now computes unrounded `Decimal` duty and break-even ratios directly (with `ri_years in (1, 3)` validation) while keeping exported `breakEvenUtilizationPct` rounded to 2 decimal places.

**Proposition 2 (Partial Min-Active Floor Dominance).** *Commit only a base floor of $H_{\min}$ hosts ($0 < H_{\min} < H$, $F = T_0 H_{\min}$) and pay PAYG on burst: $A_{\text{floor}} = \min(A, F)$, $A_{\text{burst}} = \max(0, A - F)$. Under $C_{\text{part}}(A; I) = F c_{\text{comm}} + I A_{\text{floor}} \delta_w + A_{\text{burst}}(w_{\text{ahb}} + I \delta_w)$ and $C_{\text{full}}(A; I) = W c_{\text{comm}} + I A \delta_w + \max(0, A - W) w_{\text{ahb}}$, partial commitment strictly beats pure PAYG iff $A_{\text{floor}} > F \eta^*$, and strictly beats full-fleet commitment iff $A_{\text{burst}} < (W - F)\eta^*$ when $A \le W$ (or iff $\eta^* > 1$ when $A > W$).*

*Proof.* Subtracting $C_{\text{PAYG}}$ cancels both $I A_{\text{floor}} \delta_w$ and the entire burst term, leaving $w_{\text{ahb}}(F\eta^* - A_{\text{floor}})$. For $A \le W$, subtracting $C_{\text{full}}$ cancels $I A \delta_w$, leaving $w_{\text{ahb}}(A_{\text{burst}} - (W - F)\eta^*)$. For $A > W$, $A_{\text{burst}} = A - F$, so $C_{\text{part}} - C_{\text{full}} = (w_{\text{ahb}} - c_{\text{comm}})(W - F)$, which is negative iff $\eta^* > 1$. $\square$

### Corrected Decimal Sweep 1 results (`commercial:centralus`, `2026-12-28`, `730 h/mo`, $I = 0$ compute-only dollars)

Dollar figures below show the $I = 0$ (AHUB) compute-only monthly commitment cost $730 c_{\text{comm}}$; under $I = 1$ (Windows-included), add $A \delta_w$.

| VM SKU | AHB $/hr | Win $/hr | 1-yr SP ($I=0$) | 3-yr SP ($I=0$) | 1-yr RI ($I=0$) | 3-yr RI ($I=0$) |
|---|---:|---:|---:|---:|---:|---:|
| `Standard_D2as_v6` | `0.103` | `0.195` | `$45.72` (`443.84h`, `60.8%`) | `$30.45` (`295.65h`, `40.5%`) | `$39.08` (`379.45h`, `52.0%`) | `$25.19` (`244.61h`, `33.5%`) |
| `Standard_D4as_v6` | `0.205` | `0.389` | `$90.99` (`443.84h`, `60.8%`) | `$60.61` (`295.65h`, `40.5%`) | `$78.25` (`381.71h`, `52.3%`) | `$50.39` (`245.80h`, `33.7%`) |
| `Standard_D8as_v6` | `0.410` | `0.778` | `$181.97` (`443.84h`, `60.8%`) | `$121.22` (`295.65h`, `40.5%`) | `$156.42` (`381.50h`, `52.3%`) | `$100.75` (`245.73h`, `33.7%`) |
| `Standard_D8as_v5` | `0.389` | `0.757` | `$171.52` (`440.92h`, `60.4%`) | `$115.01` (`295.65h`, `40.5%`) | `$148.17` (`380.89h`, `52.2%`) | `$95.42` (`245.29h`, `33.6%`) |
| `Standard_D8ads_v6` | `0.516` | `0.884` | `$228.27` (`442.38h`, `60.6%`) | `$152.18` (`294.92h`, `40.4%`) | unavailable | unavailable |

All four priced-RI SKUs satisfy $0 < h^*_{\text{RI3Y}} < h^*_{\text{SP3Y}} < h^*_{\text{RI1Y}} < h^*_{\text{SP1Y}} < 730$. For `Standard_D8as_v6`, a host billed `220 h/mo` (`30.1%` duty cycle) falls below `245.73 h/mo` (`33.7%`), so PAYG beats a 3-year RI with zero lock-in (36-month non-cancelable liability: `$3,627/host` 3Y RI, `$4,363.79/host` 3Y SP). Note on `sp3y`: exact rational $730 \cdot c_{\text{SP3Y}} / w_{\text{ahb}} = 5913/20 = 295.65\text{ h/mo}$ (`40.5%`) for `D2as_v6`, `D4as_v6`, `D8as_v6`, and `D8as_v5`. Because IEEE-754 binary64 evaluates the `v6` ratios slightly **above** `295.65` (`295.65000000000003`) and `D8as_v5` slightly **below** (`295.65` printed; `< 295.65` exact double), **both** half-up and half-even rounding produce `295.7` on `v6` floats and `295.6` on `D8as_v5` float in `t7_crossover_sim.py` — whereas exact `Decimal("295.65")` gives `295.7` (`ROUND_HALF_UP`) vs. `295.6` (`ROUND_HALF_EVEN`).

---

## 3. Autoscale 24-Hour Duty-Cycle Operator

For a fleet of $H \ge 0$ hosts, $N \ge 0$ users, $\rho \ge 1$, $D$ business days ($0 \le 24D \le 730$, default $D = 22$ leaving $O = 730 - 24D = 202$ off-hours), 24-hour curve $\mathbf{q} \in [0, 1]^{24}$ (default `DEFAULT_HOURLY_CONCURRENCY_24`, $\sum_{h=0}^{23} q_h = 7.55$), floors $(H_{\min}, H_{\text{off}})$ (`autoscale.py` defaults: `min_active_hosts = 1`, `ramp_up_lead_hour = False`), drain buffer $b \ge 0$, and patching **host-hours** $P_{\text{patch}} \ge 0$ (assumed disjoint from scheduled hours):

- Initialize $\tilde{\mathbf{q}} \leftarrow \mathbf{q}$. When `ramp_up_lead_hour = True`, iterate $h \in \{1, \dots, 23\}$ (matching `autoscale.py`, no midnight wrap from $h = 0$ to $h = 23$): whenever $q_h > 0$ and $q_{h-1} = 0$ (tested on the **original** $\mathbf{q}$), set $\tilde{q}_{h-1} = \max(\tilde{q}_{h-1}, q_h)$.
- For each hour $h \in \{0, \dots, 23\}$: $u_h = \lceil N \tilde{q}_h \rceil$, $r_h = u_h$ (personal) or $\lceil u_h / \rho \rceil \mathbf{1}_{u_h > 0}$ (pooled), $d_h = b\,\mathbf{1}_{u_h > 0}$, and $h_h = \mathrm{clamp}(r_h + d_h,\; H_{\min},\; H)$.
- Active and deallocated host-hours:

$$A = \min\!\left(730 H,\; D \sum_{h=0}^{23} h_h + (730 - 24D) H_{\text{off}} + P_{\text{patch}}\right), \qquad A_{\text{off}} = 730 H - A, \qquad \eta = \frac{A}{730 H}.$$

- **Personal always-on override:** if `is_personal = True` and `start_vm_on_connect = False`, the simulator bypasses the hourly loop and sets $A = 730 H$, $A_{\text{off}} = 0$, $\eta = 100\%$ (for $H > 0$), and `activeHoursPerUserMonth` $= 730$ (for $N \ge 1$; `0.0` when $N = 0$).

**Proposition 3 (Duty-Cycle Sandwich Bounds and Non-Cascading Ramp).** *(a) With $H_{\text{off}} = H_{\min} \in [0, H]$ and $P_{\text{patch}} \ge 0$, $730 H_{\min} \le A \le 730 H$ and $A + A_{\text{off}} = 730 H$. (b) Because `ramp_up_lead_hour` reads the unmutated curve $q_{h-1} = 0$ for $h \in \{1, \dots, 23\}$, it activates at most one leading zero hour per contiguous positive block starting at $h \ge 1$ and never cascades or wraps past midnight. (c) Under the explicit personal always-on override, $\eta = 100\%$ for $H > 0$ and `activeHoursPerUserMonth` $= 730$ for $N \ge 1$.*

Verified in `suite_3_autoscale_bounds`: for `100` users, `16` sessions, `10` hosts, `22` business days, `autoscale.py`'s **actual defaults** (`min_active_hosts = 1, ramp_up_lead_hour = False`) yield **`A = 1654.0` host-hours/mo (`22.66%`)**; overriding to `min_active_hosts = 0, ramp_up_lead_hour = True` yields **`A = 1210.0` host-hours/mo (`16.6%`)**, which **already includes** `+22.0` host-hours from warming hour `6` (`06:00`) across `22` business days (hour `5` stays `0`).

---

## 4. Piecewise-Linear Delivery Crossover Geometry and `FOR` Amortization

In `scripts/finops/t7_crossover_sim.py` Sweep 2 (`commercial:centralus`, AHB compute, `concurrency = 0.75`, `30 GiB/user × 1.25 = 37.5 GiB/user` FSLogix on `Premium Files v1` at `$0.181/GiB-mo` with `100 GiB` floor, `P10_LRS = $19.71/mo`, **new workspace**, **1 GiB/host/mo** LA+Sentinel ingestion, and **24×7** Defender P2 MDATP at `$0.0137 × 730 = $10.001/host/mo`), standing `ent_std_q4_e5` `FOR` is:

$$\mathrm{FOR}_{\text{T7}}(H) = \underbrace{1162.20}_{\text{FW Std }912.50 + \text{Bastion }211.70 + 5\,\text{PE }36.50 + 3\,\text{DNS }1.50} + 10.001\,H + 7.98\,\max(0,\; H - 5)$$

with a hinge at $H = 5$ hosts from the `5 GB/mo` Log Analytics free allowance (Azure Monitor grants the first `5 GB/mo` per billing account, approximated in `tco.py` and `t7_crossover_sim.py` as `isReusedWorkspace = False` vs. `True`; `tco.py` also bills Defender P2 on **active host-hours** — `$3.014/host/mo` at `220h` — and `isReusedWorkspace = True` zeroes the allowance, removing the hinge at up to `+$39.90/mo`).

Total monthly costs over $(N, h, d)$ (`d` users/vCPU on `Standard_D8as_v6` pooled / `Standard_D2as_v6` personal):

- **Pooled AVD (2-host minimum):** $H(N) = \max(2, \lceil 0.75 N / (8d) \rceil)$, $S(N) = \max(100, 37.5 N)$, $C_{\text{pooled}} = H(N)(w_{\text{D8}}(I) h + 19.71) + 0.181 S(N) + \mathrm{FOR}_{\text{T7}}(H(N))$.
- **Personal AVD (omitting FSLogix in Sweep 2):** $C_{\text{pers}} = N(w_{\text{D2}}(I) h + 19.71) + \mathrm{FOR}_{\text{T7}}(N)$.
- **Windows 365 Enterprise:** $C_{\text{E2}} = 41 N$, $C_{\text{E4}} = 66 N$ (flat in $h$).
- **Windows 365 Flex Dedicated (`2v`):** `scripts/sizing_cost_engine/handoffs.py` bills $\max(\lceil N/3 \rceil, P_{\text{peak}}) \times 62$, reducing to $\lceil N/3 \rceil \times 62$ in Sweep 2 iff $P_{\text{peak}} \le \lceil N/3 \rceil$.

**Theorem 2 (Crossovers, Asymptotic Floor, and `FOR`-Induced Small-Pool Flip).** *Under `commercial:centralus` (`2026-12-28`) meters:*

1. *Personal AVD (`D2as_v6 + P10`, `FOR = none`) breaks even vs. Windows 365 Enterprise `2v` (`$41/mo`) at $h^* = 21290/103 \approx 206.6990\text{ h/mo}$ under AHUB ($I = 0$), dropping to **$109.1795\text{ h/mo}$** under default `windowsPaygHourly` ($I = 1$), and to **$140.8010\text{ h/mo}$** under AHUB if `37.5 GiB` FSLogix (`+$6.79/u/mo`) is added.*
2. *For fixed $(h, d)$ and linear marginal `FOR` slope $f_{\text{marg}}$ ($0$ for `none`; $10.001 + 7.98 = 17.981$ for 24×7 Defender), $\lim_{N\to\infty} C_{\text{pooled}}(N)/N = \frac{0.75}{8d}(w_{\text{D8}}(I) h + 19.71 + f_{\text{marg}}) + 37.5 \cdot 0.181$, with constant floors ($H_{\min}$, $S_{\min}$, `$1,162.20`, and `-5 × $7.98`) vanishing as $O(1/N)$.*
3. *At `N = 25`, `h = 220`, `d = 4` (`H = 2`), toggling `FOR` from `none` to `ent_std_q4_e5` flips Pooled AVD from `$15.58/u/mo` to `$62.87/u/mo` (`$1,571.71` total under 24×7 Defender; `$62.31/u` / `$1,557.74` under `tco.py` active-hour Defender), handing the win to Windows 365 Enterprise `2v` (`$41.00/u`).*

Unlike Theorem 1, **AVD-vs-Windows-365 crossovers are NOT AHUB-invariant**, because Windows 365 rates do not cancel $\delta_w$. Moreover, host-step jumps make $C_{\text{pooled}}(N)/N$ non-monotone (sawtooth reversals!).

### Exact crossover & asymptotic matrix (`d = 4`, `ent_std_q4_e5`, 24×7 Defender unless noted)

| Regime | Ent `2v` (first, perm) | Flex Ded `2v` (first, perm) | Asymptotic floor `$/u/mo` |
|---|---|---|---|
| AHUB, no storm buffer, `220 h/mo` | `(41, 41)` | `(109, 109)` | `$9.7849` (`$9.6212` active-hr Def; `$9.3635` `FOR=none`) |
| AHUB, no storm buffer, `730 h/mo` | `(54, 54)` | **`(202, 226)`** *(reverses `214..225`!)* | `$14.6857` (`$14.2643` `FOR=none`) |
| AHUB, `+10%` storm buffer, `730 h/mo` | `(63, 63)` | `(250, 274)` | `$14.6857` *(buffer adds $O(1)$)* |
| Non-AHUB (`windowsPaygHourly`), `220 h/mo` | `(46, 46)` | `(127, 142)` | — |
| Non-AHUB (`windowsPaygHourly`), `730 h/mo` | **`(69, 87)`** | **none** *(never crosses!)* | **`$20.9820`** (`> $20.67` Flex Ded) |

At `730 h/mo` (AHUB, no storm buffer), the step from `H = 5` to `H = 6` at `N = 214` (also triggering the LA grant hinge) pushes Pooled AVD back to `$4,596.77` (`$21.48/u`) vs. Flex Ded `$4,464.00` (`$20.86/u`) across `N = 214..225`, permanently crossing below only at `N = 226` (`$4,678.22` / `$20.70/u` vs. `$4,712.00` / `$20.85/u`). Because hyperbolic $O(1/N)$ amortization distorts small pilot pools, ADR 0074 keeps Layer C `FOR` strictly at estate scope (`estateSummary.forStandingLandingZoneMonthlyUsd`).

---

## 5. OS Disk and Azure Files Provisioned v1 vs. v2 Piecewise Geometry

### 5.1 Ephemeral vs. Managed OS Disk (Sweep 3a)

Comparing `Standard_D8ads_v6` (Ephemeral, `$0` managed disk, `ahbHourly = $0.516`) against `Standard_D8as_v6 + P10_LRS` (`$0.410/hr + $19.71/mo`) and `Standard_D8as_v5 + P10_LRS` (`$0.389/hr + $19.71/mo`):

**Proposition 4 (Exact Rational Ephemeral Crossovers).** *On pure compute + OS disk meters for $h \ge 0$, Ephemeral `D8ads_v6` beats `D8as_v6 + P10` iff $h < 9855/53 \approx 185.9434\text{ h/mo}$, and beats `D8as_v5 + P10` iff $h < 19710/127 \approx 155.1969\text{ h/mo}$.*

*Proof.* $0.516 h < 0.410 h + 19.71 \iff h < 19710/106 = 9855/53$; $0.516 h < 0.389 h + 19.71 \iff h < 19710/127$. $\square$

At `176 h/mo`, a 3-way inversion holds: `D8as_v5 + P10` (`$88.17`) `<` `D8ads_v6` Ephemeral (`$90.82`) `<` `D8as_v6 + P10` (`$91.87`). **Eligibility & residual-meter caveat (`H5`):** `select_os_disk` allows Ephemeral **only** on Commercial pooled pools with `sessionHostConfigEnabled = True` (automated host pools that delete/re-image rather than deallocate), triggering `partial-quote-required` for unmodeled residual meters: `helperVmStandardHourly = $0.22/hr` (`$160.60/mo` at `730h`, erasing `$9.11/host` `100h` savings below ~18 hosts), Managed HSM `7–90d` soft-delete (`$504–$6,480/HSM`), and `KeepOne` orphan hosts.

### 5.2 Provisioned v2 `5×` Guardrail Minimality and 3-Tier Envelope (Sweep 3b)

Microsoft Learn enforces a `5×` recommendation guardrail on Azure Files Provisioned v2 shares ($G \ge 32\text{ GiB}$):

- **SSD:** $\mathrm{Rec}_{\mathrm{IOPS}}^{\mathrm{SSD}}(G) = 3000 + G$, $\mathrm{Rec}_{\mathrm{TP}}^{\mathrm{SSD}}(G) = 100 + \lceil G/10 \rceil$.
- **HDD:** $\mathrm{Rec}_{\mathrm{IOPS}}^{\mathrm{HDD}}(G) = 1000 + \lceil G/5 \rceil$ (distinct from its `500 IOPS` provisionable minimum floor), $\mathrm{Rec}_{\mathrm{TP}}^{\mathrm{HDD}}(G) = 60 + \lceil G/50 \rceil$.

Let $r_I = \lfloor (I+4)/5 \rfloor$ and $r_T = \lfloor (T+4)/5 \rfloor$ for integers $I, T \ge 0$. `files_v2_guardrail_min_gib` returns $\max(32, g_I, g_T)$ with `SSD`: $g_I = \max(0, r_I - 3000)$, $g_T = 10(k_T - 1) + 1$ ($k_T = \max(0, r_T - 100) \ge 1$); `HDD`: $g_I = 5(k_I - 1) + 1$ ($k_I = \max(0, r_I - 1000) \ge 1$), $g_T = 50(k_T - 1) + 1$ ($k_T = \max(0, r_T - 60) \ge 1$).

**Theorem 3 (Exact Integer Minimality of `files_v2_guardrail_min_gib`).** *For every integer $I, T \ge 0$ and tier in `{"ssd", "hdd"}`, $G^* = \text{files\_v2\_guardrail\_min\_gib}(\text{tier}, I, T)$ is the unique least integer $G \ge 32$ satisfying both $5\,\mathrm{Rec}_{\mathrm{IOPS}}(G) \ge I$ and $5\,\mathrm{Rec}_{\mathrm{TP}}(G) \ge T$.*

*Proof.* For integer $G \ge 0$, integer step $s \ge 1$, base $B \ge 0$, and integer target $r \ge 0$, $B + \lceil G/s \rceil \ge r$ holds trivially when $k = \max(0, r - B) = 0$; when $k \ge 1$, $\lceil G/s \rceil \ge k \iff G/s > k - 1 \iff G \ge s(k - 1) + 1$ (for integer $G$). Applying $s \in \{10, 5, 50\}$ and SSD IOPS $B + G \ge r$, then taking $\max$ with `32`, yields the exact least feasible integer $G^*$. $\square$

Boundary-sampled across `160` `(tier, I, T)` pairs in `suite_5_ephemeral_and_provisioned_v2`.

### Exact kinks and crossovers on the `T7` ceiled ray ($I = 3G$, $T = \lceil G/10 \rceil$, `730 h/mo`, single-share, excluding ANF)

Monthly `centralus` rates (`× 730`): SSD = `$0.12337/GiB`, `$0.03358/IOPS`, `$0.04818/MiB/s` (free base `3000 IOPS`, `100 MiB/s`); HDD = `$0.00876/GiB`, `$0.04964/IOPS`, `$0.07373/MiB/s` (zero free base, `500 IOPS` / `60 MiB/s` provisionable floor).

| Capacity $G$ (GiB) | Event / Anchor | v1 Premium | v2 SSD | v2 HDD (billed GiB) | Lowest (3-tier) |
|---:|---|---:|---:|---:|---|
| `100` | Minimum v1 share floor | `$18.10` | `$12.34` | `$30.12` (`100`) | `v2_ssd_lrs` |
| `1000` | SSD free-base kink (10-GiB avg slope `$0.12337` → `$0.228928/GiB`) | `$181.00` | `$123.37` | `$165.05` (`1000`) | `v2_ssd_lrs` |
| `1653` | Exact integer $G^*_{\text{hdd} < \text{ssd}}$ (`$272.88 < $272.89`) | `$299.19` | `$272.89` | `$272.88` (`1653`) | `v2_hdd_lrs` |
| `2202` | Exact integer $G^*_{\text{v1} < \text{ssd}}$ (`$398.56 < $398.58`) | `$398.56` | `$398.58` | `$363.51` (`2202`) | `v2_hdd_lrs` |
| `2500` | Last HDD point before `5×` IOPS guardrail (`7500 ≤ 7500`) | `$452.50` | `$466.76` | `$412.63` (`2500`) | `v2_hdd_lrs` |
| `2502` | First active HDD guardrail (`7506 > 7505`, billed `2506`) | `$452.86` | `$467.26` | `$413.06` (`2506`) | `v2_hdd_lrs` |
| `4096` | Sweep 3b anchor (HDD billed `7286 GiB`) | `$741.38` | `$832.15` | `$704.03` (`7286`) | `v2_hdd_lrs` |

Note three real-world refinements verified in `suite_5` and reconciled in `sizing.py`: (1) the HDD guardrail first triggers at **`G = 2502`** (not `2501`, where $5(1000 + \lceil 2501/5 \rceil) = 7505 \ge 7503$); (2) under un-sharded **data-IOPS-only** modeling, HDD stays below v1 through integer `G = 16,666` (`I = 49,998 ≤ 50,000`), **but** `filesProvisionedV2HddLrs` carries a **`12,000` metadata IOPS ceiling** (`FILES_V2_HDD_MAX_META_IOPS`, hit at `G = 4,000` on `I = 3G`) which `select_storage_tier` in `sizing.py` now enforces (sharding `G = 4,096, I = 12,288` into 2 shares by default, or failing closed with `iops-ceiling-exceeded` when `allow_sharding=False`); (3) `sizing.py` now aligns `provisioned_tp = float(shares_required * tp_per_share)` with ceiled `tp_per_share` (`$704.03` on the single-share un-sharded `G = 4,096, I = 12,288, T = 409.6` formula vs. the historical `$704.00` un-ceiled drift), `2 × 2,048 GiB` HDD shares cost `$676.09/mo`, and `select_storage_tier` picks `anf:standard` (`$604.00/mo`) when ANF is enabled.

---

## 6. Four-Dimensional UX-Gated Pareto Frontier and Exact Decimal Contracts

`placement.py` maps every unblocked priced candidate $c \in S$ onto the 4-tuple (minimized coordinate-wise, zero blended weights):

$$\mathbf{v}(c) = \bigl(\text{recurringMonthlyTco}(c),\ \mathrm{opsRank}(c),\ -\mathrm{uxIsoRank}(c),\ -\mathrm{sovRank}(c)\bigr)$$

where `OPS_OVERHEAD_RANK` orders `saas-managed (0) < azure-iaas-managed (1) < customer-hci-hybrid (2) < local-pc (3)`, `uxIsolationFitRank` is `standing_rank * 2 + isolation_bonus` for AVD (`isolation_bonus = 1` for personal, `0` for pooled/remoteapp; `2` for W365; `1` for hybrid/local), and `sovereignFitRank` is `2` on non-commercial AVD / sovereign W365 / hybrid/local vs. `1` otherwise. Candidate $a \prec b$ iff $\mathbf{v}(a) \le \mathbf{v}(b)$ component-wise with at least one strict inequality.

**Proposition 5 (Strict Partial Order, Non-Empty Frontier, and Tie-Break Dominance).** *(a) $\prec$ is a strict partial order (irreflexive, asymmetric, transitive), so every finite non-empty $S$ has a non-empty Pareto frontier $\mathcal{F}(S)$. (b) Historically, `placement.py` sorted primaries by `(recurringMonthlyTco, opsRank, -C25_STANDING_RANK, target, sku)`, omitting `-uxIsoRank` and `-sovRank` — on **arbitrary** candidate sets, a dominated candidate could win that 5-tuple tie-break (witness: hypothetical `avd-a-pooled` with `v = (100, 1, 0, -1)` sorts before `avd-personal` with `v = (100, 1, -1, -1)`), and within `placement.py`'s target universe the primary remained $\in \mathcal{F}(S)$ only because `"avd-personal" < "avd-pooled" < "avd-remoteapp"` alphabetically put the `+1` isolation bonus first. `placement.py` now sorts `_tie_key` by `(recurringMonthlyTco, opsRank, -uxIsolationFitRank, -sovereignFitRank, -C25_STANDING_RANK, target, sku)`, guaranteeing Pareto optimality on arbitrary candidate sets as well.*

Verified in `suite_6_pareto_rounding_and_privacy` (including explicit transitivity checks, both synthetic and actual `_tie_key` sorts, `15%` simplicity callout with `primary_tco == 0.0` guard, exact `Decimal` `ROUND_HALF_UP` vs. `ROUND_HALF_EVEN` vs. IEEE-754 float witnesses, and `k = 10` complementary suppression assuming no external parent total is published).

---

## 7. Implementation-vs-Spec Audit and Epistemic Limits

| # | Area | `t7_crossover_sim.py` / `T7` | `sizing_cost_engine/` / ADR 0074 | Impact / Status |
|---|---|---|---|---|
| 1 | AHUB default | Always uses `ahbHourly` (`ahbApplied: True`) | Defaults to `windowsPaygHourly` unless `ahubEligibleAttested = True` | Theorem 1 holds for break-even; AVD-vs-W365 shifts sharply (§4). |
| 2 | Layer C `FOR` & Defender P2 | Embeds 24×7 Defender (`$10.001/host`) + new-workspace `FOR(H)` inside Sweep 2 | Estate-scoped `forStandingLandingZoneMonthlyUsd`; active-hour Defender (`$3.014` at `220h`); `isReusedWorkspace` removes `H = 5` hinge (`+$39.90/mo`); fixed fee retained at `H = 0`; `Stopped` bills compute+Defender vs. `Deallocated` | Separate scope; shift at `N=25, h=220` is `$62.87` vs. `$62.31/u`. |
| 3 | Sizing & autoscale defaults | Scalar `active_hours`, `concurrency = 0.75`, `max(2, ceil(0.75N/(8d)))` | `u_target = 0.80`, `p99` RAM, `10%` storm buffer; `autoscale.py` defaults `min_active_hosts=1, ramp_up_lead_hour=False` (`1654.0h`) | Sweep 2 is lower than production host counts only when `ceil(0.75N/(8d)) >= 2`. |
| 4 | Rounding & `riTrapDetected` | Binary float + Python `round()` (`295.7` v6 vs. `295.6` v5 from off-midpoint floats) | `Decimal` `ROUND_HALF_UP` + `add_usd`; `tco.py` now compares exact unrounded `Decimal` duty and break-even ratios (with `ri_years in (1, 3)` validation) | `H4` closed in `tco.py` (previously `±0.005` pp band across 8 RI pairs); 2-dp `breakEvenUtilizationPct` output preserved. |
| 5 | Storage ceilings & rounding | Single-share ceiled `T = ceil(G/10)`; no ANF or metadata cap | Multi-share sharding; `12k`/`35k` SSD metadata caps; `sizing.py` now enforces `FILES_V2_HDD_MAX_META_IOPS = 12000` in `select_storage_tier` and aligns `provisioned_tp` with ceiled `tp_per_share` | `M2` closed in `sizing.py` (`$704.03` single-share parity; `anf:standard = $604.00`; `2×2048` HDD = `$676.09`). |
| 6 | Omitted meters, rules & numeric guards | `strict_stale=False`; `T7` cites `2026-12-26`, `"Frontline"`, `costPerGoodUserHour` over priors | `defaultRouting="nat"` (`+$36.50/mo`); `19/33` `networkAndStanding` keys unavailable even in `centralus`; `eastus=0/16`, `eastus2=3/16`, `usgovvirginia=2/16`, `usgovarizona/texas=0/16`; `CANONICAL_RULE_IDS` lists all `17` rules (`15 -> 17`); `canonical.py` enforces `math.isfinite()` + non-negative guards (`L3`); `placement.py` `_tie_key` includes `-uxIsolationFitRank` and `-sovereignFitRank` | `L3`, `CANONICAL_RULE_IDS`, and `_tie_key` parity closed; W365 overages (`ancNote`/`mhnEgressNote`/`reserve.burstOverageNote`), LA 31-day lock-in/Purge, and `snapshotWarnDays=30` bypass noted. |
| 7 | Epistemic limits | Offline parametric model (`$0.00` live spend) | Zero `replicated` `C25` cells (`11` pilots, `N = 1..4`); excludes EA/MCA discounts, labor, and M365/Win11 licensing prerequisites | Re-calibrate once `C25` corpus cells and settled `C17` bills land (`H7.1`–`H7.5`). |

---

## Reproducing checks offline

`verify.py` validates standalone pure-stdlib formalizations (`0` network calls, `0` cloud spend, zero `scripts.*` imports). `build_math.py --check` requires `scripts/kb/requirements.txt` (`pyyaml`, `jsonschema`):

```powershell
py -3 -I math/003-ux-bounded-finops-crossover-geometry/verify.py
py -3 scripts/math/build_math.py --check
```
