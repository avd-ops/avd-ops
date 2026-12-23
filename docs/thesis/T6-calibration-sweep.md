# Offline Prior Calibration Sweep — T6 Deterministic AVD Design Interrogation (Revision 3)

- **Program:** Program 04 (`T6`, locked `2026-12-23`; sweep executed `2026-12-22`)
- **Manuscript:** [T6-deterministic-avd-design-interrogation.md](T6-deterministic-avd-design-interrogation.md)
- **Date:** `2026-12-22`
- **Region:** `centralus` (retail rates matching `docs/thesis/T4-calibration-sweep.md`)
- **Spend:** `$0.00` (pure Python 3 stdlib simulation; zero cloud resources provisioned)
- **Simulator SHA-256:** `e9b57357b03d46120442a1af58bdfdfbdca9af69fc7fd5830dd86dc2986816fa` (`calibrate_interrogation.py`, stdlib-only, deterministic)

> **Notice:** Personal project, not for production, as is, not affiliated with the author's employer or Microsoft. All figures below are offline simulation outputs over a 32-variable reference rule base and retail price sheets—not live estate telemetry, settled Azure bills, or external platform validity evidence.

---

## 1. Rule-base self-consistency verification (internal consistency only)

| Check | Result |
|---|---:|
| Variables modeled (`V = V_est ∪ V_sub ∪ V_hp`) | `32` |
| Grounded hard rules (`B_bg = C_hard`) | `21` |
| Guarded behavioral questions (`Q`) | `32` |
| Base personas with verified valid completion | `8 / 8` |
| Guard dependency graph acyclic | `true` |

---

## 2. `H6.1` — 4-mode question-pruning sweep (`24` archetypes × `3` `unknown` rates)

Compares four modes across `24` diverse valid AVD scenarios with deterministic `unknown` injection at `0%`, `20%`, and `40%`, and verifies **100% of GAC singleton deductions** against exact existential backtracking:
1. **`flat-exhaustive`:** asks all `32` questions in `Q`.
2. **`static-guarded`:** fixed-order `Q`, skipping only questions whose `requires` guard evaluates to `false` (conservative Strong Kleene $K_3$ firing: asks on `unknown` guards).
3. **`active-info-gain`:** GAC filter + `(-active_constraint_degree, -domain_size, q_id)` tie-break (prefers *larger* domains after degree for higher branching reduction / information gain).
4. **`active-mrv`:** GAC filter + `(-active_constraint_degree, +domain_size, q_id)` tie-break (prefers *smaller* domains after degree, matching Haralick & Elliott MRV fail-first).

| `unknown` Rate | Flat Median | Static Median | `active-info-gain` Median (Range) | IG vs. Flat / Static | `active-mrv` Median (Range) | MRV vs. Flat / Static | Deductions Verified vs. Oracle |
|:---:|---:|---:|---:|---:|---:|---:|---:|
| `0%` | `32.0` | `28.0` | **`21.0`** (`17–25`) | **`34.4%` / `25.0%`** | `21.5` (`17–26`) | `32.8%` / `23.2%` | **`312 / 312`** |
| `20%` | `32.0` | `30.0` | **`23.5`** (`17–28`) | **`26.6%` / `21.7%`** | `24.0` (`17–28`) | `25.0%` / `20.0%` | **`262 / 262`** |
| `40%` | `32.0` | `30.0` | **`26.0`** (`17–29`) | **`18.8%` / `13.3%`** | `26.0` (`18–29`) | `18.8%` / `13.3%` | **`214 / 214`** |

### Calibration finding (`H6.1`)

- **Information-gain tie-breaking edges MRV by `0.5` median questions** (`21.0` vs. `21.5` at `0%`; `23.5` vs. `24.0` at `20%`; tied at `26.0` at `40%`). Both signs produce `100%` oracle-verified singleton deductions (`788 / 788` total).
- **Calibrated `standing: prior` for `H6.1`:** **`>= 25%` median reduction vs. `flat-exhaustive` (`0%` `unknown`)** and **`>= 15%` marginal reduction vs. `static-guarded` (`<= 20%` `unknown`)**, explicitly stratified across `0% / 20% / 40%` `unknown` rates. (Earlier draft target `>= 55%` remains falsified offline without separate prior-confirmation bundling.)

---

## 3. Implementation consistency unit suite (internal checks — NOT external validity)

> These tests verify **solver code behavior relative to the encoded rules**. They do **not** prove the encoded rules match live Microsoft platform behavior; external ground-truth validity is reserved for `H6.2`.

| Test Check | Result |
|---|---:|
| Adversarial contradictions detected (`exists_completion = None`) | `20 / 20` |
| Minimal unsatisfiable subsets (`QuickXPlain` MUS) non-empty & valid | `20 / 20` |
| Minimal correction subsets (`FastDiag` MCS) restore consistency | `20 / 20` |
| Repairs coercing any variable to `unknown`/`undecided` | `0 / 20` |
| Priority-ordered `FastDiag([C_prior, C_confirmed])` relaxed `C_prior` (`hp.m365DesktopApps`) first | **`PASS`** |
| Concrete replacement repair from `D_std` verified (`hp.m365DesktopApps = not-required`) | **`PASS`** |
| Joint cross-cohort stamp test (`250 + 250 = 500 > 400` hosts/stamp) | **`individuallyPass = true`, `jointPass = false`** |

