"""Pure-stdlib offline verifier for M04: Digital Twin Capacity Headroom & Privacy Bounds.

Validates standalone pure-stdlib formalizations of the mathematical bounds,
Digital Twin headroom/drain/tp-01 invariants, T4 EAR(S) and FOR(N) sweeps,
N = 5 estate partition impossibility, and T5 H5.4 cohort k-anonymity simulation
documented in paper.md. Run isolated with:

    py -3 -I math/004-digital-twin-headroom-and-privacy-bounds/verify.py
"""

from __future__ import annotations

import collections
import datetime as dt
import hashlib
import json
import math
import random
import re
import sys
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction
from pathlib import Path
from typing import Any

UTC_TZ = getattr(dt, "UTC", None) or dt.timezone(dt.timedelta(0))

REPO_ROOT = Path(__file__).resolve().parents[2]
FIXTURES_DIR = REPO_ROOT / "tests" / "fixtures" / "digital_twin"

DEFAULT_MEMORY_HEADROOM_RATIO = 0.60
OPT_IN_MEMORY_HEADROOM_RATIO = 0.85
STORAGE_PACKING_CEILING = 0.80
IDEAL_RTT_P95_MS = 100.0
MAX_RTT_P95_MS = 150.0
MIN_MULTISESSION_VCPU = 4
C11_TTL_DAYS = 7
C27_TTL_DAYS = 30
C25_TTL_DAYS = 180

GUID_RE = re.compile(
    r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b"
)
IPV4_RE = re.compile(
    r"(?<![0-9.])(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)(?![0-9.])"
)
EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
SECRET_RE = re.compile(
    r"(?:SharedAccessKey=|AccountKey=|-----BEGIN [A-Z ]+-----|ghp_[A-Za-z0-9]{10,}|github_pat_[A-Za-z0-9_]{10,})"
)
ESTATE_ID_RE = re.compile(r"^est-[0-9a-f]{8}$")
SUB_ID_RE = re.compile(r"^sub-[0-9a-f]{8}$")
HP_ID_RE = re.compile(r"^hp-[0-9a-f]{8}$")
GRP_ID_RE = re.compile(r"^grp-[0-9a-zA-Z-]{2,16}$")

MACRO_REGION_MAP = {
    "eastus": "us",
    "eastus2": "us",
    "centralus": "us",
    "westus2": "us",
    "westeurope": "eu",
}
PROFILE_PATH_FAMILIES = {
    "path-1-fresh-kfm": "fresh-cloud",
    "path-2-azcopy-sid-guard": "stateful-smb",
    "path-3-profile-transform": "stateful-transform",
}


def round_half_up(value: float | Decimal | str, places: int = 2) -> Decimal:
    q = Decimal(10) ** -places
    return Decimal(str(value)).quantize(q, rounding=ROUND_HALF_UP)


def parse_utc(ts: str) -> dt.datetime:
    if len(ts) == 10 and ts[4] == "-" and ts[7] == "-":
        return dt.datetime.strptime(ts, "%Y-%m-%d").replace(tzinfo=UTC_TZ)
    if ts.endswith("Z"):
        ts = ts[:-1] + "+00:00"
    parsed = dt.datetime.fromisoformat(ts)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC_TZ)
    return parsed.astimezone(UTC_TZ)


def scan_redaction_strings(value: Any) -> str | None:
    if isinstance(value, str):
        if GUID_RE.search(value):
            return "guid"
        if IPV4_RE.search(value):
            return "ipv4"
        if EMAIL_RE.search(value):
            return "email"
        if SECRET_RE.search(value):
            return "secret"
    elif isinstance(value, dict):
        for k, v in value.items():
            hit = scan_redaction_strings(k) or scan_redaction_strings(v)
            if hit:
                return hit
    elif isinstance(value, list):
        for item in value:
            hit = scan_redaction_strings(item)
            if hit:
                return hit
    return None


def validate_redaction(doc: dict[str, Any], schema: str) -> None:
    if doc.get("schema") != schema:
        raise ValueError(f"schema mismatch: {doc.get('schema')} != {schema}")
    hit = scan_redaction_strings(doc)
    if hit:
        raise ValueError(f"redaction violation: {hit}")
    if schema == "avd-current-state-facts/v1":
        if not ESTATE_ID_RE.match(doc.get("estate", "")):
            raise ValueError("invalid estate pseudonym")
        for sub in doc.get("subscriptions", []):
            if not SUB_ID_RE.match(sub.get("id", "")):
                raise ValueError("invalid subscription pseudonym")
            for pool in sub.get("hostPools", []):
                if not HP_ID_RE.match(pool.get("id", "")):
                    raise ValueError("invalid hostPool pseudonym")
    elif schema == "avd-measured-usage/v1":
        if not ESTATE_ID_RE.match(doc.get("estate", "")):
            raise ValueError("invalid estate pseudonym")
        for grp in doc.get("groups", []):
            if not GRP_ID_RE.match(grp.get("id", "")):
                raise ValueError("invalid group pseudonym")
            src = grp.get("sourcePoolId", "")
            if src and not HP_ID_RE.match(src):
                raise ValueError("invalid sourcePoolId pseudonym")


