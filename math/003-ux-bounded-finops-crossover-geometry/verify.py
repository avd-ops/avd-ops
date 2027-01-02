"""Pure-stdlib offline verifier for M03: UX-Bounded FinOps & Crossover Geometry.

Validates standalone pure-stdlib formalizations of the mathematical models,
exact rational crossovers, piecewise kinks, guardrail minimality bounds, and
catalog lock invariants in paper.md (live engine parity and deltas are tracked
in paper.md §7 and tests/test_sizing_cost_engine.py). Run isolated with:

    python3 -I math/003-ux-bounded-finops-crossover-geometry/verify.py
"""

from __future__ import annotations

import hashlib
import hmac
import json
import math
import sys
from decimal import ROUND_HALF_EVEN, ROUND_HALF_UP, Decimal
from fractions import Fraction
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
CATALOG_PATH = REPO_ROOT / "data" / "pricing" / "retail-catalog.snapshot.json"
LOCK_PATH = REPO_ROOT / "data" / "pricing" / "retail-catalog.lock.json"

HOURS_PER_MONTH = 730
HOURS_PER_YEAR_RI = 8760
HOURS_PER_3YEAR_RI = 26280
DEFAULT_OS_OVERHEAD_GIB = 3.0
DEFAULT_U_TARGET = 0.80
PROFILE_PACKING_FACTOR = 1.25
FILES_V1_MIN_GIB = 100
FILES_V2_MIN_GIB = 32
FILES_V2_SSD_MIN_IOPS = 3000
FILES_V2_SSD_MIN_TP = 100
FILES_V2_HDD_MIN_IOPS = 500
FILES_V2_HDD_MIN_TP = 60

DEFAULT_HOURLY_CONCURRENCY_24 = (
    0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.10,
    0.55, 0.85, 0.90, 0.90, 0.70, 0.85, 0.90, 0.85,
    0.65, 0.25, 0.05, 0.0, 0.0, 0.0, 0.0, 0.0,
)

OPS_OVERHEAD_RANK = {
    "saas-managed": 0,
    "azure-iaas-managed": 1,
    "customer-hci-hybrid": 2,
    "local-pc": 3,
}


def round_half_up(value: float | Decimal | str, places: int = 2) -> Decimal:
    q = Decimal(10) ** -places
    return Decimal(str(value)).quantize(q, rounding=ROUND_HALF_UP)


def frac_to_dec(value: Fraction, places: int = 6) -> Decimal:
    scale = 10 ** places
    n = value.numerator * scale
    d = value.denominator
    sign = -1 if n < 0 else 1
    q, r = divmod(abs(n), d)
    if 2 * r >= d:
        q += 1
    return Decimal(sign * q) / Decimal(scale)


def load_verified_catalog() -> tuple[dict, bytes, str, int]:
    lock = json.loads(LOCK_PATH.read_text(encoding="utf-8"))
    if lock.get("schema") != "avd-pricing-catalog-lock/v1":
        raise AssertionError(f"unexpected lock schema: {lock.get('schema')}")
    raw = CATALOG_PATH.read_bytes()
    if b"\r" in raw:
        raise AssertionError("retail-catalog.snapshot.json contains CR bytes")
    expected_bytes = int(lock["bytes"])
    if len(raw) != expected_bytes:
        raise AssertionError(f"byte length mismatch: {len(raw)} != {expected_bytes}")
    digest = hashlib.sha256(raw).hexdigest()
    expected_sha = lock["rawLfSha256"]
    if not hmac.compare_digest(f"sha256:{digest}", expected_sha):
        raise AssertionError(f"SHA-256 mismatch: sha256:{digest} != {expected_sha}")
    catalog = json.loads(raw.decode("utf-8"))
    return catalog, raw, digest, len(raw)


def meter_val(obj: dict) -> float | None:
    if "value" in obj:
        return float(obj["value"])
    return None


def size_multisession_sessions(
    vcpu: int,
    memory_gib: float,
    cpu_p95: float,
    mem_p99: float,
    u_target: float = DEFAULT_U_TARGET,
    os_overhead_gib: float = DEFAULT_OS_OVERHEAD_GIB,
    gpu_count: int = 0,
    gpu_vram_gib: float = 0.0,
    vram_per_user: float = 0.0,
    grid_max_users: int | None = None,
) -> tuple[int, str]:
    if vcpu <= 0 or cpu_p95 <= 0 or mem_p99 <= 0 or not (0.0 < u_target <= 1.0):
        raise ValueError("invalid positive sizing inputs")
    usable_ram = memory_gib - os_overhead_gib
    if usable_ram <= 0:
        return 0, "memory-invalid"
    caps: dict[str, int] = {
        "cpu": math.floor((vcpu * u_target) / cpu_p95),
        "memory": math.floor((usable_ram * u_target) / mem_p99),
    }
    if gpu_count > 0 and gpu_vram_gib > 0 and vram_per_user > 0:
        vram_cap = math.floor(gpu_vram_gib / vram_per_user)
        if grid_max_users is not None and grid_max_users < vram_cap:
            caps["grid-entitlement"] = grid_max_users
        else:
            caps["gpu"] = vram_cap
    priority = ("grid-entitlement", "gpu", "c25-empirical", "memory", "cpu", "guidance")
    bound_by = min(caps.keys(), key=lambda k: (caps[k], priority.index(k)))
    return caps[bound_by], bound_by


def prod_host_count(peak_concurrent: int, max_sessions: int) -> tuple[int, int, int]:
    if peak_concurrent < 0 or max_sessions < 1:
        raise ValueError("invalid peak_concurrent or max_sessions")
    if peak_concurrent == 0:
        return 0, 0, 0
    base = math.ceil(peak_concurrent / max_sessions)
    storm = math.ceil(base * 0.10)
    hosts = max(2, base + max(storm, 1))
    return base, storm, hosts


