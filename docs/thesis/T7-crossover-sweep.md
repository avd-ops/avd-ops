# T7 Offline Crossover Sweep (`H7.4` UX-Bounded FinOps Frontier)

- **Program:** Program 05 (`T7`) - companion `$0` offline calibration record for [T7-empirical-performance-and-rightsizing.md](T7-empirical-performance-and-rightsizing.md)
- **Date:** `2026-12-28`
- **Region:** `centralus` (`USD`)
- **Pricing snapshot:** `data/pricing/retail-catalog.snapshot.json` (`sha256: 9adfce2750a8c02d5037deb46a3418627573ee6ce9c3c119b9e87c078ee818b8`)
- **Generator:** `scripts/finops/t7_crossover_sim.py` (pure stdlib; deterministic `--check` parity)
- **Spend:** `$0.00` (offline model over live retail pricing snapshot)

> Personal project, not for production, as is, not affiliated with the author's employer or Microsoft.
> This document reports offline parametric modeling only; live `C25` density curves and
> paired `H7.2`/`H7.3` trials remain pending before locking `T7` as `pre-registered`.

## 1. Pricing provenance and apples-to-apples disclosure

- **Azure retail meters (`centralus`, `2026-12-28`):** Canonical lockfile-verified catalog (commercial:centralus, 2026-12-28); sources: site/deploy/retail-prices.snapshot.json (2026-12-24), scripts/finops/t7_pricing_snapshot_centralus.json (2026-12-26), docs/thesis/T4-calibration-sweep.md (2026-12-22), scripts/interrogation/constraints.yaml#retailRateSnapshot (2026-12-22).
- **Windows 365 public list:** Canonical catalog regions.commercial:centralus.windows365Monthly (flexDedicated mapped for legacy frontline; fixture 2026-12-26; M365/Windows 11 entitlement prerequisite excluded).
- **Standing `FOR` presets (`T4`):** Derived directly from catalog forPresetQuantities + regions.commercial:centralus.networkAndStanding meters (exact T4 Layer C standing math: FW Std $912.50 + 5 PE $36.50 + 3 DNS $1.50 + Bastion Std $211.70 = $1,162.20 fixed, Defender P2 MDATP $10.001/host, and LA+Sentinel $7.98/GB above 5 GB free grant; no P10 OS disk double-counting).
- **Provisioned v2 included baseline:** Standard included baseline priors (SSD: 3,000 IOPS + 1 IOPS/GiB and 100 MiB/s + 0.04 MiB/s/GiB; HDD: 500 IOPS + 0.2 IOPS/GiB and 60 MiB/s + 0.02 MiB/s/GiB) applied before charging incremental Provisioned v2 IOPS and throughput meters.
- **Disclosure invariant:** Every AVD vs. Windows 365 row explicitly states the `forMode` toggle (`none`, `nz_clean`, `ent_std_q4_e5`), assumes Azure Hybrid Benefit (`AHB`/Linux base compute), sets `concurrency = 0.75`, uses `30 GiB/user x 1.25` packing on `Premium LRS` FSLogix (`100 GiB` floor), and excludes management labor and underlying M365/Windows 11 licensing entitlements.

## 2. Sweep 1 - `PAYG + Autoscale` vs. `1-yr / 3-yr` Savings Plans & Reserved Instances

Break-even active hours/month where `PAYG + Autoscale` (AHB/Linux base) equals an always-on commitment (`730 hr/mo`). Below break-even, autoscale wins; above break-even, the commitment wins.

