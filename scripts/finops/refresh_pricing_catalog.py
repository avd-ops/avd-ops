#!/usr/bin/env python3
"""Canonical pricing catalog validator, lockfile tool, and refresh CLI (stdlib only, Guardrail 6).

Manages:
  - data/pricing/retail-catalog.snapshot.json   (avd-pricing-catalog/v1)
  - data/pricing/retail-catalog.lock.json       (avd-pricing-catalog-lock/v1)
  - site/deploy/retail-prices.snapshot.json     (federalavd-retail-prices/v1, FORBIDDEN_METER_PREFIXES stripped)

Enforces all Azure Retail Prices API safeguards ported from scripts/deploy/refresh_retail_prices.py
and site/deploy/deploy-contract.json:
  - Strict https://prices.azure.com host allowlist, api-version=2023-01-01-preview
  - NextPageLink host re-validation and HTTP redirect refusal
  - OData literal escaping, maxLivePricePages=5, maxLivePriceRequests=60, livePriceBudgetSeconds=60
  - 2 MiB response cap, 20s timeout, HTTP 429 exponential backoff
  - Reservation 1Y/3Y upfront total divided by 8760.0 / 26280.0 even when unitOfMeasure == "1 Hour"
  - savingsPlan[].retailPrice stays hourly; US Gov omits Savings Plans as fail-closed "unavailable"
  - Pre-parse raw-LF-byte SHA-256 lockfile verification before json.loads()
  - Strict oneOf fail-closed meter wrapper validation (no raw 0 substitution, no NaN/Infinity/bool)
  - FORBIDDEN_METER_PREFIXES stripping when emitting site/deploy/retail-prices.snapshot.json

Exit codes:
  0  pass
  1  schema, invariant, hash, stale, or clock-skew failure
  2  usage, fetch, host-allowlist, or OData error

Community research project, not for production, provided as is; not affiliated with the author's employer or Microsoft.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import stat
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
DEFAULT_CATALOG_PATH = ROOT / "data" / "pricing" / "retail-catalog.snapshot.json"
DEFAULT_LOCK_PATH = ROOT / "data" / "pricing" / "retail-catalog.lock.json"
DEFAULT_DEPLOY_SNAPSHOT_PATH = ROOT / "site" / "deploy" / "retail-prices.snapshot.json"
DEFAULT_DEPLOY_LOCK_PATH = ROOT / "site" / "deploy" / "retail-prices.lock.json"

ALLOWED_HOST = "prices.azure.com"
PUBLIC_PRICES_ENDPOINT = "https://prices.azure.com/api/retail/prices"
RETAIL_PRICES_API_VERSION = "2023-01-01-preview"

HOURS_1Y = 8760.0
HOURS_3Y = 26280.0
HOURS_PER_MONTH_ANNUALIZED = 730
HOURS_PER_MONTH_CEILING = 744

MAX_LIVE_PRICE_PAGES = 5
MAX_LIVE_PRICE_REQUESTS = 60
LIVE_PRICE_BUDGET_SECONDS = 60.0
MAX_RESPONSE_BYTES = 2 * 1024 * 1024
MAX_CATALOG_BYTES = 8 * 1024 * 1024
MAX_LOCK_BYTES = 524288
TIMEOUT_SECONDS = 20
DEFAULT_MAX_SANITY = 100000.0
DEFAULT_SNAPSHOT_WARN_DAYS = 30
DEFAULT_LIVE_PRICE_TTL_MINUTES = 60

FORBIDDEN_METER_PREFIXES = (
    "managedHsm:",
    "anf:",
    "ddos:",
    "bastion:",
    "logAnalytics:",
)

ALLOW_REGION_RE = re.compile(r"^[A-Za-z0-9]{2,32}$")
ALLOW_REGION_LOWER_RE = re.compile(r"^[a-z0-9]{2,32}$")
ALLOW_SKU_RE = re.compile(r"^Standard_[A-Za-z0-9_]{2,40}$")
ALLOW_PRICE_TYPE_SET = {"Consumption", "Reservation"}
SHA256_RE = re.compile(r"^sha256:[0-9a-f]{64}$")
SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?$")
ISO_UTC_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,7})?Z$")

PRICED_BILLING_UNITS = {"perHour", "perMonth", "perTermUpfront"}
PRICED_SEMANTICS = {"hourly", "upfront-total", "monthly"}
UNPRICED_STATUSES = {"unavailable", "quote-required", "unknown"}

REQUIRED_FOR_PRESETS = {
    "none",
    "nz_clean",
    "nz_clean_with_jit_dr",
    "ent_std_q3_floor",
    "ent_std_q4_e5",
    "ent_full_q4_e5_anf",
    "nz_leaked",
}

REQUIRED_INTERROGATION_KEYS = {
    "snapshotId",
    "snapshotDate",
    "region",
    "currency",
    "d8adsV5HourlyUsd",
    "d4adsV5ProxyHourlyUsd",
    "p10OsDiskMonthlyUsd",
    "premiumFilesV1PerGibMonthlyUsd",
    "activeHoursPerMonth",
    "pooledSessionsPerHost",
    "pooledMinHosts",
    "pooledHeadroomRatio",
    "profileBaseGibPerUser",
    "profilePackingFactor",
    "filesV1MinGib",
    "freshnessDays",
    "missingOrStaleRatePolicy",
}

REQUIRED_TOP_LEVEL_KEYS = {
    "schema",
    "catalogVersion",
    "pricedAtUtc",
    "snapshotWarnDays",
    "livePriceTtlMinutes",
    "currencyCode",
    "hoursPerMonthAnnualized",
    "hoursPerMonthCeiling",
    "priceSources",
    "regions",
    "forPresetQuantities",
    "interrogationDefaults",
    "deploySnapshotItems",
}

ALLOWED_LOCK_KEYS = {
    "schema",
    "catalogPath",
    "catalogVersion",
    "pricedAtUtc",
    "rawLfSha256",
    "bytes",
}

EXCLUDED_COMPUTE_SUBSTRINGS = (
    "spot",
    "low priority",
    "cloud services",
    "devtest",
    "specialized",
)


class CatalogIntegrityError(Exception):
    """Raised on lockfile, hash, CRLF, or structural validation failures (exit 1)."""


class PricingFetchError(Exception):
    """Raised on HTTP, redirect, host-allowlist, budget, or OData failures (exit 2)."""


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Fail closed on all HTTP redirects so requests never leave prices.azure.com."""

    def redirect_request(
        self,
        req: urllib.request.Request,
        fp: Any,
        code: int,
        msg: str,
        headers: Any,
        newurl: str,
    ) -> urllib.request.Request | None:
        raise PricingFetchError(f"Refusing HTTP redirect ({code}) to {newurl!r}")


def _reject_json_constant(bad_const: str) -> Any:
    raise CatalogIntegrityError(f"Non-finite JSON constant disallowed: {bad_const!r}")


def parse_json_strict(raw_bytes: bytes, label: str = "JSON") -> Any:
    """Decode UTF-8 (no BOM) and parse JSON while rejecting NaN/Infinity constants."""
    if raw_bytes.startswith(b"\xef\xbb\xbf"):
        raise CatalogIntegrityError(f"{label}: UTF-8 BOM is disallowed")
    try:
        text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise CatalogIntegrityError(f"{label}: invalid UTF-8 ({exc})") from exc
    try:
        return json.loads(text, parse_constant=_reject_json_constant)
    except json.JSONDecodeError as exc:
        raise CatalogIntegrityError(f"{label}: invalid JSON ({exc})") from exc