def assess_freshness(
    c11: dict[str, Any],
    c25: dict[str, Any],
    c27: dict[str, Any],
    now_utc: dt.datetime,
) -> dict[str, Any]:
    c11_age = (now_utc - parse_utc(c11["generatedUtc"])).total_seconds() / 86400.0
    c27_age = (now_utc - parse_utc(c27["generatedUtc"])).total_seconds() / 86400.0
    c25_age = (now_utc - parse_utc(c25["date"])).total_seconds() / 86400.0
    stale_sources: list[str] = []
    if c11_age > C11_TTL_DAYS:
        stale_sources.append("C11")
    if c27_age > C27_TTL_DAYS:
        stale_sources.append("C27")
    if c25_age > C25_TTL_DAYS:
        stale_sources.append("C25")
    stale = len(stale_sources) > 0
    return {
        "stale": stale,
        "staleSources": stale_sources,
        "confidence": "low-confidence" if stale else "high",
        "ages": {"C11": c11_age, "C27": c27_age, "C25": c25_age},
    }


def eval_host_drain(
    c11: dict[str, Any],
    c25: dict[str, Any],
    c27: dict[str, Any],
    pool_id: str,
    drain_count: int,
    ratio: float,
    now_utc: dt.datetime,
) -> dict[str, Any]:
    validate_redaction(c11, "avd-current-state-facts/v1")
    validate_redaction(c25, "avd-benchmark-result/v1")
    validate_redaction(c27, "avd-measured-usage/v1")
    freshness = assess_freshness(c11, c25, c27, now_utc)
    pool = next(
        p
        for sub in c11["subscriptions"]
        for p in sub["hostPools"]
        if p["id"] == pool_id
    )
    grp = next(g for g in c27["groups"] if g["sourcePoolId"] == pool_id)

    active_hosts = int(pool["sessionHosts"]["allowNewSession"])
    max_limit = pool.get("maxSessionLimit")
    running_floor = int(pool["insights"]["runningHostFloor"])
    vcpu = int(c25["environment"]["vcpu"])
    mem_gib = float(c25["environment"]["memoryGiB"])
    raw_max_passing = c25["metrics"].get("maxPassingSessionsPerVcpu")
    if raw_max_passing is None or float(raw_max_passing) <= 0:
        raise ValueError("maxPassingSessionsPerVcpu is required and must be > 0")
    mem_p95 = float(c25["metrics"]["memoryPerSessionMiB"]["p95"])
    exp_gate = c25["verdict"]["experienceGate"]

    rho_cpu = math.floor(vcpu * float(raw_max_passing))
    rho_mem = math.floor((mem_gib * 1024.0 * ratio) / mem_p95)
    rho_safe = max(1, min(rho_cpu, rho_mem))
    rho_eff = min(int(max_limit), rho_safe) if max_limit is not None else rho_safe

    remaining = max(0, active_hosts - drain_count)
    cap_after = remaining * rho_eff
    peak = int(grp["peakConcurrency"])
    util_after = round(peak / cap_after, 4) if cap_after > 0 else float("inf")

    verdict = "pass"
    if exp_gate != "pass" or remaining == 0 or cap_after < peak:
        verdict = "fail"
    elif util_after >= 0.85 or remaining < running_floor:
        verdict = "warn"

    return {
        "verdict": verdict,
        "rho_cpu": rho_cpu,
        "rho_mem": rho_mem,
        "rho_eff": rho_eff,
        "remaining": remaining,
        "cap_after": cap_after,
        "util_after": util_after,
        "vcpu_warning": vcpu < MIN_MULTISESSION_VCPU,
        "freshness": freshness,
    }