def eval_ux_gate(
    logon_p95_s: float = 20.0,
    input_delay_p95_ms: float = 40.0,
    projected_sessions: int = 8,
    host_vcpu: int = 8,
    host_mem_gib: float = 32.0,
    cpu_p95: float = 0.4,
    mem_p99: float = 2.0,
    obs_cpu_p95_pct: float = 50.0,
    obs_ram_p99_pct: float = 50.0,
    peak_storm_iops: float = 1000.0,
    max_storage_iops: float = 3000.0,
    measurement_gate_passed: bool = True,
) -> tuple[bool, list[str]]:
    """Returns (blocked, reasons); mirrors ux_gate.py thresholds (85% CPU/RAM, 80% storm IOPS)."""
    reasons: list[str] = []
    if logon_p95_s > 45.0:
        reasons.append("logon-hot")
    if input_delay_p95_ms > 100.0:
        reasons.append("input-delay-hot")
    usable_ram = host_mem_gib - DEFAULT_OS_OVERHEAD_GIB
    if usable_ram <= 0 or (projected_sessions * mem_p99) / usable_ram > 0.85 or obs_ram_p99_pct > 85.0:
        reasons.append("memory-tight")
    if host_vcpu <= 0 or (projected_sessions * cpu_p95) / host_vcpu > 0.85 or obs_cpu_p95_pct > 85.0:
        reasons.append("cpu-tight")
    if max_storage_iops <= 0 or peak_storm_iops / max_storage_iops > 0.80:
        reasons.append("storage-storm-clip")
    if measurement_gate_passed is False:
        reasons.append("insufficient-telemetry")
    return bool(reasons), reasons


def files_v2_guardrail_min_gib(tier: str, iops_per_share: int, tp_per_share_mibps: int) -> int:
    """Exact inverse of Microsoft Learn 5x recommendation guardrail (rec >= ceil(target/5))."""
    iops_int = max(0, int(iops_per_share))
    tp_int = max(0, int(tp_per_share_mibps))
    need_rec_iops = (iops_int + 4) // 5 if iops_int > 0 else 0
    need_rec_tp = (tp_int + 4) // 5 if tp_int > 0 else 0
    if tier == "ssd":
        # Rec SSD: IOPS = 3000 + G, TP = 100 + ceil(G/10)
        g_iops = max(0, need_rec_iops - 3000)
        k_tp = max(0, need_rec_tp - 100)
        g_tp = (k_tp - 1) * 10 + 1 if k_tp >= 1 else 0
    elif tier == "hdd":
        # Rec HDD: IOPS = 1000 + ceil(G/5) (distinct from 500 IOPS provisionable min floor), TP = 60 + ceil(G/50)
        k_iops = max(0, need_rec_iops - 1000)
        g_iops = (k_iops - 1) * 5 + 1 if k_iops >= 1 else 0
        k_tp = max(0, need_rec_tp - 60)
        g_tp = (k_tp - 1) * 50 + 1 if k_tp >= 1 else 0
    else:
        raise ValueError(f"unknown tier: {tier}")
    return max(FILES_V2_MIN_GIB, g_iops, g_tp)


def rec_v2_iops(tier: str, gib: int) -> int:
    if tier == "ssd":
        return 3000 + gib
    return 1000 + math.ceil(gib / 5)


def rec_v2_tp(tier: str, gib: int) -> int:
    if tier == "ssd":
        return 100 + math.ceil(gib / 10)
    return 60 + math.ceil(gib / 50)


def simulate_autoscale(
    user_count: int,
    max_sessions: int,
    total_hosts: int,
    business_days: int = 22,
    hourly_curve: tuple[float, ...] = DEFAULT_HOURLY_CONCURRENCY_24,
    min_active_hosts: int = 1,
    min_active_hosts_offhours: int | None = None,
    drain_buffer_hosts: int = 0,
    patching_host_hours: float = 0.0,
    ramp_up_lead_hour: bool = False,
    is_personal: bool = False,
    start_vm_on_connect: bool = False,
) -> dict[str, float]:
    """Mirrors scripts/sizing_cost_engine/autoscale.py defaults (min_active_hosts=1, ramp_up_lead_hour=False).

    patching_host_hours represents host-hours assumed disjoint from scheduled hours (capped at 730*H).
    ramp_up_lead_hour scans range(1, 24) without wrapping midnight (matching autoscale.py).
    """
    if user_count < 0 or max_sessions < 1 or total_hosts < 0:
        raise ValueError("invalid autoscale dimensions")
    if not (0 <= business_days * 24 <= HOURS_PER_MONTH):
        raise ValueError("business_days * 24 must lie in [0, 730]")
    if len(hourly_curve) != 24:
        raise ValueError("hourly_curve must have length 24")
    total_host_hours = float(total_hosts * HOURS_PER_MONTH)
    if is_personal and not start_vm_on_connect:
        return {
            "active_host_hours": total_host_hours,
            "deallocated_host_hours": 0.0,
            "duty_cycle_pct": 100.0 if total_host_hours > 0 else 0.0,
            "active_hours_per_user": float(HOURS_PER_MONTH) if user_count > 0 else 0.0,
        }
    eff_curve = list(hourly_curve)
    if ramp_up_lead_hour:
        for h in range(1, 24):
            if hourly_curve[h] > 0.0 and hourly_curve[h - 1] == 0.0:
                eff_curve[h - 1] = max(eff_curve[h - 1], hourly_curve[h])
    eff_min = max(0, min(min_active_hosts, total_hosts))
    eff_min_off = eff_min if min_active_hosts_offhours is None else max(0, min(min_active_hosts_offhours, total_hosts))
    biz_host_hrs = 0.0
    biz_user_hrs = 0.0
    for h in range(24):
        active_u = math.ceil(user_count * eff_curve[h])
        raw_h = active_u if is_personal else (math.ceil(active_u / max_sessions) if active_u > 0 else 0)
        drain_h = drain_buffer_hosts if active_u > 0 else 0
        hosts_h = max(eff_min, min(total_hosts, raw_h + drain_h))
        biz_host_hrs += hosts_h
        biz_user_hrs += active_u
    off_hours = HOURS_PER_MONTH - business_days * 24
    raw_active = biz_host_hrs * business_days + off_hours * eff_min_off + patching_host_hours
    active = min(total_host_hours, raw_active)
    dealloc = max(0.0, total_host_hours - active)
    return {
        "active_host_hours": active,
        "deallocated_host_hours": dealloc,
        "duty_cycle_pct": (active / total_host_hours) * 100.0 if total_host_hours > 0 else 0.0,
        "active_hours_per_user": (biz_user_hrs * business_days) / user_count if user_count > 0 else 0.0,
    }