def serialize_lf_utf8(obj: Any) -> bytes:
    """Serialize JSON deterministically as UTF-8 (no BOM) with LF newlines."""
    text = json.dumps(obj, indent=2, allow_nan=False) + "\n"
    return text.replace("\r\n", "\n").replace("\r", "\n").encode("utf-8")


def write_lf_utf8(path: Path, obj: Any) -> bytes:
    """Write JSON file with explicit UTF-8 (no BOM) and LF newlines; return raw bytes."""
    raw = serialize_lf_utf8(obj)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as fh:
        fh.write(raw)
    return raw


def compute_raw_lf_sha256(raw_bytes: bytes) -> str:
    """Compute canonical 'sha256:<64-lowercase-hex>' over raw LF UTF-8 bytes."""
    if b"\r" in raw_bytes:
        raise CatalogIntegrityError("Catalog contains CR (\\r); LF newlines are required")
    return f"sha256:{hashlib.sha256(raw_bytes).hexdigest()}"


def parse_iso_utc(value: str, label: str = "timestamp") -> datetime:
    """Parse strict ISO-8601 UTC timestamp ending in 'Z'."""
    if not isinstance(value, str) or not ISO_UTC_RE.fullmatch(value):
        raise CatalogIntegrityError(f"{label}: expected ISO-8601 UTC timestamp ending in Z, got {value!r}")
    normalized = value[:-1] + "+00:00"
    if "." in normalized:
        main, rest = normalized.split(".", 1)
        frac, tz = rest.split("+", 1)
        normalized = f"{main}.{frac[:6].ljust(6, '0')}+{tz}"
    try:
        return datetime.fromisoformat(normalized).astimezone(UTC)
    except ValueError as exc:
        raise CatalogIntegrityError(f"{label}: invalid timestamp {value!r} ({exc})") from exc


def escape_odata_literal(value: str) -> str:
    """Escape single quotes for OData string literals and disallow control characters."""
    if any(ch in value for ch in ("\x00", "\r", "\n")):
        raise PricingFetchError(f"Control character disallowed in OData literal: {value!r}")
    return value.replace("'", "''")


def build_vm_odata_filter(region: str, arm_sku: str, price_type: str) -> str:
    """Build a strict OData filter for VM compute meters."""
    if not ALLOW_REGION_LOWER_RE.fullmatch(region):
        raise PricingFetchError(f"Invalid armRegionName: {region!r}")
    if not ALLOW_SKU_RE.fullmatch(arm_sku):
        raise PricingFetchError(f"Invalid armSkuName: {arm_sku!r}")
    if price_type not in ALLOW_PRICE_TYPE_SET:
        raise PricingFetchError(f"Invalid priceType: {price_type!r}")
    r_esc = escape_odata_literal(region)
    s_esc = escape_odata_literal(arm_sku)
    pt_esc = escape_odata_literal(price_type)
    return (
        f"serviceName eq 'Virtual Machines' and armRegionName eq '{r_esc}' "
        f"and armSkuName eq '{s_esc}' and priceType eq '{pt_esc}'"
    )


def validate_allowed_pricing_url(url: str) -> str:
    """Require strict https://prices.azure.com URL with no userinfo or unexpected port."""
    if not isinstance(url, str) or any(ch in url for ch in ("\x00", "\r", "\n")):
        raise PricingFetchError(f"Invalid pricing URL: {url!r}")
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme != "https":
        raise PricingFetchError(f"Refusing non-HTTPS pricing URL: {url!r}")
    if parsed.hostname != ALLOWED_HOST:
        raise PricingFetchError(f"Refusing off-host pricing URL: {url!r}")
    if parsed.username is not None or parsed.password is not None:
        raise PricingFetchError(f"Refusing pricing URL with userinfo: {url!r}")
    if parsed.port not in (None, 443):
        raise PricingFetchError(f"Refusing pricing URL with non-443 port: {url!r}")
    return url


def validate_price(value: Any, max_sanity: float, label: str, *, min_floor: float = 0.0) -> float:
    """Fail closed on null, bool, NaN, Inf, negative, below-floor, or out-of-range prices."""
    if value is None or isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{label}: expected finite number, got {value!r}")
    f = float(value)
    if not math.isfinite(f) or f < 0.0 or f > max_sanity:
        raise ValueError(f"{label}: price {f} outside [0, {max_sanity}]")
    if f < min_floor:
        raise ValueError(f"{label}: price {f} below minFloorUsd {min_floor}")
    return f


def is_non_windows_ahub_compute(item: dict[str, Any]) -> bool:
    """Return True strictly for non-Windows / AHUB primary compute meters."""
    product = str(item.get("productName") or "").lower()
    sku = str(item.get("skuName") or "").lower()
    meter = str(item.get("meterName") or "").lower()
    if "windows" in product:
        return False
    for bad in EXCLUDED_COMPUTE_SUBSTRINGS:
        if bad in product or bad in sku or bad in meter:
            return False
    item_type = str(item.get("type") or "")
    if item_type == "Consumption":
        return str(item.get("unitOfMeasure") or "") == "1 Hour"
    if item_type == "Reservation":
        return str(item.get("reservationTerm") or "") in ("1 Year", "3 Years")
    return False


def is_windows_payg_compute(item: dict[str, Any]) -> bool:
    """Return True strictly for Windows PAYG Consumption VM compute meters."""
    product = str(item.get("productName") or "").lower()
    sku = str(item.get("skuName") or "").lower()
    meter = str(item.get("meterName") or "").lower()
    if "windows" not in product:
        return False
    for bad in EXCLUDED_COMPUTE_SUBSTRINGS:
        if bad in product or bad in sku or bad in meter:
            return False
    return str(item.get("type") or "") == "Consumption" and str(item.get("unitOfMeasure") or "") == "1 Hour"


def convert_reservation_to_hourly(upfront_price: float, term: str, max_sanity: float = DEFAULT_MAX_SANITY) -> float:
    """Azure Retail Prices API returns FULL 1Y/3Y upfront total even when unitOfMeasure == '1 Hour'."""
    val = validate_price(upfront_price, max_sanity * HOURS_3Y, f"reservation:{term}")
    if term == "1 Year":
        return round(val / HOURS_1Y, 6)
    if term == "3 Years":
        return round(val / HOURS_3Y, 6)
    raise ValueError(f"Unsupported reservation term: {term!r}")


def make_priced_meter(value: float, billing_unit: str, price_semantics: str) -> dict[str, Any]:
    """Build a canonical priced oneOf meter wrapper."""
    if billing_unit not in PRICED_BILLING_UNITS:
        raise ValueError(f"Invalid billingUnit: {billing_unit!r}")
    if price_semantics not in PRICED_SEMANTICS:
        raise ValueError(f"Invalid priceSemantics: {price_semantics!r}")
    val = validate_price(value, DEFAULT_MAX_SANITY * HOURS_3Y, "meter.value")
    return {
        "value": val,
        "billingUnit": billing_unit,
        "priceSemantics": price_semantics,
    }


def make_unpriced_meter(status: str, reason: str) -> dict[str, Any]:
    """Build a canonical fail-closed unpriced oneOf meter wrapper."""
    if status not in UNPRICED_STATUSES:
        raise ValueError(f"Invalid unpriced status: {status!r}")
    if not isinstance(reason, str) or not reason.strip():
        raise ValueError("Unpriced meter reason must be a non-empty string")
    return {
        "status": status,
        "reason": reason,
    }


