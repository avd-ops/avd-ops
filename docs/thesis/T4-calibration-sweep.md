# T4 Offline Calibration Sweep (`H4.2` FOR & `H4.3` EAR_E5)

- **Program:** Program 02 (`T4`) — companion calibration record for [T4-dual-track-avd-design.md](T4-dual-track-avd-design.md)
- **Date:** `2026-12-22`
- **Region:** `centralus`
- **Spend:** `$0.00` (offline model over retail prices and synthetic fixture matrix)
- **Companion ADR:** [ADR 0058](../knowledge/decisions/0058-dual-track-avd-design-and-research-framework.md) (`status: accepted`)

> Personal project, not for production, as is, not affiliated with the author's employer,
> Liquidware, ServiceNow or Microsoft. This document reports offline modeling and synthetic
> fixture checks; live sandbox settled bills (`C17` `T+3d`) and paired `avd-benchmark` (`C25`) A/B
> trials (`H4.4`) remain pending.

## 1. Pricing provenance (`centralus`, `2026-12-22`)

- **Live-verified via `azure-mcp` `pricing_get`:**
  - `Standard_D8as_v6` (Linux base compute for AVD multi-session): `$0.41/hr`
  - `Standard_D8ads_v5` (Linux base compute with temp disk for Ephemeral OS Disks): `$0.466/hr`
  - `Premium SSD P10 LRS` (128 GiB managed OS disk): `$19.71/mo`
  - `Premium Files` (`Premium LRS Provisioned`): `$0.181/GiB-mo` (`100 GiB` min = `$18.10/mo`)
  - `Azure NetApp Files Standard`: `$0.000202/GiB-hr` (`4,096 GiB` × `730 hr` = `$604.01/mo`)
  - `Azure Firewall` Basic / Standard / Premium: `$0.395` / `$1.25` / `$1.75` per hour (`$288.35` / `$912.50` / `$1,277.50` per 730-hr month)
  - `Azure Bastion Standard`: `$0.29/hr` (`$211.70/mo`)
  - `Azure DNS Private Zone`: `$0.50/mo` per zone
  - `Log Analytics Analytics Logs Data Ingestion`: `$2.76/GB` (`$0` first `5 GB/mo`)
  - `Microsoft Sentinel Pay-as-you-go Analysis`: `$5.22/GB` (`$7.98/GB` combined LA+Sentinel; M365 Defender benefit `$0/GB`)
  - `Microsoft Defender for Servers` Plan 1 / Plan 2 / Plan 2 (MDATP benefit): `$0.00672` / `$0.02` / `$0.0137` per node-hour
- **Disclosed `avd-ops` documented rates** (exact `centralus` API filter returned empty):
  - `NAT Gateway`: `$0.045/hr` (`$32.85/mo`, per [serverless-alert-paging-spec.md](../knowledge/concepts/serverless-alert-paging-spec.md))
  - `Private Endpoint`: `$0.01/hr` (`$7.30/mo`, per [near-zero-siem-spec.md](../near-zero-siem-spec.md))

## 2. Model assumptions

Medium knowledge worker prior (`4` users/vCPU on 8-vCPU hosts = `32` max sessions/host, minimum `2` hosts/pool, `220 active hrs/mo` via autoscale `MinActive = 0%`, `30 GiB/user` FSLogix profile with `1.25×` packing factor for 80% ceiling and `100 GiB` Premium Files floor). Enterprise scenarios model `P10` managed OS disks, `Azure Firewall Standard` (or `Premium` + `4 TiB` ANF Standard minimum pool), `5` Private Endpoints, `3` Private DNS Zones, `Azure Bastion Standard`, `Defender for Servers P2` (`$0.02/hr` Q3 vs. `$0.0137/hr` Q4 MDATP benefit), and `1 GB/host/mo` non-granted LA+Sentinel (`max(0, hosts - 5)` billable above the 5 GB/mo free grant). `nz_leaked` adds `1` idle NAT Gateway + `4` Private Endpoints + `15 GB/mo` uncapped Log Analytics (`10 GB` billable = `$91.35/mo` standing overhead).

## 3. `H4.2` — 6-band `FOR` scale curve