def apply_k_anonymity(cohorts: list[dict], k: int = 10) -> tuple[list[dict], bool]:
    """Mirrors canonical.py complementary suppression (assumes no external parent total published)."""
    any_suppressed = False
    visible: list[dict] = []
    for c in cohorts:
        uc = c.get("userCount")
        if isinstance(uc, bool) or not isinstance(uc, int) or uc < k:
            any_suppressed = True
        else:
            visible.append(c)
    if any_suppressed and len(visible) == 1:
        visible = []
    return visible, any_suppressed


def suite_1_ux_sizing_and_gate() -> None:
    checked = 0
    headroom_checked = 0
    for vcpu in (2, 4, 8, 16, 32):
        mem = vcpu * 4.0
        assert mem > DEFAULT_OS_OVERHEAD_GIB
        for cpu_p95 in (0.15, 0.25, 0.4, 0.5, 0.75):
            for mem_p99 in (1.0, 1.5, 2.0, 3.0, 4.0):
                rho, bound_by = size_multisession_sessions(vcpu, mem, cpu_p95, mem_p99)
                checked += 1
                if rho >= 1:
                    headroom_checked += 1
                    cpu_util = (rho * cpu_p95) / vcpu
                    ram_util = (rho * mem_p99) / (mem - DEFAULT_OS_OVERHEAD_GIB)
                    assert cpu_util <= DEFAULT_U_TARGET + 1e-12
                    assert ram_util <= DEFAULT_U_TARGET + 1e-12
                    blocked, reasons = eval_ux_gate(
                        projected_sessions=rho,
                        host_vcpu=vcpu,
                        host_mem_gib=mem,
                        cpu_p95=cpu_p95,
                        mem_p99=mem_p99,
                        obs_cpu_p95_pct=cpu_util * 100.0,
                        obs_ram_p99_pct=ram_util * 100.0,
                        measurement_gate_passed=True,
                    )
                    assert not blocked, (reasons, vcpu, mem, cpu_p95, mem_p99)
                rho_bigger, _ = size_multisession_sessions(vcpu * 2, mem * 2, cpu_p95, mem_p99)
                assert rho_bigger >= rho
                rho_heavier, _ = size_multisession_sessions(vcpu, mem, cpu_p95 * 1.25, mem_p99 * 1.25)
                assert rho_heavier <= rho
                assert bound_by in ("cpu", "memory")

    rho_gpu, bound_gpu = size_multisession_sessions(
        vcpu=36, memory_gib=440.0, cpu_p95=0.25, mem_p99=2.0,
        gpu_count=1, gpu_vram_gib=24.0, vram_per_user=0.5, grid_max_users=25,
    )
    assert (rho_gpu, bound_gpu) == (25, "grid-entitlement")

    # Note: storage-storm-clip threshold is 80% (distinct from 85% CPU/RAM UX gate thresholds)
    triggers = [
        ("logon-hot", {"logon_p95_s": 45.1}),
        ("input-delay-hot", {"input_delay_p95_ms": 100.1}),
        ("memory-tight", {"obs_ram_p99_pct": 85.1}),
        ("cpu-tight", {"obs_cpu_p95_pct": 85.1}),
        ("storage-storm-clip", {"peak_storm_iops": 2401.0, "max_storage_iops": 3000.0}),
        ("insufficient-telemetry", {"measurement_gate_passed": False}),
    ]
    for expected_reason, kw in triggers:
        blocked, reasons = eval_ux_gate(**kw)
        assert blocked and expected_reason in reasons, (expected_reason, reasons)

    assert prod_host_count(0, 16) == (0, 0, 0)
    assert prod_host_count(1, 16) == (1, 1, 2)
    assert prod_host_count(100, 16) == (7, 1, 8)
    assert prod_host_count(176, 16) == (11, 2, 13)
    print(f"PASS suite_1_ux_sizing_and_gate (grid={checked}, headroom={headroom_checked}, 6 triggers, GPU cap, storm buffer)")


