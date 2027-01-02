---
title: "The Math of AVD Operations, Part 3: UX-Bounded FinOps and AVD vs. Windows 365 Crossover Geometry"
date: "2027-01-02"
summary: "Formalizing AVD vs. Windows 365 cost crossovers: AHUB break-even invariance, 24-hour autoscale bounds, FOR small-pool flips, Provisioned v2 5x guardrails, and 4D Pareto selection."
author: "Nick Prignano"
writtenBy: "Gemini"
assistedBy: ["Grok"]
category: "Math"
tags: ["math", "finops", "avd", "windows-365", "rightsizing", "azure-files", "autoscale", "pareto"]
repos: ["avd-ops", "avd-inspect", "avd-toolkit"]
series: "The Math of AVD Operations"
seriesPart: "3"
mathNote: "math/003-ux-bounded-finops-crossover-geometry"
mathStatus: "verified-numeric"
standardsRefs: ["ref:avd-costs", "ref:avd-autoscale", "ref:avd-ephemeral-os-disks", "ref:avd-fslogix-storage", "ref:finops-toolkit", "obs:azure-files-provisioned-v2-smb-tier-cliff", "obs:sizing-floor-not-measured", "gap:finops-scope"]
---
# The Math of AVD Operations, Part 3: UX-Bounded FinOps and AVD vs. Windows 365 Crossover Geometry

Comparing Azure Virtual Desktop (AVD) against Windows 365 on raw monthly spend hides three quiet distortions: unmeasured UX regressions, mismatched license baselines, and fixed-floor overhead cliffs.

