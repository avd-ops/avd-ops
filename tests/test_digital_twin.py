"""Unit tests for the offline State & Simulation Digital Twin prototype."""

from __future__ import annotations

import copy
import json
import unittest
from datetime import datetime, timezone
from pathlib import Path

from scripts.digital_twin import (
    PROVABLE_IN_STATE_TWIN,
    REQUIRES_EPHEMERAL_TWIN,
    RedactionViolationError,
    simulate_host_drain,
    simulate_tp01_logon_storm,
)
from scripts.digital_twin.cli import main as cli_main

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "digital_twin"
NOW_FRESH = datetime(2026, 11, 28, 12, 0, 0, tzinfo=timezone.utc)
NOW_STALE = datetime(2026, 12, 10, 12, 0, 0, tzinfo=timezone.utc)


def _load(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


class DigitalTwinTests(unittest.TestCase):
    def setUp(self) -> None:
        self.c11 = _load("c11-facts.json")
        self.c25 = _load("c25-benchmark.json")
        self.c27 = _load("c27-usage.json")

    def test_host_drain_pass_and_determinism(self) -> None:
        r1 = simulate_host_drain(
            self.c11,
            self.c25,
            self.c27,
            "hp-89ab12cd",
            drain_count=1,
            memory_headroom_ratio=0.85,
            now_utc=NOW_FRESH,
        )
        r2 = simulate_host_drain(
            self.c11,
            self.c25,
            self.c27,
            "hp-89ab12cd",
            drain_count=1,
            memory_headroom_ratio=0.85,
            now_utc=NOW_FRESH,
        )
        self.assertEqual(json.dumps(r1, sort_keys=True), json.dumps(r2, sort_keys=True))
        self.assertEqual(r1["verdict"], "pass")
        self.assertEqual(r1["before"]["effectiveSessionsPerHost"], 16)
        self.assertEqual(r1["confidence"], "high")
        self.assertEqual(r1["classification"], PROVABLE_IN_STATE_TWIN)
        self.assertTrue(r1["advisoryOnly"])
        self.assertEqual(r1["ephemeralFollowUp"]["classification"], REQUIRES_EPHEMERAL_TWIN)
        self.assertEqual(r1["after"]["remainingHosts"], 9)

    def test_host_drain_default_memory_headroom_060(self) -> None:
        # 32 * 1024 * 0.60 / 1510 = 13.02 -> floor 13 sessions/host; 9 * 13 = 117 < 120 -> fail
        res = simulate_host_drain(
            self.c11, self.c25, self.c27, "hp-89ab12cd", drain_count=1, now_utc=NOW_FRESH
        )
        self.assertEqual(res["memoryHeadroomRatio"], 0.60)
        self.assertEqual(res["before"]["effectiveSessionsPerHost"], 13)
        self.assertEqual(res["verdict"], "fail")

        res0 = simulate_host_drain(
            self.c11, self.c25, self.c27, "hp-89ab12cd", drain_count=0, now_utc=NOW_FRESH
        )
        self.assertEqual(res0["verdict"], "warn")  # 120 / 130 = 92.3% >= 85%

    def test_host_drain_warn_on_high_utilization(self) -> None:
        res = simulate_host_drain(
            self.c11,
            self.c25,
            self.c27,
            "hp-89ab12cd",
            drain_count=2,
            memory_headroom_ratio=0.85,
            now_utc=NOW_FRESH,
        )
        # 8 hosts * 16 = 128 capacity; 120 / 128 = 93.75% >= 85%
        self.assertEqual(res["verdict"], "warn")
        self.assertEqual(res["after"]["remainingHosts"], 8)

    def test_host_drain_fail_on_insufficient_capacity(self) -> None:
        res = simulate_host_drain(
            self.c11,
            self.c25,
            self.c27,
            "hp-89ab12cd",
            drain_count=4,
            memory_headroom_ratio=0.85,
            now_utc=NOW_FRESH,
        )
        # 6 hosts * 16 = 96 < 120 peak concurrency
        self.assertEqual(res["verdict"], "fail")
        self.assertEqual(res["after"]["remainingHosts"], 6)

    def test_host_drain_requires_max_passing_sessions_per_vcpu(self) -> None:
        c25 = copy.deepcopy(self.c25)
        del c25["metrics"]["maxPassingSessionsPerVcpu"]
        with self.assertRaises(ValueError):
            simulate_host_drain(self.c11, c25, self.c27, "hp-89ab12cd", now_utc=NOW_FRESH)

    def test_host_drain_warns_below_multisession_vcpu_floor(self) -> None:
        c25 = copy.deepcopy(self.c25)
        c25["environment"]["vcpu"] = 2
        res = simulate_host_drain(self.c11, c25, self.c27, "hp-89ab12cd", drain_count=0, now_utc=NOW_FRESH)
        self.assertTrue(any("multi-session SKU feasibility floor" in w for w in res["warnings"]))

    def test_tp01_logon_storm_pass(self) -> None:
        res = simulate_tp01_logon_storm(
            self.c11,
            self.c25,
            self.c27,
            "hp-89ab12cd",
            storage_iops_ceiling=10000.0,
            now_utc=NOW_FRESH,
        )
        self.assertEqual(res["verdict"], "pass")
        self.assertEqual(res["confidence"], "high")
        self.assertEqual(res["classification"], PROVABLE_IN_STATE_TWIN)
        self.assertEqual(res["ephemeralClassification"], REQUIRES_EPHEMERAL_TWIN)
        self.assertTrue(res["advisoryOnly"])
        self.assertEqual(res["metrics"]["peakStormIops"], 7800.0)

    def test_tp01_logon_storm_fail_when_iops_exceeds_ceiling(self) -> None:
        res = simulate_tp01_logon_storm(
            self.c11,
            self.c25,
            self.c27,
            "hp-89ab12cd",
            storage_iops_ceiling=5000.0,
            now_utc=NOW_FRESH,
        )
        self.assertEqual(res["verdict"], "fail")

    def test_tp01_logon_storm_rtt_bands_and_optional_logon_ceiling(self) -> None:
        # 125ms RTT is above 100ms ideal band (warning) but within 150ms fail limit;
        # 35s logon passes when no explicit operator/baseline ceiling is supplied.
        c11 = copy.deepcopy(self.c11)
        c11["subscriptions"][0]["hostPools"][0]["insights"]["rttP95"] = 125.0
        c27 = copy.deepcopy(self.c27)
        c27["groups"][0]["logonDurationSeconds"]["p95"] = 35.0
        res_adv = simulate_tp01_logon_storm(c11, self.c25, c27, "hp-89ab12cd", now_utc=NOW_FRESH)
        self.assertEqual(res_adv["verdict"], "pass")
        self.assertTrue(any("ideal band" in w for w in res_adv["warnings"]))

        # Supplying explicit baseline ceiling and RTT > 150ms fails both checks.
        c11["subscriptions"][0]["hostPools"][0]["insights"]["rttP95"] = 160.0
        res_fail = simulate_tp01_logon_storm(
            c11, self.c25, c27, "hp-89ab12cd", max_logon_p95_seconds=30.0, now_utc=NOW_FRESH
        )
        self.assertEqual(res_fail["verdict"], "fail")
        self.assertEqual(len(res_fail["reasons"]), 2)

    def test_freshness_ttl_marks_stale_low_confidence(self) -> None:
        res = simulate_host_drain(
            self.c11, self.c25, self.c27, "hp-89ab12cd", drain_count=1, now_utc=NOW_STALE
        )
        self.assertEqual(res["confidence"], "low-confidence")
        self.assertTrue(res["freshness"]["stale"])
        self.assertTrue(res["freshness"]["requiresLiveRecheck"])
        self.assertIn("C11", res["freshness"]["staleSources"])

    def test_redaction_rejects_guid_ipv4_email_and_secret(self) -> None:
        bad_guid = copy.deepcopy(self.c11)
        bad_guid["subscriptions"][0]["id"] = "12345678-1234-1234-1234-1234567890ab"
        with self.assertRaises(RedactionViolationError):
            simulate_host_drain(bad_guid, self.c25, self.c27, "hp-89ab12cd", now_utc=NOW_FRESH)

        bad_ip = copy.deepcopy(self.c27)
        bad_ip["groups"][0]["sharedBackendIds"] = ["10.100.1.5"]
        with self.assertRaises(RedactionViolationError):
            simulate_tp01_logon_storm(self.c11, self.c25, bad_ip, "hp-89ab12cd", now_utc=NOW_FRESH)

        bad_email = copy.deepcopy(self.c25)
        bad_email["id"] = "admin@contoso.com"
        with self.assertRaises(RedactionViolationError):
            simulate_host_drain(self.c11, bad_email, self.c27, "hp-89ab12cd", now_utc=NOW_FRESH)

        bad_secret = copy.deepcopy(self.c25)
        bad_secret["profile"]["benchmarkCommit"] = "SharedAccessKey=supersecretvalue"
        with self.assertRaises(RedactionViolationError):
            simulate_host_drain(self.c11, bad_secret, self.c27, "hp-89ab12cd", now_utc=NOW_FRESH)

    def test_cli_runs_cleanly(self) -> None:
        rc = cli_main(
            [
                "--c11",
                str(FIXTURES / "c11-facts.json"),
                "--c25",
                str(FIXTURES / "c25-benchmark.json"),
                "--c27",
                str(FIXTURES / "c27-usage.json"),
                "--pool",
                "hp-89ab12cd",
                "--drain",
                "1",
                "--iops-ceiling",
                "10000",
                "--now",
                "2026-11-28T12:00:00Z",
            ]
        )
        self.assertEqual(rc, 0)


if __name__ == "__main__":
    unittest.main()