def is_unpriced_wrapper(obj: Any) -> bool:
    """Return True if obj looks like an unpriced oneOf status wrapper."""
    return isinstance(obj, dict) and "status" in obj and "value" not in obj


def validate_one_of_meter(
    obj: Any,
    label: str,
    *,
    max_sanity: float = DEFAULT_MAX_SANITY,
    expected_unit: str | None = None,
    expected_semantics: str | None = None,
    allow_upfront_range: bool = False,
) -> list[str]:
    """Validate a strict oneOf meter wrapper (priced OR fail-closed status)."""
    if not isinstance(obj, dict):
        return [f"{label}: expected oneOf meter object, got {type(obj).__name__}"]

    has_value = "value" in obj
    has_status = "status" in obj
    if has_value == has_status:
        return [f"{label}: oneOf meter must contain exactly one of 'value' or 'status'"]

    if has_value:
        allowed = {"value", "billingUnit", "priceSemantics"}
        extra = set(obj.keys()) - allowed
        if extra:
            return [f"{label}: unexpected priced meter keys {sorted(extra)}"]
        bu = obj.get("billingUnit")
        ps = obj.get("priceSemantics")
        if bu not in PRICED_BILLING_UNITS:
            return [f"{label}: invalid meter unit"]
        if ps not in PRICED_SEMANTICS:
            return [f"{label}: invalid priceSemantics {ps!r}"]
        if expected_unit and bu != expected_unit:
            return [f"{label}: meter unit does not match expected {expected_unit!r}"]
        if expected_semantics and ps != expected_semantics:
            return [f"{label}: expected priceSemantics {expected_semantics!r}, got {ps!r}"]
        cap = max_sanity * HOURS_3Y if (allow_upfront_range or ps == "upfront-total") else max_sanity
        try:
            validate_price(obj.get("value"), cap, f"{label}.value")
        except ValueError as exc:
            return [str(exc)]
        return []

    # Unpriced fail-closed branch
    allowed = {"status", "reason"}
    extra = set(obj.keys()) - allowed
    if extra:
        return [f"{label}: unexpected unpriced meter keys {sorted(extra)}"]
    status = obj.get("status")
    if status not in UNPRICED_STATUSES:
        return [f"{label}: invalid unpriced status {status!r}"]
    if "reason" in obj:
        reason = obj["reason"]
        if not isinstance(reason, str) or not reason.strip():
            return [f"{label}: reason must be a non-empty string when present"]
    return []


def assert_no_forbidden_prefixes(items: list[dict[str, Any]], label: str = "deploySnapshot") -> None:
    """Fail closed if any intentionally omitted mandatory standing meter appears."""
    for it in items:
        mk = str(it.get("meterKey") or "")
        for pref in FORBIDDEN_METER_PREFIXES:
            if mk.startswith(pref):
                raise CatalogIntegrityError(
                    f"{label}: forbidden meter prefix {pref!r} found in {mk!r}"
                )


def _extract_vm_commitment_wrappers(
    consumption_items: list[dict[str, Any]],
    reservation_items: list[dict[str, Any]],
    cloud: str,
    max_sanity: float = DEFAULT_MAX_SANITY,
) -> dict[str, dict[str, Any]]:
    """Extract canonical oneOf wrappers for VM PAYG, SP (commercial only), and RI totals."""
    out: dict[str, dict[str, Any]] = {}

    ahb_candidates: list[float] = []
    win_candidates: list[float] = []
    sp1_candidates: list[float] = []
    sp3_candidates: list[float] = []

    for it in consumption_items:
        if is_non_windows_ahub_compute(it):
            rp = it.get("retailPrice")
            if rp is not None:
                val = validate_price(rp, max_sanity, "vm:Consumption:ahb")
                if val > 0.0:
                    ahb_candidates.append(round(val, 6))
            if cloud == "commercial":
                sp_list = it.get("savingsPlan")
                if isinstance(sp_list, list):
                    for entry in sp_list:
                        if not isinstance(entry, dict):
                            continue
                        term = str(entry.get("term") or "")
                        sp_rp = entry.get("retailPrice")
                        if sp_rp is None:
                            continue
                        sp_val = validate_price(sp_rp, max_sanity, f"savingsPlan:{term}")
                        if sp_val <= 0.0:
                            continue
                        if term == "1 Year":
                            sp1_candidates.append(round(sp_val, 6))
                        elif term == "3 Years":
                            sp3_candidates.append(round(sp_val, 6))
        elif is_windows_payg_compute(it):
            rp = it.get("retailPrice")
            if rp is not None:
                val = validate_price(rp, max_sanity, "vm:Consumption:windows")
                if val > 0.0:
                    win_candidates.append(round(val, 6))

    if ahb_candidates:
        out["ahbHourly"] = make_priced_meter(min(ahb_candidates), "perHour", "hourly")
    if win_candidates:
        out["windowsPaygHourly"] = make_priced_meter(min(win_candidates), "perHour", "hourly")

    if cloud == "usgov":
        out["sp1yHourly"] = make_unpriced_meter("unavailable", "usgov-savings-plan-not-published")
        out["sp3yHourly"] = make_unpriced_meter("unavailable", "usgov-savings-plan-not-published")
    else:
        if sp1_candidates:
            out["sp1yHourly"] = make_priced_meter(min(sp1_candidates), "perHour", "hourly")
        else:
            out["sp1yHourly"] = make_unpriced_meter("unavailable", "savings-plan-1y-not-published")
        if sp3_candidates:
            out["sp3yHourly"] = make_priced_meter(min(sp3_candidates), "perHour", "hourly")
        else:
            out["sp3yHourly"] = make_unpriced_meter("unavailable", "savings-plan-3y-not-published")

    ri1_totals: list[tuple[float, float]] = []
    ri3_totals: list[tuple[float, float]] = []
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
        upfront = round(float(rp), 6)
        if term == "1 Year":
            ri1_totals.append((hourly, upfront))
        elif term == "3 Years":
            ri3_totals.append((hourly, upfront))

    if ri1_totals:
        _, best_upfront = min(ri1_totals, key=lambda pair: pair[0])
        out["ri1yTotal"] = make_priced_meter(best_upfront, "perTermUpfront", "upfront-total")
    else:
        out["ri1yTotal"] = make_unpriced_meter("unavailable", "reservation-1y-not-published")

    if ri3_totals:
        _, best_upfront = min(ri3_totals, key=lambda pair: pair[0])
        out["ri3yTotal"] = make_priced_meter(best_upfront, "perTermUpfront", "upfront-total")
    else:
        out["ri3yTotal"] = make_unpriced_meter("unavailable", "reservation-3y-not-published")

    return out


class _RequestBudget:
    """Tracks live API request count and elapsed wall-clock budget."""

    def __init__(
        self,
        max_requests: int = MAX_LIVE_PRICE_REQUESTS,
        budget_seconds: float = LIVE_PRICE_BUDGET_SECONDS,
    ) -> None:
        self.max_requests = max_requests
        self.budget_seconds = budget_seconds
        self.requests_used = 0
        self.started_at = time.monotonic()

    def consume(self) -> None:
        elapsed = time.monotonic() - self.started_at
        if elapsed > self.budget_seconds:
            raise PricingFetchError(
                f"Live pricing budget exceeded ({elapsed:.1f}s > {self.budget_seconds:.1f}s)"
            )
        if self.requests_used >= self.max_requests:
            raise PricingFetchError(
                f"Live pricing request cap exceeded ({self.requests_used} >= {self.max_requests})"
            )
        self.requests_used += 1