[Decision 0074](https://avd-ops.dev/docs/decisions/0074-unified-workload-assessment-rightsizing-cost-modeling-and-placement.html) unified four drifting pricing silos into one deterministic engine over a SHA-256-pinned catalog (`commercial:centralus`, `2026-12-28`). In [`M03`](https://github.com/avd-ops/avd-ops/blob/main/math/003-ux-bounded-finops-crossover-geometry/paper.md), we prove its crossover geometry, verify every anchor offline with pure-stdlib Python, and audit where the offline `T7` sweep still diverges from the engine.

## Plain-language abstract

This note turns AVD and Windows 365 cost comparisons into repeatable math that protects user experience and exposes hidden break-even cliffs before you commit to a platform or reservation.

- **What the math does:** Checks user-experience capacity margins before sizing, proves exact break-even hours for reservations and autoscale, maps when pooled AVD beats fixed-seat Windows 365, and calculates minimum Azure Files Provisioned v2 share sizes under Microsoft's five-times guardrail rule.
- **Why it matters:** Teams avoid buying three-year commitments for part-time shift workers, spot standing firewall and monitoring costs that flip small-pool economics, and catch storage tier cliffs offline without spending a dollar in Azure.
- **What it does not replace:** Live benchmark runs, negotiated enterprise discounts, or settled monthly invoices—it is an offline pricing model pinned to dated public list meters.

## Sizing for UX gives you a built-in 5-point safety margin

Targeting 80% utilization on CPU and usable RAM guarantees projected multi-session loads stay strictly below the 85% projected-ratio ceilings.

In `scripts/sizing_cost_engine/sizing.py`, multi-session host capacity (for $v(s) \ge 1$, $M(s) > 3.0$, $c_{95}, m_{99} > 0$, excluding the Personal `1:1` override) takes the tightest integer floor across CPU, usable RAM, GPU VRAM or per-VM NVIDIA GRID entitlement (`gridIncludedMaxUsers`), and empirical/guidance caps (absent optional terms take $+\infty$):

$$\rho(s) = \min\!\left(\left\lfloor \frac{v(s)\,u}{c_{95}} \right\rfloor,\ \left\lfloor \frac{(M(s) - 3.0)\,u}{m_{99}} \right\rfloor,\ \rho_{\text{gpu}}(s),\ \rho_{\text{emp}}(s)\right)$$

With `DEFAULT_U_TARGET` $u = 0.80$, whenever $\rho(s) \ge 1$ we automatically have $\rho(s) c_{95} / v(s) \le 0.80 < 0.85$ and $\rho(s) m_{99} / (M(s) - 3.0) \le 0.80 < 0.85$—clearing the projected-utilization sub-clauses of `cpu-tight` and `memory-tight` in `ux_gate.py` (observed P95/P99, logon, input-delay, storage-storm-clip, and telemetry gates can still block). For $\rho(s) \ge 1$, production host counts add a 10% storm buffer and a 2-host minimum: $H(P) = \max(2, B + \max(1, \lceil 0.10 B \rceil))$ where $B = \lceil P / \rho(s) \rceil$.

## Commitment break-even hours are invariant to AHUB

Whether or not Azure Hybrid Benefit (AHUB) applies changes your total monthly bill, yet the exact break-even duty cycle on covered usage never moves.

For $w_{\text{ahb}} > 0$, Windows-included uplift $\delta_w = w_{\text{win}} - w_{\text{ahb}} \ge 0$, AHUB-independent commitment rate $c_{\text{comm}} \ge 0$, and covered usage $0 \le A \le 730H$ (`8760` hrs/yr for 1-yr RI, `26280` hrs/3yr for 3-yr RI), subtracting PAYG from commitment cancels $I A \delta_w$ identically:

$$C_{\text{comm}}(A; I) - C_{\text{PAYG}}(A; I) = w_{\text{ahb}}\,(730 H \eta^* - A), \qquad \eta^* = \frac{c_{\text{comm}}}{w_{\text{ahb}}}$$

On `Standard_D8as_v6` (`centralus`, `2026-12-28`, showing **`I = 0` AHUB compute-only** monthly commitment cost; $I = 1$ adds $A \delta_w$):

- **1-year Savings Plan:** breaks even at `443.84 hrs/mo` (`60.8%` duty cycle, `$181.97/mo` compute-only).
- **3-year Savings Plan:** breaks even at `295.65 hrs/mo` (`40.5%` duty cycle, `$121.22/mo` compute-only).
- **1-year Reserved Instance:** breaks even at `381.50 hrs/mo` (`52.3%` duty cycle, `$156.42/mo` compute-only).
- **3-year Reserved Instance:** breaks even at `245.73 hrs/mo` (`33.7%` duty cycle, `$100.75/mo` compute-only).

For a host billed `220 hrs/mo` (`30.1%`), `220 < 245.73`: **PAYG beats even an always-on 3-year RI** with zero lock-in (compare modeled autoscale host-hours including floors before committing). Also note `sp3y`: exact rational $5913/20 = 295.65\text{ hrs/mo}$ rounds to `295.7h` under `Decimal` `ROUND_HALF_UP`, whereas IEEE-754 float ratios land on opposite sides of `295.65` (`v6` slightly above $\to$ `295.7`; `D8as_v5` slightly below $\to$ `295.6`).

## Standing `FOR` overhead flips small-pool AVD vs. Windows 365

At `25` users on a standard shift schedule, enterprise landing-zone infrastructure turns a decisive Pooled AVD win into a Windows 365 win—before shrinking away at $O(1/N)$ in larger pools.

Under `T7` Sweep 2 (`Standard_D8as_v6`, `4 u/vCPU`, `concurrency = 0.75`, **`H >= 2` minimum hosts**, `220 hrs/mo`, `P10_LRS = $19.71/mo`, `37.5 GiB/user` FSLogix on Premium Files v1 with a `100 GiB` floor, AHUB), `ent_std_q4_e5` adds `$1,162.20` fixed (`Firewall Std + Bastion Std + 5 PE + 3 DNS`), `$10.001/host` 24×7 Defender P2 (`tco.py` bills active host-hours: `$3.014/host` at `220h`), and a hinge at $H = 5$ hosts where Log Analytics + Sentinel (`$7.98/GB` at `1 GiB/host`) passes the `5 GB/mo` Log Analytics free allowance (granted per billing account in Azure Monitor, modeled via `isReusedWorkspace = False` in `tco.py`):

- At `25` users with `FOR = none`, Pooled AVD costs **`$15.58/user/mo`** vs. **`$41.00/user/mo`** for Windows 365 Enterprise `2v` (AVD wins).
- At `25` users with `FOR = ent_std_q4_e5`, Pooled AVD jumps to **`$62.87/user/mo`** (`$1,571.71` total; `$62.31/u` under active-hour Defender) vs. **`$41.00/user/mo`** (Windows 365 wins).
- Pooled AVD crosses below Windows 365 Enterprise `2v` at **$N^* = 41$ users** at `220 hrs/mo` (`54` at `730 hrs/mo`; shifting to **`46`** / **`69 first, 87 permanent`** under default non-AHUB `windowsPaygHourly`), and drops to **`$22.01/u/mo`** at `100` users.
- Against shift-bounded Windows 365 Flex Dedicated `2v` (`ceil(N/3) * $62`), AHUB Pooled AVD crosses at **$N^* = 109$** at `220 hrs/mo`, and at `730 hrs/mo` **first crosses at `202`, reverses on `214..225` (host step `H = 6` + LA hinge), and permanently crosses at `226`**!

As $N \to \infty$, fixed floors vanish as $O(1/N)$, converging to **`$9.3635/u/mo`** (`FOR = none`) and **`$9.7849/u/mo`** (`ent_std_q4_e5`, 24×7 Defender) at `220 hrs/mo`. That hyperbolic small-pool distortion is why [Decision 0074](https://avd-ops.dev/docs/decisions/0074-unified-workload-assessment-rightsizing-cost-modeling-and-placement.html) keeps Layer C `FOR` strictly at estate scope.

## Ephemeral OS disks and Provisioned v2 storage cliffs

Both OS disk selection and Azure Files Provisioned v2 pricing exhibit sharp piecewise crossovers that intuition alone gets wrong.

- **Ephemeral vs. Managed OS disk (exact rationals):** On pure compute + OS disk meters, `Standard_D8ads_v6` (`$0.516/hr`, `$0` disk) beats `Standard_D8as_v6 + P10_LRS` (`$0.410/hr + $19.71/mo`) iff $h < 9855/53 \approx 185.94\text{ hrs/mo}$, and beats `Standard_D8as_v5 + P10_LRS` iff $h < 19710/127 \approx 155.20\text{ hrs/mo}$. At `176 hrs/mo`, `D8as_v5 + P10` (`$88.17`) undercuts both Ephemeral `D8ads_v6` (`$90.82`) and `D8as_v6 + P10` (`$91.87`). Note that `select_os_disk` restricts Ephemeral to Commercial pooled automated host pools, which carry unmodeled helper-VM / Managed HSM / `KeepOne` residual meters.
- **Provisioned v2 `5×` guardrail minimality:** `M03` proves `files_v2_guardrail_min_gib` returns the unique least integer $G \ge 32$ satisfying $5 \cdot \mathrm{Rec}_{\mathrm{IOPS}}(G) \ge I$ and $5 \cdot \mathrm{Rec}_{\mathrm{TP}}(G) \ge T$. Along the `T7` ceiled ray ($I = 3G$, $T = \lceil G/10 \rceil$, `730 h/mo`), SSD's flat `3,000 IOPS` / `100 MiB/s` free baseline applies through **`1,000 GiB`** (kink: 10-GiB average slope jumps from `$0.12337` to `$0.228928/GiB-mo`), then stays cheaper than HDD and v1 through `1,652 GiB`. HDD undercuts SSD at **`G = 1,653 GiB`** (`$272.88` vs. `$272.89`), v1 undercuts SSD at **`G = 2,202 GiB`** (`$398.56` vs. `$398.58`), and HDD's `5×` IOPS guardrail first activates at **`G = 2,502 GiB`** (not `2,501`, because $5(1000 + \lceil 2501/5 \rceil) = 7505 \ge 7503$). At `4,096 GiB`, single-share HDD bills `7,286 GiB` (`$704.03/mo` ceiled; `$704.00` un-ceiled in `sizing.py`), vs. `2 × 2,048 GiB` HDD (`$676.09/mo`) and `anf:standard` (`$604.00/mo`).

## Four-dimensional Pareto placement without opaque weights

Instead of inventing arbitrary cost-versus-complexity weights, `placement.py` computes the Pareto frontier across four unblended axes and excludes UX-blocked candidates.

Each unblocked priced candidate maps to `(recurringMonthlyTco, opsRank, -uxIsoRank, -sovRank)`, paired with a `15%` simplicity callout (guarded against `primary_tco == 0.0`). `M03` also reveals a subtle tie-break fragility: `placement.py` sorts primaries by `(recurringMonthlyTco, opsRank, -C25_STANDING_RANK, target, sku)`, omitting `-uxIsoRank` and `-sovRank`. On an arbitrary candidate set (e.g., a hypothetical `avd-a-pooled` sorting before `avd-personal`), a dominated candidate could win; within `placement.py`'s **current** targets, the primary stays Pareto-optimal only because `"avd-personal" < "avd-pooled" < "avd-remoteapp"` alphabetically puts the `+1` isolation bonus first!

## Reproduce the checks

`verify.py` runs fully offline using pure Python 3.10+ stdlib (validating standalone formalizations); cloning the repo and installing `pyyaml`/`jsonschema` for `build_math.py --check` require network access:

```powershell
if (-not (Test-Path ~/avd-ops)) { git clone https://github.com/avd-ops/avd-ops.git ~/avd-ops }
Set-Location ~/avd-ops; git checkout -q main; git pull -q --ff-only
python3 -I math/003-ux-bounded-finops-crossover-geometry/verify.py
python3 -m pip install -q -r scripts/kb/requirements.txt
python3 scripts/math/build_math.py --check
```

Read the full derivations and implementation-vs-spec audit in [`paper.md`](https://github.com/avd-ops/avd-ops/blob/main/math/003-ux-bounded-finops-crossover-geometry/paper.md), browse the collection index in [`math/CONTENTS.md`](https://github.com/avd-ops/avd-ops/blob/main/math/CONTENTS.md), and watch for Part 4 (`M04`: digital twin headroom and small-cohort privacy bounds).
