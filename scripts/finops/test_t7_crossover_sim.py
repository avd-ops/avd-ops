"""Unit tests for the T7 $0 offline crossover simulator (scripts/finops/t7_crossover_sim.py)."""

from __future__ import annotations

import re
import subprocess
import sys
import unittest
from pathlib import Path

SIM_DIR = Path(__file__).resolve().parent
if str(SIM_DIR) not in sys.path:
    sys.path.insert(0, str(SIM_DIR))

import t7_crossover_sim as sim


class TestT7CrossoverSimulator(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.snapshot, cls.snapshot_sha = sim.load_snapshot(sim.DEFAULT_SNAPSHOT)
        cls.sweep1 = sim.compute_commitment_breakevens(cls.snapshot)
        cls.sweep2 = sim.compute_delivery_crossovers(cls.snapshot, cls.snapshot_sha)
        cls.sweep3 = sim.compute_sku_and_storage_sensitivity(cls.snapshot)

    def test_snapshot_sha256_is_valid(self) -> None:
        self.assertRegex(self.snapshot_sha, re.compile(r"^[0-9a-f]{64}$"))
        self.assertEqual(self.snapshot["region"], "centralus")
        self.assertEqual(self.snapshot["currency"], "USD")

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

        for row in self.sweep3["storageComparison"]:
            self.assertGreater(row["v1PremiumLrs"], row["v2SsdLrs"])
        by_gib = {r["capacityGiB"]: r for r in self.sweep3["storageComparison"]}
        self.assertEqual(by_gib[100]["lowestCost"], "v2_hdd_lrs")
        self.assertEqual(by_gib[1024]["lowestCost"], "v2_ssd_lrs")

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