| VM SKU | vCPU / GiB | AHB $/hr | Win PAYG $/hr | 1-yr SP $/mo (BE hrs) | 3-yr SP $/mo (BE hrs) | 1-yr RI $/mo (BE hrs) | 3-yr RI $/mo (BE hrs) |
|---|---:|---:|---:|---:|---:|---:|---:|
| `Standard_D2as_v6` | 2 / 8 | $0.103 | $0.195 | $45.72 (443.8h / 60.8%) | $30.45 (295.7h / 40.5%) | $39.08 (379.4h / 52.0%) | $25.19 (244.6h / 33.5%) |
| `Standard_D4as_v6` | 4 / 16 | $0.205 | $0.389 | $90.99 (443.8h / 60.8%) | $60.61 (295.7h / 40.5%) | $78.25 (381.7h / 52.3%) | $50.39 (245.8h / 33.7%) |
| `Standard_D8as_v6` | 8 / 32 | $0.410 | $0.778 | $181.97 (443.8h / 60.8%) | $121.22 (295.7h / 40.5%) | $156.42 (381.5h / 52.3%) | $100.75 (245.7h / 33.7%) |
| `Standard_D8as_v5` | 8 / 32 | $0.389 | $0.757 | $171.52 (440.9h / 60.4%) | $115.01 (295.6h / 40.5%) | $148.17 (380.9h / 52.2%) | $95.42 (245.3h / 33.6%) |
| `Standard_D8ads_v6` | 8 / 32 | $0.516 | $0.884 | $228.27 (442.4h / 60.6%) | $152.18 (294.9h / 40.4%) | n/a | n/a |

## 3. Sweep 2 - `Pooled AVD` vs. `Personal AVD` vs. `Windows 365` (with `FOR` toggle)

Representative slice at medium knowledge-worker prior (`4 u/vCPU`, `concurrency = 0.75`, `220 active hrs/mo` standard shift vs. `730 active hrs/mo` always-on), reporting `$/user/mo` and `$/good-user-hour`. `Frontline 2v` assumes `<= 1/3` sequential shift eligibility (`ceil(N / 3)` licenses).

