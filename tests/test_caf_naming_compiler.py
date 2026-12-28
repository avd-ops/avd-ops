"""Unit tests for CAF naming previewer and C37 layered deploy-config compiler.

Personal project, not for production, as is, not affiliated with the author's
employer or Microsoft.
"""

from __future__ import annotations

import ast
import copy
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

from scripts.interrogation import (
    CompileConfigError,
    compile_deploy_config,
    preview_caf_names,
    validate_deploy_config,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
INTERROGATION_DIR = REPO_ROOT / "scripts" / "interrogation"
FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures" / "interrogation"

SYNTHETIC_TENANT = "11111111-1111-1111-1111-111111111111"
SYNTHETIC_SUB_A = "22222222-2222-2222-2222-222222222222"
SYNTHETIC_SUB_B = "33333333-3333-3333-3333-333333333333"
SYNTHETIC_SUB_RO = "44444444-4444-4444-4444-444444444444"
SYNTHETIC_SUB_UNAPPROVED = "55555555-5555-5555-5555-555555555555"
SYNTHETIC_DEADLINE = "2026-12-31T23:59:59Z"


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _make_org_c37(**overrides: Any) -> dict[str, Any]:
    doc: dict[str, Any] = {
        "schema": "avd-caf-binding/v1",
        "layer": "org",
        "profileName": "contoso-org",
        "tenantId": SYNTHETIC_TENANT,
        "approvedSubscriptions": [SYNTHETIC_SUB_A, SYNTHETIC_SUB_B],
        "monitoringSubscription": {
            "subscriptionId": SYNTHETIC_SUB_RO,
            "readOnlyPlatformSubscription": True,
        },
        "naming": {
            "components": ["resourceType", "workload", "purpose", "environment", "location"],
            "delimiter": "-",
            "workload": "avd",
            "environment": "prod",
            "resourceTypeCodes": {
                "hostPools": "vdpool",
                "workspaces": "vdws",
            },
        },
        "tagging": {
            "requiredTagKeys": ["environment", "workload", "owner", "costCenter"],
            "standardTags": {
                "environment": "prod",
                "workload": "avd",
                "owner": "platform-team",
                "costCenter": "cc-1000",
            },
            "customTags": {
                "orgUnit": "vdi",
            },
        },
        "resourceGroups": {
            "strategy": "layered",
        },
        "subscriptionGovernance": {
            "allowedLocations": ["eastus2", "centralus"],
            "monthlyBudgetAmount": 2500,
            "budgetActionGroupId": (
                f"/subscriptions/{SYNTHETIC_SUB_A}/resourceGroups/rg-mon"
                "/providers/Microsoft.Insights/actionGroups/ag-avd-budget"
            ),
            "autoShutdownBudgetPercent": 90,
        },
    }
    doc.update(overrides)
    return doc


def _make_stamp_c37(**overrides: Any) -> dict[str, Any]:
    doc: dict[str, Any] = {
        "schema": "avd-caf-binding/v1",
        "layer": "stamp",
        "profileName": "contoso-eus2-stamp",
        "targetSubscriptionId": SYNTHETIC_SUB_A,
        "identifier": "avd01",
        "virtualMachineNamePrefix": "avdvm",
        "naming": {
            "components": ["resourceType", "workload", "purpose", "customToken1", "location"],
            "delimiter": "-",
            "customToken1": "eus2",
            "locationAbbreviation": "eus2",
            "fslogixProfileStoragePrefix": "stcontosoprof",
        },
        "tagging": {
            "requiredTagKeys": ["environment", "workload", "owner", "costCenter", "stamp"],
            "standardTags": {
                "owner": "stamp-team",
            },
            "customTags": {
                "stamp": "eus2-01",
            },
        },
        "resourceGroups": {
            "strategy": "layered",
            "overrides": {
                "vnetResourceGroupName": "rg-contoso-net-eus2",
            },
        },
        "platformReferences": {
            "existingVnetResourceId": (
                f"/subscriptions/{SYNTHETIC_SUB_A}/resourceGroups/rg-contoso-net-eus2"
                "/providers/Microsoft.Network/virtualNetworks/vnet-contoso-eus2"
            ),
            "existingSubnetResourceId": (
                f"/subscriptions/{SYNTHETIC_SUB_A}/resourceGroups/rg-contoso-net-eus2"
                "/providers/Microsoft.Network/virtualNetworks/vnet-contoso-eus2/subnets/snet-hosts"
            ),
        },
    }
    doc.update(overrides)
    return doc


class CafNamePreviewerTests(unittest.TestCase):
    def test_commercial_and_usgov_defaults_pass_all_limits(self) -> None:
        comm = preview_caf_names(
            {
                "path": "standard",
                "cloud": "commercial",
                "location": "eastus2",
                "identifier": "avd01",
                "virtualMachineNamePrefix": "avdvm",
                "deployFSLogixStorage": True,
                "enableMonitoring": True,
            }
        )
        self.assertTrue(comm["ok"], comm["errors"])
        self.assertEqual(comm["schema"], "caf-name-preview/v1")
        self.assertEqual(comm["names"]["hostPool"], "vdpool-avd-avd01-use2")
        self.assertEqual(comm["names"]["sharedKeyVault"], "kv-avd-h60000-use2")

        usgov = preview_caf_names(
            {
                "path": "standard",
                "cloud": "usgov",
                "location": "usgovvirginia",
                "identifier": "gov01",
                "virtualMachineNamePrefix": "govvm",
                "deployFSLogixStorage": True,
                "enableMonitoring": True,
            }
        )
        self.assertTrue(usgov["ok"], usgov["errors"])
        self.assertEqual(usgov["names"]["hostPool"], "vdpool-avd-gov01-va")

    def test_enforces_azure_limits_across_all_resource_types(self) -> None:
        # 1. Resource Group > 90
        rg_bad = preview_caf_names(
            {
                "path": "standard",
                "identifier": "avd01",
                "virtualMachineNamePrefix": "avdvm",
                "resourceGroupOverrides": {"consolidatedResourceGroupName": "rg-" + ("a" * 89)},
            }
        )
        self.assertFalse(rg_bad["ok"])
        self.assertTrue(any("resourceGroups" in e for e in rg_bad["errors"]))

        # 2. Key Vault > 24, double hyphen '--', and leading digit
        kv_long = preview_caf_names(
            {
                "path": "standard",
                "identifier": "avd01",
                "virtualMachineNamePrefix": "avdvm",
                "namingConvention": {"keyVaultNameOverride": "kv-" + ("a" * 25)},
            }
        )
        self.assertFalse(kv_long["ok"])
        self.assertTrue(any("keyVaults" in e for e in kv_long["errors"]))

        kv_double_hyphen = preview_caf_names(
            {
                "path": "standard",
                "identifier": "avd01",
                "virtualMachineNamePrefix": "avdvm",
                "namingConvention": {"keyVaultNameOverride": "kv--bad01"},
            }
        )
        self.assertFalse(kv_double_hyphen["ok"])

        kv_digit = preview_caf_names(
            {
                "path": "standard",
                "identifier": "avd01",
                "virtualMachineNamePrefix": "avdvm",
                "namingConvention": {"keyVaultNameOverride": "1kvbad01"},
            }
        )
        self.assertFalse(kv_digit["ok"])

        # 3. Storage Account > 24, delimiter stripping, and prefix caps (13 / 5)
        st_prof_over = preview_caf_names(
            {
                "path": "standard",
                "identifier": "avd01",
                "virtualMachineNamePrefix": "avdvm",
                "deployFSLogixStorage": True,
                "namingConvention": {"fslogixProfileStoragePrefix": "abcdefghijklmno"},
            }
        )
        self.assertFalse(st_prof_over["ok"])
        self.assertTrue(any("fslogixProfileStoragePrefix" in e for e in st_prof_over["errors"]))

        img_prefix_over = preview_caf_names(
            {
                "path": "standard",
                "identifier": "avd01",
                "virtualMachineNamePrefix": "avdvm",
                "namingConvention": {
                    "imageManagementStoragePrefix": "img001",
                    "locationAbbreviation": "eastus2",
                },
            }
        )
        self.assertFalse(img_prefix_over["ok"])
        self.assertTrue(any("imageManagementStoragePrefix" in e for e in img_prefix_over["errors"]))

        # 4. Dynamic VM NetBIOS 15-char tightening across sessionHostCount 1 vs 10 vs 100
        vm_1 = preview_caf_names(
            {
                "path": "standard",
                "identifier": "avd01",
                "virtualMachineNamePrefix": "avdstd12345678",  # 14 chars + 1 digit = 15
                "sessionHostCount": 1,
            }
        )
        self.assertTrue(vm_1["ok"], vm_1["errors"])

        vm_10_fail = preview_caf_names(
            {
                "path": "standard",
                "identifier": "avd01",
                "virtualMachineNamePrefix": "avdstd12345678",  # 14 + 2 = 16 > 15
                "sessionHostCount": 10,
            }
        )
        self.assertFalse(vm_10_fail["ok"])

        vm_10_ok = preview_caf_names(
            {
                "path": "standard",
                "identifier": "avd01",
                "virtualMachineNamePrefix": "avdstd1234567",  # 13 + 2 = 15
                "sessionHostCount": 10,
            }
        )
        self.assertTrue(vm_10_ok["ok"], vm_10_ok["errors"])

        vm_100_fail = preview_caf_names(
            {
                "path": "standard",
                "identifier": "avd01",
                "virtualMachineNamePrefix": "avdstd1234567",  # 13 + 3 = 16 > 15
                "sessionHostCount": 100,
            }
        )
        self.assertFalse(vm_100_fail["ok"])

        vm_override_fail = preview_caf_names(
            {
                "path": "standard",
                "identifier": "avd01",
                "virtualMachineNamePrefix": "avdvm012345",
                "sessionHostCount": 1,
                "namingConvention": {"virtualMachineNameConvOverride": "avd-SHNAME"},
            }
        )
        self.assertFalse(vm_override_fail["ok"])
        self.assertTrue(any("NetBIOS" in e for e in vm_override_fail["errors"]))

        # 5. Compute Gallery (80), LA (63), DCE (44), HP/WS/AG (64), Scaling Plan (63), Automation/RSV (50)
        long_conv = {
            "components": ["resourceType", "workload", "purpose", "environment", "customToken1", "customToken2", "location"],
            "workload": "workload0123456",
            "environment": "environm0123456",
            "customToken1": "custom101234567",
            "customToken2": "custom201234567",
            "locationAbbreviation": "loc0123456789ab",
            "cpLocationAbbreviation": "loc0123456789ab",
            "vmsLocationAbbreviation": "loc0123456789ab",
        }
        over_limits = preview_caf_names(
            {
                "path": "automated",
                "identifier": "ident0123456789",
                "virtualMachineNamePrefix": "avdauto",
                "enableMonitoring": True,
                "deployImageManagement": True,
                "namingConvention": long_conv,
            }
        )
        self.assertFalse(over_limits["ok"])
        err_text = "\n".join(over_limits["errors"])
        for rtype in (
            "computeGalleries",
            "logAnalyticsWorkspaces",
            "dataCollectionEndpoints",
            "hostPools",
            "workspaces",
            "desktopApplicationGroups",
            "scalingPlans",
            "automationAccounts",
            "recoveryServicesVaults",
        ):
            self.assertIn(rtype, err_text)

        # Automation / RSV starting with digit when non-letter token comes first
        digit_first = preview_caf_names(
            {
                "path": "automated",
                "identifier": "avd01",
                "virtualMachineNamePrefix": "avdauto",
                "namingConvention": {
                    "components": ["customToken1", "resourceType", "purpose", "location"],
                    "customToken1": "1prod",
                },
            }
        )
        self.assertFalse(digit_first["ok"])
        self.assertTrue(any("start with an ASCII letter" in e for e in digit_first["errors"]))

        # Automation / RSV reject underscore delimiter even when enableMonitoring=False
        underscore_delim = preview_caf_names(
            {
                "path": "automated",
                "identifier": "avd01",
                "virtualMachineNamePrefix": "avdauto",
                "enableMonitoring": False,
                "namingConvention": {
                    "delimiter": "_",
                },
            }
        )
        self.assertFalse(underscore_delim["ok"])
        underscore_errs = "\n".join(underscore_delim["errors"])
        self.assertIn("alertsAutomation (automationAccounts)", underscore_errs)
        self.assertIn("vmBackupVault (recoveryServicesVaults)", underscore_errs)

        # Automation account < 6 chars fails
        auto_too_short = preview_caf_names(
            {
                "path": "automated",
                "identifier": "avd01",
                "virtualMachineNamePrefix": "avdauto",
                "enableMonitoring": False,
                "namingConvention": {
                    "components": ["resourceType", "location"],
                    "delimiter": "",
                    "locationAbbreviation": "us",
                    "vmsLocationAbbreviation": "us",
                },
            }
        )
        self.assertFalse(auto_too_short["ok"])
        self.assertTrue(
            any("alertsAutomation (automationAccounts)" in e for e in auto_too_short["errors"])
        )

    def test_preview_cli_json_and_strict(self) -> None:
        proc = subprocess.run(
            [
                sys.executable,
                str(INTERROGATION_DIR / "preview_caf_names.py"),
                "--path",
                "poc",
                "--cloud",
                "commercial",
                "--location",
                "centralus",
                "--identifier",
                "avdpoc",
                "--vm-prefix",
                "avdpoc",
                "--json",
            ],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            check=True,
        )
        payload = json.loads(proc.stdout)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["names"]["consolidatedResourceGroup"], "rg-avd-avdpoc-usc")

        # Strict mode converts warnings to failure (exit 1)
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "poc-warn.json"
            cfg_path.write_text(
                json.dumps(
                    {
                        "path": "poc",
                        "identifier": "avdpoc",
                        "virtualMachineNamePrefix": "avdpoc",
                        "namingConvention": {"workload": "custom"},
                    }
                ),
                encoding="utf-8",
            )
            strict_proc = subprocess.run(
                [
                    sys.executable,
                    str(INTERROGATION_DIR / "preview_caf_names.py"),
                    "--config",
                    str(cfg_path),
                    "--strict",
                    "--json",
                ],
                cwd=REPO_ROOT,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(strict_proc.returncode, 1)
            strict_out = json.loads(strict_proc.stdout)
            self.assertFalse(strict_out["ok"])


class CompilerC37MergeAndGuardsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.std_c19 = _load_json(FIXTURES_DIR / "c19-standard-itar-v2.json")
        self.poc_c19 = _load_json(FIXTURES_DIR / "c19-poc-v1.json")

    def test_layered_org_stamp_merge_and_cli_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            org_path = Path(tmp) / "org.json"
            stamp_path = Path(tmp) / "stamp.json"
            org_path.write_text(json.dumps(_make_org_c37()), encoding="utf-8")
            stamp_path.write_text(json.dumps(_make_stamp_c37()), encoding="utf-8")

            warnings_out: list[str] = []
            cfg = compile_deploy_config(
                self.std_c19,
                lab_run_id="prod-run-01",
                deadline_utc=SYNTHETIC_DEADLINE,
                is_lab=False,
                org_caf_binding=org_path,
                caf_binding=stamp_path,
                warnings_out=warnings_out,
            )
            validate_deploy_config(cfg)
            self.assertEqual(cfg["tenantId"], SYNTHETIC_TENANT)
            self.assertEqual(cfg["targetSubscriptionId"], SYNTHETIC_SUB_A)
            self.assertEqual(cfg["approvedSubscriptions"], [SYNTHETIC_SUB_A, SYNTHETIC_SUB_B])
            self.assertEqual(cfg["readOnlyPlatformSubscriptions"], [SYNTHETIC_SUB_RO])
            self.assertEqual(cfg["monitoringSubscriptionId"], SYNTHETIC_SUB_RO)
            self.assertEqual(cfg["identifier"], "avd01")
            self.assertEqual(cfg["virtualMachineNamePrefix"], "avdvm")
            self.assertEqual(cfg["tags"]["owner"], "stamp-team")
            self.assertEqual(cfg["tags"]["costCenter"], "cc-1000")
            self.assertEqual(cfg["tags"]["stamp"], "eus2-01")
            self.assertEqual(cfg["requiredTagKeys"], ["costCenter", "environment", "owner", "stamp", "workload"])
            self.assertEqual(cfg["resourceGroupOverrides"], {"vnetResourceGroupName": "rg-contoso-net-eus2"})
            self.assertNotIn("connectivitySubscriptionId", cfg)
            self.assertTrue(any("resourceTypeCodes" in w for w in warnings_out))

    def test_cli_vs_c37_conflict_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            org_path = Path(tmp) / "org.json"
            stamp_path = Path(tmp) / "stamp.json"
            org_path.write_text(json.dumps(_make_org_c37()), encoding="utf-8")
            stamp_path.write_text(json.dumps(_make_stamp_c37()), encoding="utf-8")

            with self.assertRaises(CompileConfigError):
                compile_deploy_config(
                    self.std_c19,
                    tenant_id=SYNTHETIC_SUB_UNAPPROVED,
                    lab_run_id="prod-run-01",
                    deadline_utc=SYNTHETIC_DEADLINE,
                    is_lab=False,
                    org_caf_binding=org_path,
                    caf_binding=stamp_path,
                )

            with self.assertRaises(CompileConfigError):
                compile_deploy_config(
                    self.std_c19,
                    identifier="otherid",
                    lab_run_id="prod-run-01",
                    deadline_utc=SYNTHETIC_DEADLINE,
                    is_lab=False,
                    org_caf_binding=org_path,
                    caf_binding=stamp_path,
                )

            with self.assertRaises(CompileConfigError):
                compile_deploy_config(
                    self.std_c19,
                    approved_subscriptions=[SYNTHETIC_SUB_A],  # mismatches org [A, B]
                    lab_run_id="prod-run-01",
                    deadline_utc=SYNTHETIC_DEADLINE,
                    is_lab=False,
                    org_caf_binding=org_path,
                    caf_binding=stamp_path,
                )

    def test_strict_naming_promotes_template_warnings_to_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            org_path = Path(tmp) / "org.json"
            stamp_path = Path(tmp) / "stamp.json"
            org_path.write_text(json.dumps(_make_org_c37()), encoding="utf-8")
            stamp_path.write_text(json.dumps(_make_stamp_c37()), encoding="utf-8")

            with self.assertRaises(CompileConfigError):
                compile_deploy_config(
                    self.std_c19,
                    lab_run_id="prod-run-01",
                    deadline_utc=SYNTHETIC_DEADLINE,
                    is_lab=False,
                    org_caf_binding=org_path,
                    caf_binding=stamp_path,
                    strict_naming=True,
                )

    def test_confinement_rejects_git_onedrive_oversize_depth_bom_dups_and_symlink(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)

            # 1. > 512 KB
            big_path = tmp_dir / "big.json"
            big_doc = _make_org_c37(profileName="big")
            big_doc["tagging"]["customTags"] = {"k": "x" * 530000}
            big_path.write_text(json.dumps(big_doc), encoding="utf-8")
            with self.assertRaises(CompileConfigError):
                compile_deploy_config(
                    self.std_c19,
                    lab_run_id="r1",
                    deadline_utc=SYNTHETIC_DEADLINE,
                    is_lab=False,
                    org_caf_binding=big_path,
                    caf_binding=_make_stamp_c37(),
                )

            # 2. Depth > 12
            deep_path = tmp_dir / "deep.json"
            nested: Any = "leaf"
            for _ in range(13):
                nested = {"n": nested}
            deep_path.write_text(json.dumps({"schema": "avd-caf-binding/v1", "layer": "org", "extra": nested}), encoding="utf-8")
            with self.assertRaises(CompileConfigError):
                compile_deploy_config(
                    self.std_c19,
                    lab_run_id="r1",
                    deadline_utc=SYNTHETIC_DEADLINE,
                    is_lab=False,
                    org_caf_binding=deep_path,
                    caf_binding=_make_stamp_c37(),
                )

            # 3. UTF-8 BOM
            bom_path = tmp_dir / "bom.json"
            bom_path.write_bytes(b"\xef\xbb\xbf" + json.dumps(_make_org_c37()).encode("utf-8"))
            with self.assertRaises(CompileConfigError):
                compile_deploy_config(
                    self.std_c19,
                    lab_run_id="r1",
                    deadline_utc=SYNTHETIC_DEADLINE,
                    is_lab=False,
                    org_caf_binding=bom_path,
                    caf_binding=_make_stamp_c37(),
                )

            # 4. Case-insensitive duplicate key
            dup_path = tmp_dir / "dup.json"
            dup_path.write_text('{"schema":"avd-caf-binding/v1","layer":"org","Layer":"org"}', encoding="utf-8")
            with self.assertRaises(CompileConfigError):
                compile_deploy_config(
                    self.std_c19,
                    lab_run_id="r1",
                    deadline_utc=SYNTHETIC_DEADLINE,
                    is_lab=False,
                    org_caf_binding=dup_path,
                    caf_binding=_make_stamp_c37(),
                )

            # 5. .git working tree
            git_dir = tmp_dir / "repo"
            (git_dir / ".git").mkdir(parents=True)
            in_git = git_dir / "org.json"
            in_git.write_text(json.dumps(_make_org_c37()), encoding="utf-8")
            with self.assertRaises(CompileConfigError):
                compile_deploy_config(
                    self.std_c19,
                    lab_run_id="r1",
                    deadline_utc=SYNTHETIC_DEADLINE,
                    is_lab=False,
                    org_caf_binding=in_git,
                    caf_binding=_make_stamp_c37(),
                )

            # 6. OneDrive path segment
            od_dir = tmp_dir / "OneDrive"
            od_dir.mkdir()
            in_od = od_dir / "org.json"
            in_od.write_text(json.dumps(_make_org_c37()), encoding="utf-8")
            with self.assertRaises(CompileConfigError):
                compile_deploy_config(
                    self.std_c19,
                    lab_run_id="r1",
                    deadline_utc=SYNTHETIC_DEADLINE,
                    is_lab=False,
                    org_caf_binding=in_od,
                    caf_binding=_make_stamp_c37(),
                )

            # 7. Symlink rejection
            real_org = tmp_dir / "real-org.json"
            real_org.write_text(json.dumps(_make_org_c37()), encoding="utf-8")
            link_org = tmp_dir / "link-org.json"
            try:
                os.symlink(real_org, link_org)
                symlink_created = True
            except OSError:
                symlink_created = False

            if symlink_created:
                with self.assertRaises(CompileConfigError):
                    compile_deploy_config(
                        self.std_c19,
                        lab_run_id="r1",
                        deadline_utc=SYNTHETIC_DEADLINE,
                        is_lab=False,
                        org_caf_binding=link_org,
                        caf_binding=_make_stamp_c37(),
                    )
            else:
                with (
                    mock.patch("pathlib.Path.is_symlink", return_value=True),
                    self.assertRaises(CompileConfigError),
                ):
                    compile_deploy_config(
                        self.std_c19,
                        lab_run_id="r1",
                        deadline_utc=SYNTHETIC_DEADLINE,
                        is_lab=False,
                        org_caf_binding=real_org,
                        caf_binding=_make_stamp_c37(),
                    )

    def test_security_and_smuggling_scan_is_non_echoing(self) -> None:
        secret_value = "SharedAccess" + "Key=SyntheticTestSecretValue0001"
        private_tag_key = "privSecretTagAlpha"
        bad_stamp_secret = _make_stamp_c37()
        bad_stamp_secret["tagging"]["customTags"] = {private_tag_key: secret_value}

        with self.assertRaises(CompileConfigError) as ctx1:
            compile_deploy_config(
                self.std_c19,
                lab_run_id="r1",
                deadline_utc=SYNTHETIC_DEADLINE,
                is_lab=False,
                org_caf_binding=_make_org_c37(),
                caf_binding=bad_stamp_secret,
            )
        msg1 = str(ctx1.exception)
        self.assertIn("E_SECRET_VALUE", msg1)
        self.assertNotIn(secret_value, msg1)
        self.assertNotIn(private_tag_key, msg1)

        # Case-insensitive secret key name inside customTags must not echo tag key name
        bad_key_name = "my_api_key_token"
        bad_stamp_key = _make_stamp_c37()
        bad_stamp_key["tagging"]["customTags"] = {bad_key_name: "harmless"}
        with self.assertRaises(CompileConfigError) as ctx2:
            compile_deploy_config(
                self.std_c19,
                lab_run_id="r1",
                deadline_utc=SYNTHETIC_DEADLINE,
                is_lab=False,
                org_caf_binding=_make_org_c37(),
                caf_binding=bad_stamp_key,
            )
        msg2 = str(ctx2.exception)
        self.assertIn("E_SECRET_KEY", msg2)
        self.assertNotIn(bad_key_name, msg2)

        # Bidi, zero-width, C1, and astral Unicode tag smuggling characters
        for payload in (
            "prod\u202eevil",
            "prod\u200bzero",
            "prod\x85c1",
            "prod\U000e0041tag",
        ):
            bad_smuggle = _make_stamp_c37()
            bad_smuggle["tagging"]["standardTags"]["owner"] = payload
            with self.subTest(payload=repr(payload)), self.assertRaises(CompileConfigError) as ctx3:
                compile_deploy_config(
                    self.std_c19,
                    lab_run_id="r1",
                    deadline_utc=SYNTHETIC_DEADLINE,
                    is_lab=False,
                    org_caf_binding=_make_org_c37(),
                    caf_binding=bad_smuggle,
                )
            self.assertIn("E_SMUGGLING_CHAR", str(ctx3.exception))
            self.assertNotIn(payload, str(ctx3.exception))

    def test_recursive_schema_validation_and_lab_tag_cap(self) -> None:
        # isLab=True caps tags at 45; isLab=False allows 50
        base_cfg = compile_deploy_config(
            self.poc_c19,
            tenant_id=SYNTHETIC_TENANT,
            target_subscription_id=SYNTHETIC_SUB_A,
            approved_subscriptions=[SYNTHETIC_SUB_A],
            lab_run_id="lab-tag-cap",
            identifier="avdpoc",
            vm_prefix="avdpoc",
            deadline_utc=SYNTHETIC_DEADLINE,
            is_lab=True,
        )
        cfg_46 = copy.deepcopy(base_cfg)
        cfg_46["tags"] = {f"tagKey{i:02d}": "val" for i in range(46)}
        with self.assertRaises(CompileConfigError):
            validate_deploy_config(cfg_46)

        cfg_prod_50 = copy.deepcopy(base_cfg)
        cfg_prod_50["isLab"] = False
        cfg_prod_50["keyVaultEnablePurgeProtection"] = True
        cfg_prod_50["externalAttachEligible"] = False
        cfg_prod_50["tags"] = {f"tagKey{i:02d}": "val" for i in range(50)}
        validate_deploy_config(cfg_prod_50)

        # Invalid nested property inside namingConvention
        bad_nc = copy.deepcopy(base_cfg)
        bad_nc["namingConvention"] = {"workload": "INVALID_UPPER"}
        with self.assertRaises(CompileConfigError):
            validate_deploy_config(bad_nc)

    def test_c19_governance_rules_and_audit_retention_metering(self) -> None:
        # 1. caf-precreated-rg-lab-ban on strategy and consolidatedResourceGroupName
        c19_pre = copy.deepcopy(self.std_c19)
        c19_pre["resourceGroupStrategy"] = "existing-precreated"
        with self.assertRaises(CompileConfigError):
            compile_deploy_config(
                c19_pre,
                lab_run_id="lab-ban-1",
                deadline_utc=SYNTHETIC_DEADLINE,
                is_lab=True,
                org_caf_binding=_make_org_c37(resourceGroups={"strategy": "existing-precreated"}),
                caf_binding=_make_stamp_c37(resourceGroups={"strategy": "existing-precreated"}),
            )

        with self.assertRaises(CompileConfigError):
            compile_deploy_config(
                self.std_c19,
                lab_run_id="lab-ban-2",
                deadline_utc=SYNTHETIC_DEADLINE,
                is_lab=True,
                org_caf_binding=_make_org_c37(),
                caf_binding=_make_stamp_c37(
                    resourceGroups={"overrides": {"consolidatedResourceGroupName": "rg-existing-shared"}}
                ),
            )

        # 2. caf-precreated-rg-required when isLab=False and overrides missing
        with self.assertRaises(CompileConfigError):
            compile_deploy_config(
                c19_pre,
                lab_run_id="prod-req-1",
                deadline_utc=SYNTHETIC_DEADLINE,
                is_lab=False,
                org_caf_binding=_make_org_c37(resourceGroups={"strategy": "existing-precreated"}),
                caf_binding=_make_stamp_c37(resourceGroups={"strategy": "existing-precreated"}),
            )

        # 3. caf-residency-allowed-locations (a), (b), (c)
        c19_sc = copy.deepcopy(self.std_c19)
        c19_sc["platformGovernance"] = "avd-self-contained"
        with self.assertRaises(CompileConfigError):
            compile_deploy_config(
                c19_sc,
                lab_run_id="res-a",
                deadline_utc=SYNTHETIC_DEADLINE,
                is_lab=False,
                org_caf_binding=_make_org_c37(subscriptionGovernance={"monthlyBudgetAmount": 1000}),
                caf_binding=_make_stamp_c37(),
            )
        with self.assertRaises(CompileConfigError):
            compile_deploy_config(
                c19_sc,
                lab_run_id="res-b",
                deadline_utc=SYNTHETIC_DEADLINE,
                is_lab=False,
                org_caf_binding=_make_org_c37(subscriptionGovernance={"allowedLocations": ["centralus"]}),
                caf_binding=_make_stamp_c37(),
            )
        with self.assertRaises(CompileConfigError):
            compile_deploy_config(
                c19_sc,
                lab_run_id="res-c",
                deadline_utc=SYNTHETIC_DEADLINE,
                is_lab=False,
                org_caf_binding=_make_org_c37(subscriptionGovernance={"allowedLocations": ["eastus2", "westus2"]}),
                caf_binding=_make_stamp_c37(),
            )

        # 4. caf-audit-retention-gate: lab > 31 rejected; prod > 31 requires ingestion GB and meters extended retention
        c19_ret = copy.deepcopy(self.std_c19)
        c19_ret["auditRetentionDays"] = 365
        with self.assertRaises(CompileConfigError):
            compile_deploy_config(
                c19_ret,
                lab_run_id="ret-lab",
                deadline_utc=SYNTHETIC_DEADLINE,
                is_lab=True,
                org_caf_binding=_make_org_c37(),
                caf_binding=_make_stamp_c37(),
            )
        with self.assertRaises(CompileConfigError):
            compile_deploy_config(
                c19_ret,
                lab_run_id="ret-no-gb",
                deadline_utc=SYNTHETIC_DEADLINE,
                is_lab=False,
                org_caf_binding=_make_org_c37(),
                caf_binding=_make_stamp_c37(),
            )

        cfg_metered = compile_deploy_config(
            c19_ret,
            lab_run_id="ret-ok",
            deadline_utc=SYNTHETIC_DEADLINE,
            is_lab=False,
            org_caf_binding=_make_org_c37(),
            caf_binding=_make_stamp_c37(),
            estimated_monthly_ingestion_gb=10.0,
        )
        self.assertEqual(cfg_metered["auditRetentionDays"], 365)
        self.assertEqual(cfg_metered["estimatedMonthlyIngestionGb"], 10.0)
        expected_ext = round(10.0 * ((365 - 31) / 30.4375), 4)
        self.assertEqual(cfg_metered["usageAssumptions"]["logAnalyticsExtendedRetentionGb"], expected_ext)

        cfg_ceilings = compile_deploy_config(
            c19_ret,
            lab_run_id="ret-ok-ceilings",
            deadline_utc="2027-01-10T04:00:00Z",
            now_utc="2026-12-27T04:00:00Z",
            is_lab=False,
            org_caf_binding=_make_org_c37(),
            caf_binding=_make_stamp_c37(),
            estimated_monthly_ingestion_gb=10.0,
            resolve_estimate_ceilings=True,
        )
        self.assertEqual(cfg_ceilings["unknownCeilings"]["logAnalytics:ExtendedRetention"], 1.0)

    def test_read_only_disjointness_reserved_lab_tags_and_naming_invariants(self) -> None:
        # 1. Disjointness: RO sub in approvedSubscriptions fails closed
        with self.assertRaises(CompileConfigError):
            compile_deploy_config(
                self.std_c19,
                lab_run_id="ro-overlap",
                deadline_utc=SYNTHETIC_DEADLINE,
                is_lab=False,
                org_caf_binding=_make_org_c37(
                    monitoringSubscription={
                        "subscriptionId": SYNTHETIC_SUB_B,
                        "readOnlyPlatformSubscription": True,
                    }
                ),
                caf_binding=_make_stamp_c37(),
            )

        # 2. Reserved lab tags rejected on both isLab=True and isLab=False
        for is_lab_val in (True, False):
            for reserved_key in ("avdops-lab-run", "teardownDeadlineUtc", "avdops-lab-subscription"):
                bad_stamp = _make_stamp_c37()
                bad_stamp["tagging"]["customTags"] = {reserved_key: "spoof"}
                with self.subTest(is_lab=is_lab_val, reserved_key=reserved_key), self.assertRaises(CompileConfigError):
                    compile_deploy_config(
                        self.std_c19,
                        lab_run_id="lab-spoof",
                        deadline_utc=SYNTHETIC_DEADLINE,
                        is_lab=is_lab_val,
                        org_caf_binding=_make_org_c37(),
                        caf_binding=bad_stamp,
                    )

        # 3. Missing purpose component or unset token fails closed
        with self.assertRaises(CompileConfigError):
            compile_deploy_config(
                self.std_c19,
                lab_run_id="no-purpose",
                deadline_utc=SYNTHETIC_DEADLINE,
                is_lab=False,
                org_caf_binding=_make_org_c37(),
                caf_binding=_make_stamp_c37(naming={"components": ["resourceType", "workload", "location"]}),
            )
        with self.assertRaises(CompileConfigError):
            compile_deploy_config(
                self.std_c19,
                lab_run_id="unset-tok",
                deadline_utc=SYNTHETIC_DEADLINE,
                is_lab=False,
                org_caf_binding=_make_org_c37(),
                caf_binding=_make_stamp_c37(
                    naming={"components": ["resourceType", "workload", "purpose", "customToken2", "location"]}
                ),
            )

        # 4. standardTags vs customTags collision & requiredTagKeys casing conflict
        with self.assertRaises(CompileConfigError):
            compile_deploy_config(
                self.std_c19,
                lab_run_id="std-cust-col",
                deadline_utc=SYNTHETIC_DEADLINE,
                is_lab=False,
                org_caf_binding=_make_org_c37(),
                caf_binding=_make_stamp_c37(tagging={"customTags": {"Owner": "override-attempt"}}),
            )
        with self.assertRaises(CompileConfigError):
            compile_deploy_config(
                self.std_c19,
                lab_run_id="req-case-col",
                deadline_utc=SYNTHETIC_DEADLINE,
                is_lab=False,
                org_caf_binding=_make_org_c37(),
                caf_binding=_make_stamp_c37(tagging={"requiredTagKeys": ["Owner"]}),
            )

    def test_ast_stdlib_only_new_modules(self) -> None:
        allowed_stdlib = set(sys.stdlib_module_names) | {"scripts"}
        for fname in ("preview_caf_names.py", "compile_deploy_config.py", "__init__.py"):
            py_path = INTERROGATION_DIR / fname
            tree = ast.parse(py_path.read_text(encoding="utf-8"), filename=str(py_path))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        top = alias.name.split(".")[0]
                        self.assertIn(top, allowed_stdlib, f"Non-stdlib import {top!r} in {fname}")
                elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                    top = node.module.split(".")[0]
                    self.assertIn(top, allowed_stdlib, f"Non-stdlib import {top!r} in {fname}")
