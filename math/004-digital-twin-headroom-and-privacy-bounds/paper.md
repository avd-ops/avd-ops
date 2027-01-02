# M04 — Digital Twin Capacity Headroom and Small-Cohort Privacy Bounds

- **ID:** `M04`
- **Track:** Foundational
- **Verification tier:** `verified-numeric` (see [`verify.py`](verify.py); Lean 4 slot reserved in [`lean/README.md`](lean/README.md))
- **Published:** `2027-01-02`
- **License:** Prose, derivations, tables, and figures under CC BY-SA 4.0; code snippets, `verify.py`, and `lean/` under MIT ([`../LICENSE`](../LICENSE)).
- **Source specs & code:** [`docs/formal-validation-math-spec.md`](../../docs/formal-validation-math-spec.md) (§2.2, §3.4 #4, §3.5), [`docs/digital-twin-spec.md`](../../docs/digital-twin-spec.md), [`docs/thesis/T4-dual-track-avd-design.md`](../../docs/thesis/T4-dual-track-avd-design.md) (`T4`), [`docs/thesis/T4-calibration-sweep.md`](../../docs/thesis/T4-calibration-sweep.md), [`docs/thesis/T5-near-zero-avd-migration-factory.md`](../../docs/thesis/T5-near-zero-avd-migration-factory.md) (`T5`), [Decision 0031](../../docs/knowledge/decisions/0031-digital-twin-architecture.md) (`status: deprecated` under [Decision 0053](../../docs/knowledge/decisions/0053-recenter-on-measurement-benchmarking-and-governed-automation.md) §4), [Digital Twin concept](../../docs/knowledge/concepts/digital-twin.md), [`scripts/digital_twin/twin.py`](../../scripts/digital_twin/twin.py), [`scripts/digital_twin/redaction.py`](../../scripts/digital_twin/redaction.py), [`migration-factory/src/avdmf/core/delivery.py`](../../migration-factory/src/avdmf/core/delivery.py), [`migration-factory/src/avdmf/core/t5_simulator.py`](../../migration-factory/src/avdmf/core/t5_simulator.py), and companion blog post [Part 5](../../docs/blog/2027-01-02-math-of-avd-operations-digital-twin-headroom-privacy.md).

> Community research project, not for production, as is; not affiliated with the author's employer or Microsoft.
> Offline runs incur no live Azure spend (`$0.00`). Decision 0031 remains `deprecated` / reference-only under Decision 0053 §4; active twin loops are not scheduled, and all `T4`/`T5` empirical evaluations remain `pre-registered` (`0` live production migration or paired `H4.4` runs executed).

## Abstract

Offline capacity modeling and public benchmark sharing in Azure Virtual Desktop (AVD) share a structural failure mode: silently reusing the wrong threshold or privacy heuristic hides unsafe host-drain cliffs and re-identification risks. Specifically, conflating an `85%` opt-in headroom simulation ceiling with Azure Advisor's `60%` user-facing memory target multiplies un-floored host memory capacity by `17/12` (a `+5/12 ≈ +41.67%` relative increase), masking host-drain failures. Similarly, claiming formal $k$-anonymity ($k \ge 3$) across $N = 5$ estates is combinatorially vacuous because every partition admits at most one surviving class (`0` distinguishing quasi-identifier bits). This note formalizes the headroom, logon-storm, philosophy-coherence, and disclosure-limitation bounds implemented across `scripts/digital_twin/`, `T4`, and `migration-factory/`:

1. **Capacity headroom separation and drain safety (`twin.py`):** Separates $r_{\text{mem,default}} = 0.60$, $r_{\text{pack}} = 0.80$, and $r_{\text{mem,opt}} = 0.85$ (distinct from the `0.85` post-drain safe-capacity utilization `warn` SLO); proves exact inflation bounds and post-drain `fail`/`warn`/`pass` monotonicity for $d \in [0, H_{\text{act}})$ (Theorem 1); and verifies the `tests/fixtures/digital_twin/` witness and multi-session `vCPU >= 4` feasibility floor.
2. **Logon-storm envelope, TTL lattice, and fail-closed redaction (`twin.py`, `redaction.py`):** Formalizes the three-zone RTT envelope (`<= 100 ms` ideal, `(100, 150] ms` advisory, `> 150 ms` fail), optional operator-parameterized logon `p95` and IOPS ceilings, advisory freshness TTL lattice (`7d` / `30d` / `180d`), `provable-in-state-twin` vs. `requires-ephemeral-twin` proof boundary, and 4-regex fail-closed redaction + pseudonym checks.
3. **Design philosophy coherence, `EAR(S)` monotonicity, and `FOR(N)` dilution (`T4` v2, `T4-calibration-sweep.md`):** Proves coverage-bounded `EAR(S)` substitution monotonicity (Theorem 2) across all 8 `H4.3` fixtures and proves $O(1/N)$ fixed-overhead dilution $\mathrm{FOR}(N) \to 0$ (Theorem 3), deriving why component-level prohibitions are mandatory above `~200` users (`N = 166` crossing on `nz_leaked`) alongside the exact $Q_3$ crossover at $N^* = 59$.
4. **Small-cohort privacy impossibility at $N = 5$ estates (`formal-validation-math-spec.md` §3.5):** Proves that for $N = 5$ estates and $k \ge 3$ ($k = 2$ admits `3 + 2`), every partition yields at most one non-suppressed equivalence class (`0` distinguishing QI bits), exposes membership under dynamic 6th-estate arrival transitions (`3+2 -> 3+3`, `4+1 -> 5+1`/`3+3`, `5 -> 3+3`), and breaks $l \ge 2$-diversity on homogeneous or minority-suppressed classes (Theorem 4).
5. **Cohort-level hierarchical $k$-anonymity and cross-join linkage (`T5` `H5.4`, `delivery.py`, `t5_simulator.py`):** Proves soundness of `enforce_cohort_k_anonymity` (`uniqueCount == 0`, `minEquivalenceClassSize >= min_k` or empty export; Theorem 5), flags `privacyReport` raw count emission (`inputWaves`, `suppressedUnderMinUsers`, `suppressedForKAnonymity`) for omission on public shared exports, and verifies the 20-estate `H5.4` cross-join simulation (`99.14%` baseline uniqueness $\to$ `83.87%` mild coarsening $\to$ `0.0%` at `min_cohort_k = 3`, `min_k = 3`, `97.20%` cohort export retention).

---

## 1. Digital Twin Capacity Headroom Separation and Drain Margin

Let a pooled AVD host pool in `C11` (`avd-current-state-facts/v1`) have `allowNewSession` active hosts $H_{\text{act}} \ge 0$, optional `maxSessionLimit` $L_{\max} \in \mathbb{Z}_{\ge 1} \cup \{\infty\}$ (where `None` denotes $+\infty$), `runningHostFloor` $H_{\text{floor}} \ge 0$, and drain count $d \in \mathbb{Z}_{\ge 0}$. Let `C27` (`avd-measured-usage/v1`) supply peak concurrency $P_{\text{peak}} \ge 0$, and let `C25` (`avd-benchmark-result/v1`) supply integer vCPUs $v \ge 1$, host memory $M > 0$ (GiB), `experienceGate` $\in \{\text{pass}, \text{warn}, \text{fail}\}$, `p95` per-session memory $m_{95} > 0$ (MiB), and empirical passing density $d_{\max} > 0$ (**strictly `maxPassingSessionsPerVcpu`**, never `sessionsPerVcpuTested`).

`docs/formal-validation-math-spec.md` §3.4 #4 and `twin.py` separate three distinct capacity ratios that were previously conflated:

- **$r_{\text{mem,default}} = 0.60$ (`DEFAULT_MEMORY_HEADROOM_RATIO`):** Azure Advisor user-facing `P99` memory rightsize ceiling (`ref:advisor-vm-rightsize#user-facing-targets`).
- **$r_{\text{pack}} = 0.80$ (`storagePackingCeiling`):** Azure Files `100 TiB` / `100k IOPS` `1.25x` packing ceiling (`gap:scale-and-sharding`), distinct from host memory headroom.
- **$r_{\text{mem,opt}} = 0.85$ (`OPT_IN_MEMORY_HEADROOM_RATIO`):** Explicit raw VM memory simulation override (`--memory-headroom 0.85`), never the default — and distinct from the `0.85` post-drain safe-capacity utilization `warn` SLO on $U'(r)$ below.

For any headroom ratio $r \in (0, 1]$ and pooled pool limit $L_{\max} \ge 1$ (or $+\infty$), `simulate_host_drain` defines:

$$\rho_{\text{cpu}} = \lfloor v \cdot d_{\max} \rfloor, \qquad \rho_{\text{mem}}(r) = \left\lfloor \frac{1024 M \cdot r}{m_{95}} \right\rfloor,$$

$$\rho_{\text{safe}}(r) = \max\!\bigl(1,\; \min(\rho_{\text{cpu}}, \rho_{\text{mem}}(r))\bigr), \qquad \rho_{\text{eff}}(r) = \min\!\bigl(L_{\max},\; \rho_{\text{safe}}(r)\bigr).$$

After draining $d$ active hosts, $H' = \max(0, H_{\text{act}} - d)$, post-drain safe capacity is $C'(r) = H' \cdot \rho_{\text{eff}}(r)$, and post-drain utilization against safe capacity (when $C'(r) > 0$) is $U'(r) = \mathrm{round}_4(P_{\text{peak}} / C'(r))$. `simulate_host_drain` assigns verdict $V(r, d) \in \{\text{pass}, \text{warn}, \text{fail}\}$ as:

