#!/usr/bin/env python3
"""Maintainer refresh tool for site/deploy/retail-prices.snapshot.json (stdlib only, Guardrail 6).

Queries the public Azure Retail Prices API (read-only, zero spend) strictly on a
non-Windows / AHUB compute basis for vm:* meters:
  - Consumption (hourly PAYG)
  - Reservation (1 Year upfront / 8760, 3 Years upfront / 26280)
  - savingsPlan (1 Year / 3 Years hourly on commercial; intentionally absent on US Gov)

Enforces strict OData literal escaping, finite non-negative sanity bounds, and the
fail-closed omitted-meters invariant (Managed HSM, ANF, DDoS, Bastion, Log Analytics
must stay absent from the snapshot so Step 2 surfaces unknown mandatory ceilings).

Personal project, not for production, as is; not affiliated with the author's employer or Microsoft.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent.parent
CONTRACT_PATH = ROOT / "site" / "deploy" / "deploy-contract.json"
SNAPSHOT_PATH = ROOT / "site" / "deploy" / "retail-prices.snapshot.json"
LOCK_PATH = ROOT / "site" / "deploy" / "retail-prices.lock.json"
SHA256_RE = re.compile(r"^sha256:[0-9a-f]{64}$")

HOURS_1Y = 8760.0
HOURS_3Y = 26280.0
MAX_PAGES = 5
TIMEOUT_SECONDS = 20

FORBIDDEN_METER_PREFIXES = (
    "managedHsm:",
    "anf:",
    "ddos:",
    "bastion:",
    "logAnalytics:",
)

ALLOW_REGION_RE = re.compile(r"^[a-z0-9]{2,32}$")
ALLOW_SKU_RE = re.compile(r"^Standard_[A-Za-z0-9_]{2,40}$")
ALLOW_PRICE_TYPE_SET = {"Consumption", "Reservation"}

PUBLIC_PRICES_ENDPOINT = "https://prices.azure.com/api/retail/prices"
ALLOWED_HOST = "prices.azure.com"


def escape_odata_literal(value: str) -> str:
    """Escape single quotes for OData string literals."""
    if any(ch in value for ch in ("\x00", "\r", "\n")):
        raise ValueError(f"Control character disallowed in OData literal: {value!r}")
    return value.replace("'", "''")


def build_vm_odata_filter(region: str, arm_sku: str, price_type: str) -> str:
    """Build a strict OData filter for non-Windows/AHUB VM compute meters."""
    if not ALLOW_REGION_RE.fullmatch(region):
        raise ValueError(f"Invalid armRegionName: {region!r}")
    if not ALLOW_SKU_RE.fullmatch(arm_sku):
        raise ValueError(f"Invalid armSkuName: {arm_sku!r}")
    if price_type not in ALLOW_PRICE_TYPE_SET:
        raise ValueError(f"Invalid priceType: {price_type!r}")
    r_esc = escape_odata_literal(region)
    s_esc = escape_odata_literal(arm_sku)
    pt_esc = escape_odata_literal(price_type)
    return (
        f"serviceName eq 'Virtual Machines' and armRegionName eq '{r_esc}' "
        f"and armSkuName eq '{s_esc}' and priceType eq '{pt_esc}'"
    )


def validate_price(value: Any, max_sanity: float, label: str) -> float:
    """Fail closed on null, bool, NaN, Inf, negative, or out-of-range prices."""
    if value is None or isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{label}: expected finite number, got {value!r}")
    f = float(value)
    if not math.isfinite(f) or f < 0.0 or f > max_sanity:
        raise ValueError(f"{label}: price {f} outside [0, {max_sanity}]")
    return f


def is_non_windows_ahub_compute(item: dict[str, Any]) -> bool:
    """Return True strictly for non-Windows / AHUB primary compute meters."""
    product = str(item.get("productName") or "")
    sku = str(item.get("skuName") or "")
    meter = str(item.get("meterName") or "")
    if "windows" in product.lower():
        return False
    for bad in ("spot", "low priority", "cloud services", "devtest", "specialized"):
        if bad in product.lower() or bad in sku.lower() or bad in meter.lower():
            return False
    if str(item.get("type") or "") == "Consumption":
        return str(item.get("unitOfMeasure") or "") == "1 Hour"
    if str(item.get("type") or "") == "Reservation":
        term = str(item.get("reservationTerm") or "")
        return term in ("1 Year", "3 Years")
    return False


def convert_reservation_to_hourly(upfront_price: float, term: str, max_sanity: float) -> float:
    """Azure Retail Prices API returns FULL 1Y/3Y upfront total even when unitOfMeasure == '1 Hour'."""
    val = validate_price(upfront_price, max_sanity * HOURS_3Y, f"reservation:{term}")
    if term == "1 Year":
        return round(val / HOURS_1Y, 6)
    if term == "3 Years":
        return round(val / HOURS_3Y, 6)
    raise ValueError(f"Unsupported reservation term: {term!r}")


def extract_commitment_rates(
    consumption_items: list[dict[str, Any]],
    reservation_items: list[dict[str, Any]],
    cloud: str,
    max_sanity: float,
) -> dict[str, float]:
    """Extract non-Windows/AHUB SP and RI hourly rates; leave absent terms omitted (fail-closed)."""
    rates: dict[str, float] = {}

    if cloud == "commercial":
        sp1_candidates: list[float] = []
        sp3_candidates: list[float] = []
        for it in consumption_items:
            if not is_non_windows_ahub_compute(it):
                continue
            sp_list = it.get("savingsPlan")
            if not isinstance(sp_list, list):
                continue
            for entry in sp_list:
                if not isinstance(entry, dict):
                    continue
                term = str(entry.get("term") or "")
                rp = entry.get("retailPrice")
                if rp is None:
                    continue
                val = validate_price(rp, max_sanity, f"savingsPlan:{term}")
                if val <= 0.0:
                    continue
                if term == "1 Year":
                    sp1_candidates.append(round(val, 6))
                elif term == "3 Years":
                    sp3_candidates.append(round(val, 6))
        if sp1_candidates:
            rates["sp1yHourly"] = min(sp1_candidates)
        if sp3_candidates:
            rates["sp3yHourly"] = min(sp3_candidates)

    ri1_candidates: list[float] = []
    ri3_candidates: list[float] = []
    for it in reservation_items:
        if not is_non_windows_ahub_compute(it):
            continue
        term = str(it.get("reservationTerm") or "")
        rp = it.get("retailPrice")
        if rp is None:
            continue
        hourly = convert_reservation_to_hourly(rp, term, max_sanity)
        if hourly <= 0.0:
            continue
        if term == "1 Year":
            ri1_candidates.append(hourly)
        elif term == "3 Years":
            ri3_candidates.append(hourly)
    if ri1_candidates:
        rates["ri1yHourly"] = min(ri1_candidates)
    if ri3_candidates:
        rates["ri3yHourly"] = min(ri3_candidates)

    return rates


def assert_omitted_meters_absent(snapshot: dict[str, Any]) -> None:
    """Fail closed if any intentionally omitted mandatory standing meter appears in snapshot."""
    for it in snapshot.get("items") or []:
        mk = str(it.get("meterKey") or "")
        for pref in FORBIDDEN_METER_PREFIXES:
            if mk.startswith(pref):
                raise ValueError(f"Intentionally omitted meter {mk!r} must NOT appear in retail-prices.snapshot.json")


def fetch_pages(api_version: str, odata_filter: str) -> list[dict[str, Any]]:
    params = urllib.parse.urlencode({"api-version": api_version, "$filter": odata_filter})
    url = f"{PUBLIC_PRICES_ENDPOINT}?{params}"
    items: list[dict[str, Any]] = []
    for _ in range(MAX_PAGES):
        parsed = urllib.parse.urlparse(url)
        if parsed.scheme != "https" or parsed.hostname != ALLOWED_HOST:
            raise ValueError(f"Refusing unexpected pricing host: {url!r}")
        raw = None
        for attempt in range(4):
            req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "avd-ops-price-refresh/1.0"})
            try:
                with urllib.request.urlopen(req, timeout=TIMEOUT_SECONDS) as resp:
                    raw = resp.read(2 * 1024 * 1024)
                break
            except urllib.error.HTTPError as exc:
                if exc.code == 429 and attempt < 3:
                    retry_after = exc.headers.get("Retry-After") if exc.headers else None
                    wait_s = min(15.0, float(retry_after)) if retry_after and retry_after.isdigit() else (2.0 ** (attempt + 1))
                    time.sleep(wait_s)
                    continue
                raise
        assert raw is not None
        payload = json.loads(raw.decode("utf-8"))
        page_items = payload.get("Items")
        if not isinstance(page_items, list):
            raise TypeError("Unexpected Retail Prices payload shape: missing Items[]")
        items.extend(x for x in page_items if isinstance(x, dict))
        nxt = payload.get("NextPageLink")
        if not nxt:
            break
        url = str(nxt)
        time.sleep(0.6)
    return items


def refresh_snapshot(
    snapshot: dict[str, Any],
    api_version: str,
    max_sanity: float,
    fixture_data: dict[str, Any] | None = None,
    update_timestamp: bool = True,
) -> dict[str, Any]:
    assert_omitted_meters_absent(snapshot)
    out = json.loads(json.dumps(snapshot))
    for it in out.get("items") or []:
        mk = str(it.get("meterKey") or "")
        if not mk.startswith("vm:"):
            continue
        arm_sku = mk[3:]
        region = str(it.get("region") or "")
        cloud = str(it.get("cloud") or "")
        if fixture_data is not None:
            key = f"{cloud}/{region}/{mk}"
            entry = fixture_data.get(key) or {}
            cons_items = entry.get("Consumption") or []
            res_items = entry.get("Reservation") or []
        else:
            cons_items = fetch_pages(api_version, build_vm_odata_filter(region, arm_sku, "Consumption"))
            res_items = fetch_pages(api_version, build_vm_odata_filter(region, arm_sku, "Reservation"))
        cons_payg = [
            validate_price(x.get("retailPrice"), max_sanity, f"{mk}:Consumption")
            for x in cons_items
            if is_non_windows_ahub_compute(x) and x.get("retailPrice") is not None
        ]
        if cons_payg:
            it["retailPrice"] = round(min(cons_payg), 6)
        rates = extract_commitment_rates(cons_items, res_items, cloud, max_sanity)
        if rates:
            it["commitmentRates"] = rates
        elif "commitmentRates" in it:
            del it["commitmentRates"]
    if update_timestamp:
        out["pricedAtUtc"] = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    assert_omitted_meters_absent(out)
    return out


def validate_snapshot_structure(snapshot: dict[str, Any], max_sanity: float) -> list[str]:
    errors: list[str] = []
    if snapshot.get("schema") != "federalavd-retail-prices/v1":
        errors.append(f"unexpected schema {snapshot.get('schema')!r}")
    try:
        assert_omitted_meters_absent(snapshot)
    except ValueError as exc:
        errors.append(str(exc))
    for it in snapshot.get("items") or []:
        mk = str(it.get("meterKey") or "")
        try:
            validate_price(it.get("retailPrice"), max_sanity, mk)
        except ValueError as exc:
            errors.append(str(exc))
        cr = it.get("commitmentRates")
        if cr is not None:
            if not isinstance(cr, dict):
                errors.append(f"{mk}: commitmentRates must be an object")
                continue
            allowed_keys = {"sp1yHourly", "sp3yHourly", "ri1yHourly", "ri3yHourly"}
            extra = set(cr.keys()) - allowed_keys
            if extra:
                errors.append(f"{mk}: unexpected commitmentRates keys {sorted(extra)}")
            if it.get("cloud") == "usgov" and ("sp1yHourly" in cr or "sp3yHourly" in cr):
                errors.append(f"{mk}: US Gov must not declare Savings Plan rates")
            for k, v in cr.items():
                try:
                    validate_price(v, max_sanity, f"{mk}.commitmentRates.{k}")
                except ValueError as exc:
                    errors.append(str(exc))
    return errors


def _snapshot_rel_path(snapshot_path: Path) -> str:
    try:
        return snapshot_path.resolve().relative_to(ROOT.resolve()).as_posix()
    except ValueError:
        return snapshot_path.name


def build_lock_document(
    snapshot: dict[str, Any],
    raw_bytes: bytes,
    snapshot_rel_path: str = "site/deploy/retail-prices.snapshot.json",
) -> dict[str, Any]:
    if b"\r" in raw_bytes:
        raise ValueError("Snapshot contains CR (\\r); LF newlines are required")
    return {
        "schema": "avd-pricing-catalog-lock/v1",
        "catalogPath": snapshot_rel_path,
        "pricedAtUtc": str(snapshot.get("pricedAtUtc") or ""),
        "rawLfSha256": f"sha256:{hashlib.sha256(raw_bytes).hexdigest()}",
        "bytes": len(raw_bytes),
    }


def validate_snapshot_lock(snapshot_path: Path, lock_path: Path) -> None:
    if not lock_path.is_file():
        raise ValueError(f"missing lockfile: {lock_path}")
    raw_lock = lock_path.read_bytes()
    if raw_lock.startswith(b"\xef\xbb\xbf") or b"\r" in raw_lock:
        raise ValueError(f"{lock_path.name}: LF-only UTF-8 without BOM required")
    lock_obj = json.loads(raw_lock.decode("utf-8"))
    if not isinstance(lock_obj, dict) or lock_obj.get("schema") != "avd-pricing-catalog-lock/v1":
        raise ValueError(f"{lock_path.name}: invalid lockfile schema")
    expected_sha = lock_obj.get("rawLfSha256")
    if not isinstance(expected_sha, str) or not SHA256_RE.fullmatch(expected_sha):
        raise ValueError(f"{lock_path.name}: invalid rawLfSha256")
    expected_bytes = lock_obj.get("bytes")
    if isinstance(expected_bytes, bool) or not isinstance(expected_bytes, int) or expected_bytes <= 0:
        raise ValueError(f"{lock_path.name}: invalid bytes")

    raw_bytes = snapshot_path.read_bytes()
    if raw_bytes.startswith(b"\xef\xbb\xbf") or b"\r" in raw_bytes:
        raise ValueError(f"{snapshot_path.name}: LF-only UTF-8 without BOM required")
    actual_sha = f"sha256:{hashlib.sha256(raw_bytes).hexdigest()}"
    if len(raw_bytes) != expected_bytes or actual_sha != expected_sha:
        raise ValueError(
            f"{snapshot_path.name} does not match {lock_path.name} "
            f"({actual_sha}/{len(raw_bytes)} vs {expected_sha}/{expected_bytes})"
        )


def _resolve_lock_path(snapshot_path: Path, explicit_lock: Path | None) -> Path | None:
    if explicit_lock is not None:
        return explicit_lock
    if snapshot_path.resolve() == SNAPSHOT_PATH.resolve():
        return LOCK_PATH
    sibling = snapshot_path.parent / "retail-prices.lock.json"
    if sibling.is_file():
        return sibling
    return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Refresh non-Windows/AHUB VM commitmentRates in retail-prices.snapshot.json.")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true", help="Fetch rates and update site/deploy/retail-prices.snapshot.json.")
    mode.add_argument("--check", action="store_true", help="Validate snapshot invariants offline (zero network).")
    parser.add_argument("--fixture", type=Path, help="Optional offline JSON fixture mapping cloud/region/meterKey to API payloads.")
    parser.add_argument("--snapshot", type=Path, default=SNAPSHOT_PATH, help="Path to retail-prices.snapshot.json.")
    parser.add_argument("--lock", type=Path, default=None, help="Optional path to retail-prices.lock.json.")
    args = parser.parse_args(argv)

    contract = json.loads(CONTRACT_PATH.read_text(encoding="utf-8"))
    api_version = str(contract.get("retailPricesApiVersion") or "2023-01-01-preview")
    max_sanity = float((contract.get("safeLimits") or {}).get("maxEstimateUsdSanity") or 100000)
    snapshot = json.loads(args.snapshot.read_text(encoding="utf-8"))
    lock_path = _resolve_lock_path(args.snapshot, args.lock)

    if args.check:
        errs = validate_snapshot_structure(snapshot, max_sanity)
        if lock_path is not None:
            try:
                validate_snapshot_lock(args.snapshot, lock_path)
            except ValueError as exc:
                errs.append(str(exc))
        if errs:
            for e in errs:
                print(f"RESULT FAIL {e}", file=sys.stderr)
            return 1
        lock_note = f", lock verified ({lock_path.name})" if lock_path is not None else ""
        print(f"RESULT PASS {args.snapshot.name} ({len(snapshot.get('items') or [])} items, omitted meters absent{lock_note})")
        return 0

    fixture_data = json.loads(args.fixture.read_text(encoding="utf-8")) if args.fixture else None
    updated = refresh_snapshot(snapshot, api_version, max_sanity, fixture_data=fixture_data, update_timestamp=(fixture_data is None))
    errs = validate_snapshot_structure(updated, max_sanity)
    if errs:
        for e in errs:
            print(f"RESULT FAIL {e}", file=sys.stderr)
        return 1
    raw_bytes = (json.dumps(updated, indent=2) + "\n").encode("utf-8")
    args.snapshot.write_bytes(raw_bytes)
    if lock_path is not None:
        lock_doc = build_lock_document(updated, raw_bytes, snapshot_rel_path=_snapshot_rel_path(args.snapshot))
        lock_path.write_bytes((json.dumps(lock_doc, indent=2) + "\n").encode("utf-8"))
    print(f"RESULT PASS updated {args.snapshot.name} ({len(updated.get('items') or [])} items)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