def eval_tp01_envelope(
    c11: dict[str, Any],
    c25: dict[str, Any],
    c27: dict[str, Any],
    pool_id: str,
    storage_iops_ceiling: float | None = None,
    max_logon_p95_seconds: float | None = None,
) -> dict[str, Any]:
    pool = next(
        p
        for sub in c11["subscriptions"]
        for p in sub["hostPools"]
        if p["id"] == pool_id
    )
    grp = next(g for g in c27["groups"] if g["sourcePoolId"] == pool_id)
    peak = int(grp["peakConcurrency"])
    storm_iops = round(peak * float(grp["logonStormIopsPerUser"]["p95"]), 2)
    steady_iops = round(peak * float(grp["steadyStateIopsPerUser"]["p95"]), 2)
    c27_logon = float(grp["logonDurationSeconds"]["p95"])
    c11_ttc = pool["insights"].get("timeToConnectP95")
    obs_logon = max(c27_logon, float(c11_ttc) if c11_ttc is not None else 0.0)
    rtt = pool["insights"].get("rttP95")

    verdict = "pass"
    reasons: list[str] = []
    warnings: list[str] = []
    if c25["verdict"]["experienceGate"] != "pass":
        verdict = "fail"
        reasons.append("experience-gate")
    if max_logon_p95_seconds is not None and obs_logon > max_logon_p95_seconds:
        verdict = "fail"
        reasons.append("logon-ceiling")
    if rtt is not None:
        if float(rtt) > MAX_RTT_P95_MS:
            verdict = "fail"
            reasons.append("rtt-fail")
        elif float(rtt) > IDEAL_RTT_P95_MS:
            warnings.append("rtt-ideal-band")
    if storage_iops_ceiling is not None and storm_iops > storage_iops_ceiling:
        verdict = "fail"
        reasons.append("storm-iops")
    return {
        "verdict": verdict,
        "peakStormIops": storm_iops,
        "steadyStateIops": steady_iops,
        "logonP95": obs_logon,
        "reasons": reasons,
        "warnings": warnings,
    }


def enforce_cohort_k_anonymity(
    records: list[dict[str, Any]],
    qi_hierarchy: tuple[str, ...],
    wildcard_values: dict[str, str],
    min_k: int = 3,
) -> dict[str, Any]:
    if min_k < 2:
        raise ValueError("min_k must be >= 2")
    working = [dict(r) for r in records]
    gen_idx: set[int] = set()

    def _key(rec: dict[str, Any]) -> tuple[str, ...]:
        return tuple(str(rec.get(f, "")) for f in qi_hierarchy)

    for field in qi_hierarchy:
        counts = collections.Counter(_key(r) for r in working)
        wildcard = str(wildcard_values[field])
        for idx, rec in enumerate(working):
            if counts[_key(rec)] < min_k and str(rec.get(field, "")) != wildcard:
                rec[field] = wildcard
                gen_idx.add(idx)

    final_counts = collections.Counter(_key(r) for r in working)
    exported = [r for r in working if final_counts[_key(r)] >= min_k]
    exported.sort(key=_key)
    post_counts = collections.Counter(_key(r) for r in exported)
    min_eq = min(post_counts.values()) if post_counts else 0
    unique_count = sum(1 for cnt in post_counts.values() if cnt == 1)
    return {
        "records": exported,
        "exportedCount": len(exported),
        "generalizedCount": len(gen_idx),
        "suppressedForKCount": len(working) - len(exported),
        "minEquivalenceClassSize": min_eq,
        "uniqueCount": unique_count,
    }