def _build_no_redirect_opener(opener: urllib.request.OpenerDirector | None = None) -> urllib.request.OpenerDirector:
    if opener is not None:
        return opener
    return urllib.request.build_opener(_NoRedirectHandler())


def fetch_paginated_prices(
    api_version: str,
    odata_filter: str,
    *,
    max_pages: int = MAX_LIVE_PRICE_PAGES,
    timeout_seconds: int = TIMEOUT_SECONDS,
    max_bytes: int = MAX_RESPONSE_BYTES,
    budget: _RequestBudget | None = None,
    opener: urllib.request.OpenerDirector | None = None,
    sleep_fn: Any = time.sleep,
) -> list[dict[str, Any]]:
    """Fetch paginated items from prices.azure.com with strict host, redirect, size, and budget guards."""
    params = urllib.parse.urlencode({"api-version": api_version, "$filter": odata_filter})
    url = f"{PUBLIC_PRICES_ENDPOINT}?{params}"
    active_opener = _build_no_redirect_opener(opener)
    active_budget = budget or _RequestBudget()
    items: list[dict[str, Any]] = []

    for page_idx in range(max_pages):
        validate_allowed_pricing_url(url)
        raw: bytes | None = None
        for attempt in range(4):
            active_budget.consume()
            req = urllib.request.Request(
                url,
                headers={"Accept": "application/json", "User-Agent": "avd-ops-pricing-catalog/1.0"},
            )
            try:
                with active_opener.open(req, timeout=timeout_seconds) as resp:
                    status_code = getattr(resp, "status", None)
                    if status_code is not None and 300 <= int(status_code) < 400:
                        raise PricingFetchError(f"Refusing redirect status {status_code} from {url!r}")
                    chunk = resp.read(max_bytes + 1)
                    if len(chunk) > max_bytes:
                        raise PricingFetchError(f"Response exceeded {max_bytes} byte cap for {url!r}")
                    raw = chunk
                break
            except urllib.error.HTTPError as exc:
                if 300 <= exc.code < 400:
                    raise PricingFetchError(f"Refusing HTTP redirect ({exc.code}) for {url!r}") from exc
                if exc.code == 429 and attempt < 3:
                    retry_after = exc.headers.get("Retry-After") if exc.headers else None
                    wait_s = (
                        min(15.0, float(retry_after))
                        if retry_after and retry_after.isdigit()
                        else (2.0 ** (attempt + 1))
                    )
                    sleep_fn(wait_s)
                    continue
                raise PricingFetchError(f"HTTP {exc.code} fetching {url!r}") from exc
            except urllib.error.URLError as exc:
                raise PricingFetchError(f"Network error fetching {url!r}: {exc}") from exc

        if raw is None:
            raise PricingFetchError(f"No response received for {url!r}")
        try:
            payload = json.loads(raw.decode("utf-8"), parse_constant=_reject_json_constant)
        except (UnicodeDecodeError, json.JSONDecodeError, CatalogIntegrityError) as exc:
            raise PricingFetchError(f"Invalid Retail Prices JSON payload: {exc}") from exc
        if not isinstance(payload, dict):
            raise PricingFetchError("Unexpected Retail Prices payload shape: expected object")
        page_items = payload.get("Items")
        if not isinstance(page_items, list):
            raise PricingFetchError("Unexpected Retail Prices payload shape: missing Items[]")
        items.extend(x for x in page_items if isinstance(x, dict))

        nxt = payload.get("NextPageLink")
        if not nxt:
            break
        nxt_str = str(nxt)
        validate_allowed_pricing_url(nxt_str)
        url = nxt_str
        if page_idx + 1 < max_pages:
            sleep_fn(0.6)

    return items


def build_lock_document(
    catalog: dict[str, Any],
    raw_bytes: bytes,
    catalog_rel_path: str = "data/pricing/retail-catalog.snapshot.json",
) -> dict[str, Any]:
    """Build external lockfile payload over exact raw LF UTF-8 catalog bytes."""
    return {
        "schema": "avd-pricing-catalog-lock/v1",
        "catalogPath": catalog_rel_path,
        "catalogVersion": str(catalog["catalogVersion"]),
        "pricedAtUtc": str(catalog["pricedAtUtc"]),
        "rawLfSha256": compute_raw_lf_sha256(raw_bytes),
        "bytes": len(raw_bytes),
    }


def _assert_safe_regular_file(path: Path, max_bytes: int, label: str) -> None:
    """Reject symlinks (target or existing ancestors), non-regular files, and oversized files before reading."""
    raw_p = Path(os.path.abspath(str(path)))
    for candidate in (raw_p, *raw_p.parents):
        if candidate == candidate.anchor or str(candidate) == candidate.anchor:
            continue
        if candidate.is_symlink() or os.path.islink(str(candidate)):
            raise CatalogIntegrityError(f"Symlink rejected for {label}: {candidate}")
    try:
        st = raw_p.lstat()
    except OSError as exc:
        raise CatalogIntegrityError(f"{label} not found or unreadable: {path}") from exc
    if not stat.S_ISREG(st.st_mode):
        raise CatalogIntegrityError(f"Non-regular file rejected for {label}: {path}")
    if st.st_size > max_bytes:
        raise CatalogIntegrityError(
            f"{label} size {st.st_size} exceeds cap {max_bytes}: {path}"
        )


def validate_catalog_lock(
    catalog_path: Path,
    lock_path: Path,
) -> tuple[bytes, dict[str, Any]]:
    """Verify raw LF-UTF-8 byte length and SHA-256 against external lockfile BEFORE json.loads()."""
    _assert_safe_regular_file(lock_path, MAX_LOCK_BYTES, "lockfile")
    _assert_safe_regular_file(catalog_path, MAX_CATALOG_BYTES, "catalog file")

    lock_obj = parse_json_strict(lock_path.read_bytes(), label=str(lock_path.name))
    if not isinstance(lock_obj, dict):
        raise CatalogIntegrityError("Lockfile must be a JSON object")
    extra = set(lock_obj.keys()) - ALLOWED_LOCK_KEYS
    missing = ALLOWED_LOCK_KEYS - set(lock_obj.keys())
    if extra:
        raise CatalogIntegrityError(f"Lockfile has unexpected keys: {sorted(extra)}")
    if missing:
        raise CatalogIntegrityError(f"Lockfile missing required keys: {sorted(missing)}")
    if lock_obj.get("schema") != "avd-pricing-catalog-lock/v1":
        raise CatalogIntegrityError(f"Unexpected lockfile schema: {lock_obj.get('schema')!r}")
    expected_sha = lock_obj.get("rawLfSha256")
    if not isinstance(expected_sha, str) or not SHA256_RE.fullmatch(expected_sha):
        raise CatalogIntegrityError(f"Invalid lockfile rawLfSha256: {expected_sha!r}")
    expected_bytes = lock_obj.get("bytes")
    if isinstance(expected_bytes, bool) or not isinstance(expected_bytes, int) or expected_bytes < 0:
        raise CatalogIntegrityError(f"Invalid lockfile bytes field: {expected_bytes!r}")

    # Pre-parse integrity verification on raw bytes.
    raw_bytes = catalog_path.read_bytes()
    actual_sha = compute_raw_lf_sha256(raw_bytes)
    if len(raw_bytes) != expected_bytes:
        raise CatalogIntegrityError(
            f"Catalog byte length mismatch: expected {expected_bytes}, got {len(raw_bytes)}"
        )
    if actual_sha != expected_sha:
        raise CatalogIntegrityError(
            f"Catalog rawLfSha256 mismatch: expected {expected_sha}, got {actual_sha}"
        )
    return raw_bytes, lock_obj