- **`fail`:** $\text{experienceGate} \ne \text{pass} \;\lor\; H' = 0 \;\lor\; C'(r) < P_{\text{peak}}$;
- **`warn`** (if not `fail`): $U'(r) \ge 0.85 \;\lor\; H' < H_{\text{floor}}$;
- **`pass`:** otherwise.

**Theorem 1 (Headroom Inflation and Drain Safety Monotonicity).** *For all valid host and workload parameters ($v \ge 1, M > 0, m_{95} > 0, d_{\max} > 0, H_{\text{act}} \ge 0, P_{\text{peak}} \ge 0, L_{\max} \in \mathbb{Z}_{\ge 1} \cup \{\infty\}$):*

1. *Un-floored memory-bound multiplier between opt-in and default headroom is exact:*
   $$\frac{1024 M \cdot r_{\text{mem,opt}} / m_{95}}{1024 M \cdot r_{\text{mem,default}} / m_{95}} = \frac{0.85}{0.60} = \frac{17}{12} = 1.41\overline{6},$$
   *a relative increase of $+5/12 \approx +41.67\%$. Under integer $\lfloor \cdot \rfloor$, discrete jumps can exceed or fall below $+41.67\%$ (e.g., $\lfloor 2.833 \rfloor = 2 \to 3$ gives $+50.0\%$, whereas on `tests/fixtures/digital_twin/` $13 \to 18$ gives $+38.46\%$ uncapped or $13 \to 16$ $+23.08\%$ capped at $L_{\max} = 16$).*