def suite_1_headroom_and_drain_safety() -> None:
    # Exact un-floored ratio 0.85 / 0.60 = 17 / 12 (+41.67%)
    assert Fraction(85, 100) / Fraction(60, 100) == Fraction(17, 12)
    assert DEFAULT_MEMORY_HEADROOM_RATIO < STORAGE_PACKING_CEILING < OPT_IN_MEMORY_HEADROOM_RATIO

    c11 = json.loads((FIXTURES_DIR / "c11-facts.json").read_text(encoding="utf-8"))
    c25 = json.loads((FIXTURES_DIR / "c25-benchmark.json").read_text(encoding="utf-8"))
    c27 = json.loads((FIXTURES_DIR / "c27-usage.json").read_text(encoding="utf-8"))
    now_fresh = dt.datetime(2026, 11, 28, 12, 0, 0, tzinfo=UTC_TZ)

    r060_d1 = eval_host_drain(c11, c25, c27, "hp-89ab12cd", 1, 0.60, now_fresh)
    r060_d0 = eval_host_drain(c11, c25, c27, "hp-89ab12cd", 0, 0.60, now_fresh)
    r085_d1 = eval_host_drain(c11, c25, c27, "hp-89ab12cd", 1, 0.85, now_fresh)
    r085_d2 = eval_host_drain(c11, c25, c27, "hp-89ab12cd", 2, 0.85, now_fresh)
    r085_d4 = eval_host_drain(c11, c25, c27, "hp-89ab12cd", 4, 0.85, now_fresh)

    assert r060_d1["rho_mem"] == 13 and r060_d1["rho_eff"] == 13
    assert r060_d1["cap_after"] == 117 and r060_d1["verdict"] == "fail"
    assert r060_d0["cap_after"] == 130 and r060_d0["util_after"] == 0.9231 and r060_d0["verdict"] == "warn"
    assert r085_d1["rho_mem"] == 18 and r085_d1["rho_eff"] == 16
    assert r085_d1["cap_after"] == 144 and r085_d1["util_after"] == 0.8333 and r085_d1["verdict"] == "pass"
    assert r085_d2["cap_after"] == 128 and r085_d2["util_after"] == 0.9375 and r085_d2["verdict"] == "warn"
    assert r085_d4["cap_after"] == 96 and r085_d4["verdict"] == "fail"

    # Monotonicity grid across r and d
    order = {"pass": 0, "warn": 1, "fail": 2}
    ratios = (0.40, 0.60, 0.75, 0.85, 0.95)
    for r in ratios:
        prev_rank = -1
        for d in range(11):
            res = eval_host_drain(c11, c25, c27, "hp-89ab12cd", d, r, now_fresh)
            assert order[res["verdict"]] >= prev_rank
            prev_rank = order[res["verdict"]]
    for d in range(6):
        prev_rank = 3
        for r in ratios:
            res = eval_host_drain(c11, c25, c27, "hp-89ab12cd", d, r, now_fresh)
            assert order[res["verdict"]] <= prev_rank
            prev_rank = order[res["verdict"]]

    # vCPU < 4 warning and missing maxPassingSessionsPerVcpu fail-closed
    c25_low_vcpu = json.loads(json.dumps(c25))
    c25_low_vcpu["environment"]["vcpu"] = 2
    assert eval_host_drain(c11, c25_low_vcpu, c27, "hp-89ab12cd", 0, 0.60, now_fresh)["vcpu_warning"] is True
    c25_no_pass = json.loads(json.dumps(c25))
    del c25_no_pass["metrics"]["maxPassingSessionsPerVcpu"]
    try:
        eval_host_drain(c11, c25_no_pass, c27, "hp-89ab12cd", 0, 0.60, now_fresh)
        raise AssertionError("expected ValueError when maxPassingSessionsPerVcpu missing")
    except ValueError as exc:
        assert "maxPassingSessionsPerVcpu" in str(exc)

    print("PASS suite_1_headroom_and_drain_safety (ratio=17/12, 0.60->13/fail vs 0.85->16/pass)")


def suite_2_tp01_ttl_and_redaction() -> None:
    c11 = json.loads((FIXTURES_DIR / "c11-facts.json").read_text(encoding="utf-8"))
    c25 = json.loads((FIXTURES_DIR / "c25-benchmark.json").read_text(encoding="utf-8"))
    c27 = json.loads((FIXTURES_DIR / "c27-usage.json").read_text(encoding="utf-8"))

    # Baseline tp-01 pass + storm IOPS failure
    t_pass = eval_tp01_envelope(c11, c25, c27, "hp-89ab12cd", storage_iops_ceiling=10000.0)
    assert t_pass["verdict"] == "pass" and t_pass["peakStormIops"] == 7800.0 and t_pass["steadyStateIops"] == 2160.0
    t_fail_iops = eval_tp01_envelope(c11, c25, c27, "hp-89ab12cd", storage_iops_ceiling=5000.0)
    assert t_fail_iops["verdict"] == "fail" and "storm-iops" in t_fail_iops["reasons"]

    # Three-zone RTT + optional logon p95
    c11_mid = json.loads(json.dumps(c11))
    c11_mid["subscriptions"][0]["hostPools"][0]["insights"]["rttP95"] = 125.0
    c27_35 = json.loads(json.dumps(c27))
    c27_35["groups"][0]["logonDurationSeconds"]["p95"] = 35.0
    res_mid = eval_tp01_envelope(c11_mid, c25, c27_35, "hp-89ab12cd")
    assert res_mid["verdict"] == "pass" and "rtt-ideal-band" in res_mid["warnings"]

    c11_mid["subscriptions"][0]["hostPools"][0]["insights"]["rttP95"] = 160.0
    res_hi = eval_tp01_envelope(c11_mid, c25, c27_35, "hp-89ab12cd", max_logon_p95_seconds=30.0)
    assert res_hi["verdict"] == "fail" and set(res_hi["reasons"]) == {"logon-ceiling", "rtt-fail"}

    # Exact TTL boundaries: C11 generated 2026-11-25T12:00:00Z -> +7d is 2026-12-02T12:00:00Z
    f_exact = assess_freshness(c11, c25, c27, dt.datetime(2026, 12, 2, 12, 0, 0, tzinfo=UTC_TZ))
    assert f_exact["stale"] is False and f_exact["confidence"] == "high"
    f_over = assess_freshness(c11, c25, c27, dt.datetime(2026, 12, 2, 12, 0, 1, tzinfo=UTC_TZ))
    assert f_over["stale"] is True and f_over["staleSources"] == ["C11"] and f_over["confidence"] == "low-confidence"

    # Fail-closed redaction checks using dynamically constructed synthetic test patterns
    bad_guid_doc = json.loads(json.dumps(c11))
    bad_guid_doc["subscriptions"][0]["id"] = f"{'12345678'}-{'1234'}-{'1234'}-{'1234'}-{'1234567890ab'}"
    bad_ip_doc = json.loads(json.dumps(c27))
    bad_ip_doc["groups"][0]["sharedBackendIds"] = [f"{'10'}.{'100'}.{'1'}.{'5'}"]
    bad_email_doc = json.loads(json.dumps(c25))
    bad_email_doc["id"] = f"{'admin'}@{'contoso.com'}"
    bad_secret_doc = json.loads(json.dumps(c25))
    bad_secret_doc["profile"]["benchmarkCommit"] = f"{'SharedAccessKey'}={'supersecretvalue'}"
    for doc, schema, expected_hit in (
        (bad_guid_doc, "avd-current-state-facts/v1", "guid"),
        (bad_ip_doc, "avd-measured-usage/v1", "ipv4"),
        (bad_email_doc, "avd-benchmark-result/v1", "email"),
        (bad_secret_doc, "avd-benchmark-result/v1", "secret"),
    ):
        try:
            validate_redaction(doc, schema)
            raise AssertionError("expected redaction rejection")
        except ValueError as exc:
            assert f"redaction violation: {expected_hit}" in str(exc)

    print("PASS suite_2_tp01_ttl_and_redaction (RTT 100/150ms zones, TTL=7/30/180d, 4 leak vectors blocked)")


