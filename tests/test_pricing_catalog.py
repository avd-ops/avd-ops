#!/usr/bin/env python3
"""Offline unit and CLI tests for Wave 1 Track A canonical pricing catalog & lockfile (ADR 0074)."""
from __future__ import annotations

import ast
import io
import json
import subprocess
import sys
import tempfile
import unittest
import urllib.error
import urllib.request
from contextlib import redirect_stderr
from datetime import UTC, datetime
from pathlib import Path
from typing import Self
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts.deploy import refresh_retail_prices as rrp
from scripts.finops import refresh_pricing_catalog as rpc

CATALOG_PATH = ROOT / "data" / "pricing" / "retail-catalog.snapshot.json"
LOCK_PATH = ROOT / "data" / "pricing" / "retail-catalog.lock.json"
DEPLOY_SNAPSHOT_PATH = ROOT / "site" / "deploy" / "retail-prices.snapshot.json"
T7_PATH = ROOT / "scripts" / "finops" / "t7_pricing_snapshot_centralus.json"


class _FakeResponse:
    def __init__(self, body: bytes, status: int = 200) -> None:
        self._body = body
        self.status = status

    def read(self, n: int = -1) -> bytes:
        return self._body if n < 0 else self._body[:n]

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *args: object) -> bool:
        return False


class _FakeOpener:
    def __init__(self, responses: list[object]) -> None:
        self._responses = list(responses)
        self.urls: list[str] = []

    def open(self, req: urllib.request.Request, timeout: int = 20) -> _FakeResponse:
        self.urls.append(req.full_url)
        nxt = self._responses.pop(0)
        if isinstance(nxt, Exception):
            raise nxt
        assert isinstance(nxt, _FakeResponse)
        return nxt