def suite_2_commitment_breakeven_and_ahub(catalog: dict) -> None:
    region = catalog["regions"]["commercial:centralus"]
    skus = ("Standard_D2as_v6", "Standard_D4as_v6", "Standard_D8as_v6", "Standard_D8as_v5", "Standard_D8ads_v6")
    print("  Sweep 1 (commercial:centralus, 730 h/mo, I=0 AHUB compute dollars):")
    for sku in skus:
        m = region["vms"][sku]
        ahb = Fraction(str(meter_val(m["ahbHourly"])))
        win = Fraction(str(meter_val(m["windowsPaygHourly"])))
        assert ahb > 0 and win >= ahb
        delta_w = win - ahb
        sp1 = Fraction(str(meter_val(m["sp1yHourly"])))
        sp3 = Fraction(str(meter_val(m["sp3yHourly"])))
        ri1_t = meter_val(m["ri1yTotal"])
        ri3_t = meter_val(m["ri3yTotal"])
        ri1 = Fraction(str(ri1_t)) / HOURS_PER_YEAR_RI if ri1_t is not None else None
        ri3 = Fraction(str(ri3_t)) / HOURS_PER_3YEAR_RI if ri3_t is not None else None

        be_hours: dict[str, Fraction] = {}
        for label, c_comm in (("sp1y", sp1), ("sp3y", sp3), ("ri1y", ri1), ("ri3y", ri3)):
            if c_comm is None:
                continue
            assert 0 < c_comm < ahb
            eta_star = c_comm / ahb
            h_star = HOURS_PER_MONTH * eta_star
            assert 0 < h_star < HOURS_PER_MONTH
            be_hours[label] = h_star
            for H in (1, 2, 7):
                A_star = H * h_star
                for ahub_on in (True, False):
                    payg_at = A_star * (ahb if ahub_on else win)
                    comm_at = H * HOURS_PER_MONTH * c_comm + (0 if ahub_on else A_star * delta_w)
                    assert payg_at == comm_at
                A_low = max(Fraction(0), A_star - Fraction(1, 10))
                A_high = min(Fraction(H * HOURS_PER_MONTH), A_star + Fraction(1, 10))
                assert A_low < A_star < A_high
                for ahub_on in (True, False):
                    payg_lo = A_low * (ahb if ahub_on else win)
                    comm_lo = H * HOURS_PER_MONTH * c_comm + (0 if ahub_on else A_low * delta_w)
                    assert payg_lo < comm_lo
                    payg_hi = A_high * (ahb if ahub_on else win)
                    comm_hi = H * HOURS_PER_MONTH * c_comm + (0 if ahub_on else A_high * delta_w)
                    assert payg_hi > comm_hi
        assert 0 < be_hours["sp3y"] < be_hours["sp1y"] < HOURS_PER_MONTH
        if "ri1y" in be_hours and "ri3y" in be_hours:
            assert 0 < be_hours["ri3y"] < be_hours["sp3y"] < be_hours["ri1y"] < be_hours["sp1y"] < HOURS_PER_MONTH
        row = {
            k: f"${frac_to_dec(HOURS_PER_MONTH * c, 2)}/mo ({frac_to_dec(v, 2)}h / {frac_to_dec(v / HOURS_PER_MONTH * 100, 1)}%)"
            for k, c, v in (
                ("sp1y", sp1, be_hours.get("sp1y")),
                ("sp3y", sp3, be_hours.get("sp3y")),
                ("ri1y", ri1, be_hours.get("ri1y")),
                ("ri3y", ri3, be_hours.get("ri3y")),
            )
            if c is not None and v is not None
        }
        print(f"    {sku}: {row}")

    # Verify H4 witness: tco.py compares unrounded duty_cycle_pct to 2-dp-rounded breakEvenUtilizationPct
    d8 = region["vms"]["Standard_D8as_v6"]
    d8_ahb = Fraction(str(meter_val(d8["ahbHourly"])))
    d8_ri3 = Fraction(str(meter_val(d8["ri3yTotal"]))) / HOURS_PER_3YEAR_RI
    eta_d8_ri3_pct = float(d8_ri3 / d8_ahb * 100)
    eta_d8_ri3_r2 = float(round_half_up(eta_d8_ri3_pct, 2))  # 33.66% vs exact 33.661878%
    duty_fn = 33.660939  # strictly < exact, strictly >= rounded 33.66%
    assert duty_fn < eta_d8_ri3_pct and not (duty_fn < eta_d8_ri3_r2)

    d2 = region["vms"]["Standard_D2as_v6"]
    d2_ahb = Fraction(str(meter_val(d2["ahbHourly"])))
    d2_ri1 = Fraction(str(meter_val(d2["ri1yTotal"]))) / HOURS_PER_YEAR_RI
    eta_d2_ri1_pct = float(d2_ri1 / d2_ahb * 100)
    eta_d2_ri1_r2 = float(round_half_up(eta_d2_ri1_pct, 2))  # 51.98% vs exact 51.979430%
    duty_fp = 51.979715  # strictly > exact, strictly < rounded 51.98%
    assert duty_fp > eta_d2_ri1_pct and (duty_fp < eta_d2_ri1_r2)

    # Proposition 2: Partial min-active floor dominance (A <= W = 730*H)
    win = Fraction(str(meter_val(d8["windowsPaygHourly"])))
    delta_w = win - d8_ahb
    eta_star = d8_ri3 / d8_ahb
    for H in (4, 8):
        for H_min in (1, 2):
            F = Fraction(H_min * HOURS_PER_MONTH)
            max_A = Fraction(H * HOURS_PER_MONTH)
            for A_int in (0, 200, 400, 730, 1000, 1460, 2000, int(max_A)):
                if A_int > max_A:
                    continue
                A = Fraction(A_int)
                A_floor = min(A, F)
                A_burst = max(Fraction(0), A - F)
                for ahub_on in (True, False):
                    w_payg = d8_ahb if ahub_on else win
                    dw = Fraction(0) if ahub_on else delta_w
                    c_payg = A * w_payg
                    c_full = max_A * d8_ri3 + A * dw
                    c_part = F * d8_ri3 + A_floor * dw + A_burst * w_payg
                    assert (c_part < c_payg) == (A_floor > F * eta_star)
                    assert (c_part < c_full) == (A_burst < (max_A - F) * eta_star)
    print("PASS suite_2_commitment_breakeven_and_ahub (5 SKUs, exact Fraction AHUB invariance, H4 witness, Prop 2)")