| Scenario | Users | Hosts | Active ($/mo) | Standing ($/mo) | Total ($/mo) | $/u/mo | FOR % | <=10% | <=15% | <=25% |
|---|---:|---:|---:|---:|---:|---:|---:|:---:|:---:|:---:|
| `nz_clean` | 5 | 2 | 239.07 | 1.70 | 240.77 | 48.15 | 0.71% | Y | Y | Y |
| `nz_clean` | 25 | 2 | 374.82 | 1.70 | 376.52 | 15.06 | 0.45% | Y | Y | Y |
| `nz_clean` | 100 | 4 | 1088.83 | 1.70 | 1090.53 | 10.91 | 0.16% | Y | Y | Y |
| `nz_clean` | 250 | 8 | 2517.04 | 1.70 | 2518.74 | 10.07 | 0.07% | Y | Y | Y |
| `nz_clean` | 500 | 16 | 5034.07 | 1.70 | 5035.77 | 10.07 | 0.03% | Y | Y | Y |
| `nz_clean` | 2500 | 79 | 25067.83 | 1.70 | 25069.53 | 10.03 | 0.01% | Y | Y | Y |
| `nz_clean_with_jit_dr` | 5 | 2 | 239.07 | 6.70 | 245.77 | 49.15 | 2.73% | Y | Y | Y |
| `nz_clean_with_jit_dr` | 25 | 2 | 374.82 | 6.70 | 381.52 | 15.26 | 1.76% | Y | Y | Y |
| `nz_clean_with_jit_dr` | 100 | 4 | 1088.83 | 6.70 | 1095.53 | 10.96 | 0.61% | Y | Y | Y |
| `nz_clean_with_jit_dr` | 250 | 8 | 2517.04 | 6.70 | 2523.74 | 10.09 | 0.27% | Y | Y | Y |
| `nz_clean_with_jit_dr` | 500 | 16 | 5034.07 | 6.70 | 5040.77 | 10.08 | 0.13% | Y | Y | Y |
| `nz_clean_with_jit_dr` | 2500 | 79 | 25067.83 | 6.70 | 25074.53 | 10.03 | 0.03% | Y | Y | Y |
| `nz_leaked` | 5 | 2 | 239.07 | 91.35 | 330.42 | 66.08 | 27.65% | N | N | N |
| `nz_leaked` | 25 | 2 | 374.82 | 91.35 | 466.17 | 18.65 | 19.60% | N | N | Y |
| `nz_leaked` | 100 | 4 | 1088.83 | 91.35 | 1180.18 | 11.80 | 7.74% | Y | Y | Y |
| `nz_leaked` | 250 | 8 | 2517.04 | 91.35 | 2608.39 | 10.43 | 3.50% | Y | Y | Y |
| `nz_leaked` | 500 | 16 | 5034.07 | 91.35 | 5125.42 | 10.25 | 1.78% | Y | Y | Y |
| `nz_leaked` | 2500 | 79 | 25067.83 | 91.35 | 25159.18 | 10.06 | 0.36% | Y | Y | Y |
| `ent_std_q3_floor` | 5 | 2 | 214.43 | 1230.82 | 1445.25 | 289.05 | 85.16% | N | N | N |
| `ent_std_q3_floor` | 25 | 2 | 350.18 | 1230.82 | 1581.00 | 63.24 | 77.85% | N | N | N |
| `ent_std_q3_floor` | 100 | 4 | 1039.55 | 1299.44 | 2338.99 | 23.39 | 55.56% | N | N | N |
| `ent_std_q3_floor` | 250 | 8 | 2418.48 | 1460.62 | 3879.10 | 15.52 | 37.65% | N | N | N |
| `ent_std_q3_floor` | 500 | 16 | 4836.95 | 1798.94 | 6635.89 | 13.27 | 27.11% | N | N | N |
| `ent_std_q3_floor` | 2500 | 79 | 24094.55 | 4463.21 | 28557.76 | 11.42 | 15.63% | N | N | Y |
| `ent_std_q4_e5` | 5 | 2 | 214.43 | 1221.62 | 1436.05 | 287.21 | 85.07% | N | N | N |
| `ent_std_q4_e5` | 25 | 2 | 350.18 | 1221.62 | 1571.80 | 62.87 | 77.72% | N | N | N |
| `ent_std_q4_e5` | 100 | 4 | 1039.55 | 1281.04 | 2320.59 | 23.21 | 55.20% | N | N | N |
| `ent_std_q4_e5` | 250 | 8 | 2418.48 | 1423.83 | 3842.31 | 15.37 | 37.06% | N | N | N |
| `ent_std_q4_e5` | 500 | 16 | 4836.95 | 1725.36 | 6562.31 | 13.12 | 26.29% | N | N | N |
| `ent_std_q4_e5` | 2500 | 79 | 24094.55 | 4099.89 | 28194.44 | 11.28 | 14.54% | N | Y | Y |
| `ent_full_q4_e5_anf` | 5 | 2 | 208.05 | 2162.97 | 2371.02 | 474.20 | 91.23% | N | N | N |
| `ent_full_q4_e5_anf` | 25 | 2 | 318.64 | 2052.37 | 2371.02 | 94.84 | 86.56% | N | N | N |
| `ent_full_q4_e5_anf` | 100 | 4 | 913.77 | 1697.07 | 2610.84 | 26.11 | 65.00% | N | N | N |
| `ent_full_q4_e5_anf` | 250 | 8 | 2104.04 | 1788.83 | 3892.87 | 15.57 | 45.95% | N | N | N |
| `ent_full_q4_e5_anf` | 500 | 16 | 4208.07 | 2090.36 | 6298.43 | 12.60 | 33.19% | N | N | N |
| `ent_full_q4_e5_anf` | 2500 | 79 | 20950.17 | 4464.89 | 25415.06 | 10.17 | 17.57% | N | N | Y |