class TestPricingCatalogLockAndClock(unittest.TestCase):
    def test_repo_catalog_lockfile_passes_preparse_and_cli(self) -> None:
        raw_bytes, lock_obj = rpc.validate_catalog_lock(CATALOG_PATH, LOCK_PATH)
        self.assertNotIn(b"\r", raw_bytes)
        self.assertEqual(len(raw_bytes), lock_obj["bytes"])
        self.assertEqual(rpc.compute_raw_lf_sha256(raw_bytes), lock_obj["rawLfSha256"])

        catalog = json.loads(raw_bytes.decode("utf-8"))
        self.assertNotIn("rawLfSha256", catalog)
        self.assertEqual(catalog["schema"], "avd-pricing-catalog/v1")
        self.assertEqual(lock_obj["schema"], "avd-pricing-catalog-lock/v1")

        # Verify retired legacy T7 snapshot is absent and all 5 historical T7 SKUs are preserved verbatim in commercial:centralus
        self.assertFalse(T7_PATH.exists())
        historical_t7_vms = {
            "Standard_D2as_v6": {"vcpu": 2, "memoryGiB": 8, "ahbHourly": 0.103, "windowsPaygHourly": 0.195, "sp1YrHourly": 0.062624, "sp3YrHourly": 0.041715, "ri1YrTotal": 469.0, "ri3YrTotal": 907.0},
            "Standard_D4as_v6": {"vcpu": 4, "memoryGiB": 16, "ahbHourly": 0.205, "windowsPaygHourly": 0.389, "sp1YrHourly": 0.12464, "sp3YrHourly": 0.083025, "ri1YrTotal": 939.0, "ri3YrTotal": 1814.0},
            "Standard_D8as_v6": {"vcpu": 8, "memoryGiB": 32, "ahbHourly": 0.41, "windowsPaygHourly": 0.778, "sp1YrHourly": 0.24928, "sp3YrHourly": 0.16605, "ri1YrTotal": 1877.0, "ri3YrTotal": 3627.0},
            "Standard_D8as_v5": {"vcpu": 8, "memoryGiB": 32, "ahbHourly": 0.389, "windowsPaygHourly": 0.757, "sp1YrHourly": 0.234956, "sp3YrHourly": 0.157545, "ri1YrTotal": 1778.0, "ri3YrTotal": 3435.0},
            "Standard_D8ads_v6": {"vcpu": 8, "memoryGiB": 32, "ahbHourly": 0.516, "windowsPaygHourly": 0.884, "sp1YrHourly": 0.312696, "sp3YrHourly": 0.208464},
        }
        cus_vms = catalog["regions"]["commercial:centralus"]["vms"]
        for sku, spec in historical_t7_vms.items():
            self.assertIn(sku, cus_vms)
            self.assertEqual(cus_vms[sku]["vcpu"], spec["vcpu"])
            self.assertEqual(cus_vms[sku]["memoryGiB"], spec["memoryGiB"])
            self.assertEqual(cus_vms[sku]["ahbHourly"]["value"], spec["ahbHourly"])
            self.assertEqual(cus_vms[sku]["windowsPaygHourly"]["value"], spec["windowsPaygHourly"])
            self.assertEqual(cus_vms[sku]["sp1yHourly"]["value"], spec["sp1YrHourly"])
            self.assertEqual(cus_vms[sku]["sp3yHourly"]["value"], spec["sp3YrHourly"])
            if "ri1YrTotal" in spec:
                self.assertEqual(cus_vms[sku]["ri1yTotal"]["value"], spec["ri1YrTotal"])
            else:
                self.assertEqual(cus_vms[sku]["ri1yTotal"]["status"], "unavailable")
            if "ri3YrTotal" in spec:
                self.assertEqual(cus_vms[sku]["ri3yTotal"]["value"], spec["ri3YrTotal"])
            else:
                self.assertEqual(cus_vms[sku]["ri3yTotal"]["status"], "unavailable")

        # Verify CLI --check passes at exact snapshot date
        rc = rpc.main(["--check", "--now-utc", "2026-12-28T12:00:00Z"])
        self.assertEqual(rc, 0)

    def test_mutated_single_byte_fails_before_json_loads(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp_cat = Path(td) / "catalog.json"
            tmp_lock = Path(td) / "catalog.lock.json"
            raw = CATALOG_PATH.read_bytes()
            tmp_cat.write_bytes(raw)
            tmp_lock.write_bytes(LOCK_PATH.read_bytes())

            # Flip one byte inside JSON (still valid whitespace or content)
            mutated = bytearray(raw)
            idx = mutated.index(b"1.0.0")
            mutated[idx] = ord("2")
            tmp_cat.write_bytes(bytes(mutated))

            real_loads = json.loads
            calls: list[str] = []

            def spy(s: str, *args: object, **kwargs: object) -> object:
                calls.append(str(s)[:120])
                return real_loads(s, *args, **kwargs)

            with mock.patch("scripts.finops.refresh_pricing_catalog.json.loads", side_effect=spy):
                rc = rpc.main(["--check", "--catalog", str(tmp_cat), "--lock", str(tmp_lock)])
            self.assertEqual(rc, 1)
            # Only deploy-contract.json and the lockfile may be parsed; catalog JSON must NOT be parsed.
            self.assertFalse(any("avd-pricing-catalog/v1" in c for c in calls), f"Catalog parsed before hash check: {calls}")
            self.assertTrue(any("avd-pricing-catalog-lock/v1" in c for c in calls))

    def test_crlf_rejected_by_lock_check(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp_cat = Path(td) / "catalog.json"
            tmp_lock = Path(td) / "catalog.lock.json"
            crlf_bytes = CATALOG_PATH.read_bytes().replace(b"\n", b"\r\n")
            tmp_cat.write_bytes(crlf_bytes)
            tmp_lock.write_bytes(LOCK_PATH.read_bytes())
            with self.assertRaises(rpc.CatalogIntegrityError):
                rpc.validate_catalog_lock(tmp_cat, tmp_lock)

    def test_clock_age_30_passes_31_and_negative_1_fail(self) -> None:
        # Catalog pricedAtUtc is 2026-12-28T00:00:00Z
        self.assertEqual(rpc.main(["--check", "--now-utc", "2027-01-27T00:00:00Z"]), 0)  # age == 30d
        for stale_ts in ("2027-01-27T00:00:01Z", "2027-01-28T00:00:00Z", "2027-01-28T00:00:01Z"):
            err = io.StringIO()
            with redirect_stderr(err):
                rc = rpc.main(["--check", "--now-utc", stale_ts])
            self.assertEqual(rc, 1, stale_ts)
            self.assertIn("Stale pricing catalog", err.getvalue(), stale_ts)

        skew_err = io.StringIO()
        with redirect_stderr(skew_err):
            rc_skew = rpc.main(["--check", "--now-utc", "2026-12-27T00:00:00Z"])
        self.assertEqual(rc_skew, 1)  # age == -1d (clock skew)
        self.assertIn("Clock skew detected", skew_err.getvalue())

    def test_nvads_a10_v5_learn_aligned_specs_across_all_6_vm_regions(self) -> None:
        catalog = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
        expected_vm_regions = (
            "commercial:centralus",
            "commercial:eastus2",
            "commercial:eastus",
            "usgov:usgovvirginia",
            "usgov:usgovarizona",
            "usgov:usgovtexas",
        )
        vm_bearing_regions = tuple(
            sorted(rk for rk, reg in catalog["regions"].items() if reg.get("vms"))
        )
        self.assertEqual(set(vm_bearing_regions), set(expected_vm_regions))
        for region_key in expected_vm_regions:
            vms = catalog["regions"][region_key]["vms"]
            nv12 = vms["Standard_NV12ads_A10_v5"]
            nv36 = vms["Standard_NV36ads_A10_v5"]
            self.assertEqual(nv12["tempDiskGiB"], 360, region_key)
            self.assertEqual(nv12["gpuVramGiB"], 8, region_key)
            self.assertEqual(nv36["tempDiskGiB"], 1440, region_key)


class TestFixtureRefreshAndSafeguards(unittest.TestCase):
    def test_raw_api_fixture_conversion_and_usgov_sp_omission(self) -> None:
        self.assertAlmostEqual(rpc.convert_reservation_to_hourly(8760.0, "1 Year"), 1.0, places=6)
        self.assertAlmostEqual(rpc.convert_reservation_to_hourly(26280.0, "3 Years"), 1.0, places=6)
        self.assertAlmostEqual(
            rpc.convert_reservation_to_hourly(1877.0, "1 Year"),
            round(1877.0 / 8760.0, 6),
            places=6,
        )

        fixture = {
            "commercial/eastus2/vm:Standard_D8as_v6": {
                "Consumption": [
                    {
                        "type": "Consumption",
                        "productName": "Virtual Machines Dasv6 Series",
                        "skuName": "Standard_D8as_v6",
                        "meterName": "D8as v6",
                        "unitOfMeasure": "1 Hour",
                        "retailPrice": 0.41,
                        "savingsPlan": [
                            {"term": "1 Year", "retailPrice": 0.24928},
                            {"term": "3 Years", "retailPrice": 0.16605},
                        ],
                    },
                    {
                        "type": "Consumption",
                        "productName": "Virtual Machines Dasv6 Series",
                        "skuName": "Standard_D8as_v6 Spot",
                        "meterName": "D8as v6 Spot",
                        "unitOfMeasure": "1 Hour",
                        "retailPrice": 0.05,
                    },
                    {
                        "type": "Consumption",
                        "productName": "Virtual Machines Dasv6 Series Windows",
                        "skuName": "Standard_D8as_v6",
                        "meterName": "D8as v6",
                        "unitOfMeasure": "1 Hour",
                        "retailPrice": 0.778,
                    },
                    {
                        # $0 free tier candidate must be ignored
                        "type": "Consumption",
                        "productName": "Virtual Machines Dasv6 Series",
                        "skuName": "Standard_D8as_v6",
                        "meterName": "D8as v6 Free",
                        "unitOfMeasure": "1 Hour",
                        "retailPrice": 0.0,
                    },
                ],
                "Reservation": [
                    {
                        "type": "Reservation",
                        "productName": "Virtual Machines Dasv6 Series",
                        "skuName": "Standard_D8as_v6",
                        "meterName": "D8as v6",
                        "unitOfMeasure": "1 Hour",
                        "reservationTerm": "1 Year",
                        "retailPrice": 1877.0,
                    },
                    {
                        "type": "Reservation",
                        "productName": "Virtual Machines Dasv6 Series",
                        "skuName": "Standard_D8as_v6",
                        "meterName": "D8as v6",
                        "unitOfMeasure": "1 Hour",
                        "reservationTerm": "3 Years",
                        "retailPrice": 3627.0,
                    },
                ],
            },
            "usgov/usgovvirginia/vm:Standard_D4ads_v5": {
                "Consumption": [
                    {
                        "type": "Consumption",
                        "productName": "Virtual Machines Dadsv5 Series",
                        "skuName": "Standard_D4ads_v5",
                        "meterName": "D4ads v5",
                        "unitOfMeasure": "1 Hour",
                        "retailPrice": 0.262,
                        "savingsPlan": [
                            {"term": "1 Year", "retailPrice": 0.1},
                            {"term": "3 Years", "retailPrice": 0.05},
                        ],
                    }
                ],
                "Reservation": [
                    {
                        "type": "Reservation",
                        "productName": "Virtual Machines Dadsv5 Series",
                        "skuName": "Standard_D4ads_v5",
                        "meterName": "D4ads v5",
                        "unitOfMeasure": "1 Hour",
                        "reservationTerm": "1 Year",
                        "retailPrice": 1354.0,
                    }
                ],
            },
        }

        with tempfile.TemporaryDirectory() as td:
            tmp_cat = Path(td) / "catalog.json"
            tmp_lock = Path(td) / "catalog.lock.json"
            tmp_fix = Path(td) / "fixture.json"
            tmp_cat.write_bytes(CATALOG_PATH.read_bytes())
            tmp_lock.write_bytes(LOCK_PATH.read_bytes())
            tmp_fix.write_text(json.dumps(fixture), encoding="utf-8", newline="\n")

            rc = rpc.main(
                [
                    "--write",
                    "--fixture",
                    str(tmp_fix),
                    "--catalog",
                    str(tmp_cat),
                    "--lock",
                    str(tmp_lock),
                    "--now-utc",
                    "2026-12-28T12:00:00Z",
                ]
            )
            self.assertEqual(rc, 0)

            updated = json.loads(tmp_cat.read_text(encoding="utf-8"))
            d8 = updated["regions"]["commercial:eastus2"]["vms"]["Standard_D8as_v6"]
            # Spot and $0 excluded
            self.assertEqual(d8["ahbHourly"]["value"], 0.41)
            self.assertEqual(d8["windowsPaygHourly"]["value"], 0.778)
            # SP stays hourly
            self.assertEqual(d8["sp1yHourly"]["value"], 0.24928)
            self.assertEqual(d8["sp3yHourly"]["value"], 0.16605)
            # RI stored as upfront-total and converts via /8760 and /26280
            self.assertEqual(d8["ri1yTotal"]["value"], 1877.0)
            self.assertEqual(d8["ri1yTotal"]["priceSemantics"], "upfront-total")
            self.assertAlmostEqual(
                rpc.convert_reservation_to_hourly(d8["ri1yTotal"]["value"], "1 Year"),
                round(1877.0 / 8760.0, 6),
                places=6,
            )
            self.assertAlmostEqual(
                rpc.convert_reservation_to_hourly(d8["ri3yTotal"]["value"], "3 Years"),
                round(3627.0 / 26280.0, 6),
                places=6,
            )

            # US Gov ALWAYS omits SP and keeps ephemeralOsEligible False
            gov_d4 = updated["regions"]["usgov:usgovvirginia"]["vms"]["Standard_D4ads_v5"]
            self.assertFalse(gov_d4["ephemeralOsEligible"])
            self.assertEqual(gov_d4["sp1yHourly"], {"status": "unavailable", "reason": "usgov-savings-plan-not-published"})
            self.assertEqual(gov_d4["sp3yHourly"], {"status": "unavailable", "reason": "usgov-savings-plan-not-published"})
            self.assertEqual(gov_d4["ri1yTotal"]["value"], 1354.0)

            # Lockfile verifies cleanly
            self.assertEqual(
                rpc.main(["--check", "--catalog", str(tmp_cat), "--lock", str(tmp_lock), "--now-utc", "2026-12-28T12:00:00Z"]),
                0,
            )

    def test_off_host_next_page_link_and_redirect_refused(self) -> None:
        # Off-host NextPageLink
        bad_next = json.dumps({"Items": [], "NextPageLink": "https://evil.example/api/retail/prices?skip=100"}).encode("utf-8")
        opener = _FakeOpener([_FakeResponse(bad_next)])
        with self.assertRaises(rpc.PricingFetchError):
            rpc.fetch_paginated_prices(
                rpc.RETAIL_PRICES_API_VERSION,
                rpc.build_vm_odata_filter("eastus2", "Standard_D8as_v6", "Consumption"),
                opener=opener,  # type: ignore[arg-type]
                sleep_fn=lambda _: None,
            )

        # Non-HTTPS NextPageLink
        http_next = json.dumps({"Items": [], "NextPageLink": "http://prices.azure.com/api/retail/prices?skip=100"}).encode("utf-8")
        opener_http = _FakeOpener([_FakeResponse(http_next)])
        with self.assertRaises(rpc.PricingFetchError):
            rpc.fetch_paginated_prices(
                rpc.RETAIL_PRICES_API_VERSION,
                rpc.build_vm_odata_filter("eastus2", "Standard_D8as_v6", "Consumption"),
                opener=opener_http,  # type: ignore[arg-type]
                sleep_fn=lambda _: None,
            )

        # HTTP redirect refusal via custom handler
        handler = rpc._NoRedirectHandler()
        req = urllib.request.Request("https://prices.azure.com/api/retail/prices")
        with self.assertRaises(rpc.PricingFetchError):
            handler.redirect_request(req, io.BytesIO(b""), 302, "Found", {}, "https://evil.example/pwn")

        # HTTP 302 raised by opener
        fp_302 = io.BytesIO(b"")
        redir_err = urllib.error.HTTPError(
            "https://prices.azure.com/api/retail/prices", 302, "Found", hdrs={}, fp=fp_302  # type: ignore[arg-type]
        )
        opener_302 = _FakeOpener([redir_err])
        try:
            with self.assertRaises(rpc.PricingFetchError):
                rpc.fetch_paginated_prices(
                    rpc.RETAIL_PRICES_API_VERSION,
                    rpc.build_vm_odata_filter("eastus2", "Standard_D8as_v6", "Consumption"),
                    opener=opener_302,  # type: ignore[arg-type]
                    sleep_fn=lambda _: None,
                )
        finally:
            redir_err.close()

        # OData injection / control chars rejected
        with self.assertRaises(rpc.PricingFetchError):
            rpc.escape_odata_literal("eastus2\n")
        with self.assertRaises(rpc.PricingFetchError):
            rpc.build_vm_odata_filter("eastus2' or '1'='1", "Standard_D8as_v6", "Consumption")


class TestOneOfAndUsGovInvariants(unittest.TestCase):
    def test_one_of_rejects_raw_zero_bool_nan_inf_and_invalid_usgov(self) -> None:
        base = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))

        # Reject raw 0 / NaN / Infinity / bool in oneOf meter validator
        self.assertTrue(rpc.validate_one_of_meter(0, "test"))
        self.assertTrue(rpc.validate_one_of_meter(False, "test"))
        self.assertTrue(rpc.validate_one_of_meter({"value": float("nan"), "billingUnit": "perHour", "priceSemantics": "hourly"}, "test"))
        self.assertTrue(rpc.validate_one_of_meter({"value": float("inf"), "billingUnit": "perHour", "priceSemantics": "hourly"}, "test"))
        self.assertTrue(rpc.validate_one_of_meter({"value": True, "billingUnit": "perHour", "priceSemantics": "hourly"}, "test"))
        self.assertTrue(rpc.validate_one_of_meter({"value": -0.01, "billingUnit": "perHour", "priceSemantics": "hourly"}, "test"))
        self.assertEqual(rpc.validate_one_of_meter({"value": 0.41, "billingUnit": "perHour", "priceSemantics": "hourly"}, "test"), [])
        self.assertEqual(rpc.validate_one_of_meter({"status": "unavailable", "reason": "usgov"}, "test"), [])

        # Reject raw 0 substitution for US Gov SP
        bad_sp = json.loads(json.dumps(base))
        bad_sp["regions"]["usgov:usgovvirginia"]["vms"]["Standard_D4ads_v5"]["sp1yHourly"] = 0
        self.assertTrue(rpc.validate_catalog_structure(bad_sp))

        # Reject raw 0 substitution for US Gov W365
        bad_w365 = json.loads(json.dumps(base))
        bad_w365["regions"]["usgov:usgovvirginia"]["windows365Monthly"] = 0
        self.assertTrue(rpc.validate_catalog_structure(bad_w365))

        # Reject raw 0 substitution for hybrid fees
        bad_hybrid = json.loads(json.dumps(base))
        bad_hybrid["regions"]["commercial:centralus"]["hybridAndLocal"]["azureLocalPhysicalCoreMonthly"] = 0
        self.assertTrue(rpc.validate_catalog_structure(bad_hybrid))

        # Reject ephemeralOsEligible True in US Gov
        bad_eph = json.loads(json.dumps(base))
        bad_eph["regions"]["usgov:usgovvirginia"]["vms"]["Standard_D4ads_v5"]["ephemeralOsEligible"] = True
        self.assertTrue(rpc.validate_catalog_structure(bad_eph))

        # Reject embedded rawLfSha256 inside catalog
        bad_embed = json.loads(json.dumps(base))
        bad_embed["rawLfSha256"] = "sha256:" + ("0" * 64)
        self.assertTrue(rpc.validate_catalog_structure(bad_embed))

    def test_usgov_regions_invariants(self) -> None:
        catalog = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
        for reg_key in ("usgov:usgovvirginia", "usgov:usgovarizona", "usgov:usgovtexas"):
            reg = catalog["regions"][reg_key]
            self.assertEqual(reg["windows365Monthly"]["status"], "quote-required")
            self.assertEqual(reg["externalUserAccessMonthly"]["status"], "unavailable")
            for sku, vm in reg["vms"].items():
                self.assertIs(vm["ephemeralOsEligible"], False, f"{reg_key}/{sku}")
                self.assertEqual(vm["sp1yHourly"]["status"], "unavailable", f"{reg_key}/{sku}")
                self.assertEqual(vm["sp3yHourly"]["status"], "unavailable", f"{reg_key}/{sku}")

    def test_emit_deploy_snapshot_strips_forbidden_prefixes_and_passes_legacy_check(self) -> None:
        catalog = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
        with_forbidden = json.loads(json.dumps(catalog))
        for pref in rpc.FORBIDDEN_METER_PREFIXES:
            with_forbidden["deploySnapshotItems"].append(
                {
                    "cloud": "commercial",
                    "region": "eastus2",
                    "meterKey": f"{pref}TestMeter",
                    "unit": "1 Hour",
                    "retailPrice": 1.0,
                }
            )
        with tempfile.TemporaryDirectory() as td:
            out_path = Path(td) / "retail-prices.snapshot.json"
            emitted = rpc.emit_deploy_snapshot(with_forbidden, out_path)
            self.assertEqual(len(emitted["items"]), len(catalog["deploySnapshotItems"]))
            self.assertEqual(rrp.validate_snapshot_structure(emitted, 100000.0), [])
            raw = out_path.read_bytes()
            self.assertNotIn(b"\r", raw)

        # Also validate repo emitted snapshot passes refresh_retail_prices.py --check
        proc = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "deploy" / "refresh_retail_prices.py"), "--check"],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(DEPLOY_SNAPSHOT_PATH.read_bytes().count(b"\r"), 0)

    def test_deploy_lockfiles_verify_and_refresh_scripts_sync_lockfile(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            out_snap = Path(td) / "retail-prices.snapshot.json"
            out_lock = Path(td) / "retail-prices.lock.json"
            rc_emit = rpc.main(
                [
                    "--emit-deploy-snapshot",
                    "--deploy-snapshot",
                    str(out_snap),
                    "--deploy-lock",
                    str(out_lock),
                    "--now-utc",
                    "2026-12-28T12:00:00Z",
                ]
            )
            self.assertEqual(rc_emit, 0)
            self.assertTrue(out_lock.is_file())
            self.assertEqual(rrp.main(["--check", "--snapshot", str(out_snap), "--lock", str(out_lock)]), 0)

            # Tampering a single byte must fail --check
            tampered = out_snap.read_bytes().replace(b"0.005", b"0.006", 1)
            out_snap.write_bytes(tampered)
            err = io.StringIO()
            with redirect_stderr(err):
                rc_bad = rrp.main(["--check", "--snapshot", str(out_snap), "--lock", str(out_lock)])
            self.assertEqual(rc_bad, 1)
            self.assertIn("does not match", err.getvalue())

            # --write with empty fixture restores lockfile sync
            fix_path = Path(td) / "empty-fixture.json"
            fix_path.write_text("{}", encoding="utf-8", newline="\n")
            out_snap.write_bytes(DEPLOY_SNAPSHOT_PATH.read_bytes())
            self.assertEqual(
                rrp.main(["--write", "--fixture", str(fix_path), "--snapshot", str(out_snap), "--lock", str(out_lock)]),
                0,
            )
            self.assertEqual(rrp.main(["--check", "--snapshot", str(out_snap), "--lock", str(out_lock)]), 0)

    def test_parse_json_strict_rejects_nan_and_bom(self) -> None:
        with self.assertRaises(rpc.CatalogIntegrityError):
            rpc.parse_json_strict(b'{"a": NaN}')
        with self.assertRaises(rpc.CatalogIntegrityError):
            rpc.parse_json_strict(b"\xef\xbb\xbf{}")

    def test_now_utc_helper(self) -> None:
        dt = rpc.parse_iso_utc("2026-12-28T12:00:00Z")
        self.assertEqual(dt, datetime(2026, 12, 28, 12, 0, 0, tzinfo=UTC))

    def test_anf_rejects_monthly_unit_in_catalog_validation(self) -> None:
        catalog = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
        bad = json.loads(json.dumps(catalog))
        bad["regions"]["commercial:centralus"]["profileStorage"]["anf"]["standard"] = {
            "value": 0.1475,
            "billingUnit": "perMonth",
            "priceSemantics": "monthly",
        }
        errs = rpc.validate_catalog_structure(bad)
        self.assertTrue(
            any("profileStorage.anf.standard" in e for e in errs),
            f"Expected ANF unit mismatch error, got: {errs}",
        )

    def test_provisioned_v2_learn_baselines_and_centralus_dads_v5_rates(self) -> None:
        catalog = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
        cus_vms = catalog["regions"]["commercial:centralus"]["vms"]
        self.assertEqual(cus_vms["Standard_D4ads_v5"]["ahbHourly"]["value"], 0.233)
        self.assertEqual(cus_vms["Standard_D4ads_v5"]["windowsPaygHourly"]["value"], 0.417)
        self.assertEqual(cus_vms["Standard_D8ads_v5"]["ahbHourly"]["value"], 0.466)
        self.assertEqual(cus_vms["Standard_D8ads_v5"]["windowsPaygHourly"]["value"], 0.834)

        checked = 0
        for rk, rdata in catalog["regions"].items():
            ps = rdata.get("profileStorage")
            if not isinstance(ps, dict):
                continue
            for key in ("filesProvisionedV2SsdLrs", "filesProvisionedV2SsdZrs"):
                if key in ps:
                    self.assertEqual(ps[key]["freeIopsBase"], 3000, f"{rk}.{key}")
                    self.assertEqual(ps[key]["freeIopsPerGiB"], 0, f"{rk}.{key}")
                    self.assertEqual(ps[key]["freeThroughputBaseMibps"], 100, f"{rk}.{key}")
                    self.assertEqual(ps[key]["freeThroughputPerGiBMibps"], 0, f"{rk}.{key}")
                    checked += 1
            for key in ("filesProvisionedV2HddLrs", "filesProvisionedV2HddZrs"):
                if key in ps:
                    self.assertEqual(ps[key]["freeIopsBase"], 0, f"{rk}.{key}")
                    self.assertEqual(ps[key]["freeIopsPerGiB"], 0, f"{rk}.{key}")
                    self.assertEqual(ps[key]["freeThroughputBaseMibps"], 0, f"{rk}.{key}")
                    self.assertEqual(ps[key]["freeThroughputPerGiBMibps"], 0, f"{rk}.{key}")
                    checked += 1
        self.assertEqual(checked, 24)

        bad_ssd = json.loads(json.dumps(catalog))
        bad_ssd["regions"]["commercial:centralus"]["profileStorage"]["filesProvisionedV2SsdLrs"]["freeIopsPerGiB"] = 1
        errs_ssd = rpc.validate_catalog_structure(bad_ssd)
        self.assertTrue(any("filesProvisionedV2SsdLrs.freeIopsPerGiB" in e for e in errs_ssd), errs_ssd)

        bad_hdd = json.loads(json.dumps(catalog))
        bad_hdd["regions"]["commercial:centralus"]["profileStorage"]["filesProvisionedV2HddLrs"]["freeIopsBase"] = 500
        errs_hdd = rpc.validate_catalog_structure(bad_hdd)
        self.assertTrue(any("filesProvisionedV2HddLrs.freeIopsBase" in e for e in errs_hdd), errs_hdd)

    def test_codeql_clear_text_logging_guard_no_billing_vars_in_logs(self) -> None:
        targets = [
            ROOT / "scripts" / "finops" / "refresh_pricing_catalog.py",
            *sorted((ROOT / "scripts" / "sizing_cost_engine").glob("*.py")),
        ]
        for py_path in targets:
            tree = ast.parse(py_path.read_text(encoding="utf-8"), filename=str(py_path))
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                fn_src = ast.unparse(node.func)
                if not any(tok in fn_src for tok in ("print", "stderr", "log", "warn", "error", "info", "debug")):
                    continue
                for arg in [*node.args, *(kw.value for kw in node.keywords)]:
                    bad_names = [
                        n.id
                        for n in ast.walk(arg)
                        if isinstance(n, ast.Name) and "billing" in n.id.lower()
                    ]
                    self.assertEqual(
                        bad_names,
                        [],
                        f"{py_path.name}:{node.lineno} interpolates billing-named var into log/stderr: {bad_names}",
                    )


if __name__ == "__main__":
    unittest.main()