def _validate_nonneg_number(value: Any, label: str, max_sanity: float = DEFAULT_MAX_SANITY) -> list[str]:
    try:
        validate_price(value, max_sanity, label)
        return []
    except ValueError as exc:
        return [str(exc)]


def validate_catalog_structure(
    catalog: dict[str, Any],
    *,
    now_utc: datetime | None = None,
    lock_obj: dict[str, Any] | None = None,
    max_sanity: float = DEFAULT_MAX_SANITY,
) -> list[str]:
    """Validate avd-pricing-catalog/v1 schema, oneOf wrappers, US Gov invariants, and optional clock."""
    errors: list[str] = []
    if not isinstance(catalog, dict):
        return ["Catalog root must be a JSON object"]

    if "rawLfSha256" in catalog:
        errors.append("rawLfSha256 must NEVER be embedded inside retail-catalog.snapshot.json")

    missing = REQUIRED_TOP_LEVEL_KEYS - set(catalog.keys())
    if missing:
        errors.append(f"Catalog missing required top-level keys: {sorted(missing)}")

    if catalog.get("schema") != "avd-pricing-catalog/v1":
        errors.append(f"Unexpected schema: {catalog.get('schema')!r}")

    version = catalog.get("catalogVersion")
    if not isinstance(version, str) or not SEMVER_RE.fullmatch(version):
        errors.append(f"Invalid catalogVersion SemVer: {version!r}")

    priced_at_str = catalog.get("pricedAtUtc")
    priced_at_dt: datetime | None = None
    try:
        priced_at_dt = parse_iso_utc(str(priced_at_str), "pricedAtUtc")
    except CatalogIntegrityError as exc:
        errors.append(str(exc))

    warn_days = catalog.get("snapshotWarnDays")
    if isinstance(warn_days, bool) or warn_days != DEFAULT_SNAPSHOT_WARN_DAYS:
        errors.append(f"snapshotWarnDays must be {DEFAULT_SNAPSHOT_WARN_DAYS}, got {warn_days!r}")

    ttl_min = catalog.get("livePriceTtlMinutes")
    if isinstance(ttl_min, bool) or ttl_min != DEFAULT_LIVE_PRICE_TTL_MINUTES:
        errors.append(f"livePriceTtlMinutes must be {DEFAULT_LIVE_PRICE_TTL_MINUTES}, got {ttl_min!r}")

    if catalog.get("currencyCode") != "USD":
        errors.append(f"currencyCode must be 'USD', got {catalog.get('currencyCode')!r}")

    h_ann = catalog.get("hoursPerMonthAnnualized")
    if isinstance(h_ann, bool) or h_ann != HOURS_PER_MONTH_ANNUALIZED:
        errors.append(f"hoursPerMonthAnnualized must be {HOURS_PER_MONTH_ANNUALIZED}, got {h_ann!r}")

    h_ceil = catalog.get("hoursPerMonthCeiling")
    if isinstance(h_ceil, bool) or h_ceil != HOURS_PER_MONTH_CEILING:
        errors.append(f"hoursPerMonthCeiling must be {HOURS_PER_MONTH_CEILING}, got {h_ceil!r}")

    if lock_obj is not None:
        if lock_obj.get("catalogVersion") != version:
            errors.append(
                f"Lockfile catalogVersion {lock_obj.get('catalogVersion')!r} != catalog {version!r}"
            )
        if lock_obj.get("pricedAtUtc") != priced_at_str:
            errors.append(
                f"Lockfile pricedAtUtc {lock_obj.get('pricedAtUtc')!r} != catalog {priced_at_str!r}"
            )

    if now_utc is not None and priced_at_dt is not None and isinstance(warn_days, int) and not isinstance(warn_days, bool):
        elapsed_days = (now_utc - priced_at_dt).total_seconds() / 86400.0
        if elapsed_days < 0.0:
            errors.append(f"Clock skew detected: pricedAtUtc is in the future (elapsed_days={elapsed_days:.2f})")
        elif elapsed_days > float(warn_days):
            errors.append(f"Stale pricing catalog: elapsed_days={elapsed_days:.2f} > snapshotWarnDays={warn_days}")

    price_sources = catalog.get("priceSources")
    if not isinstance(price_sources, dict):
        errors.append("priceSources must be an object")
    else:
        if price_sources.get("retailPricesApiVersion") != RETAIL_PRICES_API_VERSION:
            errors.append(
                f"priceSources.retailPricesApiVersion must be {RETAIL_PRICES_API_VERSION!r}"
            )
        if price_sources.get("endpoint") != PUBLIC_PRICES_ENDPOINT:
            errors.append(f"priceSources.endpoint must be {PUBLIC_PRICES_ENDPOINT!r}")

    regions = catalog.get("regions")
    if not isinstance(regions, dict) or not regions:
        errors.append("regions must be a non-empty object")
    else:
        for region_id, reg_data in regions.items():
            if not isinstance(region_id, str) or ":" not in region_id:
                errors.append(f"Invalid region key {region_id!r}: expected '<cloud>:<region>'")
                continue
            cloud, region_slug = region_id.split(":", 1)
            if cloud not in ("commercial", "usgov"):
                errors.append(f"{region_id}: invalid cloud key {cloud!r}")
            if not ALLOW_REGION_RE.fullmatch(region_slug):
                errors.append(f"{region_id}: invalid region name {region_slug!r}")
            if not isinstance(reg_data, dict):
                errors.append(f"{region_id}: region entry must be an object")
                continue
            errors.extend(_validate_region_entry(region_id, cloud, region_slug, reg_data, max_sanity))

    presets = catalog.get("forPresetQuantities")
    if not isinstance(presets, dict):
        errors.append("forPresetQuantities must be an object")
    else:
        missing_presets = REQUIRED_FOR_PRESETS - set(presets.keys())
        if missing_presets:
            errors.append(f"forPresetQuantities missing required presets: {sorted(missing_presets)}")

    interr = catalog.get("interrogationDefaults")
    if not isinstance(interr, dict):
        errors.append("interrogationDefaults must be an object")
    else:
        missing_ik = REQUIRED_INTERROGATION_KEYS - set(interr.keys())
        if missing_ik:
            errors.append(f"interrogationDefaults missing keys: {sorted(missing_ik)}")
        for num_k in (
            "d8adsV5HourlyUsd",
            "d4adsV5ProxyHourlyUsd",
            "p10OsDiskMonthlyUsd",
            "premiumFilesV1PerGibMonthlyUsd",
            "activeHoursPerMonth",
            "pooledSessionsPerHost",
            "pooledMinHosts",
            "pooledHeadroomRatio",
            "profileBaseGibPerUser",
            "profilePackingFactor",
            "filesV1MinGib",
            "freshnessDays",
        ):
            if num_k in interr:
                errors.extend(_validate_nonneg_number(interr[num_k], f"interrogationDefaults.{num_k}", max_sanity))

    deploy_items = catalog.get("deploySnapshotItems")
    if not isinstance(deploy_items, list) or not deploy_items:
        errors.append("deploySnapshotItems must be a non-empty list")
    else:
        for idx, it in enumerate(deploy_items):
            if not isinstance(it, dict):
                errors.append(f"deploySnapshotItems[{idx}] must be an object")
                continue
            mk = str(it.get("meterKey") or "")
            errors.extend(_validate_nonneg_number(it.get("retailPrice"), f"deploySnapshotItems[{idx}]({mk}).retailPrice", max_sanity))
            cr = it.get("commitmentRates")
            if isinstance(cr, dict):
                if it.get("cloud") == "usgov" and ("sp1yHourly" in cr or "sp3yHourly" in cr):
                    errors.append(f"deploySnapshotItems[{idx}]({mk}): US Gov must not declare SP rates")
                for ck, cv in cr.items():
                    errors.extend(_validate_nonneg_number(cv, f"deploySnapshotItems[{idx}]({mk}).{ck}", max_sanity))

    return errors