| `FOR` Mode | Users | Active hrs/mo | Pooled Hosts | Pooled $/u/mo ($/u-hr) | Personal $/u/mo ($/u-hr) | W365 Ent 2v $/u/mo | W365 Ent 4v $/u/mo | W365 FL 2v* $/u/mo | Winner (all-shift) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `none` | 10 | 220 | 2 | $28.77 ($0.1308) | $42.37 ($0.1926) | $41.00 | $66.00 | $24.80 | `pooled_avd` |
| `none` | 25 | 220 | 2 | $15.58 ($0.0708) | $42.37 ($0.1926) | $41.00 | $66.00 | $22.32 | `pooled_avd` |
| `none` | 100 | 220 | 3 | $10.08 ($0.0458) | $42.37 ($0.1926) | $41.00 | $66.00 | $21.08 | `pooled_avd` |
| `none` | 500 | 220 | 12 | $9.43 ($0.0428) | $42.37 ($0.1926) | $41.00 | $66.00 | $20.71 | `pooled_avd` |
| `none` | 2500 | 220 | 59 | $9.38 ($0.0426) | $42.37 ($0.1926) | $41.00 | $66.00 | $20.68 | `pooled_avd` |
| `none` | 10 | 730 | 2 | $70.59 ($0.0967) | $94.90 ($0.1300) | $41.00 | $66.00 | $24.80 | `win365_ent_2vcpu` |
| `none` | 25 | 730 | 2 | $32.31 ($0.0443) | $94.90 ($0.1300) | $41.00 | $66.00 | $22.32 | `pooled_avd` |
| `none` | 100 | 730 | 3 | $16.36 ($0.0224) | $94.90 ($0.1300) | $41.00 | $66.00 | $21.08 | `pooled_avd` |
| `none` | 500 | 730 | 12 | $14.44 ($0.0198) | $94.90 ($0.1300) | $41.00 | $66.00 | $20.71 | `pooled_avd` |
| `none` | 2500 | 730 | 59 | $14.32 ($0.0196) | $94.90 ($0.1300) | $41.00 | $66.00 | $20.68 | `pooled_avd` |
| `nz_clean` | 10 | 220 | 2 | $28.94 ($0.1315) | $42.54 ($0.1934) | $41.00 | $66.00 | $24.80 | `pooled_avd` |
| `nz_clean` | 25 | 220 | 2 | $15.65 ($0.0711) | $42.44 ($0.1929) | $41.00 | $66.00 | $22.32 | `pooled_avd` |
| `nz_clean` | 100 | 220 | 3 | $10.10 ($0.0459) | $42.39 ($0.1927) | $41.00 | $66.00 | $21.08 | `pooled_avd` |
| `nz_clean` | 500 | 220 | 12 | $9.43 ($0.0429) | $42.37 ($0.1926) | $41.00 | $66.00 | $20.71 | `pooled_avd` |
| `nz_clean` | 2500 | 220 | 59 | $9.38 ($0.0426) | $42.37 ($0.1926) | $41.00 | $66.00 | $20.68 | `pooled_avd` |
| `nz_clean` | 10 | 730 | 2 | $70.76 ($0.0969) | $95.07 ($0.1302) | $41.00 | $66.00 | $24.80 | `win365_ent_2vcpu` |
| `nz_clean` | 25 | 730 | 2 | $32.38 ($0.0444) | $94.97 ($0.1301) | $41.00 | $66.00 | $22.32 | `pooled_avd` |
| `nz_clean` | 100 | 730 | 3 | $16.37 ($0.0224) | $94.92 ($0.1300) | $41.00 | $66.00 | $21.08 | `pooled_avd` |
| `nz_clean` | 500 | 730 | 12 | $14.45 ($0.0198) | $94.90 ($0.1300) | $41.00 | $66.00 | $20.71 | `pooled_avd` |
| `nz_clean` | 2500 | 730 | 59 | $14.32 ($0.0196) | $94.90 ($0.1300) | $41.00 | $66.00 | $20.68 | `pooled_avd` |
| `ent_std_q4_e5` | 10 | 220 | 2 | $146.99 ($0.6681) | $172.58 ($0.7845) | $41.00 | $66.00 | $24.80 | `win365_ent_2vcpu` |
| `ent_std_q4_e5` | 25 | 220 | 2 | $62.87 ($0.2858) | $105.24 ($0.4784) | $41.00 | $66.00 | $22.32 | `win365_ent_2vcpu` |
| `ent_std_q4_e5` | 100 | 220 | 3 | $22.01 ($0.1000) | $71.57 ($0.3253) | $41.00 | $66.00 | $21.08 | `pooled_avd` |
| `ent_std_q4_e5` | 500 | 220 | 12 | $12.10 ($0.0550) | $62.60 ($0.2845) | $41.00 | $66.00 | $20.71 | `pooled_avd` |
| `ent_std_q4_e5` | 2500 | 220 | 59 | $10.25 ($0.0466) | $60.80 ($0.2764) | $41.00 | $66.00 | $20.68 | `pooled_avd` |
| `ent_std_q4_e5` | 10 | 730 | 2 | $188.81 ($0.2586) | $225.11 ($0.3084) | $41.00 | $66.00 | $24.80 | `win365_ent_2vcpu` |
| `ent_std_q4_e5` | 25 | 730 | 2 | $79.60 ($0.1090) | $157.77 ($0.2161) | $41.00 | $66.00 | $22.32 | `win365_ent_2vcpu` |
| `ent_std_q4_e5` | 100 | 730 | 3 | $28.28 ($0.0387) | $124.10 ($0.1700) | $41.00 | $66.00 | $21.08 | `pooled_avd` |
| `ent_std_q4_e5` | 500 | 730 | 12 | $17.12 ($0.0235) | $115.13 ($0.1577) | $41.00 | $66.00 | $20.71 | `pooled_avd` |
| `ent_std_q4_e5` | 2500 | 730 | 59 | $15.19 ($0.0208) | $113.33 ($0.1552) | $41.00 | $66.00 | $20.68 | `pooled_avd` |

## 4. Sweep 3a - VM generation & Ephemeral vs. Managed OS Disk (8 vCPU, AHB)

Exact `D8ads_v6` (Ephemeral OS Disk, `$0` managed disk) vs. `D8as_v6 + P10 LRS` (`$19.71/mo`) break-even: **`185.9 active hrs/mo`**. Below `185.9 hrs/mo`, Ephemeral OS Disk saves money; above `185.9 hrs/mo`, `D8as_v6 + P10` wins.