2. *For $0 < r_1 \le r_2 \le 1$, $\rho_{\text{mem}}(r_1) \le \rho_{\text{mem}}(r_2)$, hence $\rho_{\text{eff}}(r_1) \le \rho_{\text{eff}}(r_2)$ and $C'(r_1) \le C'(r_2)$ at every drain count $d$. Under `experienceGate == "pass"`, $V(r, d)$ is monotonically non-improving in $d \ge 0$ (`pass` $\to$ `warn` $\to$ `fail`), and for every $d \in [0, H_{\text{act}})$ (so $H' \ge 1$) $V(r, d)$ is monotonically non-worsening in $r$ (`fail` $\to$ `warn` $\to$ `pass`; when $d \ge H_{\text{act}}$, $H' = 0$ forces `fail` regardless of $r$).*
3. *Whenever $1024 M \cdot r / m_{95} < 1$ (so $\rho_{\text{mem}}(r) = 0$) and $\rho_{\text{cpu}} \ge 1$, the `max(1, ...)` clamp forces $\rho_{\text{safe}}(r) = 1$, and for any pooled pool ($L_{\max} \ge 1$) $\rho_{\text{eff}}(r) = 1$ exceeds the raw memory ceiling (audit item §6 #2).*
4. *Multi-session feasibility floor: when $v < 4$ (`MIN_MULTISESSION_VCPU = 4`), `simulate_host_drain` emits a non-fatal multi-session SKU feasibility warning.*

*Proof.* (1) Canceling $1024 M / m_{95} > 0$ leaves $0.85 / 0.60 = 17/12 = 1 + 5/12$. (2) Multiplication by $1024 M / m_{95} > 0$, $\lfloor \cdot \rfloor$, $\min(\rho_{\text{cpu}}, \cdot)$, $\max(1, \cdot)$, $\min(L_{\max}, \cdot)$, and scaling by $H' \ge 0$ preserve weak monotonicity. Increasing $d$ weakly decreases $H'$ and $C'(r)$ and weakly increases $P_{\text{peak}} / C'(r)$ (preserved by $\mathrm{round}_4$); for $d < H_{\text{act}}$, $H' \ge 1$ so increasing $r$ weakly increases $C'(r)$ and weakly decreases $P_{\text{peak}} / C'(r)$. Each trigger predicate for `fail` and `warn` is therefore monotone under `pass` $<$ `warn` $<$ `fail`. (3) Direct from $\max(1, 0) = 1$ and $\min(L_{\max}, 1) = 1$ for $L_{\max} \ge 1$. $\square$

### Fixture Witness (`tests/fixtures/digital_twin/`)

On `c11-facts.json` ($H_{\text{act}} = 10$, $L_{\max} = 16$, $H_{\text{floor}} = 4$), `c25-benchmark.json` ($v = 4$, $M = 32\text{ GiB}$, $d_{\max} = 4.0$, $m_{95} = 1510\text{ MiB}$, `experienceGate = "pass"`), and `c27-usage.json` ($P_{\text{peak}} = 120$):

- $\rho_{\text{cpu}} = \lfloor 4 \times 4.0 \rfloor = 16$.
- **Default $r = 0.60$:** $\rho_{\text{mem}}(0.60) = \lfloor 19660.8 / 1510 \rfloor = 13$, so $\rho_{\text{eff}}(0.60) = \min(16, 13) = 13$. At $d = 1$ ($H' = 9$), $C'(0.60) = 117 < 120 \implies$ **`fail`**. Even at $d = 0$ ($H' = 10$), $C'(0.60) = 130$ yields $U'(0.60) = 0.9231 \ge 0.85 \implies$ **`warn`**.
- **Opt-in $r = 0.85$:** $\rho_{\text{mem}}(0.85) = \lfloor 27852.8 / 1510 \rfloor = 18$ (an uncapped $18/13 = 1.3846$, $+38.46\%$ jump), capped by $L_{\max} = 16$ to $\rho_{\text{eff}}(0.85) = 16$. At $d = 1$, $C'(0.85) = 144 \ge 120$ and $U'(0.85) = 0.8333 < 0.85 \implies$ **`pass`**; at $d = 2$, $C'(0.85) = 128$ and $U'(0.85) = 0.9375 \ge 0.85 \implies$ **`warn`**; at $d = 4$, $C'(0.85) = 96 < 120 \implies$ **`fail`**.

Verified in `suite_1_headroom_and_drain_safety` (including negative `vcpu = 2` warning and missing `maxPassingSessionsPerVcpu` fail-closed error).

---

## 2. `tp-01` Logon-Storm Envelope, TTL Lattice, and Redaction Invariants

`simulate_tp01_logon_storm` evaluates network and storage envelopes over redacted `C11`, `C25`, and `C27` snapshots:

1. **Three-zone RTT envelope:** With `IDEAL_RTT_P95_MS = 100.0` (`ref:avd-insights-use-cases#rtt-ideal-100-poor-200`) and `MAX_RTT_P95_MS = 150.0` (`ref:avd-prerequisites#rtt-under-150`):
   - $\text{rtt}_{P95} \le 100\text{ ms}$: ideal (pass, zero warnings);
   - $100\text{ ms} < \text{rtt}_{P95} \le 150\text{ ms}$: advisory warning only (`pass` if other gates hold);
   - $\text{rtt}_{P95} > 150\text{ ms}$: hard `fail`.
2. **Operator-parameterized logon `p95` and storm IOPS:** Observed logon duration takes $L_{\text{obs}} = \max(L_{\text{C27},P95},\; \text{ttc}_{\text{C11},P95} \text{ or } 0)$. Because published baselines list `logonDurationSeconds.p95` as `standing: baseline` (`gap:logon-target`), `twin.py` **never** hardcodes a universal `30 s` failure: `max_logon_p95_seconds` and `storage_iops_ceiling` are both optional (`None` skips that check), so a logon failure fires iff an explicit ceiling `max_logon_p95_seconds` is supplied and $L_{\text{obs}} > L_{\max}$, and a storm-IOPS failure fires iff `storage_iops_ceiling` is supplied and $I_{\text{storm}} = \mathrm{round}_2(P_{\text{peak}} \cdot i_{\text{storm},P95}) > I_{\text{ceil}}$.
3. **Freshness TTL lattice (advisory decoupling):** With `now_utc` reference $t_{\text{ref}}$ (assuming non-negative clock ordering $t_{\text{ref}} \ge t_s$, i.e., `age >= 0`), snapshot ages $a_s = (t_{\text{ref}} - t_s) / 86400$ compare against closed TTLs $(\text{TTL}_{\text{C11}}, \text{TTL}_{\text{C27}}, \text{TTL}_{\text{C25}}) = (7, 30, 180)$ days. Any $a_s > \text{TTL}_s$ flips `stale = True`, `confidence = "low-confidence"`, and `requiresLiveRecheck = True` (boundary $a_s = \text{TTL}_s$ stays `high`), while `verdict` remains decoupled so stale snapshots still compute deterministic pass/warn/fail diagnostics flagged low-confidence.
4. **Proof-boundary partition & fail-closed redaction (`redaction.py`):** Every offline output is tagged `provable-in-state-twin`, while OS image, WDOT, Defender exclusion, and FSLogix filter-driver regressions remain explicitly tagged `requires-ephemeral-twin` (requiring a spend-gated Tier B run under `go batch <id> $<total>`). Before any simulation runs, `validate_contract_redaction` recursively walks all JSON keys and string values, rejecting matches to 4 explicit regex classes (`GUID_RE`, `IPV4_RE`, `EMAIL_RE`, and 5-prefix `SECRET_RE`: `SharedAccessKey=`, `AccountKey=`, PEM headers, `ghp_`, `github_pat_`) and enforcing strict pseudonym formats (`est-[0-9a-f]{8}`, `sub-[0-9a-f]{8}`, `hp-[0-9a-f]{8}`, `grp-[0-9a-zA-Z-]{2,16}`). It intentionally omits SAS `sig=`, JWTs, ARM `/resourceGroups/` paths, UNC paths, IPv6, generic auth headers, and bare hostnames, complementing `redact_guard.py` rather than replacing broader leak scanners.

Verified across all RTT zones, optional logon/IOPS ceilings, TTL boundary exactness, and redaction negative controls in `suite_2_tp01_ttl_and_redaction`.

---

## 3. Design Philosophy Coherence, `EAR(S)` Monotonicity, and `FOR(N)` Dilution (`T4`)

In [`T4` v2](../../docs/thesis/T4-dual-track-avd-design.md), every estate declares a composable `avd-design-philosophy/v1` profile over one **Shared Non-Negotiable Floor** (UX gates, identity/host hardening, scaling/oversight invariants). Any violation of the Shared Floor scores a hard `gap` regardless of declared `stances` (`infraPosture`, `hostLifecycle`, `trustBoundary`, `identityModel`, `toolingStrategy`, `resiliencyStance`).

### 3.1 Coverage-Bounded Entitlement Activation Ratio `EAR(S)`

Let a declared paid suite $S$ have control set $C(S)$, positive weights $w_i > 0$, activation levels $a_i \in [0, 1]$ (binary $\{0, 1\}$ in `T4`), and substitute indicators $m_i \in \{0, 1\}$ (`1` when control $i$ is legitimately marked `not-applicable` via `declaredSubstitutes[]`). Let $C_{\text{app}}(S) = \{i \in C(S) : m_i = 0\} \ne \emptyset$, $A = \sum_{i \in C_{\text{app}}(S)} w_i a_i$, and $W = \sum_{i \in C_{\text{app}}(S)} w_i > 0$. Then:

$$\mathrm{EAR}(S) = \frac{A}{W} \in [0, 1].$$

**Theorem 2 (`EAR(S)` Coverage-Bounded Substitution Monotonicity).** *Suppose $|C_{\text{app}}(S)| \ge 2$, $w_i > 0$, $a_i \in [0, 1]$, and an applicable control $j \in C_{\text{app}}(S)$ is excluded via `declaredSubstitutes[]` ($m_j: 0 \to 1$), leaving $W' = W - w_j > 0$. Then:*

$$\mathrm{EAR}'(S) - \mathrm{EAR}(S) = \frac{w_j\,(A - a_j W)}{W\,(W - w_j)}.$$

*Consequently:*
1. *If $j$ is **inactive** ($a_j = 0$): $\mathrm{EAR}'(S) - \mathrm{EAR}(S) = \frac{w_j A}{W(W - w_j)} \ge 0$, with strict increase iff $A > 0$ ($\mathrm{EAR}(S) > 0$).*
2. *If $j$ is **active** ($a_j = 1$): $\mathrm{EAR}'(S) - \mathrm{EAR}(S) = \frac{w_j(A - W)}{W(W - w_j)} \le 0$, with strict decrease iff $A < W$ ($\mathrm{EAR}(S) < 1$).*
3. *Because `EAR(S)` measures claim-adjusted activation coverage **assuming** every `declaredSubstitutes[]` entry is valid and no substitution with $W' > 0$ breaks $\mathrm{EAR}(S) \in [0, 1]$, `T4` pairs `EAR(S)` with mandatory hard trap gates (such as `e7-gsa-multisession-trap`) and substitute-evidence checks.*

*Proof.* Computing $\frac{A - a_j w_j}{W - w_j} - \frac{A}{W} = \frac{W(A - a_j w_j) - A(W - w_j)}{W(W - w_j)} = \frac{w_j(A - a_j W)}{W(W - w_j)}$. Since $w_j, W, W - w_j > 0$, substituting $a_j = 0$ gives numerator $w_j A \ge 0$ (strictly positive iff $A > 0$), and substituting $a_j = 1$ gives numerator $w_j(A - W) \le 0$ (strictly negative iff $A < W$). $\square$

On the 8 `H4.3` fixtures in `T4-calibration-sweep.md` (§5), Theorem 2 explains why `e5-activated-with-3p-siem-edr` (`5/5 (2 NA)`) rises from `5/7` (`71.4%`) to `100.0%` once two inactive native controls have genuine `declaredSubstitutes[]` evidence, why the prior cutoff `EAR >= 80%` separates activated (`100%`) from partial (`e5-security-only-no-purview`: `4/7` $\to$ `57.1%` unweighted / `64.7%` severity / `61.1%` risk, where a `60%` threshold would falsely pass severity and risk weights!) and shelfware (`0%`–`38%`), and why `e7-gsa-multisession-trap` still fails hard despite `10/10 = 100%` `EAR` (note `T4-calibration-sweep.md` §5 publishes the rounded percentage table without listing raw per-control weights, so `verify.py` verifies `EAR(S)` with explicit representative integer weight vectors matching every table entry).

### 3.2 `FOR(N)` Dilution and `Q3` Cost-Risk Inversion Crossover

For user count $N \ge 1$, let fixed standing infrastructure overhead be $L_0 > 0$ and active variable compute/storage spend be $V(N)$ (in `T4-calibration-sweep.md`, `centralus` `2026-12-22`, Linux base meters: $H(N) = \max(2, \lceil N/32 \rceil)$ hosts at `220 h/mo` using `Standard_D8ads_v5` at `$0.466/hr` for `nz_*` or `Standard_D8as_v6` at `$0.41/hr` for `ent_std_*`, plus $S(N) = \max(100, \lceil 37.5 N \rceil)$ GiB Premium Files at `$0.181/GiB-mo`). Then:

$$\mathrm{FOR}(N) = \frac{L_0}{L_0 + V(N)}.$$

For `infraPosture: consumption-first`, `T4` enforces both active `FOR <= 5%` (`standing: prior`) and idle absolute-dollar floors when hosts are off (`<= $1/mo` SIEM idle, `<= $2/mo` paging idle, `<= $10/mo` JIT recovery cold floor).

**Theorem 3 (`FOR(N)` $O(1/N)$ Dilution and `Q3` Inversion Threshold).**
1. *For any fixed leak $L_0 > 0$ and target threshold $\tau \in (0, 1)$, $\mathrm{FOR}(N) \le \tau \iff V(N) \ge L_0(1 - \tau)/\tau$. When $V(N) = c_V N + O(1)$ with positive asymptotic slope $c_V = \lim_{N \to \infty} V(N)/N > 0$, $\mathrm{FOR}(N) = \frac{L_0}{c_V N} + O(N^{-2}) \to 0$ as $O(1/N)$.*
2. *In `T4-calibration-sweep.md` (`centralus`, `2026-12-22`), a `$91.35/mo` standing leak (`nz_leaked`: 1 idle NAT Gateway `$32.85` + 4 Private Endpoints `$29.20` + 10 GB billable Log Analytics `$27.60` + `$1.70` base) dilutes from `27.65%` at $N = 5$ and `19.60%` at $N = 25$ down to `7.74%` at $N = 100$, crosses below `5%` at **`N = 166` users** (`5.001%` at `N = 165` vs. `4.983%` at `N = 166`), and reaches `3.50%` at $N = 250$ and `0.36%` at $N = 2,500$ — proving why `T4` mandates component-level standing-meter prohibitions above `~200` users.*
3. *For `ent_std_q3_floor` (`H = 2` constant standing overhead `$1,230.82/mo` for $1 \le N \le 64$) against the `$21.00/u/mo` E5–E3 commercial list delta, standing Azure platform overhead exceeds upgrading every user from E3 to E5 iff $N \le \lfloor 1230.82 / 21 \rfloor = 58$, yielding an exact crossover at **$N^* = 59$ users** (`$21.22/u` at $N = 58$ vs. `$20.86/u` at $N = 59$).*

*Proof.* $\frac{L_0}{L_0 + V(N)} \le \tau \iff L_0 \le \tau L_0 + \tau V(N) \iff V(N) \ge L_0 \frac{1 - \tau}{\tau}$. With $V(N) = c_V N + O(1)$, $\mathrm{FOR}(N) = \frac{L_0}{c_V N(1 + O(1/N))} = \frac{L_0}{c_V N} + O(N^{-2})$. For `ent_std_q3_floor` with $N \le 64$, $H(N) = \max(2, \lceil N/32 \rceil) = 2$, so standing overhead (`$1,162.20` fixed + `2 * ($19.71 + $14.60)`) is `$1,230.82/mo`; solving $1230.82 / N < 21.00$ for integer $N \in [1, 64]$ yields $N > 58.6105 \implies N^* = 59$. For $65 \le N \le 96$, $H(N) = 3$ gives standing `$1,265.13/mo` (`<= $19.46/u/mo` at $N = 65$); for $N \ge 97$, $H(N) \ge 4$ gives standing `>= $1,299.44/mo` (`<= $13.40/u/mo` at $N = 97$, `$12.99/u/mo` at $N = 100$) — strictly below `$21.00/u/mo` for all $N \ge 59$. $\square$

Verified across all 6 user bands and all 8 `H4.3` fixtures in `suite_3_t4_ear_and_for_bounds` (matching `T4-calibration-sweep.md` under `ROUND_HALF_UP`).

---

## 4. Combinatorial Impossibility of Non-Trivial $k$-Anonymity at $N = 5$ Estates

Earlier schema notes (`assess-index.schema.json`) proposed enforcing $k$-anonymity ($k \ge 3$) and $l$-diversity ($l \ge 2$) across $N = 5$ consenting estates sharing 7 quasi-identifiers (`docs/formal-validation-math-spec.md` §2.2 & §3.5).

**Theorem 4 (Combinatorial Impossibility at $N = 5$ for $k \ge 3$).** *Let $N = 5$ records be partitioned into disjoint equivalence classes $\{E_1, \dots, E_m\}$ with published classes required to satisfy $|E_j| \ge k$ for $k \ge 3$ (note $k = 2$ admits a `3 + 2` partition; any class with $|E_j| < k$ is suppressed):*

1. *Every valid partition has **at most one** non-suppressed equivalence class, whose size is $c \in \{3, 4, 5\}$ (with $5 - c \in \{0, 1, 2\}$ suppressed records).*
2. *Over any non-trivial published set ($c \ge 3$), all surviving records must share identical generalized quasi-identifiers, preserving **$\log_2 1 = 0$ bits** of inter-estate quasi-identifier (QI) distinguishing information (distinct from any sensitive attribute).*
3. *Under dynamic arrival of a 6th estate, comparing sequential releases ($N = 5 \to N = 6$) shifts surviving and suppressed class counts (`3+2 -> 3+3`, `4+1 -> 5+1` or `3+3`, `5 -> 3+3`), exposing the suppressed or newly grouped estate's membership via count differencing.*
4. *For distinct $l \ge 2$-diversity on a binary sensitive attribute, any partition fails whenever all $5$ estates share one label (`5-0`), or when a `3-2` or `4-1` dataset suppresses the minority records ($c \in \{3, 4\}$ homogeneous class); even on a `3-2` split, $l = 2$ holds only at $c = 5$ with `0` distinguishing QI bits.*

*Proof.* (1) If two distinct published classes existed with $|E_1|, |E_2| \ge k \ge 3$, then $N \ge |E_1| + |E_2| \ge 6 > 5$, contradiction. Hence $m_{\text{pub}} \in \{0, 1\}$, and if $m_{\text{pub}} = 1$, $3 \le |E_1| \le 5$. (2) A single equivalence class maps all $c$ surviving records to one identical QI tuple, leaving $1$ distinct QI tuple ($\log_2 1 = 0$ bits). (3) Comparing a size-$5$ release (`3+2`, `4+1`, or `5`) against a size-$6$ release (`3+3` or `5+1`) leaks whether the 6th estate joined the suppressed minority or split an existing `5` class. (4) On `5-0`, every subset has $1$ distinct value ($l = 1$); on `3-2` (`4-1`), suppressing the $2$ (`1`) minority estates leaves $c = 3$ (`c = 4`) identical labels ($l = 1 < 2$), so $l \ge 2$ forces $c = 5$ (all estates collapsed to one QI class). $\square$

Theorem 4 proves why `docs/formal-validation-math-spec.md` §3.5 strips formal $k$/$l$-anonymity claims at $N = 5$ and keeps `source: estate` records **offline-quarantined by maintainer policy** (`sampleHostsBand >= "3-9"`, `sampleSessionsBand >= "10-25"`, excluded from public `datapackage.json`).

---

## 5. Cohort-Level Hierarchical $k$-Anonymity and Cross-Join Linkage (`T5` `H5.4`)

Whereas $N = 5$ *estates* cannot support non-trivial $k$-anonymity, intra-estate or cross-estate *cohort* exports (`avd-wave-plan-shared-export/v1` in `delivery.py`) contain dozens of cohorts per estate ($N_{\text{cohorts}} \gg k$). Still, `T5` `H5.4` shows that `k_users >= 10` size banding alone fails under cross-joining (`C27 + C28 + C29`): an adversary joining `(region, waveWeek, sizeBand, appFingerprint)` uniquely isolates small cohorts carrying rare LOB apps.

Given cohort records $R$, ordered quasi-identifier hierarchy $(q_1, \dots, q_d)$ with wildcards $w_1, \dots, w_d$, and target $k_{\min} \ge 2$ (`default = 3`), `enforce_cohort_k_anonymity` executes:

1. For $j = 1, \dots, d$: count current equivalence-class sizes $c(r) = |\{r' \in R : \mathbf{q}(r') = \mathbf{q}(r)\}|$; for every $r$ with $c(r) < k_{\min}$ and $r[q_j] \ne w_j$, generalize $r[q_j] \leftarrow w_j$.
2. Fail-closed filter: emit $R_{\text{exp}} = \{r \in R : c_{\text{final}}(r) \ge k_{\min}\}$, sorted deterministically by $\mathbf{q}(r)$ (`harden_shared_c29_export` uses the 4-level QI hierarchy `("profileFamily", "sizeBand", "macroGeo", "ring")`, stripping `groupIds`, `sourcePoolId`, `targetPoolId`, `stampId`, `warnings`, exact `userCount`, exact `estimatedDeltaSyncHours`, and per-cohort app lists, and rotating estate/engagement pseudonyms with a per-export `export_salt`; `t5_simulator.py` `H5.4` evaluates the 3-level hierarchy `("sizeBand", "macroGeo", "ring")` with `profileFamily` omitted).

**Theorem 5 (Soundness of `enforce_cohort_k_anonymity` and Differencing Caveat).** *For every finite cohort list $R$, hierarchy $(q_1, \dots, q_d)$, and integer $k_{\min} \ge 2$:*
1. *Every equivalence class in $R_{\text{exp}}$ has size $\ge k_{\min}$, so `uniqueCount == 0` always and either `exportedCount == 0` or `minEquivalenceClassSize >= k_min`.*
2. *Generalization before fail-closed filtering is strictly order-dependent across $(q_1, \dots, q_d)$ and is non-minimal when single-step generalization on $q_2$ could have satisfied $k_{\min}$ without generalizing $q_1$.*
3. *Differencing & projection caveat: `harden_shared_c29_export` directly emits `inputWaves`, `suppressedUnderMinUsers`, and `suppressedForKAnonymity` inside `privacyReport` alongside `exportedRecords`. Because `suppressedForKAnonymity == 1` with `inputWaves` exposes single-cell differencing (`1` suppressed cohort), publishers MUST omit `inputWaves`, `suppressedUnderMinUsers`, and `suppressedForKAnonymity` on public shared exports (analogous to `M02`/`M03` complementary suppression), ensure callers project away non-QI fields (`constraints`, `waiverCount`) across separate exports, and rotate per-export `export_salt`.*

*Proof.* (1) Step 2 retains $r$ iff $c_{\text{final}}(r) \ge k_{\min}$. Because $\mathbf{q}(r)$ is unchanged after step 2, every non-empty equivalence class in $R_{\text{exp}}$ has size $c_{\text{final}}(r) \ge k_{\min} \ge 2 > 1$, so `uniqueCount == 0`. (2) Step 1 mutates $q_1$ greedily using counts before examining $q_2$; on $(A, X) \times 1, (A, Y) \times 2, (B, Z) \times 2$ (`min_k = 3`), `(q1, q2)` collapses all 5 records to `(*, *)` (`exportedCount = 5`, `min_k = 5`) whereas `(q2, q1)` collapses `A` to `(A, *) x 3` and suppresses `B` (`exportedCount = 3`, `min_k = 3`). (3) Immediate when `inputWaves` and `suppressedUnderMinUsers` are emitted alongside `suppressedForKAnonymity = 1`. $\square$

### `H5.4` 20-Estate Cross-Join Verification (`t5_simulator.py` parity)

Reproducing the deterministic 20-estate simulation (`seeds 54000..54019`, `465` cohorts with `userCount >= 10` across `1,000–25,000`-user estates, 3-level QI hierarchy `("sizeBand", "macroGeo", "ring")`):

| Export regime | Cohorts exported | Unique rate | Min eq. class $k$ | Cohort export retention |
|---|---:|---:|---:|---:|
| Baseline (`k_users >= 10` size-band only) | `465` | `99.14%` | `1` | `100.0%` |
| Mild coarsening (drop rare apps $< 3$, bi-weekly, `10-100`/`100+`) | `465` | `83.87%` | `1` | `100.0%` |
| **Hardened (`stripped + min_cohort_k = 3`)** | **`452`** (`62` gen., `13` supp.) | **`0.0%`** | **`3`** | **`97.20%`** |

Note that `97.20%` (`452/465`) measures cohort export retention rather than QI attribute fidelity (`62` of the `452` exported cohorts were generalized). Verified in `suite_5_cohort_k_anonymity_and_h54` (alongside the order-sensitivity witness asserting `minEquivalenceClassSize >= 3` and `uniqueCount == 0` on both permutations, plus the fail-closed `tiny` export witness).

---

## 6. Implementation-vs-Spec Audit and Epistemic Limits

| # | Area | Finding / Parity Status | Impact / Action |
|---|---|---|---|
| 1 | `twin.py` constant reconciliation | All 5 defects flagged in `formal-validation-math-spec.md` §2.1 & §3.4 #4 are resolved in `scripts/digital_twin/twin.py`: `0.60` default memory headroom (`0.85` opt-in), `MAX_RTT_P95_MS = 150.0` (`100.0` ideal warning), optional `max_logon_p95_seconds` & `storage_iops_ceiling`, `maxPassingSessionsPerVcpu` required, `vcpu < 4` feasibility warning, and advisory `low-confidence` freshness decoupling (`age >= 0`). | Verified against `tests/fixtures/digital_twin/`. |
| 2 | `twin.py` `max(1, ...)` clamp, `m_95 <= 0`, & rounding | `max(1, min(cpu_bound, mem_bound))` yields `>= 1` even if `mem_bound == 0` (so any pooled pool `L_max >= 1` stays `>= 1`); `m_95 <= 0` is unguarded (would raise `ZeroDivisionError`); `U'(r)` uses `round(..., 4)` before comparing `>= 0.85`, so `0.84996` rounds to `0.85` (`warn`). | Explicit in Theorem 1; non-issue at valid positive AVD session memory (`m_95 > 0`, `M >= 8 GiB`). |
| 3 | `redaction.py` regex scope | Enforces 4 regex classes (`GUID`, `IPv4`, `EMAIL`, 5-prefix `SECRET_RE`) + strict `C11`/`C27` pseudonyms; intentionally omits SAS `sig=`, JWTs, ARM `/resourceGroups/` paths, UNC paths, IPv6, generic auth headers, and bare hostnames. | Complements `redact_guard.py`; callers must sanitize upstream collectors before ingestion. |
| 4 | `T4` simulator provenance | `T4-dual-track-avd-design.md` §7 notes `T4-calibration-sweep.md` lacked a standalone SHA-256-pinned simulator script; `M04/verify.py` now independently reproduces all 6-band `FOR` (`ROUND_HALF_UP`) and `H4.3` `EAR` percentages using pure stdlib. | Keeps `docs/thesis/T4-*` frozen; provenance gap closed in `M04`. |
| 5 | `delivery.py` `privacyReport` counts & QI levels | `harden_shared_c29_export` uses 4-level QI hierarchy `("profileFamily", "sizeBand", "macroGeo", "ring")` (vs. 3-level in `H5.4`) and emits `inputWaves`, `suppressedUnderMinUsers`, and `suppressedForKAnonymity` directly inside `privacyReport`, plus non-QI fields (`constraints`, `waiverCount`). | Omit `privacyReport` counts and project non-QI fields on public shared exports; rotate per-export `export_salt`. |
| 6 | Epistemic limits | `Decision 0031` is `deprecated` / reference-only under `Decision 0053` §4; `T4` (`H4.4`) and `T5` remain `pre-registered` with `0` live Azure runs; `M04` proves internal consistency of offline capacity/privacy bounds, not empirical guest telemetry or real-tenant re-identification resistance beyond the modeled QIs. | Live telemetry calibration awaits `C25` corpus expansion (`avd-toolkit/benchmark/`). |

---

## Reproducing checks offline

`verify.py` validates standalone pure-stdlib formalizations (`0` network calls, `0` cloud spend, zero `scripts.*` or `avdmf` imports). `build_math.py --check` requires `scripts/kb/requirements.txt` (`pyyaml`, `jsonschema`):

```powershell
py -3 -I math/004-digital-twin-headroom-and-privacy-bounds/verify.py
py -3 scripts/math/build_math.py --check
```