def suite_3_autoscale_bounds() -> None:
    assert abs(sum(DEFAULT_HOURLY_CONCURRENCY_24) - 7.55) < 1e-12
    # Actual autoscale.py defaults: min_active_hosts=1, ramp_up_lead_hour=False -> 1654.0h (22.66%)
    sim_default = simulate_autoscale(user_count=100, max_sessions=16, total_hosts=10, business_days=22)
    assert abs(sim_default["active_host_hours"] - 1654.0) < 1e-12
    assert abs(round(sim_default["duty_cycle_pct"], 2) - 22.66) < 1e-12
    # Zero floor + ramp-up lead hour: 1210.0h (16.6%), already including +22.0h vs ramp_up=False
    sim_zero_ramp = simulate_autoscale(
        user_count=100, max_sessions=16, total_hosts=10, business_days=22,
        min_active_hosts=0, ramp_up_lead_hour=True,
    )
    sim_zero_noramp = simulate_autoscale(
        user_count=100, max_sessions=16, total_hosts=10, business_days=22,
        min_active_hosts=0, ramp_up_lead_hour=False,
    )
    assert abs(sim_zero_ramp["active_host_hours"] - 1210.0) < 1e-12
    assert abs((sim_zero_ramp["active_host_hours"] - sim_zero_noramp["active_host_hours"]) - 22.0) < 1e-12
    # Midnight non-wrap check: curve busy at hour 0 does NOT warm hour 23
    midnight_curve = (0.5,) + (0.0,) * 23
    m_on = simulate_autoscale(100, 16, 10, min_active_hosts=0, hourly_curve=midnight_curve, ramp_up_lead_hour=True)
    m_off = simulate_autoscale(100, 16, 10, min_active_hosts=0, hourly_curve=midnight_curve, ramp_up_lead_hour=False)
    assert m_on["active_host_hours"] == m_off["active_host_hours"]
    # Sandwich bounds (24x7 floor min_active_hosts, disjoint patching_host_hours capped at 730*H)
    for min_h in (0, 2, 5, 10):
        for drain in (0, 1):
            for patch in (0.0, 20.0):
                s = simulate_autoscale(
                    user_count=80, max_sessions=16, total_hosts=8,
                    business_days=22, min_active_hosts=min_h,
                    drain_buffer_hosts=drain, patching_host_hours=patch,
                )
                assert s["active_host_hours"] >= min(8, min_h) * HOURS_PER_MONTH - 1e-12
                assert s["active_host_hours"] <= 8 * HOURS_PER_MONTH + 1e-12
                assert abs(s["active_host_hours"] + s["deallocated_host_hours"] - 8 * HOURS_PER_MONTH) < 1e-12
    # Personal always-on degeneracy (for N >= 1) and N = 0 edge case
    pers = simulate_autoscale(user_count=25, max_sessions=1, total_hosts=25, is_personal=True, start_vm_on_connect=False)
    assert pers["duty_cycle_pct"] == 100.0 and pers["deallocated_host_hours"] == 0.0
    assert pers["active_hours_per_user"] == float(HOURS_PER_MONTH)
    pers0 = simulate_autoscale(user_count=0, max_sessions=1, total_hosts=0, is_personal=True, start_vm_on_connect=False)
    assert pers0["active_hours_per_user"] == 0.0
    print("PASS suite_3_autoscale_bounds (defaults=1654.0h/22.66%, zero+ramp=1210.0h/+22.0h, non-wrap OK)")