def _validate_region_entry(
    region_id: str,
    cloud: str,
    region_slug: str,
    reg_data: dict[str, Any],
    max_sanity: float,
) -> list[str]:
    errors: list[str] = []

    vms = reg_data.get("vms")
    if vms is not None:
        if not isinstance(vms, dict):
            errors.append(f"{region_id}.vms must be an object")
        else:
            for sku, vm in vms.items():
                if not isinstance(vm, dict):
                    errors.append(f"{region_id}.vms.{sku}: must be an object")
                    continue
                if cloud == "usgov":
                    if vm.get("ephemeralOsEligible") is not False:
                        errors.append(f"{region_id}.vms.{sku}: ephemeralOsEligible must be False in US Gov")
                    for commitment_field in ("sp1yHourly", "sp3yHourly"):
                        sp_val = vm.get(commitment_field)
                        if not is_unpriced_wrapper(sp_val) or sp_val.get("status") != "unavailable":
                            errors.append(
                                f"{region_id}.vms.{sku}.{commitment_field}: US Gov must be {{'status': 'unavailable', ...}}"
                            )
                for meter_field, bu, ps, allow_upfront in (
                    ("ahbHourly", "perHour", "hourly", False),
                    ("windowsPaygHourly", "perHour", "hourly", False),
                    ("sp1yHourly", "perHour", "hourly", False),
                    ("sp3yHourly", "perHour", "hourly", False),
                    ("ri1yTotal", "perTermUpfront", "upfront-total", True),
                    ("ri3yTotal", "perTermUpfront", "upfront-total", True),
                ):
                    if meter_field in vm:
                        errors.extend(
                            validate_one_of_meter(
                                vm[meter_field],
                                f"{region_id}.vms.{sku}.{meter_field}",
                                max_sanity=max_sanity,
                                expected_unit=bu,
                                expected_semantics=ps,
                                allow_upfront_range=allow_upfront,
                            )
                        )
                if not isinstance(vm.get("ephemeralOsEligible"), bool):
                    errors.append(f"{region_id}.vms.{sku}.ephemeralOsEligible must be a boolean")

    disks = reg_data.get("osDisksMonthly")
    if disks is not None:
        if not isinstance(disks, dict):
            errors.append(f"{region_id}.osDisksMonthly must be an object")
        else:
            for d_sku, d_val in disks.items():
                if d_sku == "S10_LRS" and isinstance(d_val, dict) and "meter" in d_val:
                    errors.extend(
                        validate_one_of_meter(
                            d_val["meter"],
                            f"{region_id}.osDisksMonthly.{d_sku}.meter",
                            max_sanity=max_sanity,
                            expected_unit="perMonth",
                            expected_semantics="monthly",
                        )
                    )
                else:
                    errors.extend(
                        validate_one_of_meter(
                            d_val,
                            f"{region_id}.osDisksMonthly.{d_sku}",
                            max_sanity=max_sanity,
                            expected_unit="perMonth",
                            expected_semantics="monthly",
                        )
                    )

    net = reg_data.get("networkAndStanding")
    if net is not None:
        if not isinstance(net, dict):
            errors.append(f"{region_id}.networkAndStanding must be an object")
        else:
            for mk, mv in net.items():
                errors.extend(
                    validate_one_of_meter(mv, f"{region_id}.networkAndStanding.{mk}", max_sanity=max_sanity)
                )

    w365 = reg_data.get("windows365Monthly")
    if w365 is not None:
        if cloud == "usgov":
            if is_unpriced_wrapper(w365):
                errors.extend(validate_one_of_meter(w365, f"{region_id}.windows365Monthly", max_sanity=max_sanity))
                if w365.get("status") != "quote-required":
                    errors.append(f"{region_id}.windows365Monthly: US Gov must have status 'quote-required'")
            elif isinstance(w365, dict):
                for ed, ed_val in w365.items():
                    if not is_unpriced_wrapper(ed_val) or ed_val.get("status") != "quote-required":
                        errors.append(
                            f"{region_id}.windows365Monthly.{ed}: US Gov must be {{'status': 'quote-required', ...}}"
                        )
            else:
                errors.append(f"{region_id}.windows365Monthly: US Gov must be quote-required wrapper")
        elif isinstance(w365, dict):
            if is_unpriced_wrapper(w365):
                errors.extend(validate_one_of_meter(w365, f"{region_id}.windows365Monthly", max_sanity=max_sanity))
            else:
                for ed, ed_val in w365.items():
                    if is_unpriced_wrapper(ed_val):
                        errors.extend(validate_one_of_meter(ed_val, f"{region_id}.windows365Monthly.{ed}", max_sanity=max_sanity))
                    elif isinstance(ed_val, dict):
                        for sku_field, sku_v in ed_val.items():
                            if sku_field in ("maxUsersPerLicense", "notes", "burstDayQuota", "burstOverageNote", "ancNote", "mhnEgressNote"):
                                continue
                            errors.extend(
                                validate_one_of_meter(
                                    sku_v,
                                    f"{region_id}.windows365Monthly.{ed}.{sku_field}",
                                    max_sanity=max_sanity,
                                    expected_unit="perMonth",
                                    expected_semantics="monthly",
                                )
                            )

    ext = reg_data.get("externalUserAccessMonthly")
    if ext is not None:
        if cloud == "usgov":
            if is_unpriced_wrapper(ext):
                errors.extend(validate_one_of_meter(ext, f"{region_id}.externalUserAccessMonthly", max_sanity=max_sanity))
                if ext.get("status") != "unavailable":
                    errors.append(f"{region_id}.externalUserAccessMonthly: US Gov must have status 'unavailable'")
            elif isinstance(ext, dict):
                for ek, ev in ext.items():
                    if not is_unpriced_wrapper(ev) or ev.get("status") != "unavailable":
                        errors.append(
                            f"{region_id}.externalUserAccessMonthly.{ek}: US Gov must be {{'status': 'unavailable', ...}}"
                        )
            else:
                errors.append(f"{region_id}.externalUserAccessMonthly: US Gov must be unavailable wrapper")
        elif isinstance(ext, dict):
            if is_unpriced_wrapper(ext):
                errors.extend(validate_one_of_meter(ext, f"{region_id}.externalUserAccessMonthly", max_sanity=max_sanity))
            else:
                for ek, ev in ext.items():
                    errors.extend(
                        validate_one_of_meter(
                            ev,
                            f"{region_id}.externalUserAccessMonthly.{ek}",
                            max_sanity=max_sanity,
                            expected_unit="perMonth",
                            expected_semantics="monthly",
                        )
                    )

    hybrid = reg_data.get("hybridAndLocal")
    if hybrid is not None:
        if not isinstance(hybrid, dict):
            errors.append(f"{region_id}.hybridAndLocal must be an object")
        else:
            for hk, hv in hybrid.items():
                if hk == "notes":
                    continue
                if not is_unpriced_wrapper(hv) or hv.get("status") != "quote-required":
                    errors.append(
                        f"{region_id}.hybridAndLocal.{hk}: must be fail-closed {{'status': 'quote-required', ...}}"
                    )
                errors.extend(validate_one_of_meter(hv, f"{region_id}.hybridAndLocal.{hk}", max_sanity=max_sanity))

    prof = reg_data.get("profileStorage")
    if prof is not None and isinstance(prof, dict):
        anf = prof.get("anf")
        if isinstance(anf, dict):
            for tier_k in ("standard", "premium", "ultra", "flexible", "flexibleThroughput"):
                if tier_k in anf:
                    tier_v = anf[tier_k]
                    if not isinstance(tier_v, dict):
                        errors.append(
                            f"{region_id}.profileStorage.anf.{tier_k}: expected oneOf meter object, got {type(tier_v).__name__}"
                        )
                    else:
                        errors.extend(
                            validate_one_of_meter(
                                tier_v,
                                f"{region_id}.profileStorage.anf.{tier_k}",
                                max_sanity=max_sanity,
                                expected_unit="perHour",
                                expected_semantics="hourly",
                            )
                        )
        for storage_family, pval in prof.items():
            if storage_family == "anf":
                continue
            if isinstance(pval, dict):
                for meter_field, mval in pval.items():
                    if meter_field in ("gibMonthUsd", "gibHourUsd", "iopsHourUsd", "throughputMibpsHourUsd"):
                        if isinstance(mval, dict):
                            errors.extend(validate_one_of_meter(mval, f"{region_id}.profileStorage.{storage_family}.{meter_field}", max_sanity=max_sanity))
                        else:
                            errors.extend(_validate_nonneg_number(mval, f"{region_id}.profileStorage.{storage_family}.{meter_field}", max_sanity))
                if storage_family.startswith("filesProvisionedV2Ssd"):
                    expected_baseline = {
                        "freeIopsBase": 3000,
                        "freeIopsPerGiB": 0,
                        "freeThroughputBaseMibps": 100,
                        "freeThroughputPerGiBMibps": 0,
                    }
                elif storage_family.startswith("filesProvisionedV2Hdd"):
                    expected_baseline = {
                        "freeIopsBase": 0,
                        "freeIopsPerGiB": 0,
                        "freeThroughputBaseMibps": 0,
                        "freeThroughputPerGiBMibps": 0,
                    }
                else:
                    expected_baseline = None
                if expected_baseline is not None:
                    for bk, bv in expected_baseline.items():
                        actual = pval.get(bk)
                        if isinstance(actual, bool) or actual != bv:
                            errors.append(
                                f"{region_id}.profileStorage.{storage_family}.{bk}: expected {bv}, got {actual!r}"
                            )

    return errors


