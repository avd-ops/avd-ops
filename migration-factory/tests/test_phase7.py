# Personal project, not for production, as is, not affiliated with the author's employer, Liquidware or Microsoft.
"""Phase 7 unit and integration tests: multicloud & on-premises source adapters (AWS, GCP, vSphere, Hyper-V, physical PC, multi-tenant AVD)."""

from __future__ import annotations

import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

from avdmf.core.contracts import validate_contract
from avdmf.core.join import join_estate_model
from avdmf.core.multicloud_ingest import (
    SUPPORTED_MULTICLOUD_PLATFORMS,
    compute_source_pseudonym,
    normalize_multicloud_sources,
)
from avdmf.core.redact_guard import assert_clean_file, assert_clean_payload
from avdmf.core.synthetic import TELEMETRY_TIERS, generate_synthetic_estate


class TestPhase7MulticloudIngest(unittest.TestCase):
    def test_multicloud_normalizer_all_7_platforms_and_k10_floor(self) -> None:
        raw_records = [
            {
                "platform": "aws-workspaces",
                "rawId": "ws-bundle-finance-prod",
                "region": "us-east-1",
                "poolKind": "Pooled",
                "deliveryKind": "Desktop",
                "assignedUserCount": 240,
                "hostCount": 16,
                "vmSize": "Standard_D8s_v5",
                "osCategory": "windows-multisession-current",
                "identityMode": "ad-ds",
                "onPremisesSidSynced": True,
                "profileFormat": "aws-fsx-smb",
                "peakConcurrency": 195,
                "cpuP50": 0.42,
                "cpuP95": 0.90,
                "memoryGiBP50": 2.8,
                "memoryGiBP95": 4.9,
                "profileGiBP50": 11.0,
                "profileGiBP95": 24.0,
                "appFingerprint": ["microsoft-365-apps", "microsoft-teams"],
            },
            {
                "platform": "aws-appstream",
                "rawId": "as2-fleet-erp",
                "region": "us-west-2",
                "poolKind": "Pooled",
                "deliveryKind": "RemoteApp",
                "assignedUserCount": 120,
                "hostCount": 8,
                "vmSize": "Standard_D8s_v5",
                "osCategory": "windows-server-current",
                "identityMode": "entra-only",
                "profileFormat": "aws-s3-appstream",
                "peakConcurrency": 90,
                "cpuP50": 0.30,
                "cpuP95": 0.60,
                "memoryGiBP50": 1.8,
                "memoryGiBP95": 3.0,
            },
            {
                "platform": "gcp-vdi",
                "rawId": "gcp-mig-vdi-eu",
                "region": "europe-west1",
                "poolKind": "Pooled",
                "deliveryKind": "Desktop",
                "assignedUserCount": 150,
                "hostCount": 10,
                "vmSize": "Standard_D8s_v5",
                "osCategory": "windows-multisession-current",
                "identityMode": "hybrid-entra-ad",
                "profileFormat": "gcp-filestore-smb",
                "peakConcurrency": 115,
                "cpuP50": 0.40,
                "cpuP95": 0.85,
                "memoryGiBP50": 2.5,
                "memoryGiBP95": 4.5,
            },
            {
                "platform": "vsphere-rvtools",
                "rawId": "vcenter-cluster-plant01",
                "region": "on-premises",
                "poolKind": "Pooled",
                "deliveryKind": "Desktop",
                "assignedUserCount": 180,
                "hostCount": 12,
                "vmSize": "Standard_D8s_v5",
                "osCategory": "windows-server-current",
                "identityMode": "hybrid-entra-ad",
                "profileFormat": "onprem-smb-share",
                "onPremDataSovereigntyRequired": True,
                "localHardwareLatencyMsP95": 4.2,
                "peakConcurrency": 140,
                "cpuP50": 0.38,
                "cpuP95": 0.80,
                "memoryGiBP50": 2.2,
                "memoryGiBP95": 4.1,
            },
            {
                "platform": "hyper-v",
                "rawId": "scvmm-legacy-rds",
                "region": "on-premises",
                "poolKind": "Pooled",
                "deliveryKind": "Desktop",
                "assignedUserCount": 95,
                "hostCount": 6,
                "vmSize": "Standard_D8s_v5",
                "osCategory": "windows-server-legacy",
                "identityMode": "ad-ds",
                "requiresAdDs": True,
                "profileFormat": "rds-upd",
                "peakConcurrency": 75,
                "cpuP50": 0.35,
                "cpuP95": 0.75,
                "memoryGiBP50": 2.1,
                "memoryGiBP95": 3.8,
            },
            {
                "platform": "physical-pc",
                "rawId": "sccm-fleet-frontline",
                "region": "us-east-2",
                "poolKind": "Personal",
                "deliveryKind": "Desktop",
                "assignedUserCount": 300,
                "hostCount": 300,
                "vmSize": "Standard_D4s_v5",
                "osCategory": "windows-client-single",
                "identityMode": "entra-only",
                "oneDriveKfmEnabled": True,
                "profileFormat": "local-only",
                "shiftBasedFrontline": True,
                "peakConcurrency": 100,
                "cpuP50": 0.28,
                "cpuP95": 0.58,
                "memoryGiBP50": 2.0,
                "memoryGiBP95": 3.2,
            },
            {
                "platform": "multi-tenant-avd",
                "rawId": "tenantB-hp-shared",
                "region": "centralus",
                "poolKind": "Pooled",
                "deliveryKind": "Desktop",
                "assignedUserCount": 110,
                "hostCount": 7,
                "vmSize": "Standard_D8s_v5",
                "osCategory": "windows-multisession-current",
                "identityMode": "entra-only",
                "onPremisesSidSynced": False,
                "profileFormat": "fslogix-vhdx",
                "peakConcurrency": 85,
                "cpuP50": 0.40,
                "cpuP95": 0.82,
                "memoryGiBP50": 2.6,
                "memoryGiBP95": 4.4,
            },
            # Cohort below k >= 10 floor (assignedUserCount = 6): must be excluded from measuredGroups
            {
                "platform": "aws-workspaces",
                "rawId": "ws-tiny-pilot",
                "region": "us-east-1",
                "poolKind": "Personal",
                "deliveryKind": "Desktop",
                "assignedUserCount": 6,
                "hostCount": 6,
                "vmSize": "Standard_D4s_v5",
                "osCategory": "windows-client-single",
                "identityMode": "ad-ds",
                "profileFormat": "local-only",
                "peakConcurrency": 5,
                "cpuP50": 0.30,
                "cpuP95": 0.60,
                "memoryGiBP50": 2.0,
                "memoryGiBP95": 3.0,
            },
        ]

        result = normalize_multicloud_sources(
            raw_records,
            estate_id="est-00000001",
            estate_key="unit-test-salt",
        )
        src_inv = result["sourceInventory"]
        measured = result["measuredUsage"]

        validate_contract(src_inv, "avd-source-inventory/v1")
        validate_contract(measured, "avd-measured-usage/v1")
        assert_clean_payload(src_inv, context="multicloud-source-inventory")
        assert_clean_payload(measured, context="multicloud-measured-usage")

        platforms_seen = {sp["platform"] for sp in src_inv["sourcePools"]}
        self.assertEqual(platforms_seen, set(SUPPORTED_MULTICLOUD_PLATFORMS))

        # 8 source pools in inventory, but only 7 measured groups (the 6-user cohort is suppressed by k >= 10 floor)
        self.assertEqual(len(src_inv["sourcePools"]), 8)
        self.assertEqual(len(measured["groups"]), 7)

        # Verify multi-tenant-avd gets hp-XXXXXXXX pseudonym while non-AVD gets src-XXXXXXXX
        mt_pool = [sp for sp in src_inv["sourcePools"] if sp["platform"] == "multi-tenant-avd"][0]
        self.assertTrue(mt_pool["id"].startswith("hp-"))
        aws_pool = [sp for sp in src_inv["sourcePools"] if sp["platform"] == "aws-workspaces"][0]
        self.assertTrue(aws_pool["id"].startswith("src-"))
        self.assertEqual(aws_pool["location"], "eastus")

        # Verify deterministic pseudonym generation
        p1 = compute_source_pseudonym(b"unit-test-salt", "src", "ws-bundle-finance-prod")
        p2 = compute_source_pseudonym(b"unit-test-salt", "src", "ws-bundle-finance-prod")
        self.assertEqual(p1, p2)

    def test_multicloud_hybrid_synthetic_archetype_all_tiers(self) -> None:
        for tier in TELEMETRY_TIERS:
            with self.subTest(tier=tier):
                with tempfile.TemporaryDirectory() as tmp:
                    eng_dir = pathlib.Path(tmp)
                    generate_synthetic_estate(
                        eng_dir,
                        archetype="multicloud-hybrid",
                        telemetry_tier=tier,
                        seed=42,
                    )
                    model = join_estate_model(eng_dir)
                    self.assertEqual(len(model["sourcePools"]), 4)
                    platforms = {sp["platform"] for sp in model["sourcePools"]}
                    self.assertEqual(
                        platforms,
                        {"aws-appstream", "vsphere-rvtools", "aws-workspaces", "rds"},
                    )

    def test_collector_script_and_test_pass_redaction_guard(self) -> None:
        repo_root = pathlib.Path(__file__).resolve().parents[1]
        collector = repo_root / "scripts" / "collectors" / "Export-MulticloudSourceInventory.ps1"
        self.assertTrue(collector.exists())
        assert_clean_file(collector)
        assert_clean_file(pathlib.Path(__file__), allow_doc_placeholders=True)


if __name__ == "__main__":
    unittest.main()
