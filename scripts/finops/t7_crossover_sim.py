#!/usr/bin/env python3
"""Offline parametric crossover simulator for T7 (H7.4).

Pure Python standard-library tool that loads a dated Azure Retail Prices
snapshot and emits deterministic Markdown (and optional JSON) crossover tables
covering:
  1. PAYG + Autoscale vs. 1-yr / 3-yr Savings Plans and Reserved Instances
  2. Pooled Multi-Session AVD vs. Personal AVD vs. Windows 365 Enterprise/Frontline
  3. VM SKU generation (v5 vs. v6), Ephemeral vs. Managed OS Disk, and
     Azure Files Provisioned v1 vs. Provisioned v2 SSD/HDD sensitivity.

Usage:
    py -3 scripts/finops/t7_crossover_sim.py
    py -3 scripts/finops/t7_crossover_sim.py --check
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SNAPSHOT = Path(__file__).resolve().parent / "t7_pricing_snapshot_centralus.json"
DEFAULT_OUTPUT_MD = REPO_ROOT / "docs" / "thesis" / "T7-crossover-sweep.md"

DEFAULT_USERS_GRID = (10, 25, 50, 100, 250, 500, 2500)
DEFAULT_ACTIVE_HOURS_GRID = (100, 176, 220, 350, 500, 730)
DEFAULT_DENSITY_GRID = (2, 4, 6)
DEFAULT_STORAGE_GIB_GRID = (100, 250, 500, 1024, 2048, 4096)
DEFAULT_CONCURRENCY = 0.75
DEFAULT_PROFILE_GIB_PER_USER = 30.0
DEFAULT_PROFILE_PACKING_FACTOR = 1.25
DEFAULT_TARGET_IOPS_PER_GIB = 3.0
DEFAULT_TARGET_THROUGHPUT_PER_GIB = 0.1


def load_snapshot(path: Path) -> tuple[dict[str, Any], str]:
    """Load JSON pricing snapshot and compute SHA-256 over canonical LF bytes."""
    raw = path.read_text(encoding="utf-8")
    data = json.loads(raw)
    if data.get("schema") != "avd-t7-pricing-snapshot/v1":
        raise ValueError(f"Unexpected snapshot schema: {data.get('schema')!r}")
    canonical = json.dumps(data, sort_keys=True, separators=(",", ":")).encode("utf-8")
    digest = hashlib.sha256(canonical).hexdigest()
    return data, digest


def compute_commitment_breakevens(snapshot: dict[str, Any]) -> list[dict[str, Any]]:
    """Sweep 1: Break-even active hours/month vs. PAYG + Autoscale (AHB/Linux base)."""
    hours_mo = float(snapshot["hoursPerMonth"])
    rows: list[dict[str, Any]] = []
    for sku, info in snapshot["vms"].items():
        ahb = float(info["ahbHourly"])
        win_payg = float(info["windowsPaygHourly"])
        entry: dict[str, Any] = {
            "sku": sku,
            "vcpu": int(info["vcpu"]),
            "memoryGiB": int(info["memoryGiB"]),
            "ahbHourly": ahb,
            "windowsPaygHourly": win_payg,
            "alwaysOnAhbMonthly": round(ahb * hours_mo, 2),
            "alwaysOnWindowsPaygMonthly": round(win_payg * hours_mo, 2),
            "commitments": {},
        }
        commit_specs = [
            ("sp1Yr", float(info["sp1YrHourly"]) * hours_mo),
            ("sp3Yr", float(info["sp3YrHourly"]) * hours_mo),
        ]
        if "ri1YrTotal" in info:
            commit_specs.append(("ri1Yr", float(info["ri1YrTotal"]) / 12.0))
        if "ri3YrTotal" in info:
            commit_specs.append(("ri3Yr", float(info["ri3YrTotal"]) / 36.0))
        for key, monthly_cost in commit_specs:
            be_hours = monthly_cost / ahb
            entry["commitments"][key] = {
                "monthlyAlwaysOn": round(monthly_cost, 2),
                "breakevenHoursAhb": round(be_hours, 1),
                "breakevenPctMonth": round((be_hours / hours_mo) * 100.0, 1),
                "discountVsAhbPct": round((1.0 - (be_hours / hours_mo)) * 100.0, 1),
            }
        rows.append(entry)
    return rows


def _premium_v1_monthly(snapshot: dict[str, Any], required_gib: float) -> float:
    tier = snapshot["profileStorage"]["premium_v1_lrs"]
    billed_gib = max(float(tier["minGiB"]), required_gib)
    return billed_gib * float(tier["gibMonthUsd"])


def compute_delivery_crossovers(
    snapshot: dict[str, Any],
    snapshot_sha: str,
    users_grid: tuple[int, ...] = DEFAULT_USERS_GRID,
    active_hours_grid: tuple[int, ...] = DEFAULT_ACTIVE_HOURS_GRID,
    density_grid: tuple[int, ...] = DEFAULT_DENSITY_GRID,
    concurrency: float = DEFAULT_CONCURRENCY,
) -> list[dict[str, Any]]:
    """Sweep 2: Pooled AVD vs. Personal AVD vs. Windows 365 Enterprise/Frontline."""
    pooled_sku = snapshot["vms"]["Standard_D8as_v6"]
    personal_sku = snapshot["vms"]["Standard_D2as_v6"]
    p10_mo = float(snapshot["osDisksMonthly"]["P10_LRS"])
    w365_ent_2 = float(snapshot["windows365Monthly"]["enterprise"]["2vcpu_8gb_128gb"])
    w365_ent_4 = float(snapshot["windows365Monthly"]["enterprise"]["4vcpu_16gb_128gb"])
    w365_fl_2 = float(snapshot["windows365Monthly"]["frontline"]["2vcpu_8gb_128gb"])
    fl_ratio = int(snapshot["windows365Monthly"]["frontline"]["maxUsersPerLicense"])
    for_presets = snapshot["forStandingPresetsMonthly"]

    rows: list[dict[str, Any]] = []
    for for_mode, preset in for_presets.items():
        fixed_for = float(preset["fixedMonthly"])
        per_host_for = float(preset["perHostMonthly"])
        for n_users in users_grid:
            profile_gib = n_users * DEFAULT_PROFILE_GIB_PER_USER * DEFAULT_PROFILE_PACKING_FACTOR
            profile_mo = _premium_v1_monthly(snapshot, profile_gib)
            for active_hours in active_hours_grid:
                user_hours = float(n_users * active_hours)
                pers_active = n_users * (float(personal_sku["ahbHourly"]) * active_hours + p10_mo)
                pers_total = pers_active + fixed_for + (n_users * per_host_for)
                w365_e2_total = n_users * w365_ent_2
                w365_e4_total = n_users * w365_ent_4
                w365_fl2_licenses = math.ceil(n_users / fl_ratio)
                w365_fl2_total = w365_fl2_licenses * w365_fl_2

                for density in density_grid:
                    sessions_needed = n_users * concurrency
                    hosts = max(2, math.ceil(sessions_needed / (int(pooled_sku["vcpu"]) * density)))
                    pooled_active = (
                        hosts * (float(pooled_sku["ahbHourly"]) * active_hours + p10_mo)
                        + profile_mo
                    )
                    pooled_total = pooled_active + fixed_for + (hosts * per_host_for)

                    options_always_eligible = {
                        "pooled_avd": pooled_total,
                        "personal_avd": pers_total,
                        "win365_ent_2vcpu": w365_e2_total,
                        "win365_ent_4vcpu": w365_e4_total,
                    }
                    winner = min(options_always_eligible, key=options_always_eligible.get)
                    options_with_frontline = dict(options_always_eligible)
                    options_with_frontline["win365_frontline_2vcpu_shift"] = w365_fl2_total
                    winner_shift = min(options_with_frontline, key=options_with_frontline.get)

                    rows.append(
                        {
                            "forMode": for_mode,
                            "users": n_users,
                            "activeHours": active_hours,
                            "densityUsersPerVcpu": density,
                            "pooledHosts": hosts,
                            "monthly": {
                                "pooledAvd": round(pooled_total, 2),
                                "personalAvd": round(pers_total, 2),
                                "win365Ent2vcpu": round(w365_e2_total, 2),
                                "win365Ent4vcpu": round(w365_e4_total, 2),
                                "win365Frontline2vcpuShift": round(w365_fl2_total, 2),
                            },
                            "monthlyPerUser": {
                                "pooledAvd": round(pooled_total / n_users, 2),
                                "personalAvd": round(pers_total / n_users, 2),
                                "win365Ent2vcpu": round(w365_ent_2, 2),
                                "win365Ent4vcpu": round(w365_ent_4, 2),
                                "win365Frontline2vcpuShift": round(w365_fl2_total / n_users, 2),
                            },
                            "costPerGoodUserHour": {
                                "pooledAvd": round(pooled_total / user_hours, 4),
                                "personalAvd": round(pers_total / user_hours, 4),
                                "win365Ent2vcpu": round(w365_e2_total / user_hours, 4),
                                "win365Ent4vcpu": round(w365_e4_total / user_hours, 4),
                                "win365Frontline2vcpuShift": round(w365_fl2_total / user_hours, 4),
                            },
                            "winner": winner,
                            "winnerWithShiftFrontline": winner_shift,
                            "disclosure": {
                                "forMode": for_mode,
                                "ahbApplied": True,
                                "concurrencyRatio": concurrency,
                                "win365LicensePrereqExcluded": True,
                                "managementLaborExcluded": True,
                                "pricingSnapshotDate": snapshot["snapshotDate"],
                                "pricingSnapshotSha256": snapshot_sha,
                            },
                        }
                    )
    return rows


def compute_sku_and_storage_sensitivity(
    snapshot: dict[str, Any],
    active_hours_grid: tuple[int, ...] = DEFAULT_ACTIVE_HOURS_GRID,
    storage_gib_grid: tuple[int, ...] = DEFAULT_STORAGE_GIB_GRID,
) -> dict[str, Any]:
    """Sweep 3: v5 vs. v6 vs. Ephemeral OS Disk and Azure Files v1 vs. v2."""
    hours_mo = float(snapshot["hoursPerMonth"])
    d8v5 = float(snapshot["vms"]["Standard_D8as_v5"]["ahbHourly"])
    d8v6 = float(snapshot["vms"]["Standard_D8as_v6"]["ahbHourly"])
    d8adv6 = float(snapshot["vms"]["Standard_D8ads_v6"]["ahbHourly"])
    p10_mo = float(snapshot["osDisksMonthly"]["P10_LRS"])

    ephemeral_breakeven_hours = p10_mo / (d8adv6 - d8v6)
    sku_rows: list[dict[str, Any]] = []
    for hrs in active_hours_grid:
        c_v5_p10 = d8v5 * hrs + p10_mo
        c_v6_p10 = d8v6 * hrs + p10_mo
        c_v6_eph = d8adv6 * hrs
        candidates = {
            "D8as_v5+P10": c_v5_p10,
            "D8as_v6+P10": c_v6_p10,
            "D8ads_v6_ephemeral": c_v6_eph,
        }
        sku_rows.append(
            {
                "activeHours": hrs,
                "d8asV5PlusP10": round(c_v5_p10, 2),
                "d8asV6PlusP10": round(c_v6_p10, 2),
                "d8adsV6Ephemeral": round(c_v6_eph, 2),
                "ephDeltaVsV6P10": round(c_v6_eph - c_v6_p10, 2),
                "winner": min(candidates, key=candidates.get),
            }
        )

    storage_rows: list[dict[str, Any]] = []
    ps = snapshot["profileStorage"]
    for gib in storage_gib_grid:
        req_iops = gib * DEFAULT_TARGET_IOPS_PER_GIB
        req_tp = gib * DEFAULT_TARGET_THROUGHPUT_PER_GIB

        v1_mo = max(float(ps["premium_v1_lrs"]["minGiB"]), float(gib)) * float(
            ps["premium_v1_lrs"]["gibMonthUsd"]
        )

        def _v2_cost(
            tier_key: str,
            cap_gib: int = gib,
            target_iops: float = req_iops,
            target_tp: float = req_tp,
        ) -> float:
            t = ps[tier_key]
            billed_gib = max(float(t["minGiB"]), float(cap_gib))
            free_iops = float(t["freeIopsBase"]) + billed_gib * float(t["freeIopsPerGiB"])
            free_tp = float(t["freeThroughputBaseMibps"]) + billed_gib * float(
                t["freeThroughputPerGiBMibps"]
            )
            billable_iops = max(0.0, target_iops - free_iops)
            billable_tp = max(0.0, target_tp - free_tp)
            hourly = (
                billed_gib * float(t["gibHourUsd"])
                + billable_iops * float(t["iopsHourUsd"])
                + billable_tp * float(t["throughputMibpsHourUsd"])
            )
            return hourly * hours_mo

        v2_ssd_mo = _v2_cost("provisioned_v2_ssd_lrs")
        v2_hdd_mo = _v2_cost("provisioned_v2_hdd_lrs")
        tiers = {
            "v1_premium_lrs": v1_mo,
            "v2_ssd_lrs": v2_ssd_mo,
            "v2_hdd_lrs": v2_hdd_mo,
        }
        storage_rows.append(
            {
                "capacityGiB": gib,
                "targetIops": round(req_iops, 1),
                "targetThroughputMibps": round(req_tp, 1),
                "v1PremiumLrs": round(v1_mo, 2),
                "v2SsdLrs": round(v2_ssd_mo, 2),
                "v2HddLrs": round(v2_hdd_mo, 2),
                "v1UsdPerGiB": round(v1_mo / gib, 4),
                "v2SsdUsdPerGiB": round(v2_ssd_mo / gib, 4),
                "v2HddUsdPerGiB": round(v2_hdd_mo / gib, 4),
                "lowestCost": min(tiers, key=tiers.get),
            }
        )

    return {
        "ephemeralBreakevenHoursVsV6P10": round(ephemeral_breakeven_hours, 1),
        "skuComparison": sku_rows,
        "storageComparison": storage_rows,
    }


def _find_first_row(
    rows: list[dict[str, Any]],
    *,
    for_mode: str,
    users: int,
    active_hours: int,
    density: int,
) -> dict[str, Any]:
    for r in rows:
        if (
            r["forMode"] == for_mode
            and r["users"] == users
            and r["activeHours"] == active_hours
            and r["densityUsersPerVcpu"] == density
        ):
            return r
    raise KeyError((for_mode, users, active_hours, density))


def render_markdown(
    snapshot: dict[str, Any],
    snapshot_sha: str,
    sweep1: list[dict[str, Any]],
    sweep2: list[dict[str, Any]],
    sweep3: dict[str, Any],
) -> str:
    """Render deterministic LF Markdown matching T4-calibration-sweep.md conventions."""
    lines: list[str] = [
        "# T7 Offline Crossover Sweep (`H7.4` UX-Bounded FinOps Frontier)",
        "",
        "- **Program:** Program 05 (`T7`) - companion `$0` offline calibration record for [T7-empirical-performance-and-rightsizing.md](T7-empirical-performance-and-rightsizing.md)",
        f"- **Date:** `{snapshot['snapshotDate']}`",
        f"- **Region:** `{snapshot['region']}` (`{snapshot['currency']}`)",
        f"- **Pricing snapshot:** `scripts/finops/t7_pricing_snapshot_centralus.json` (`sha256: {snapshot_sha}`)",
        "- **Generator:** `scripts/finops/t7_crossover_sim.py` (pure stdlib; deterministic `--check` parity)",
        "- **Spend:** `$0.00` (offline model over live retail pricing snapshot)",
        "",
        "> Personal project, not for production, as is, not affiliated with the author's employer or Microsoft.",
        "> This document reports offline parametric modeling only; live `C25` density curves and",
        "> paired `H7.2`/`H7.3` trials remain pending before locking `T7` as `pre-registered`.",
        "",
        "## 1. Pricing provenance and apples-to-apples disclosure",
        "",
        f"- **Azure retail meters (`{snapshot['region']}`, `{snapshot['snapshotDate']}`):** {snapshot['provenance']['azureMeters']}",
        f"- **Windows 365 public list:** {snapshot['provenance']['windows365']}",
        f"- **Standing `FOR` presets (`T4`):** {snapshot['provenance']['forStandingPresets']}",
        f"- **Provisioned v2 included baseline:** {snapshot['provenance']['provisionedV2Baseline']}",
        "- **Disclosure invariant:** Every AVD vs. Windows 365 row explicitly states the `forMode` toggle (`none`, `nz_clean`, `ent_std_q4_e5`), assumes Azure Hybrid Benefit (`AHB`/Linux base compute), sets `concurrency = 0.75`, uses `30 GiB/user x 1.25` packing on `Premium LRS` FSLogix (`100 GiB` floor), and excludes management labor and underlying M365/Windows 11 licensing entitlements.",
        "",
        "## 2. Sweep 1 - `PAYG + Autoscale` vs. `1-yr / 3-yr` Savings Plans & Reserved Instances",
        "",
        "Break-even active hours/month where `PAYG + Autoscale` (AHB/Linux base) equals an always-on commitment (`730 hr/mo`). Below break-even, autoscale wins; above break-even, the commitment wins.",
        "",
        "| VM SKU | vCPU / GiB | AHB $/hr | Win PAYG $/hr | 1-yr SP $/mo (BE hrs) | 3-yr SP $/mo (BE hrs) | 1-yr RI $/mo (BE hrs) | 3-yr RI $/mo (BE hrs) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]

    for row in sweep1:
        c = row["commitments"]
        ri1 = (
            f"${c['ri1Yr']['monthlyAlwaysOn']:.2f} ({c['ri1Yr']['breakevenHoursAhb']:.1f}h / {c['ri1Yr']['breakevenPctMonth']:.1f}%)"
            if "ri1Yr" in c
            else "n/a"
        )
        ri3 = (
            f"${c['ri3Yr']['monthlyAlwaysOn']:.2f} ({c['ri3Yr']['breakevenHoursAhb']:.1f}h / {c['ri3Yr']['breakevenPctMonth']:.1f}%)"
            if "ri3Yr" in c
            else "n/a"
        )
        lines.append(
            f"| `{row['sku']}` | {row['vcpu']} / {row['memoryGiB']} | ${row['ahbHourly']:.3f} | ${row['windowsPaygHourly']:.3f} "
            f"| ${c['sp1Yr']['monthlyAlwaysOn']:.2f} ({c['sp1Yr']['breakevenHoursAhb']:.1f}h / {c['sp1Yr']['breakevenPctMonth']:.1f}%) "
            f"| ${c['sp3Yr']['monthlyAlwaysOn']:.2f} ({c['sp3Yr']['breakevenHoursAhb']:.1f}h / {c['sp3Yr']['breakevenPctMonth']:.1f}%) "
            f"| {ri1} | {ri3} |"
        )

    lines.extend(
        [
            "",
            "## 3. Sweep 2 - `Pooled AVD` vs. `Personal AVD` vs. `Windows 365` (with `FOR` toggle)",
            "",
            "Representative slice at medium knowledge-worker prior (`4 u/vCPU`, `concurrency = 0.75`, `220 active hrs/mo` standard shift vs. `730 active hrs/mo` always-on), reporting `$/user/mo` and `$/good-user-hour`. `Frontline 2v` assumes `<= 1/3` sequential shift eligibility (`ceil(N / 3)` licenses).",
            "",
            "| `FOR` Mode | Users | Active hrs/mo | Pooled Hosts | Pooled $/u/mo ($/u-hr) | Personal $/u/mo ($/u-hr) | W365 Ent 2v $/u/mo | W365 Ent 4v $/u/mo | W365 FL 2v* $/u/mo | Winner (all-shift) |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|---|",
        ]
    )

    for for_mode in ("none", "nz_clean", "ent_std_q4_e5"):
        for active_hours in (220, 730):
            for n_users in (10, 25, 100, 500, 2500):
                r = _find_first_row(
                    sweep2,
                    for_mode=for_mode,
                    users=n_users,
                    active_hours=active_hours,
                    density=4,
                )
                mu = r["monthlyPerUser"]
                uh = r["costPerGoodUserHour"]
                lines.append(
                    f"| `{for_mode}` | {n_users} | {active_hours} | {r['pooledHosts']} "
                    f"| ${mu['pooledAvd']:.2f} (${uh['pooledAvd']:.4f}) "
                    f"| ${mu['personalAvd']:.2f} (${uh['personalAvd']:.4f}) "
                    f"| ${mu['win365Ent2vcpu']:.2f} | ${mu['win365Ent4vcpu']:.2f} "
                    f"| ${mu['win365Frontline2vcpuShift']:.2f} | `{r['winner']}` |"
                )

    eph_be = sweep3["ephemeralBreakevenHoursVsV6P10"]
    lines.extend(
        [
            "",
            "## 4. Sweep 3a - VM generation & Ephemeral vs. Managed OS Disk (8 vCPU, AHB)",
            "",
            f"Exact `D8ads_v6` (Ephemeral OS Disk, `$0` managed disk) vs. `D8as_v6 + P10 LRS` (`$19.71/mo`) break-even: **`{eph_be:.1f} active hrs/mo`**. Below `{eph_be:.1f} hrs/mo`, Ephemeral OS Disk saves money; above `{eph_be:.1f} hrs/mo`, `D8as_v6 + P10` wins.",
            "",
            "| Active hrs/mo | `D8as_v5 + P10` $/mo | `D8as_v6 + P10` $/mo | `D8ads_v6` Ephemeral $/mo | Eph - (v6+P10) | Lowest Cost |",
            "|---:|---:|---:|---:|---:|---|",
        ]
    )

    for r in sweep3["skuComparison"]:
        sign = "+" if r["ephDeltaVsV6P10"] >= 0 else ""
        lines.append(
            f"| {r['activeHours']} | ${r['d8asV5PlusP10']:.2f} | ${r['d8asV6PlusP10']:.2f} "
            f"| ${r['d8adsV6Ephemeral']:.2f} | {sign}${r['ephDeltaVsV6P10']:.2f} | `{r['winner']}` |"
        )

    lines.extend(
        [
            "",
            "## 5. Sweep 3b - Azure Files `Provisioned v1` vs. `Provisioned v2` (LRS)",
            "",
            "Evaluated at `3 IOPS/GiB` and `0.1 MiB/s/GiB` medium profile targets across `730 hrs/mo` using the included Provisioned v2 baselines disclosed in section 1.",
            "",
            "| Capacity GiB | Target IOPS | Target MiB/s | v1 Premium $/mo ($/GiB) | v2 SSD $/mo ($/GiB) | v2 HDD $/mo ($/GiB) | Lowest Cost |",
            "|---:|---:|---:|---:|---:|---:|---|",
        ]
    )

    for r in sweep3["storageComparison"]:
        lines.append(
            f"| {r['capacityGiB']} | {r['targetIops']:.0f} | {r['targetThroughputMibps']:.1f} "
            f"| ${r['v1PremiumLrs']:.2f} (${r['v1UsdPerGiB']:.4f}) "
            f"| ${r['v2SsdLrs']:.2f} (${r['v2SsdUsdPerGiB']:.4f}) "
            f"| ${r['v2HddLrs']:.2f} (${r['v2HddUsdPerGiB']:.4f}) "
            f"| `{r['lowestCost']}` |"
        )

    d8_row = next(r for r in sweep1 if r["sku"] == "Standard_D8as_v6")
    d8_ri3_be = d8_row["commitments"]["ri3Yr"]["breakevenHoursAhb"]
    d8_sp1_be = d8_row["commitments"]["sp1Yr"]["breakevenHoursAhb"]
    ent_25_220 = _find_first_row(sweep2, for_mode="ent_std_q4_e5", users=25, active_hours=220, density=4)
    none_25_220 = _find_first_row(sweep2, for_mode="none", users=25, active_hours=220, density=4)
    ent_100_220 = _find_first_row(sweep2, for_mode="ent_std_q4_e5", users=100, active_hours=220, density=4)
    s100 = next(r for r in sweep3["storageComparison"] if r["capacityGiB"] == 100)
    s4096 = next(r for r in sweep3["storageComparison"] if r["capacityGiB"] == 4096)

    lines.extend(
        [
            "",
            "## 6. Calibration conclusions (`H7.4`)",
            "",
            f"1. **Autoscale beats 1-yr SP and even 3-yr RI at standard 220 hrs/mo shift schedules:** On `Standard_D8as_v6` (AHB), `1-yr SP` breaks even at `{d8_sp1_be:.1f} hrs/mo` and `3-yr RI` breaks even at `{d8_ri3_be:.1f} hrs/mo`. At `220 active hrs/mo` (`30.1%` duty cycle), `PAYG + Autoscale` beats an always-on 3-yr RI without lock-in.",
            f"2. **Ephemeral OS Disk crossover sits at `{eph_be:.1f} active hrs/mo`:** Comparing `Standard_D8ads_v6` (Ephemeral, `$0` disk) against `Standard_D8as_v6 + P10 LRS` (`$19.71/mo`), Ephemeral wins at `100-176 hrs/mo` and trails at `220+ hrs/mo` (always-on `730 hrs/mo` costs `${sweep3['skuComparison'][-1]['ephDeltaVsV6P10']:.2f}/mo` more per host).",
            f"3. **`FOR` standing overhead flips small-pool `AVD vs. Windows 365` winners:** At `25` users / `220 hrs/mo` / `4 u/vCPU`, Pooled AVD is `${none_25_220['monthlyPerUser']['pooledAvd']:.2f}/u/mo` with `forMode=none` (`{none_25_220['winner']}` wins) versus `${ent_25_220['monthlyPerUser']['pooledAvd']:.2f}/u/mo` with `forMode=ent_std_q4_e5` (`{ent_25_220['winner']}` wins). At `100` users under `ent_std_q4_e5`, Pooled AVD drops to `${ent_100_220['monthlyPerUser']['pooledAvd']:.2f}/u/mo` (`{ent_100_220['winner']}` wins).",
            f"4. **`Provisioned v2` cuts SSD profile-storage cost across every modeled band:** At `100 GiB` (`300 IOPS`, `10 MiB/s`), `v2_ssd_lrs` is `${s100['v2SsdLrs']:.2f}/mo` vs. `${s100['v1PremiumLrs']:.2f}/mo` for `v1_premium_lrs`; at `4,096 GiB`, `v2_ssd_lrs` is `${s4096['v2SsdLrs']:.2f}/mo` vs. `${s4096['v1PremiumLrs']:.2f}/mo`. Validate actual burst/metadata IOPS live (`H7.3`) before choosing HDD tiers.",
            "",
        ]
    )
    return "\n".join(lines)


def run(args: argparse.Namespace) -> int:
    snapshot_path = Path(args.snapshot)
    output_md = Path(args.output_md)
    snapshot, snapshot_sha = load_snapshot(snapshot_path)

    sweep1 = compute_commitment_breakevens(snapshot)
    sweep2 = compute_delivery_crossovers(snapshot, snapshot_sha)
    sweep3 = compute_sku_and_storage_sensitivity(snapshot)
    md_text = render_markdown(snapshot, snapshot_sha, sweep1, sweep2, sweep3)

    if args.check:
        if not output_md.is_file():
            print(f"FAIL missing output markdown: {output_md}", file=sys.stderr)
            return 1
        existing = output_md.read_text(encoding="utf-8").replace("\r\n", "\n")
        if existing != md_text:
            print(f"FAIL {output_md} is out of date; rerun t7_crossover_sim.py", file=sys.stderr)
            return 1
        print(
            f"PASS {output_md.name} current (snapshot sha256={snapshot_sha[:12]}, "
            f"s1={len(sweep1)}, s2={len(sweep2)}, s3_sku={len(sweep3['skuComparison'])}, "
            f"s3_storage={len(sweep3['storageComparison'])})"
        )
        return 0

    output_md.parent.mkdir(parents=True, exist_ok=True)
    output_md.write_text(md_text, encoding="utf-8", newline="\n")
    print(f"WROTE {output_md} (snapshot sha256={snapshot_sha[:12]})")

    if args.output_json:
        out_json = Path(args.output_json)
        out_json.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "schema": "avd-t7-crossover-results/v1",
            "snapshotDate": snapshot["snapshotDate"],
            "snapshotSha256": snapshot_sha,
            "region": snapshot["region"],
            "currency": snapshot["currency"],
            "sweep1Commitments": sweep1,
            "sweep2Delivery": sweep2,
            "sweep3Sensitivity": sweep3,
        }
        out_json.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8", newline="\n")
        print(f"WROTE {out_json}")

    return 0


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="T7 offline parametric crossover simulator (H7.4)")
    parser.add_argument("--snapshot", default=str(DEFAULT_SNAPSHOT), help="Path to pricing snapshot JSON")
    parser.add_argument("--output-md", default=str(DEFAULT_OUTPUT_MD), help="Path to generated Markdown report")
    parser.add_argument("--output-json", default="", help="Optional path to emit full JSON grid")
    parser.add_argument("--check", action="store_true", help="Fail if output Markdown differs from generated output")
    return parser.parse_args(argv)


if __name__ == "__main__":
    raise SystemExit(run(parse_args()))