def emit_deploy_snapshot(
    catalog: dict[str, Any],
    deploy_snapshot_path: Path,
    *,
    deploy_lock_path: Path | None = None,
) -> dict[str, Any]:
    """Emit FORBIDDEN_METER_PREFIXES-stripped federalavd-retail-prices/v1 compatibility snapshot."""
    meta = catalog.get("deploySnapshotMeta") or {}
    raw_items = catalog.get("deploySnapshotItems")
    if not isinstance(raw_items, list):
        raise CatalogIntegrityError("Catalog missing deploySnapshotItems list")

    filtered_items: list[dict[str, Any]] = []
    for item in raw_items:
        if not isinstance(item, dict):
            continue
        mk = str(item.get("meterKey") or "")
        if any(mk.startswith(pref) for pref in FORBIDDEN_METER_PREFIXES):
            continue
        entry = json.loads(json.dumps(item))
        if entry.get("cloud") == "usgov" and isinstance(entry.get("commitmentRates"), dict):
            entry["commitmentRates"].pop("sp1yHourly", None)
            entry["commitmentRates"].pop("sp3yHourly", None)
            if not entry["commitmentRates"]:
                entry.pop("commitmentRates", None)
        filtered_items.append(entry)

    assert_no_forbidden_prefixes(filtered_items, label="emit_deploy_snapshot")

    snapshot = {
        "schema": "federalavd-retail-prices/v1",
        "pricedAtUtc": str(meta.get("pricedAtUtc") or catalog["pricedAtUtc"]),
        "snapshotWarnDays": int(meta.get("snapshotWarnDays") or catalog["snapshotWarnDays"]),
        "currencyCode": str(meta.get("currencyCode") or catalog["currencyCode"]),
        "priceSource": str(meta.get("priceSource") or "azure-retail-prices-api-and-usgov-pin"),
        "regionScope": list(meta.get("regionScope") or ["eastus2", "centralus", "Global", "usgovvirginia"]),
        "notes": str(
            meta.get("notes")
            or "Generated from data/pricing/retail-catalog.snapshot.json via refresh_pricing_catalog.py --emit-deploy-snapshot."
        ),
        "items": filtered_items,
    }
    raw_bytes = write_lf_utf8(deploy_snapshot_path, snapshot)
    target_lock = deploy_lock_path
    if target_lock is None and deploy_snapshot_path.resolve() == DEFAULT_DEPLOY_SNAPSHOT_PATH.resolve():
        target_lock = DEFAULT_DEPLOY_LOCK_PATH
    if target_lock is not None:
        lock_doc = {
            "schema": "avd-pricing-catalog-lock/v1",
            "catalogPath": _catalog_rel_path(deploy_snapshot_path),
            "pricedAtUtc": str(snapshot["pricedAtUtc"]),
            "rawLfSha256": compute_raw_lf_sha256(raw_bytes),
            "bytes": len(raw_bytes),
        }
        write_lf_utf8(target_lock, lock_doc)
    return snapshot


def refresh_catalog(
    catalog: dict[str, Any],
    *,
    api_version: str = RETAIL_PRICES_API_VERSION,
    max_sanity: float = DEFAULT_MAX_SANITY,
    fixture_data: dict[str, Any] | None = None,
    update_timestamp: bool = True,
    now_utc: datetime | None = None,
) -> dict[str, Any]:
    """Refresh VM pricing entries from offline fixture or live Azure Retail Prices API."""
    out = json.loads(json.dumps(catalog))
    budget = _RequestBudget()

    regions = out.get("regions") or {}
    for region_id, reg_data in regions.items():
        if not isinstance(reg_data, dict) or ":" not in region_id:
            continue
        cloud, region_slug = region_id.split(":", 1)
        vms = reg_data.get("vms")
        if not isinstance(vms, dict):
            continue
        for sku, vm in vms.items():
            if not isinstance(vm, dict):
                continue
            meter_key = f"vm:{sku}"
            if fixture_data is not None:
                fkey = f"{cloud}/{region_slug}/{meter_key}"
                if fkey not in fixture_data:
                    continue
                entry = fixture_data[fkey] or {}
                cons_items = entry.get("Consumption") or []
                res_items = entry.get("Reservation") or []
            else:
                cons_items = fetch_paginated_prices(
                    api_version,
                    build_vm_odata_filter(region_slug, sku, "Consumption"),
                    budget=budget,
                )
                res_items = fetch_paginated_prices(
                    api_version,
                    build_vm_odata_filter(region_slug, sku, "Reservation"),
                    budget=budget,
                )

            wrappers = _extract_vm_commitment_wrappers(cons_items, res_items, cloud, max_sanity)
            for wk, wv in wrappers.items():
                vm[wk] = wv

            if cloud == "usgov":
                vm["ephemeralOsEligible"] = False
                vm["sp1yHourly"] = make_unpriced_meter("unavailable", "usgov-savings-plan-not-published")
                vm["sp3yHourly"] = make_unpriced_meter("unavailable", "usgov-savings-plan-not-published")

    if update_timestamp:
        stamp_dt = now_utc if now_utc is not None else datetime.now(UTC)
        out["pricedAtUtc"] = stamp_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    elif now_utc is not None:
        out["pricedAtUtc"] = now_utc.strftime("%Y-%m-%dT%H:%M:%SZ")

    return out


