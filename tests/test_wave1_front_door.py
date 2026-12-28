#!/usr/bin/env python3
"""Offline unit & cross-runtime parity tests for ADR 0072 Wave 1 front-door deliverables."""
from __future__ import annotations

import importlib
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts.deploy import refresh_retail_prices as rrp

cdc = importlib.import_module("scripts.interrogation.compile_deploy_config")


class TestWave1RetailPrices(unittest.TestCase):
    def test_reservation_upfront_conversion_8760_and_26280(self) -> None:
        self.assertAlmostEqual(rrp.convert_reservation_to_hourly(8760.0, "1 Year", 100000.0), 1.0, places=6)
        self.assertAlmostEqual(rrp.convert_reservation_to_hourly(26280.0, "3 Years", 100000.0), 1.0, places=6)
        self.assertAlmostEqual(rrp.convert_reservation_to_hourly(1065.0, "1 Year", 100000.0), round(1065.0 / 8760.0, 6), places=6)
        self.assertAlmostEqual(rrp.convert_reservation_to_hourly(2057.0, "3 Years", 100000.0), round(2057.0 / 26280.0, 6), places=6)

    def test_usgov_ri_included_and_savings_plan_omitted(self) -> None:
        cons = [
            {
                "type": "Consumption",
                "productName": "Virtual Machines Dadsv5 Series",
                "skuName": "Standard_D4ads_v5",
                "meterName": "D4ads v5",
                "unitOfMeasure": "1 Hour",
                "retailPrice": 0.262,
                "savingsPlan": [{"term": "1 Year", "retailPrice": 0.1}],
            }
        ]
        res = [
            {
                "type": "Reservation",
                "productName": "Virtual Machines Dadsv5 Series",
                "skuName": "Standard_D4ads_v5",
                "meterName": "D4ads v5",
                "unitOfMeasure": "1 Hour",
                "reservationTerm": "1 Year",
                "retailPrice": 1354.0,
            }
        ]
        rates = rrp.extract_commitment_rates(cons, res, "usgov", 100000.0)
        self.assertNotIn("sp1yHourly", rates)
        self.assertNotIn("sp3yHourly", rates)
        self.assertAlmostEqual(rates["ri1yHourly"], round(1354.0 / 8760.0, 6), places=6)

    def test_non_windows_ahub_filter_and_odata_escaping(self) -> None:
        self.assertFalse(rrp.is_non_windows_ahub_compute({"type": "Consumption", "productName": "Virtual Machines Dadsv5 Series Windows", "unitOfMeasure": "1 Hour"}))
        self.assertFalse(rrp.is_non_windows_ahub_compute({"type": "Consumption", "productName": "Virtual Machines Dadsv5 Series", "skuName": "D4ads v5 Spot", "unitOfMeasure": "1 Hour"}))
        self.assertTrue(rrp.is_non_windows_ahub_compute({"type": "Consumption", "productName": "Virtual Machines Dadsv5 Series", "skuName": "Standard_D4ads_v5", "unitOfMeasure": "1 Hour"}))
        self.assertEqual(rrp.escape_odata_literal("foo'bar"), "foo''bar")
        with self.assertRaises(ValueError):
            rrp.escape_odata_literal("bad\nvalue")
        with self.assertRaises(ValueError):
            rrp.validate_price(None, 100000.0, "test")
        with self.assertRaises(ValueError):
            rrp.validate_price(float("nan"), 100000.0, "test")

    def test_committed_snapshot_omits_mandatory_standing_meters(self) -> None:
        snap = json.loads((ROOT / "site" / "deploy" / "retail-prices.snapshot.json").read_text(encoding="utf-8"))
        self.assertEqual(rrp.validate_snapshot_structure(snap, 100000.0), [])
        d2as = next(x for x in snap["items"] if x["cloud"] == "commercial" and x["region"] == "centralus" and x["meterKey"] == "vm:Standard_D2as_v6")
        self.assertEqual(d2as["retailPrice"], 0.103)
        bad = {"schema": "federalavd-retail-prices/v1", "items": [{"cloud": "commercial", "region": "eastus2", "meterKey": "managedHsm:StandardB1", "unit": "1 Hour", "retailPrice": 3.2}]}
        with self.assertRaises(ValueError):
            rrp.assert_omitted_meters_absent(bad)


class TestWave1CidrAndParity(unittest.TestCase):
    def test_strict_rfc1918_rejects_non_rfc1918_and_host_bits(self) -> None:
        for ok in ("10.20.0.0/22", "172.16.0.0/20", "192.168.1.0/24"):
            self.assertTrue(cdc.is_valid_rfc1918_cidr(ok), ok)
        for bad in ("100.64.0.0/10", "127.0.0.0/8", "169.254.0.0/16", "0.0.0.0/8", "8.8.8.0/24", "10.0.0.1/24", "172.32.0.0/16"):
            self.assertFalse(cdc.is_valid_rfc1918_cidr(bad), bad)

    def test_python_vs_js_greenfield_cidr_and_brownfield_capacity_parity(self) -> None:
        cfg = {
            "vnetAddressPrefix": "10.50.0.0/22",
            "sessionHostCount": 4,
            "path": "automated",
            "defaultRouting": "nva",
            "storageBackend": "anf",
            "firewallSku": "Basic",
            "usageAssumptions": {"privateEndpointCount": 5, "bastionCount": 1},
        }
        py_plan = cdc.derive_greenfield_subnets(cfg)
        self.assertTrue(any(s["purpose"] == "hosts" and s["prefix"] <= 26 for s in py_plan["managedSubnets"]))
        self.assertTrue(any(s["purpose"] == "AzureFirewallManagementSubnet" and s["prefix"] == 26 for s in py_plan["reservedOutOfBandSubnets"]))
        self.assertEqual({s["purpose"] for s in py_plan["managedSubnets"]}, {"hosts", "privateEndpoints", "functionApp"})

        js_out = subprocess.check_output(
            [
                "node",
                "-e",
                (
                    "const D = require('./site/deploy/deploy-core.js'); "
                    f"const plan = D.deriveGreenfieldSubnets({json.dumps(cfg)}); "
                    "const cap = D.checkBrownfieldCapacity('10.50.1.0/26', 4, 1, 0); "
                    "console.log(JSON.stringify({ plan, cap }));"
                ),
            ],
            cwd=str(ROOT),
            text=True,
        )
        js_data = json.loads(js_out)
        self.assertEqual(py_plan, js_data["plan"])
        py_cap = cdc.check_brownfield_capacity("10.50.1.0/26", 4, 1, 0)
        self.assertEqual(py_cap, js_data["cap"])
        self.assertEqual(py_cap["availableIps"], 59)
        self.assertEqual(py_cap["requiredIps"], 14)

    def test_greenfield_overflow_fails_closed(self) -> None:
        with self.assertRaises(cdc.CompileConfigError):
            cdc.derive_greenfield_subnets({"vnetAddressPrefix": "10.50.0.0/26", "sessionHostCount": 4, "path": "automated"})


if __name__ == "__main__":
    unittest.main()