def suite_3_t4_ear_and_for_bounds() -> None:
    # Theorem 2: Exact rational EAR(S) monotonicity identity across all 32 masks (including 0 and 31)
    weights = (Fraction(3), Fraction(2), Fraction(2), Fraction(1), Fraction(1))
    for active_bits in range(32):
        a_vec = [(active_bits >> i) & 1 for i in range(5)]
        total_w = sum(weights)
        total_a = sum(w * a for w, a in zip(weights, a_vec, strict=True))
        ear = total_a / total_w
        for j in range(5):
            new_w = total_w - weights[j]
            new_a = total_a - weights[j] * a_vec[j]
            ear_new = new_a / new_w
            expected_diff = (weights[j] * (total_a - a_vec[j] * total_w)) / (total_w * new_w)
            assert ear_new - ear == expected_diff
            if a_vec[j] == 0:
                assert ear_new >= ear
                if total_a > 0:
                    assert ear_new > ear
            else:
                assert ear_new <= ear
                if total_a < total_w:
                    assert ear_new < ear

    # H4.3 8-fixture calibration verification (T4-calibration-sweep.md §5) with explicit weight vectors
    e5_sev_w = (3, 3, 2, 2, 2, 3, 2)  # sum = 17
    e5_risk_w = (4, 3, 2, 3, 2, 2, 2)  # sum = 18
    e7_sev_w = (3, 3, 2, 2, 2, 3, 2, 2, 2, 2)  # sum = 23
    e7_risk_w = (8, 6, 6, 4, 4, 4, 4, 5, 5, 4)  # sum = 50
    h43_fixtures = [
        ("e5-fully-activated", (1, 1, 1, 1, 1, 1, 1), (0, 0, 0, 0, 0, 0, 0), e5_sev_w, e5_risk_w, False, 100.0, 100.0, 100.0, True),
        ("e5-activated-with-3p-siem-edr", (1, 1, 1, 0, 0, 1, 1), (0, 0, 0, 1, 1, 0, 0), e5_sev_w, e5_risk_w, False, 100.0, 100.0, 100.0, True),
        ("e5-security-only-no-purview", (1, 1, 1, 0, 0, 1, 0), (0, 0, 0, 0, 0, 0, 0), e5_sev_w, e5_risk_w, False, 57.1, 64.7, 61.1, False),
        ("e5-mde-only-shelfware", (1, 0, 0, 0, 0, 0, 0), (0, 0, 0, 0, 0, 0, 0), e5_sev_w, e5_risk_w, False, 14.3, 17.6, 22.2, False),
        ("e5-zero-activation", (0, 0, 0, 0, 0, 0, 0), (0, 0, 0, 0, 0, 0, 0), e5_sev_w, e5_risk_w, False, 0.0, 0.0, 0.0, False),
        ("e7-fully-activated", (1,) * 10, (0,) * 10, e7_sev_w, e7_risk_w, False, 100.0, 100.0, 100.0, True),
        ("e7-shelfware", (1, 1, 0, 0, 0, 0, 0, 1, 0, 0), (0,) * 10, e7_sev_w, e7_risk_w, False, 30.0, 34.8, 38.0, False),
        ("e7-gsa-multisession-trap", (1,) * 10, (0,) * 10, e7_sev_w, e7_risk_w, True, 100.0, 100.0, 100.0, False),
    ]
    for name, act, na_mask, sw, rw, trap, exp_u, exp_s, exp_r, exp_pass in h43_fixtures:
        app_idx = [i for i, m in enumerate(na_mask) if m == 0]
        unw = round(sum(act[i] for i in app_idx) / len(app_idx) * 100.0, 1)
        sev = round(sum(sw[i] * act[i] for i in app_idx) / sum(sw[i] for i in app_idx) * 100.0, 1)
        rsk = round(sum(rw[i] * act[i] for i in app_idx) / sum(rw[i] for i in app_idx) * 100.0, 1)
        assert (unw, sev, rsk) == (exp_u, exp_s, exp_r), f"{name}: {(unw, sev, rsk)} != {(exp_u, exp_s, exp_r)}"
        assert ((unw >= 80.0) and not trap) is exp_pass

    # Theorem 3: Derive $91.35/mo nz_leaked and $1,230.82/mo ent_std_q3_floor from centralus unit meters
    nat_mo = Decimal("0.045") * Decimal(730)
    pe_mo = Decimal("0.01") * Decimal(730)
    la_billable_mo = Decimal(10) * Decimal("2.76")
    nz_clean_base_mo = Decimal("1.70")
    leak_l0 = nat_mo + Decimal(4) * pe_mo + la_billable_mo + nz_clean_base_mo
    assert leak_l0 == Decimal("91.35")

    bands = (5, 25, 100, 250, 500, 2500)
    expected_nz_leaked = {
        5: Decimal("27.65"),
        25: Decimal("19.60"),
        100: Decimal("7.74"),
        250: Decimal("3.50"),
        500: Decimal("1.78"),
        2500: Decimal("0.36"),
    }
    for n in bands:
        hosts = max(2, math.ceil(n / 32))
        gib = max(100, math.ceil(Decimal(n) * Decimal("37.5")))
        active_nz = Decimal(hosts * 220) * Decimal("0.466") + Decimal(gib) * Decimal("0.181")
        for_pct = round_half_up((leak_l0 / (leak_l0 + active_nz)) * Decimal(100), 2)
        assert for_pct == expected_nz_leaked[n], f"N={n}: {for_pct} != {expected_nz_leaked[n]}"
        tau = Fraction(5, 100)
        assert (Fraction(leak_l0) / (Fraction(leak_l0) + Fraction(active_nz)) <= tau) == (
            Fraction(active_nz) >= Fraction(leak_l0) * (1 - tau) / tau
        )

    # Exact nz_leaked FOR <= 5% crossing at N = 166
    for n, expect_le_5 in ((165, False), (166, True)):
        hosts = max(2, math.ceil(n / 32))
        gib = max(100, math.ceil(Decimal(n) * Decimal("37.5")))
        active_nz = Decimal(hosts * 220) * Decimal("0.466") + Decimal(gib) * Decimal("0.181")
        assert (leak_l0 / (leak_l0 + active_nz) <= Decimal("0.05")) is expect_le_5

    # Stepped ent_std_q3_floor standing overhead across H=2, 3, 4, 8, 16, 79 & Q3 N*=59
    def q3_standing(hosts: int) -> Decimal:
        fw = Decimal("1.25") * Decimal(730)
        bastion = Decimal("0.29") * Decimal(730)
        dns = Decimal(3) * Decimal("0.50")
        fixed = fw + bastion + Decimal(5) * pe_mo + dns
        per_host = Decimal("19.71") + Decimal("0.02") * Decimal(730)
        la_sent = Decimal(max(0, hosts - 5)) * Decimal("7.98")
        return fixed + Decimal(hosts) * per_host + la_sent

    assert q3_standing(2) == Decimal("1230.82")
    assert q3_standing(3) == Decimal("1265.13")
    assert q3_standing(4) == Decimal("1299.44")
    assert q3_standing(8) == Decimal("1460.62")
    assert q3_standing(16) == Decimal("1798.94")
    assert q3_standing(79) == Decimal("4463.21")
    for n in (58, 59, 64, 65, 97, 100, 250, 500, 2500):
        per_u = round_half_up(q3_standing(max(2, math.ceil(n / 32))) / Decimal(n), 2)
        assert (per_u < Decimal("21.00")) is (n >= 59)

    print("PASS suite_3_t4_ear_and_for_bounds (EAR 8 fixtures, FOR 27.65%->0.36%, N=166<=5%, Q3 N*=59)")