## 4. Q3 Cost-Risk Inversion crossover vs. E5-E3 list delta (`$21/u/mo`)

| Users | Standing Enterprise $/u/mo | E5-E3 Delta $/u/mo | Ratio | Standing > E5 Delta? |
|---:|---:|---:|---:|:---:|
| 5 | 246.16 | 21.00 | 11.72x | YES |
| 25 | 49.23 | 21.00 | 2.34x | YES |
| 100 | 12.99 | 21.00 | 0.62x | no |
| 250 | 5.84 | 21.00 | 0.28x | no |
| 500 | 3.60 | 21.00 | 0.17x | no |
| 2500 | 1.79 | 21.00 | 0.09x | no |

## 5. `H4.3` — `EAR_E5` sensitivity matrix

| Fixture | Tier | Expected | Active/App (NA) | Unw % | Sev % | Risk % | Unw Pass @80% | Unused $/u/yr (upper bound) |
|---|---:|---|---:|---:|---:|---:|:---:|---:|
| `e5-fully-activated` | `e5` | activated | 7/7 (0) | 100.0% | 100.0% | 100.0% | Y | $0.00 |
| `e5-activated-with-3p-siem-edr` | `e5` | activated | 5/5 (2) | 100.0% | 100.0% | 100.0% | Y | $0.00 |
| `e5-security-only-no-purview` | `e5` | partial | 4/7 (0) | 57.1% | 64.7% | 61.1% | N | $108.11 |
| `e5-mde-only-shelfware` | `e5` | shelfware | 1/7 (0) | 14.3% | 17.6% | 22.2% | N | $215.96 |
| `e5-zero-activation` | `e5` | shelfware | 0/7 (0) | 0.0% | 0.0% | 0.0% | N | $252.00 |
| `e7-fully-activated` | `e7` | activated | 10/10 (0) | 100.0% | 100.0% | 100.0% | Y | $0.00 |
| `e7-shelfware` | `e7` | shelfware | 3/10 (0) | 30.0% | 34.8% | 38.0% | N | $504.00 |
| `e7-gsa-multisession-trap` | `e7` | trap-fail | 10/10 (0) | 100.0% | 100.0% | 100.0% | N | $0.00 |

## 6. Calibration conclusions

1. **Tighten `FOR` active prior from `15%` to `5%` + mandatory component checks above ~200 users:** Clean Near-Zero runs at `0.01%–0.71%` (`0.03%–2.73%` with `$5/mo` JIT recovery), whereas a `$91.35/mo` leak slips under `15%` (and even `10%`) at `100+` users, and full Enterprise Q4 drops to `14.54%` at `2,500` users.
2. **Q3 crossover sits near `~59` users:** Below `~59` users, standing Enterprise Azure overhead costs more per user than upgrading every user from E3 to E5 (`11.72×` at `5` users, `2.34×` at `25` users).
3. **`EAR_E5 >= 80%` holds across all three weighting schemes:** Full activation and genuine 3P-substituted (`notApplicable = 2`) estates pass at `100%`, while partial and shelfware fixtures fail under unweighted, severity, and risk weights (whereas `60%` would falsely pass `e5-security-only-no-purview` under severity/risk weights).
4. **Trap gates remain mandatory:** `e7-gsa-multisession-trap` scores `100%` `EAR` yet must still fail hard on the multi-session boundary rule.