def suite_4_delivery_crossovers_and_for(catalog: dict) -> None:
    region = catalog["regions"]["commercial:centralus"]
    d2_ahb = Fraction(str(meter_val(region["vms"]["Standard_D2as_v6"]["ahbHourly"])))
    d2_win = Fraction(str(meter_val(region["vms"]["Standard_D2as_v6"]["windowsPaygHourly"])))
    d8_ahb = Fraction(str(meter_val(region["vms"]["Standard_D8as_v6"]["ahbHourly"])))
    d8_win = Fraction(str(meter_val(region["vms"]["Standard_D8as_v6"]["windowsPaygHourly"])))
    p10 = Fraction(str(meter_val(region["osDisksMonthly"]["P10_LRS"])))
    v1_rate = Fraction(str(meter_val(region["profileStorage"]["filesPremiumV1Lrs"]["gibMonthUsd"])))
    w365_e2 = Fraction(str(meter_val(region["windows365Monthly"]["enterprise"]["2vcpu_8gb_128gb"])))
    w365_fl2 = Fraction(str(meter_val(region["windows365Monthly"]["flexDedicated"]["2vcpu_8gb_128gb"])))
    assert w365_e2 == Fraction(41) and w365_fl2 == Fraction(62)

    net = region["networkAndStanding"]
    fw_std = Fraction(str(meter_val(net["firewallStandardHourly"]))) * HOURS_PER_MONTH
    bastion = Fraction(str(meter_val(net["bastionStandardHourly"]))) * HOURS_PER_MONTH
    pe = Fraction(str(meter_val(net["privateEndpointHourly"]))) * HOURS_PER_MONTH
    dns = Fraction(str(meter_val(net["privateDnsZoneMonthly"])))
    def_hr = Fraction(str(meter_val(net["defenderForServersP2MdatpHourly"])))
    la_sent_rate = Fraction(str(meter_val(net["logAnalyticsIngestionPerGb"]))) + Fraction(
        str(meter_val(net["sentinelIngestionPerGb"]))
    )
    for_fixed = fw_std + bastion + 5 * pe + 3 * dns
    assert for_fixed == Fraction("1162.20")
    assert def_hr * HOURS_PER_MONTH == Fraction("10.001")
    assert def_hr * 220 == Fraction("3.014")
    assert la_sent_rate == Fraction("7.98")

    # Assumes 1 GiB/host/mo LA+Sentinel ingestion (5 GB new-workspace free grant -> hinge at H=5)
    def standing_for(mode: str, hosts: int, hours: int = HOURS_PER_MONTH) -> Fraction:
        if mode == "none":
            return Fraction(0)
        if mode == "nz_clean":
            return Fraction("1.70")
        if mode == "ent_std_q4_e5":
            return for_fixed + hosts * (def_hr * hours) + max(Fraction(0), Fraction(hosts) - 5) * la_sent_rate
        raise ValueError(mode)

    def pooled_total(
        n: int, h: int, d: int = 4, mode: str = "ent_std_q4_e5",
        ahub: bool = True, def_active: bool = False, storm: bool = False,
    ) -> tuple[int, Fraction]:
        base_h = math.ceil(Fraction(n * 3, 4) / (8 * d))
        hosts = max(2, base_h + max(1, math.ceil(Fraction(base_h, 10)))) if storm else max(2, base_h)
        vm = d8_ahb if ahub else d8_win
        billed_gib = max(Fraction(FILES_V1_MIN_GIB), Fraction(n) * 30 * Fraction(5, 4))
        prof_mo = billed_gib * v1_rate
        for_mo = standing_for(mode, hosts, h if def_active else HOURS_PER_MONTH)
        return hosts, hosts * (vm * h + p10) + prof_mo + for_mo

    # Personal AVD vs W365 Ent 2v crossovers (AHUB, non-AHUB, AHUB+FSLogix)
    h_pers_ahub = (w365_e2 - p10) / d2_ahb
    h_pers_win = (w365_e2 - p10) / d2_win
    h_pers_fslogix = (w365_e2 - p10 - Fraction(75, 2) * v1_rate) / d2_ahb
    assert h_pers_ahub == Fraction(21290, 103)
    assert frac_to_dec(h_pers_win, 4) == Decimal("109.1795")
    assert frac_to_dec(h_pers_fslogix, 4) == Decimal("140.8010")

    # Small-pool FOR flip at N=25, h=220, d=4 (24x7 Defender vs active-hour Defender)
    h25, p25_none = pooled_total(25, 220, mode="none")
    _, p25_ent = pooled_total(25, 220, mode="ent_std_q4_e5")
    _, p25_ent_act = pooled_total(25, 220, mode="ent_std_q4_e5", def_active=True)
    _, p100_ent = pooled_total(100, 220, mode="ent_std_q4_e5")
    assert h25 == 2
    assert frac_to_dec(p25_none / 25, 2) == Decimal("15.58")
    assert frac_to_dec(p25_ent, 2) == Decimal("1571.71")
    assert frac_to_dec(p25_ent / 25, 2) == Decimal("62.87")
    assert frac_to_dec(p25_ent_act, 2) == Decimal("1557.74")
    assert frac_to_dec(p25_ent_act / 25, 2) == Decimal("62.31")
    assert frac_to_dec(p100_ent / 100, 2) == Decimal("22.01")

    # Scan past first hit to catch sawtooth reversals (H3!)
    def scan_crossovers(h: int, ahub: bool, storm: bool, is_flex: bool) -> tuple[int | None, int | None]:
        hi = 500
        def beats(n: int) -> bool:
            _, tot = pooled_total(n, h, ahub=ahub, storm=storm)
            target = math.ceil(n / 3) * w365_fl2 if is_flex else w365_e2 * n
            return tot <= target
        first = next((n for n in range(1, hi) if beats(n)), None)
        perm = next((n for n in range(1, hi) if all(beats(k) for k in range(n, hi))), None)
        return first, perm

    assert scan_crossovers(220, True, False, False) == (41, 41)
    assert scan_crossovers(730, True, False, False) == (54, 54)
    assert scan_crossovers(220, True, False, True) == (109, 109)
    assert scan_crossovers(730, True, False, True) == (202, 226)
    # Explicitly verify H3 reversal band N=214..225
    assert all(pooled_total(n, 730)[1] > math.ceil(n / 3) * w365_fl2 for n in range(214, 226))
    assert pooled_total(226, 730)[1] <= math.ceil(226 / 3) * w365_fl2
    # Non-AHUB & 10% storm buffer shifts (H2)
    assert scan_crossovers(220, False, False, False) == (46, 46)
    assert scan_crossovers(730, False, False, False) == (69, 87)
    assert scan_crossovers(730, False, False, True) == (None, None)
    assert scan_crossovers(730, True, True, False) == (63, 63)

    # Asymptotic floors (N = 10^7 for tight convergence check < $0.001)
    for (mode, h, ahub, def_act, expected) in (
        ("none", 220, True, False, Decimal("9.3635")),
        ("none", 730, True, False, Decimal("14.2643")),
        ("ent_std_q4_e5", 220, True, False, Decimal("9.7849")),
        ("ent_std_q4_e5", 220, True, True, Decimal("9.6212")),
        ("ent_std_q4_e5", 730, True, False, Decimal("14.6857")),
        ("ent_std_q4_e5", 730, False, False, Decimal("20.9820")),
    ):
        vm = d8_ahb if ahub else d8_win
        dp2 = Fraction(0) if mode == "none" else def_hr * (h if def_act else HOURS_PER_MONTH)
        ls = Fraction(0) if mode == "none" else la_sent_rate
        floor_val = Fraction(3, 128) * (vm * h + p10 + dp2 + ls) + Fraction(75, 2) * v1_rate
        _, big_tot = pooled_total(10**7, h, mode=mode, ahub=ahub, def_active=def_act)
        assert abs(big_tot / (10**7) - floor_val) < Fraction(1, 1000)
        assert frac_to_dec(floor_val, 4) == expected

    print("PASS suite_4_delivery_crossovers_and_for (H1/H2/H3 verified, Flex 730h first=202 / rev 214..225 / perm=226)")


