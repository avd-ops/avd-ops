"""Tests for L0 KB graph_health.py and pin_graph.py."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import graph_health
import kblib
import pin_graph


class TestGraphHealth(unittest.TestCase):
    def test_analyze_graph_flags_orphans_unreachable_dead_ends_and_superseded(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            kb = Path(tmp) / "docs" / "knowledge"
            (kb / "concepts").mkdir(parents=True)
            (kb / "decisions").mkdir(parents=True)

            (kb / "README.md").write_text(
                "---\ntitle: Home\nsummary: Home page\ntopic: overview\nstatus: verified\nlast_reviewed: 2026-12-20\n---\n"
                "# Home\n\nSee [Guide](concepts/guide.md).\n",
                encoding="utf-8",
            )
            (kb / "concepts" / "guide.md").write_text(
                "---\ntitle: Guide\nsummary: Guide page\ntopic: concepts\nstatus: verified\nlast_reviewed: 2026-12-20\n---\n"
                "# Guide\n\nOld call: [0001](../decisions/0001-old.md).\n",
                encoding="utf-8",
            )
            (kb / "concepts" / "orphan.md").write_text(
                "---\ntitle: Orphan\nsummary: Orphan page\ntopic: concepts\nstatus: verified\nlast_reviewed: 2026-12-20\n---\n"
                "# Orphan\n\nNo inbound links.\n",
                encoding="utf-8",
            )
            (kb / "decisions" / "0001-old.md").write_text(
                "---\nstatus: superseded by 0002\ndate: 2026-01-01\n---\n"
                "# 0001. Old\n\nSuperseded.\n",
                encoding="utf-8",
            )

            g = graph_health.build_kb_graph(kb)
            report = graph_health.analyze_graph(g)

            self.assertEqual(report["orphans"], ["concepts/orphan.md"])
            self.assertEqual(report["unreachable"], ["concepts/orphan.md"])
            self.assertIn("concepts/orphan.md", report["deadEnds"])
            self.assertIn("decisions/0001-old.md", report["deadEnds"])
            self.assertEqual(len(report["supersededLinks"]), 1)
            self.assertEqual(report["supersededLinks"][0]["source"], "concepts/guide.md")
            self.assertEqual(report["supersededLinks"][0]["target"], "decisions/0001-old.md")

    def test_real_avd_ops_routing_and_golden_evals(self) -> None:
        report = graph_health.check_routing_and_evals(kblib.ROOT)
        self.assertTrue(report["present"])
        self.assertEqual(report["errors"], [])
        self.assertGreaterEqual(len(report["evalResults"]), 5)
        self.assertTrue(all(r["passed"] for r in report["evalResults"]))


class TestPinGraph(unittest.TestCase):
    def test_build_pin_graph_detects_lag_and_co_change(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            upstream = ws / "avd-assess"
            consumer = ws / "avd-current-state"
            upstream.mkdir()
            consumer.mkdir()

            subprocess.run(["git", "-C", str(upstream), "init", "-q"], check=True)
            subprocess.run(["git", "-C", str(upstream), "config", "user.email", "user@contoso.com"], check=True)
            subprocess.run(["git", "-C", str(upstream), "config", "user.name", "Tester"], check=True)
            (upstream / "README.md").write_text("v1\n", encoding="utf-8")
            subprocess.run(["git", "-C", str(upstream), "add", "README.md"], check=True)
            subprocess.run(["git", "-C", str(upstream), "commit", "-qm", "init"], check=True)
            old_sha = subprocess.check_output(["git", "-C", str(upstream), "rev-parse", "HEAD"], text=True).strip()

            (upstream / "README.md").write_text("v2\n", encoding="utf-8")
            subprocess.run(["git", "-C", str(upstream), "commit", "-qam", "bump"], check=True)

            subprocess.run(["git", "-C", str(consumer), "init", "-q"], check=True)
            (consumer / "assess").mkdir()
            (consumer / "assess" / "PINS.json").write_text(
                json.dumps({
                    "source": "https://github.com/avd-ops/avd-assess",
                    "commit": old_sha,
                    "release": "v1.0.0",
                }),
                encoding="utf-8",
            )

            report = pin_graph.build_pin_graph(ws, repo_names=["avd-assess", "avd-current-state"])
            self.assertEqual(report["schema"], "family-graph/v1")
            self.assertEqual(len(report["edges"]), 1)
            self.assertTrue(report["edges"][0]["source"])
            self.assertEqual(len(report["pinLag"]), 1)
            self.assertFalse(report["pinLag"][0]["inSync"])
            self.assertEqual(report["coChangeSet"], {"avd-assess": ["avd-current-state"]})


if __name__ == "__main__":
    unittest.main()