def _catalog_rel_path(catalog_path: Path) -> str:
    try:
        return catalog_path.resolve().relative_to(ROOT.resolve()).as_posix()
    except ValueError:
        return catalog_path.name


def write_catalog_and_lock(
    catalog: dict[str, Any],
    catalog_path: Path,
    lock_path: Path,
    *,
    catalog_rel_path: str | None = None,
) -> dict[str, Any]:
    """Write catalog (LF UTF-8, no BOM) and matching external lockfile."""
    if "rawLfSha256" in catalog:
        raise CatalogIntegrityError("rawLfSha256 must NEVER be embedded inside catalog")
    raw_bytes = write_lf_utf8(catalog_path, catalog)
    rel_path = catalog_rel_path or _catalog_rel_path(catalog_path)
    lock_doc = build_lock_document(catalog, raw_bytes, catalog_rel_path=rel_path)
    write_lf_utf8(lock_path, lock_doc)
    return lock_doc


def _load_contract_limits() -> tuple[str, float]:
    if not CONTRACT_PATH.is_file():
        return RETAIL_PRICES_API_VERSION, DEFAULT_MAX_SANITY
    data = parse_json_strict(CONTRACT_PATH.read_bytes(), label=CONTRACT_PATH.name)
    api_version = str(data.get("retailPricesApiVersion") or RETAIL_PRICES_API_VERSION)
    max_sanity = float((data.get("safeLimits") or {}).get("maxEstimateUsdSanity") or DEFAULT_MAX_SANITY)
    return api_version, max_sanity


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Validate, refresh, or emit deploy compatibility snapshot for avd-pricing-catalog/v1."
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true", help="Offline lockfile, schema, oneOf, clock, and US Gov check.")
    mode.add_argument("--write", action="store_true", help="Fetch live or fixture prices and update catalog + lockfile.")
    mode.add_argument(
        "--emit-deploy-snapshot",
        action="store_true",
        help="Emit FORBIDDEN_METER_PREFIXES-stripped site/deploy/retail-prices.snapshot.json.",
    )
    parser.add_argument("--fixture", type=Path, help="Optional offline raw Azure Retail Prices API JSON fixture.")
    parser.add_argument("--catalog", type=Path, default=DEFAULT_CATALOG_PATH, help="Path to retail-catalog.snapshot.json.")
    parser.add_argument("--lock", type=Path, default=DEFAULT_LOCK_PATH, help="Path to retail-catalog.lock.json.")
    parser.add_argument(
        "--deploy-snapshot",
        type=Path,
        default=DEFAULT_DEPLOY_SNAPSHOT_PATH,
        help="Path to retail-prices.snapshot.json.",
    )
    parser.add_argument(
        "--deploy-lock",
        type=Path,
        default=None,
        help="Optional path to retail-prices.lock.json for --emit-deploy-snapshot.",
    )
    parser.add_argument("--now-utc", type=str, help="Optional injectable UTC clock (ISO-8601 ending in Z).")
    args = parser.parse_args(argv)

    try:
        api_version, max_sanity = _load_contract_limits()
        now_dt = parse_iso_utc(args.now_utc, "--now-utc") if args.now_utc else None
    except CatalogIntegrityError as exc:
        print(f"RESULT FAIL {exc}", file=sys.stderr)
        return 1

    if args.check:
        try:
            raw_bytes, lock_obj = validate_catalog_lock(args.catalog, args.lock)
            catalog = parse_json_strict(raw_bytes, label=args.catalog.name)
        except CatalogIntegrityError as exc:
            print(f"RESULT FAIL {exc}", file=sys.stderr)
            return 1
        errs = validate_catalog_structure(catalog, now_utc=now_dt, lock_obj=lock_obj, max_sanity=max_sanity)
        if errs:
            for e in errs:
                print(f"RESULT FAIL {e}", file=sys.stderr)
            return 1
        reg_count = len(catalog.get("regions") or {})
        item_count = len(catalog.get("deploySnapshotItems") or [])
        print(
            f"RESULT PASS {args.catalog.name} "
            f"({reg_count} regions, {item_count} deploy items, lock verified: {lock_obj['rawLfSha256']})"
        )
        return 0

    if args.emit_deploy_snapshot:
        try:
            raw_bytes, lock_obj = validate_catalog_lock(args.catalog, args.lock)
            catalog = parse_json_strict(raw_bytes, label=args.catalog.name)
            errs = validate_catalog_structure(catalog, now_utc=now_dt, lock_obj=lock_obj, max_sanity=max_sanity)
            if errs:
                for e in errs:
                    print(f"RESULT FAIL {e}", file=sys.stderr)
                return 1
            snapshot = emit_deploy_snapshot(catalog, args.deploy_snapshot, deploy_lock_path=args.deploy_lock)
        except CatalogIntegrityError as exc:
            print(f"RESULT FAIL {exc}", file=sys.stderr)
            return 1
        print(
            f"RESULT PASS emitted {args.deploy_snapshot.name} "
            f"({len(snapshot['items'])} items, forbidden prefixes stripped)"
        )
        return 0

    # --write mode
    try:
        _assert_safe_regular_file(args.catalog, MAX_CATALOG_BYTES, "catalog file")
        catalog = parse_json_strict(args.catalog.read_bytes(), label=args.catalog.name)
    except (OSError, CatalogIntegrityError) as exc:
        print(f"RESULT FAIL loading catalog: {exc}", file=sys.stderr)
        return 1

    fixture_data: dict[str, Any] | None = None
    if args.fixture is not None:
        try:
            fixture_data = parse_json_strict(args.fixture.read_bytes(), label=args.fixture.name)
        except (OSError, CatalogIntegrityError) as exc:
            print(f"RESULT FAIL loading fixture: {exc}", file=sys.stderr)
            return 2
        if not isinstance(fixture_data, dict):
            print("RESULT FAIL fixture must be a JSON object", file=sys.stderr)
            return 2

    try:
        updated = refresh_catalog(
            catalog,
            api_version=api_version,
            max_sanity=max_sanity,
            fixture_data=fixture_data,
            update_timestamp=(fixture_data is None),
            now_utc=now_dt,
        )
    except PricingFetchError as exc:
        print(f"RESULT FAIL fetch error: {exc}", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"RESULT FAIL invalid price data: {exc}", file=sys.stderr)
        return 1

    errs = validate_catalog_structure(updated, now_utc=now_dt, max_sanity=max_sanity)
    if errs:
        for e in errs:
            print(f"RESULT FAIL {e}", file=sys.stderr)
        return 1

    try:
        lock_doc = write_catalog_and_lock(updated, args.catalog, args.lock)
    except CatalogIntegrityError as exc:
        print(f"RESULT FAIL writing catalog/lock: {exc}", file=sys.stderr)
        return 1

    print(
        f"RESULT PASS updated {args.catalog.name} and {args.lock.name} "
        f"(rawLfSha256={lock_doc['rawLfSha256']}, bytes={lock_doc['bytes']})"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