Hidden `unknown`-mediated contradictions caught by existential `Sat()` (missed by local $K_3$ checks alone):
- `C19_hidden_unk_join_auth_b2b`: `est.externalB2B = true`, `hp.joinType = UNKNOWN`, `hp.profileAuth = ad-ds-smb` → `MUS = ['est.externalB2B=true', 'hp.profileAuth=ad-ds-smb']`.
- `C20_hidden_unk_pool_personal_bcdr`: `hp.appMultiSessionCompat = incompatible`, `hp.poolType = UNKNOWN`, `hp.bcdrModel = cloud-cache` → `MUS = ['hp.appMultiSessionCompat=incompatible', 'hp.bcdrModel=cloud-cache']`.

---

## 4. `H6.4` — Parametric break-even cost sweep (`centralus` retail rates)

**Pricing provenance (`centralus`, `2026-12-22`, matching `T4-calibration-sweep.md`):**
- Pooled multi-session host: `Standard_D8ads_v5` (`8` vCPU, `32` max sessions/host at `4 u/vCPU` medium prior, `$0.466/hr` × `220 active hrs/mo` = `$102.52/mo`, Ephemeral OS disk = `$0/mo`), min `2` hosts/pool, `10%` sign-in storm headroom.
- Pooled profile storage: `Premium Files Provisioned v1` (`$0.181/GiB-mo`, `100 GiB` min = `$18.10/mo`, `30 GiB/user` × exact `1.25×` buffer = `37.5 GiB/user` provisioned for `80%` packing ceiling).
- Personal single-session host: `Standard_D4ads_v5` proxy (`$0.233/hr`, disclosed `0.5×` proportional proxy of `D8ads_v5`) × `220 active hrs/mo` + `Premium SSD P10` 24/7 managed OS disk (`$19.71/mo`) = `$70.97/user-mo`.
- **Excluded meters (illustrative compute + OS/profile storage only):** firewalls, Bastion, NAT Gateway, Private Endpoints, Log Analytics/Sentinel, Defender, and bandwidth egress.

### 4.1 Sweep 4A — Modeled savings **vs. all-personal fallback** (all `42` cells)

> **Scope warning:** These percentages compare a $\sigma$-bifurcated (`Pooled + Personal`) estate **strictly against an all-personal fallback** where 100% of users run dedicated single-session VMs. They do **not** measure savings against an all-pooled estate with app remediation or RemoteApp isolation.

| `N` | `f` | `u_base` (Pooled) | `u_exc` (Personal) | All-Personal (\$/mo) | $\sigma$-Split (\$/mo) | Savings vs. All-Personal |
|---:|---:|---:|---:|---:|---:|---:|
| `20` | `0.02` | `19` | `1` | `1,419.40` | `404.97` | `71.5%` |
| `20` | `0.05` | `19` | `1` | `1,419.40` | `404.97` | `71.5%` |
| `20` | `0.10` | `18` | `2` | `1,419.40` | `469.16` | `66.9%` |
| `20` | `0.15` | `17` | `3` | `1,419.40` | `533.34` | `62.4%` |
| `20` | `0.25` | `15` | `5` | `1,419.40` | `661.70` | `53.4%` |
| `20` | `0.40` | `12` | `8` | `1,419.40` | `854.25` | `39.8%` |
| `20` | `0.50` | `10` | `10` | `1,419.40` | `982.62` | `30.8%` |
| `50` | `0.02` | `49` | `1` | `3,548.50` | `608.60` | `82.8%` |
| `50` | `0.05` | `48` | `2` | `3,548.50` | `672.78` | `81.0%` |
| `50` | `0.10` | `45` | `5` | `3,548.50` | `865.33` | `75.6%` |
| `50` | `0.15` | `42` | `8` | `3,548.50` | `1,057.88` | `70.2%` |
| `50` | `0.25` | `38` | `12` | `3,548.50` | `1,314.61` | `63.0%` |
| `50` | `0.40` | `30` | `20` | `3,548.50` | `1,828.07` | `48.5%` |
| `50` | `0.50` | `25` | `25` | `3,548.50` | `2,148.98` | `39.4%` |
| `100` | `0.02` | `98` | `2` | `7,097.00` | `1,217.20` | `82.8%` |
| `100` | `0.05` | `95` | `5` | `7,097.00` | `1,409.74` | `80.1%` |
| `100` | `0.10` | `90` | `10` | `7,097.00` | `1,730.66` | `75.6%` |
| `100` | `0.15` | `85` | `15` | `7,097.00` | `1,949.05` | `72.5%` |
| `100` | `0.25` | `75` | `25` | `7,097.00` | `2,590.87` | `63.5%` |
| `100` | `0.40` | `60` | `40` | `7,097.00` | `3,553.61` | `49.9%` |
| `100` | `0.50` | `50` | `50` | `7,097.00` | `4,092.91` | `42.3%` |
| `250` | `0.02` | `245` | `5` | `17,742.50` | `2,940.47` | `83.4%` |
| `250` | `0.05` | `238` | `12` | `17,742.50` | `3,389.74` | `80.9%` |
| `250` | `0.10` | `225` | `25` | `17,742.50` | `4,121.60` | `76.8%` |
| `250` | `0.15` | `212` | `38` | `17,742.50` | `4,955.97` | `72.1%` |
| `250` | `0.25` | `188` | `62` | `17,742.50` | `6,393.83` | `64.0%` |
| `250` | `0.40` | `150` | `100` | `17,742.50` | `8,730.24` | `50.8%` |
| `250` | `0.50` | `125` | `125` | `17,742.50` | `10,232.29` | `42.3%` |
| `500` | `0.02` | `490` | `10` | `35,485.00` | `5,778.42` | `83.7%` |
| `500` | `0.05` | `475` | `25` | `35,485.00` | `6,741.15` | `81.0%` |
| `500` | `0.10` | `450` | `50` | `35,485.00` | `8,243.19` | `76.8%` |
| `500` | `0.15` | `425` | `75` | `35,485.00` | `9,745.24` | `72.5%` |
| `500` | `0.25` | `375` | `125` | `35,485.00` | `12,749.32` | `64.1%` |
| `500` | `0.40` | `300` | `200` | `35,485.00` | `17,357.97` | `51.1%` |
| `500` | `0.50` | `250` | `250` | `35,485.00` | `20,362.06` | `42.6%` |
| `1000` | `0.02` | `980` | `20` | `70,970.00` | `11,556.83` | `83.7%` |
| `1000` | `0.05` | `950` | `50` | `70,970.00` | `13,379.78` | `81.1%` |
| `1000` | `0.10` | `900` | `100` | `70,970.00` | `16,383.87` | `76.9%` |
| `1000` | `0.15` | `850` | `150` | `70,970.00` | `19,490.48` | `72.5%` |
| `1000` | `0.25` | `750` | `250` | `70,970.00` | `25,498.65` | `64.1%` |
| `1000` | `0.40` | `600` | `400` | `70,970.00` | `34,613.42` | `51.2%` |
| `1000` | `0.50` | `500` | `500` | `70,970.00` | `40,724.11` | `42.6%` |