def suite_5_ephemeral_and_provisioned_v2(catalog: dict) -> None:
    region = catalog["regions"]["commercial:centralus"]
    d8v5 = Fraction(str(meter_val(region["vms"]["Standard_D8as_v5"]["ahbHourly"])))
    d8v6 = Fraction(str(meter_val(region["vms"]["Standard_D8as_v6"]["ahbHourly"])))
    d8adv6 = Fraction(str(meter_val(region["vms"]["Standard_D8ads_v6"]["ahbHourly"])))
    p10 = Fraction(str(meter_val(region["osDisksMonthly"]["P10_LRS"])))

    h_eph_v6 = p10 / (d8adv6 - d8v6)
    h_eph_v5 = p10 / (d8adv6 - d8v5)
    assert h_eph_v6 == Fraction(9855, 53)
    assert h_eph_v5 == Fraction(19710, 127)
    assert frac_to_dec(h_eph_v6, 4) == Decimal("185.9434")
    assert frac_to_dec(h_eph_v5, 4) == Decimal("155.1969")
    assert d8v5 * 176 + p10 < d8adv6 * 176 < d8v6 * 176 + p10
    assert frac_to_dec(d8v5 * 176 + p10, 2) == Decimal("88.17")
    assert frac_to_dec(d8adv6 * 176, 2) == Decimal("90.82")
    assert frac_to_dec(d8v6 * 176 + p10, 2) == Decimal("91.87")

    # Boundary sample (160 pairs) confirming monotonicity + minimality against 5x rule
    checked_pairs = 0
    for tier in ("ssd", "hdd"):
        for iops in (0, 500, 3000, 5000, 6144, 12288, 15000, 15001, 20000, 35000):
            for tp in (0, 60, 100, 300, 301, 500, 501, 1024):
                g_min = files_v2_guardrail_min_gib(tier, iops, tp)
                assert g_min >= FILES_V2_MIN_GIB
                assert 5 * rec_v2_iops(tier, g_min) >= iops
                assert 5 * rec_v2_tp(tier, g_min) >= tp
                if g_min > FILES_V2_MIN_GIB:
                    assert (5 * rec_v2_iops(tier, g_min - 1) < iops) or (5 * rec_v2_tp(tier, g_min - 1) < tp)
                checked_pairs += 1
    assert checked_pairs == 160

    st = region["profileStorage"]
    v1_rate = Fraction(str(meter_val(st["filesPremiumV1Lrs"]["gibMonthUsd"])))
    ssd = st["filesProvisionedV2SsdLrs"]
    hdd = st["filesProvisionedV2HddLrs"]
    ssd_g = Fraction(str(meter_val(ssd["gibHourUsd"]))) * HOURS_PER_MONTH
    ssd_i = Fraction(str(meter_val(ssd["iopsHourUsd"]))) * HOURS_PER_MONTH
    ssd_t = Fraction(str(meter_val(ssd["throughputMibpsHourUsd"]))) * HOURS_PER_MONTH
    hdd_g = Fraction(str(meter_val(hdd["gibHourUsd"]))) * HOURS_PER_MONTH
    hdd_i = Fraction(str(meter_val(hdd["iopsHourUsd"]))) * HOURS_PER_MONTH
    hdd_t = Fraction(str(meter_val(hdd["throughputMibpsHourUsd"]))) * HOURS_PER_MONTH

    # T7 Sweep 3b ray uses ceiled integer throughput T = ceil(G / 10)
    def costs_ceiled(gib: int) -> tuple[Fraction, Fraction, Fraction, int, int]:
        req_i = 3 * gib
        req_t = math.ceil(Fraction(gib, 10))
        v1 = max(FILES_V1_MIN_GIB, gib) * v1_rate
        p_i_ssd = max(FILES_V2_SSD_MIN_IOPS, req_i)
        p_t_ssd = max(FILES_V2_SSD_MIN_TP, req_t)
        g_ssd = max(gib, files_v2_guardrail_min_gib("ssd", p_i_ssd, p_t_ssd))
        c_ssd = g_ssd * ssd_g + max(0, p_i_ssd - 3000) * ssd_i + max(0, p_t_ssd - 100) * ssd_t
        p_i_hdd = max(FILES_V2_HDD_MIN_IOPS, req_i)
        p_t_hdd = max(FILES_V2_HDD_MIN_TP, req_t)
        g_hdd = max(gib, files_v2_guardrail_min_gib("hdd", p_i_hdd, p_t_hdd))
        c_hdd = g_hdd * hdd_g + p_i_hdd * hdd_i + p_t_hdd * hdd_t
        return v1, c_ssd, c_hdd, g_ssd, g_hdd

    # 10-GiB average slope post-kink (vs single-GiB step without/with ceil jump)
    ssd_avg_slope_post = ssd_g + 3 * ssd_i + Fraction(1, 10) * ssd_t
    assert frac_to_dec(ssd_g, 6) == Decimal("0.123370")
    assert frac_to_dec(ssd_avg_slope_post, 6) == Decimal("0.228928")
    assert costs_ceiled(1010)[1] - costs_ceiled(1000)[1] == 10 * ssd_avg_slope_post

    # Exact HDD 5x IOPS guardrail activation kink on I = 3G, T = ceil(G/10): G=2502 (7506 > 7505)
    kink = next((g for g in range(100, 5000) if files_v2_guardrail_min_gib("hdd", 3 * g, math.ceil(Fraction(g, 10))) > g), None)
    assert kink == 2502
    assert files_v2_guardrail_min_gib("hdd", 3 * 2501, math.ceil(Fraction(2501, 10))) <= 2501

    g_hdd_beats_ssd = next((g for g in range(101, 4097) if costs_ceiled(g)[2] < costs_ceiled(g)[1]), None)
    g_v1_beats_ssd = next((g for g in range(101, 4097) if costs_ceiled(g)[0] < costs_ceiled(g)[1]), None)
    assert g_hdd_beats_ssd == 1653 and costs_ceiled(1652)[2] >= costs_ceiled(1652)[1]
    assert g_v1_beats_ssd == 2202 and costs_ceiled(2201)[0] >= costs_ceiled(2201)[1]

    # Verify exact Sweep 3b ceiled anchors AND sizing.py un-ceiled 409.6 MiB/s note ($704.00 vs $704.03)
    assert tuple(frac_to_dec(x, 2) for x in costs_ceiled(100)[:3]) == (Decimal("18.10"), Decimal("12.34"), Decimal("30.12"))
    assert tuple(frac_to_dec(x, 2) for x in costs_ceiled(4096)[:3]) == (Decimal("741.38"), Decimal("832.15"), Decimal("704.03"))
    assert costs_ceiled(4096)[4] == 7286
    hdd_un_ceiled_4096 = 7286 * hdd_g + 12288 * hdd_i + Fraction("409.6") * hdd_t
    assert frac_to_dec(hdd_un_ceiled_4096, 2) == Decimal("704.00")
    hdd_2x2048 = 2 * costs_ceiled(2048)[2]
    assert frac_to_dec(hdd_2x2048, 2) == Decimal("676.09")

    print(
        f"PASS suite_5_ephemeral_and_provisioned_v2 (pairs={checked_pairs}, "
        f"kink={kink}, G_hdd<ssd={g_hdd_beats_ssd}, G_v1<ssd={g_v1_beats_ssd}, "
        "4096_hdd_ceiled=$704.03/unceiled=$704.00, 2x2048=$676.09)"
    )