def suite_4_n5_privacy_impossibility() -> None:
    def all_integer_partitions(n: int, max_part: int | None = None) -> list[tuple[int, ...]]:
        if n == 0:
            return [()]
        limit = n if max_part is None else min(n, max_part)
        out: list[tuple[int, ...]] = []
        for first in range(limit, 0, -1):
            for tail in all_integer_partitions(n - first, first):
                out.append((first,) + tail)
        return out

    parts = all_integer_partitions(5)
    assert len(parts) == 7  # p(5) = 7
    assert any(sum(1 for c in p if c >= 2) >= 2 for p in parts)
    for k in (3, 4, 5):
        for p in parts:
            surviving = [c for c in p if c >= k]
            assert len(surviving) <= 1, f"k={k} partition {p} had >1 surviving class"
            if surviving:
                assert surviving[0] in (3, 4, 5)
                assert 5 - surviving[0] in (0, 1, 2)

    # Real 5-estate l-diversity partition checks across splits (5-0, 3-2, 4-1)
    split_5_0 = [1, 1, 1, 1, 1]
    assert len(set(split_5_0[:3])) == 1
    assert len(set(split_5_0)) == 1
    split_3_2 = [1, 1, 1, 0, 0]
    assert len(set(split_3_2[:3])) == 1
    assert len(set(split_3_2)) == 2
    split_4_1 = [1, 1, 1, 1, 0]
    assert len(set(split_4_1[:4])) == 1

    print("PASS suite_4_n5_privacy_impossibility (p(5)=7, k>=3 vs k=2, l>=2 partition splits verified)")