### 4.2 Sweep 4B — Fixed-floor penalty for pooled-to-pooled $\sigma$ split (`200`-user baseline, exact attribution)

Separated **Compute $\Delta$** (minimum `2`-host floor) vs. **Storage $\Delta$** (`100 GiB` Provisioned v1 minimum share floor):

| `u_sub` Split | `u_main` | Single / Split Hosts | `u_sub` Share (GiB) | Single (\$/mo) | Split (\$/mo) | Compute $\Delta$ (\$/mo) | Storage $\Delta$ (\$/mo) | Total Penalty (\$/mo) | Penalty % |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **`2`** | `198` | `7` → `9` | `100.0` *(min floor)* | `2,075.14` | `2,284.70` | `+$205.04` | **`+$4.52`** | `+$209.56` | `+10.1%` |
| `5` | `195` | `7` → `9` | `187.5` | `2,075.14` | `2,280.18` | `+$205.04` | **`+$0.00`** | `+$205.04` | `+9.9%` |
| `10` | `190` | `7` → `9` | `375.0` | `2,075.14` | `2,280.18` | `+$205.04` | **`+$0.00`** | `+$205.04` | `+9.9%` |
| `15` | `185` | `7` → `9` | `562.5` | `2,075.14` | `2,280.18` | `+$205.04` | **`+$0.00`** | `+$205.04` | `+9.9%` |
| `25` | `175` | `7` → `9` | `937.5` | `2,075.14` | `2,280.18` | `+$205.04` | **`+$0.00`** | `+$205.04` | `+9.9%` |
| `40` | `160` | `7` → `8` | `1,500.0` | `2,075.14` | `2,177.66` | `+$102.52` | **`+$0.00`** | `+$102.52` | `+4.9%` |
| `64` | `136` | `7` → `8` | `2,400.0` | `2,075.14` | `2,177.66` | `+$102.52` | **`+$0.00`** | `+$102.52` | `+4.9%` |

### Calibration finding (`H6.4` — corrected attribution)

- For `u_sub >= 5` users (at `37.5 GiB/user` provisioned), `u_sub` already exceeds `100 GiB` (`187.5 GiB`), so **`100%` of the `+$205.04/mo` (`u_sub <= 25`) and `+$102.52/mo` (`u_sub >= 40`) split penalty comes from the minimum `2`-host compute floor (`Storage Δ = +$0.00`)**.
- The `100 GiB` Premium Files v1 minimum floor adds only **`+$4.52/mo`** at `u_sub = 2` (`75.0 GiB` demand rounded up to `100.0 GiB`).
- Note that continuous storage math assumes exact GiB provisioning; real-world Azure Files operational quota rounding increments or separate-account IOPS floors can add small incremental overhead if provisioned separately.