| Active hrs/mo | `D8as_v5 + P10` $/mo | `D8as_v6 + P10` $/mo | `D8ads_v6` Ephemeral $/mo | Eph - (v6+P10) | Lowest Cost |
|---:|---:|---:|---:|---:|---|
| 100 | $58.61 | $60.71 | $51.60 | $-9.11 | `D8ads_v6_ephemeral` |
| 176 | $88.17 | $91.87 | $90.82 | $-1.05 | `D8as_v5+P10` |
| 220 | $105.29 | $109.91 | $113.52 | +$3.61 | `D8as_v5+P10` |
| 350 | $155.86 | $163.21 | $180.60 | +$17.39 | `D8as_v5+P10` |
| 500 | $214.21 | $224.71 | $258.00 | +$33.29 | `D8as_v5+P10` |
| 730 | $303.68 | $319.01 | $376.68 | +$57.67 | `D8as_v5+P10` |

## 5. Sweep 3b - Azure Files `Provisioned v1` vs. `Provisioned v2` (LRS)

Evaluated at `3 IOPS/GiB` and `0.1 MiB/s/GiB` medium profile targets across `730 hrs/mo` using the included Provisioned v2 baselines disclosed in section 1.

| Capacity GiB | Target IOPS | Target MiB/s | v1 Premium $/mo ($/GiB) | v2 SSD $/mo ($/GiB) | v2 HDD $/mo ($/GiB) | Lowest Cost |
|---:|---:|---:|---:|---:|---:|---|
| 100 | 300 | 10.0 | $18.10 ($0.1810) | $12.34 ($0.1234) | $0.88 ($0.0088) | `v2_hdd_lrs` |
| 250 | 750 | 25.0 | $45.25 ($0.1810) | $30.84 ($0.1234) | $12.12 ($0.0485) | `v2_hdd_lrs` |
| 500 | 1500 | 50.0 | $90.50 ($0.1810) | $61.68 ($0.1234) | $49.06 ($0.0981) | `v2_hdd_lrs` |
| 1024 | 3072 | 102.4 | $185.34 ($0.1810) | $126.33 ($0.1234) | $128.09 ($0.1251) | `v2_ssd_lrs` |
| 2048 | 6144 | 204.8 | $370.69 ($0.1810) | $290.57 ($0.1419) | $285.43 ($0.1394) | `v2_hdd_lrs` |
| 4096 | 12288 | 409.6 | $741.38 ($0.1810) | $686.69 ($0.1676) | $600.11 ($0.1465) | `v2_hdd_lrs` |

## 6. Calibration conclusions (`H7.4`)

1. **Autoscale beats 1-yr SP and even 3-yr RI at standard 220 hrs/mo shift schedules:** On `Standard_D8as_v6` (AHB), `1-yr SP` breaks even at `443.8 hrs/mo` and `3-yr RI` breaks even at `245.7 hrs/mo`. At `220 active hrs/mo` (`30.1%` duty cycle), `PAYG + Autoscale` beats an always-on 3-yr RI without lock-in.
2. **Ephemeral OS Disk crossover sits at `185.9 active hrs/mo`:** Comparing `Standard_D8ads_v6` (Ephemeral, `$0` disk) against `Standard_D8as_v6 + P10 LRS` (`$19.71/mo`), Ephemeral wins at `100-176 hrs/mo` and trails at `220+ hrs/mo` (always-on `730 hrs/mo` costs `$57.67/mo` more per host).
3. **`FOR` standing overhead flips small-pool `AVD vs. Windows 365` winners:** At `25` users / `220 hrs/mo` / `4 u/vCPU`, Pooled AVD is `$15.58/u/mo` with `forMode=none` (`pooled_avd` wins) versus `$62.87/u/mo` with `forMode=ent_std_q4_e5` (`win365_ent_2vcpu` wins). At `100` users under `ent_std_q4_e5`, Pooled AVD drops to `$22.01/u/mo` (`pooled_avd` wins).
4. **`Provisioned v2` cuts SSD profile-storage cost across every modeled band:** At `100 GiB` (`300 IOPS`, `10 MiB/s`), `v2_ssd_lrs` is `$12.34/mo` vs. `$18.10/mo` for `v1_premium_lrs`; at `4,096 GiB`, `v2_ssd_lrs` is `$686.69/mo` vs. `$741.38/mo`. Validate actual burst/metadata IOPS live (`H7.3`) before choosing HDD tiers.