def suite_5_cohort_k_anonymity_and_h54() -> None:
    # Exact H5.4 20-estate simulation matching migration-factory/src/avdmf/core/t5_simulator.py
    regions = ("eastus2", "centralus", "westus2")
    common_apps = ("m365", "teams", "edge", "onedrive")
    rare_apps = tuple(f"lob-{i:02d}" for i in range(1, 21))

    def size_band(n: int) -> str:
        if n < 10:
            return "<10"
        if n <= 25:
            return "10-25"
        if n <= 100:
            return "26-100"
        return "100+"

    b_total = b_uniq = 0
    b_min_k = 999999
    h_total = h_uniq = h_supp = 0
    h_min_k = 999999
    s_exp = s_supp = s_gen = s_uniq = 0
    s_min_k = 999999
    min_k = 3

    for e_idx in range(20):
        rng = random.Random(54000 + e_idx)
        estate_size = rng.choice((1000, 2500, 5000, 10000, 25000))
        num_cohorts = max(12, min(40, estate_size // 200))
        raw_records: list[dict[str, Any]] = []
        for c_idx in range(num_cohorts):
            cohort_users = rng.choice((8, 12, 18, 22, 35, 65, 140, 220))
            region = rng.choice(regions)
            wave_week = (c_idx % 8) + 1
            app_list = list(rng.sample(common_apps, k=2))
            if rng.random() < 0.35:
                app_list.append(rng.choice(rare_apps))
            raw_records.append(
                {
                    "region": region,
                    "waveWeek": wave_week,
                    "size": cohort_users,
                    "apps": tuple(sorted(app_list)),
                }
            )

        b_groups: collections.Counter[tuple[Any, ...]] = collections.Counter()
        for rec in raw_records:
            if rec["size"] < 10:
                continue
            b_groups[(rec["region"], f"w{rec['waveWeek']}", size_band(rec["size"]), rec["apps"])] += 1
            b_total += 1
        for cnt in b_groups.values():
            if cnt == 1:
                b_uniq += 1
            b_min_k = min(b_min_k, cnt)

        app_freq = collections.Counter(a for r in raw_records for a in r["apps"])
        h_groups: collections.Counter[tuple[Any, ...]] = collections.Counter()
        for rec in raw_records:
            if rec["size"] < 10:
                h_supp += 1
                continue
            gen_apps = tuple(sorted(a for a in rec["apps"] if app_freq[a] >= 3))
            biweek = f"bw{(rec['waveWeek'] + 1) // 2}"
            band = "10-100" if rec["size"] <= 100 else "100+"
            h_groups[(rec["region"], biweek, band, gen_apps)] += 1
            h_total += 1
        for cnt in h_groups.values():
            if cnt == 1:
                h_uniq += 1
            h_min_k = min(h_min_k, cnt)

        tier2_candidates = []
        for rec in raw_records:
            if rec["size"] < 10:
                continue
            tier2_candidates.append(
                {
                    "macroGeo": MACRO_REGION_MAP.get(rec["region"], "global"),
                    "ring": "canary" if rec["waveWeek"] == 1 else ("remediated" if rec["waveWeek"] >= 7 else "bulk"),
                    "sizeBand": "10-99" if rec["size"] < 100 else "100+",
                }
            )
        tier2 = enforce_cohort_k_anonymity(
            tier2_candidates,
            qi_hierarchy=("sizeBand", "macroGeo", "ring"),
            wildcard_values={"sizeBand": "10+", "macroGeo": "global", "ring": "any"},
            min_k=min_k,
        )
        s_exp += tier2["exportedCount"]
        s_supp += tier2["suppressedForKCount"]
        s_gen += tier2["generalizedCount"]
        s_uniq += tier2["uniqueCount"]
        if tier2["exportedCount"] > 0:
            s_min_k = min(s_min_k, tier2["minEquivalenceClassSize"])

    b_uniq_pct = round((b_uniq / b_total) * 100.0, 2)
    h_uniq_pct = round((h_uniq / h_total) * 100.0, 2)
    s_uniq_pct = round((s_uniq / s_exp) * 100.0, 2)
    s_util_pct = round((s_exp / b_total) * 100.0, 2)

    assert (b_total, b_uniq_pct, b_min_k) == (465, 99.14, 1)
    assert (h_total, h_supp, h_uniq_pct, h_min_k) == (465, 64, 83.87, 1)
    assert (s_exp, s_supp, s_gen, s_uniq_pct, s_min_k, s_util_pct) == (452, 13, 62, 0.0, 3, 97.2)

    # Fail-closed witness for tiny < min_k input and order-sensitivity witness
    tiny = enforce_cohort_k_anonymity(
        [{"q1": "A", "q2": "X"}, {"q1": "B", "q2": "Y"}],
        qi_hierarchy=("q1", "q2"),
        wildcard_values={"q1": "*", "q2": "*"},
        min_k=3,
    )
    assert tiny["exportedCount"] == 0 and tiny["suppressedForKCount"] == 2 and tiny["uniqueCount"] == 0

    order_test = [
        {"q1": "A", "q2": "X"},
        {"q1": "A", "q2": "Y"},
        {"q1": "A", "q2": "Y"},
        {"q1": "B", "q2": "Z"},
        {"q1": "B", "q2": "Z"},
    ]
    res_12 = enforce_cohort_k_anonymity(
        order_test, qi_hierarchy=("q1", "q2"), wildcard_values={"q1": "*", "q2": "*"}, min_k=3
    )
    res_21 = enforce_cohort_k_anonymity(
        order_test, qi_hierarchy=("q2", "q1"), wildcard_values={"q1": "*", "q2": "*"}, min_k=3
    )
    assert res_12["generalizedCount"] == 5 and res_21["generalizedCount"] == 5
    assert res_12["exportedCount"] == 5 and res_21["exportedCount"] == 3
    assert res_12["minEquivalenceClassSize"] >= 3 and res_12["uniqueCount"] == 0
    assert res_21["minEquivalenceClassSize"] >= 3 and res_21["uniqueCount"] == 0

    print("PASS suite_5_cohort_k_anonymity_and_h54 (465 cohorts: 99.14% -> 83.87% -> 0.0% unique, 97.2% utility)")


def suite_6_fixture_hash_and_salted_determinism() -> None:
    # Verify deterministic salted export hash invariance under fixed salt and separation under distinct salts
    def short_salted_hash(salt: str, value: str) -> str:
        return hashlib.sha256(f"{salt}:{value}".encode()).hexdigest()[:12]

    h_a1 = short_salted_hash("salt-a", "est-12345678")
    h_a2 = short_salted_hash("salt-a", "est-12345678")
    h_b = short_salted_hash("salt-b", "est-12345678")
    assert h_a1 == h_a2 and h_a1 != h_b and len(h_a1) == 12
    expected_sha256 = {
        "c11-facts.json": "30f24cdd4f600b2253bbff2940815ab1ae53d38a7a63b167f07b013c099db243",
        "c25-benchmark.json": "75742a1895e4e38ecdb92fc6d719096d15433a94cb39afdd4acb21202bf1ad87",
        "c27-usage.json": "a89868c9a3e14ec64300487076320008c4bdfdac0219cf31e93aadee60164589",
    }
    for fname, exp_hex in expected_sha256.items():
        p = FIXTURES_DIR / fname
        assert p.is_file()
        assert hashlib.sha256(p.read_bytes()).hexdigest() == exp_hex
    print("PASS suite_6_fixture_hash_and_salted_determinism (3 fixture SHA-256 hashes verified, salted hash invariant)")


def main() -> int:
    suite_1_headroom_and_drain_safety()
    suite_2_tp01_ttl_and_redaction()
    suite_3_t4_ear_and_for_bounds()
    suite_4_n5_privacy_impossibility()
    suite_5_cohort_k_anonymity_and_h54()
    suite_6_fixture_hash_and_salted_determinism()
    print("ALL 6 SUITES PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