def suite_6_pareto_rounding_and_privacy() -> None:
    def dominates(a: tuple[float, int, int, int], b: tuple[float, int, int, int]) -> bool:
        va = (a[0], a[1], -a[2], -a[3])
        vb = (b[0], b[1], -b[2], -b[3])
        return all(x <= y for x, y in zip(va, vb, strict=True)) and any(x < y for x, y in zip(va, vb, strict=True))

    pts = [
        (tco, ops, ux, sov)
        for tco in (100.0, 120.0)
        for ops in OPS_OVERHEAD_RANK.values()
        for ux in (0, 1, 2)
        for sov in (1, 2)
    ]
    for a in pts:
        assert not dominates(a, a)
    for i, a in enumerate(pts):
        for b in pts[i + 1:]:
            assert not (dominates(a, b) and dominates(b, a))
    # Explicit transitivity check over sampled triples
    triples = 0
    sub_pts = pts[:24]
    for a in sub_pts:
        for b in sub_pts:
            if dominates(a, b):
                for c in sub_pts:
                    if dominates(b, c):
                        assert dominates(a, c)
                        triples += 1
    assert triples > 0

    frontier = [p for p in pts if not any(dominates(q, p) for q in pts)]
    assert len(frontier) >= 1

    # Verify synthetic _tie_key fragility (valid negative image coordinates: -uxIso, -sov)
    # Hypothetical target "avd-a-pooled" sorts before "avd-personal" despite lower isolation bonus!
    def _tie_key(c: dict) -> tuple:
        return (c["tco"], c["ops"], -c["standing"], c["target"], c["sku"])

    c_dom = {"target": "avd-a-pooled", "sku": "D8as_v6", "tco": 100.0, "ops": 1, "standing": 0, "ux": 0, "sov": 1}
    c_better = {"target": "avd-personal", "sku": "D8as_v6", "tco": 100.0, "ops": 1, "standing": 0, "ux": 1, "sov": 1}
    ranked_synth = sorted([c_better, c_dom], key=_tie_key)
    synth_dominated_wins = dominates(
        (c_better["tco"], c_better["ops"], c_better["ux"], c_better["sov"]),
        (ranked_synth[0]["tco"], ranked_synth[0]["ops"], ranked_synth[0]["ux"], ranked_synth[0]["sov"]),
    )
    assert ranked_synth[0]["target"] == "avd-a-pooled" and synth_dominated_wins is True

    # In placement.py's actual target set, "avd-personal" < "avd-pooled" < "avd-remoteapp",
    # so the +1 isolation bonus ALWAYS sorts first on any (tco, ops, standing) tie!
    actual_avd = [
        {"target": "avd-remoteapp", "sku": "D8as_v6", "tco": 100.0, "ops": 1, "standing": 0, "ux": 0, "sov": 1},
        {"target": "avd-pooled", "sku": "D8as_v6", "tco": 100.0, "ops": 1, "standing": 0, "ux": 0, "sov": 1},
        {"target": "avd-personal", "sku": "D8as_v6", "tco": 100.0, "ops": 1, "standing": 0, "ux": 1, "sov": 1},
    ]
    ranked_actual = sorted(actual_avd, key=_tie_key)
    assert ranked_actual[0]["target"] == "avd-personal"

    # Simplicity callout: primary_tco == 0.0 edge case + 15% threshold
    def emit_simplicity(primary_tco: float, p_ops: int, cand_tco: float, c_ops: int, thresh: float = 0.15) -> bool:
        if c_ops >= p_ops:
            return False
        if primary_tco == 0.0:
            return True
        return (cand_tco - primary_tco) / primary_tco <= thresh

    assert emit_simplicity(0.0, 1, 10.0, 0) is True
    assert emit_simplicity(100.0, 1, 115.0, 0) is True
    assert emit_simplicity(100.0, 1, 115.01, 0) is False

    # Exact Decimal ROUND_HALF_UP vs ROUND_HALF_EVEN vs IEEE-754 binary64 off-midpoint artifacts
    assert round_half_up("0.005", 2) == Decimal("0.01")
    assert Decimal("0.005").quantize(Decimal("0.01"), ROUND_HALF_EVEN) == Decimal("0.00")
    assert round_half_up("295.65", 1) == Decimal("295.7")
    assert Decimal("295.65").quantize(Decimal("0.1"), ROUND_HALF_EVEN) == Decimal("295.6")
    # IEEE-754 float ratios sit on opposite sides of 295.65 (NOT exact ties!)
    f_v6 = (0.16605 * 730.0) / 0.41
    f_v5 = (0.157545 * 730.0) / 0.389
    assert f_v6 > 295.65 and f_v5 <= 295.65
    assert round(f_v6, 1) == 295.7 and round(f_v5, 1) == 295.6

    # k=10 complementary suppression (valid integer counts, no external parent total published)
    vis1, sup1 = apply_k_anonymity([{"id": "a", "userCount": 5}, {"id": "b", "userCount": 25}])
    assert sup1 is True and vis1 == []
    vis2, sup2 = apply_k_anonymity([{"id": "a", "userCount": 5}, {"id": "b", "userCount": 25}, {"id": "c", "userCount": 30}])
    assert sup2 is True and len(vis2) == 2
    vis3, sup3 = apply_k_anonymity([{"id": "a", "userCount": 10}, {"id": "b", "userCount": 20}])
    assert sup3 is False and len(vis3) == 2

    print(
        f"PASS suite_6_pareto_rounding_and_privacy (pts={len(pts)}, triples={triples}, "
        f"synth_dom_wins={synth_dominated_wins}, actual_primary={ranked_actual[0]['target']})"
    )


def suite_7_catalog_lock_integrity(raw: bytes, digest: str, byte_len: int) -> None:
    recomputed = hashlib.sha256(raw).hexdigest()
    assert len(raw) == byte_len and hmac.compare_digest(recomputed, digest)
    print(f"PASS suite_7_catalog_lock_integrity (bytes={byte_len}, sha256={digest[:16]}...)")


def main() -> int:
    catalog, raw, digest, byte_len = load_verified_catalog()
    suite_1_ux_sizing_and_gate()
    suite_2_commitment_breakeven_and_ahub(catalog)
    suite_3_autoscale_bounds()
    suite_4_delivery_crossovers_and_for(catalog)
    suite_5_ephemeral_and_provisioned_v2(catalog)
    suite_6_pareto_rounding_and_privacy()
    suite_7_catalog_lock_integrity(raw, digest, byte_len)
    print("ALL 7 SUITES PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
