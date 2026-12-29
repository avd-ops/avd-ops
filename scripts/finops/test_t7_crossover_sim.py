"""Unit tests for the T7 $0 offline crossover simulator (scripts/finops/t7_crossover_sim.py)."""

from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SIM_DIR = Path(__file__).resolve().parent
for p in (str(REPO_ROOT), str(SIM_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

import t7_crossover_sim as sim

from scripts.sizing_cost_engine.pricing import CatalogIntegrityError


class TestT7CrossoverSimulator(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.snapshot, cls.snapshot_sha = sim.load_snapshot(sim.DEFAULT_SNAPSHOT)
        cls.sweep1 = sim.compute_commitment_breakevens(cls.snapshot)
        cls.sweep2 = sim.compute_delivery_crossovers(cls.snapshot, cls.snapshot_sha)
        cls.sweep3 = sim.compute_sku_and_storage_sensitivity(cls.snapshot)

    def test_snapshot_sha256_is_valid(self) -> None:
        self.assertRegex(self.snapshot_sha, re.compile(r"^[0-9a-f]{64}$"))
        self.assertEqual(self.snapshot["schema"], "avd-pricing-catalog/v1")
        self.assertEqual(self.snapshot["region"], "centralus")
        self.assertEqual(self.snapshot["currency"], "USD")
        lock = json.loads(sim.DEFAULT_LOCK.read_text(encoding="utf-8"))
        self.assertEqual(f"sha256:{self.snapshot_sha}", lock["rawLfSha256"])

    def test_tampered_catalog_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bad_cat = Path(tmp) / "retail-catalog.snapshot.json"
            bad_lock = Path(tmp) / "retail-catalog.lock.json"
            bad_cat.write_bytes(sim.DEFAULT_SNAPSHOT.read_bytes() + b" ")
            bad_lock.write_bytes(sim.DEFAULT_LOCK.read_bytes())
            with self.assertRaises(CatalogIntegrityError):
                sim.load_snapshot(bad_cat, lock_path=bad_lock)

    def test_shadow_diff_against_inline_legacy_centralus_fixture(self) -> None:
        legacy_fixture = {
            "schema": "avd-t7-pricing-snapshot/v1",
            "region": "centralus",
            "currency": "USD",
            "snapshotDate": "2026-12-26",
            "hoursPerMonth": 730,
            "vms": {
                "Standard_D2as_v6": {"vcpu": 2, "memoryGiB": 8, "ephemeralOsDisk": False, "ahbHourly": 0.103, "windowsPaygHourly": 0.195, "sp1YrHourly": 0.062624, "sp3YrHourly": 0.041715, "ri1YrTotal": 469.0, "ri3YrTotal": 907.0},
                "Standard_D4as_v6": {"vcpu": 4, "memoryGiB": 16, "ephemeralOsDisk": False, "ahbHourly": 0.205, "windowsPaygHourly": 0.389, "sp1YrHourly": 0.12464, "sp3YrHourly": 0.083025, "ri1YrTotal": 939.0, "ri3YrTotal": 1814.0},
                "Standard_D8as_v6": {"vcpu": 8, "memoryGiB": 32, "ephemeralOsDisk": False, "ahbHourly": 0.41, "windowsPaygHourly": 0.778, "sp1YrHourly": 0.24928, "sp3YrHourly": 0.16605, "ri1YrTotal": 1877.0, "ri3YrTotal": 3627.0},
                "Standard_D8as_v5": {"vcpu": 8, "memoryGiB": 32, "ephemeralOsDisk": False, "ahbHourly": 0.389, "windowsPaygHourly": 0.757, "sp1YrHourly": 0.234956, "sp3YrHourly": 0.157545, "ri1YrTotal": 1778.0, "ri3YrTotal": 3435.0},
                "Standard_D8ads_v6": {"vcpu": 8, "memoryGiB": 32, "ephemeralOsDisk": True, "ahbHourly": 0.516, "windowsPaygHourly": 0.884, "sp1YrHourly": 0.312696, "sp3YrHourly": 0.208464},
            },
            "osDisksMonthly": {"P6_LRS": 10.207, "P10_LRS": 19.71, "P15_LRS": 38.012142},
            "profileStorage": {
                "premium_v1_lrs": {"label": "Provisioned v1 Premium LRS", "gibMonthUsd": 0.181, "minGiB": 100},
                "provisioned_v2_ssd_lrs": {"label": "Provisioned v2 SSD LRS", "gibHourUsd": 0.000169, "iopsHourUsd": 0.000046, "throughputMibpsHourUsd": 0.000066, "minGiB": 32, "freeIopsBase": 3000, "freeIopsPerGiB": 0, "freeThroughputBaseMibps": 100, "freeThroughputPerGiBMibps": 0},
                "provisioned_v2_hdd_lrs": {"label": "Provisioned v2 HDD LRS", "gibHourUsd": 0.000012, "iopsHourUsd": 0.000068, "throughputMibpsHourUsd": 0.000101, "minGiB": 32, "freeIopsBase": 0, "freeIopsPerGiB": 0, "freeThroughputBaseMibps": 0, "freeThroughputPerGiBMibps": 0},
            },
            "windows365Monthly": {
                "enterprise": {"2vcpu_8gb_128gb": 41.0, "4vcpu_16gb_128gb": 66.0, "8vcpu_32gb_256gb": 132.0},
                "frontline": {"2vcpu_8gb_128gb": 62.0, "4vcpu_16gb_128gb": 99.0, "8vcpu_32gb_128gb": 185.0, "maxUsersPerLicense": 3},
            },
            "forStandingPresetsMonthly": {
                "none": {"fixedMonthly": 0.0, "perHostMonthly": 0.0},
                "nz_clean": {"fixedMonthly": 1.7, "perHostMonthly": 0.0},
                "ent_std_q4_e5": {"fixedMonthly": 1200.0, "perHostMonthly": 36.7},
            },
        }
        old_s1 = sim.compute_commitment_breakevens(legacy_fixture)
        old_s2 = sim.compute_delivery_crossovers(legacy_fixture, self.snapshot_sha)
        old_s3 = sim.compute_sku_and_storage_sensitivity(legacy_fixture)

        self.assertEqual(self.sweep1, old_s1)
        self.assertEqual(self.sweep3, old_s3)

        # Sweep 2 exact $0.00 parity for none and nz_clean (252 rows)
        new_idx = {(r["forMode"], r["users"], r["activeHours"], r["densityUsersPerVcpu"]): r for r in self.sweep2}
        old_idx = {(r["forMode"], r["users"], r["activeHours"], r["densityUsersPerVcpu"]): r for r in old_s2}
        for key, old_row in old_idx.items():
            if key[0] in ("none", "nz_clean"):
                self.assertEqual(new_idx[key]["monthly"], old_row["monthly"], key)
        # ent_std_q4_e5 uses exact T4 networkAndStanding meters ($1,162.20 fixed + Defender + LA>5GB),
        # eliminating legacy T7's rounded $1,200/$36.70 P10 double-count.
        ent_25_220 = new_idx[("ent_std_q4_e5", 25, 220, 4)]
        self.assertAlmostEqual(ent_25_220["monthly"]["pooledAvd"], 1571.71, places=2)
        self.assertAlmostEqual(ent_25_220["monthlyPerUser"]["pooledAvd"], 62.87, places=2)

    def test_sweep1_commitment_breakeven_ordering(self) -> None:
        d8 = next(r for r in self.sweep1 if r["sku"] == "Standard_D8as_v6")
        c = d8["commitments"]
        self.assertLess(0.0, c["ri3Yr"]["breakevenHoursAhb"])
        self.assertLess(c["ri3Yr"]["breakevenHoursAhb"], c["sp3Yr"]["breakevenHoursAhb"])
        self.assertLess(c["sp3Yr"]["breakevenHoursAhb"], c["ri1Yr"]["breakevenHoursAhb"])
        self.assertLess(c["ri1Yr"]["breakevenHoursAhb"], c["sp1Yr"]["breakevenHoursAhb"])
        self.assertLess(c["sp1Yr"]["breakevenHoursAhb"], 730.0)
        self.assertLess(220.0, c["ri3Yr"]["breakevenHoursAhb"])

    def test_sweep2_monotonicity_and_disclosures(self) -> None:
        indexed = {
            (r["forMode"], r["users"], r["activeHours"], r["densityUsersPerVcpu"]): r
            for r in self.sweep2
        }
        for n_users in sim.DEFAULT_USERS_GRID:
            for hrs in sim.DEFAULT_ACTIVE_HOURS_GRID:
                for density in sim.DEFAULT_DENSITY_GRID:
                    r_none = indexed[("none", n_users, hrs, density)]
                    r_nz = indexed[("nz_clean", n_users, hrs, density)]
                    r_ent = indexed[("ent_std_q4_e5", n_users, hrs, density)]
                    self.assertLessEqual(r_none["monthly"]["pooledAvd"], r_nz["monthly"]["pooledAvd"])
                    self.assertLessEqual(r_nz["monthly"]["pooledAvd"], r_ent["monthly"]["pooledAvd"])
                    self.assertEqual(r_none["disclosure"]["pricingSnapshotSha256"], self.snapshot_sha)
                    self.assertTrue(r_none["disclosure"]["win365LicensePrereqExcluded"])
                    self.assertTrue(r_none["disclosure"]["ahbApplied"])

                r_d2 = indexed[("none", n_users, hrs, 2)]
                r_d4 = indexed[("none", n_users, hrs, 4)]
                r_d6 = indexed[("none", n_users, hrs, 6)]
                self.assertGreaterEqual(r_d2["monthly"]["pooledAvd"], r_d4["monthly"]["pooledAvd"])
                self.assertGreaterEqual(r_d4["monthly"]["pooledAvd"], r_d6["monthly"]["pooledAvd"])

            # Personal AVD grows with active hours; Windows 365 Enterprise is flat per month.
            r_100 = indexed[("none", n_users, 100, 4)]
            r_730 = indexed[("none", n_users, 730, 4)]
            self.assertLess(r_100["monthly"]["personalAvd"], r_730["monthly"]["personalAvd"])
            self.assertEqual(r_100["monthly"]["win365Ent2vcpu"], r_730["monthly"]["win365Ent2vcpu"])

    def test_sweep3_ephemeral_crossover_and_storage(self) -> None:
        be = self.sweep3["ephemeralBreakevenHoursVsV6P10"]
        self.assertAlmostEqual(be, 19.71 / (0.516 - 0.410), places=1)
        by_hrs = {r["activeHours"]: r for r in self.sweep3["skuComparison"]}
        self.assertLess(by_hrs[176]["ephDeltaVsV6P10"], 0.0)
        self.assertGreater(by_hrs[220]["ephDeltaVsV6P10"], 0.0)
        self.assertEqual(by_hrs[100]["winner"], "D8ads_v6_ephemeral")
        self.assertEqual(by_hrs[176]["winner"], "D8as_v5+P10")
        self.assertEqual(by_hrs[730]["winner"], "D8as_v5+P10")

        by_gib = {r["capacityGiB"]: r for r in self.sweep3["storageComparison"]}
        for gib in (100, 250, 500, 1024, 2048):
            self.assertGreater(by_gib[gib]["v1PremiumLrs"], by_gib[gib]["v2SsdLrs"])
        for gib in (100, 250, 500, 1024):
            self.assertEqual(by_gib[gib]["lowestCost"], "v2_ssd_lrs")
        self.assertEqual(by_gib[2048]["lowestCost"], "v2_hdd_lrs")
        self.assertEqual(by_gib[4096]["lowestCost"], "v2_hdd_lrs")
        # 4096 GiB HDD @ 12288 IOPS hits the 5x IOPS guardrail (7286 GiB billed vs 4096 requested).
        self.assertAlmostEqual(by_gib[4096]["v2HddLrs"], 704.03, places=2)
        self.assertGreater(by_gib[4096]["v2SsdLrs"], by_gib[4096]["v1PremiumLrs"])

    def test_retired_legacy_t7_snapshot_removed(self) -> None:
        self.assertFalse((SIM_DIR / "t7_pricing_snapshot_centralus.json").exists())

    def test_cli_check_matches_committed_markdown(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(SIM_DIR / "t7_crossover_sim.py"), "--check"],
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, msg=proc.stderr + proc.stdout)
        self.assertIn("PASS T7-crossover-sweep.md current", proc.stdout)


if __name__ == "__main__":
    unittest.main()
