"""Cross-compiler parity and T6 -> T2 -> T1 $0 offline capstone tests.

Personal project, not for production, as is, not affiliated with the author's
employer or Microsoft.
"""

from __future__ import annotations

import copy
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

from scripts.interrogation import (
    CompileConfigError,
    compile_deploy_config,
    jcs_dumps,
    sha256_jcs,
    validate_deploy_config,
)
from scripts.interrogation.compile_deploy_config import (
    compile_byo_deployer_handoff,
    compile_deploy_or_handoff,
    validate_byo_deployer_handoff,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
INTERROGATION_DIR = REPO_ROOT / "scripts" / "interrogation"
DEPLOY_CONTRACT_PATH = REPO_ROOT / "site" / "deploy" / "deploy-contract.json"

SYNTHETIC_TENANT = "11111111-1111-1111-1111-111111111111"
SYNTHETIC_SUB_A = "22222222-2222-2222-2222-222222222222"
SYNTHETIC_SUB_B = "33333333-3333-3333-3333-333333333333"
SYNTHETIC_SUB_RO = "44444444-4444-4444-4444-444444444444"
SYNTHETIC_NOW_UTC = "2026-12-27T04:00:00Z"
SYNTHETIC_DEADLINE_UTC = "2027-01-03T04:00:00Z"
VALID_HASH_1 = "sha256:" + ("1" * 64)
VALID_HASH_2 = "sha256:" + ("2" * 64)
VALID_WAIVER_HASH = "sha256:" + ("a" * 64)


def _has_pwsh() -> bool:
    return shutil.which("pwsh") is not None


def _resolve_toolkit_deploy_root() -> Path | None:
    env_override = os.environ.get("AVD_TOOLKIT_DEPLOY_ROOT", "").strip()
    candidate = Path(env_override) if env_override else (REPO_ROOT.parent / "avd-toolkit" / "deploy")
    required = (
        candidate / "scripts" / "deploy" / "FederalAvdDeploy.psm1",
        candidate / "scripts" / "deploy" / "Invoke-FederalAvdDeploy.ps1",
        candidate / "scripts" / "deploy" / "ConvertFrom-AvdIntakeToDeployConfig.ps1",
    )
    if all(p.is_file() for p in required):
        return candidate
    return None


def _can_run_ps_parity() -> bool:
    return _has_pwsh() and _resolve_toolkit_deploy_root() is not None


def _make_intake_v2(**overrides: Any) -> dict[str, Any]:
    doc: dict[str, Any] = {
        "schema": "avd-intake/v2",
        "estate": "est-0a1b2c3d",
        "answeredOn": "2026-12-27",
        "cloud": "commercial",
        "complianceProfile": "standard",
        "isolationClass": "standard",
        "residency": {"required": False, "regions": []},
        "preferredRegions": ["centralus"],
        "existingHub": "none",
        "identityConstraints": "entra-only",
        "workingHours": {
            "start": "08:00",
            "end": "18:00",
            "days": ["Mon", "Tue", "Wed", "Thu", "Fri"],
            "timeZone": "UTC",
        },
        "infraPosture": "near-zero",
        "profileSolution": "fslogix",
        "profileStorageType": "azure-files",
        "sampleBand": "10-25",
        "waivers": [],
        "interrogation": {
            "ruleSetSha256": VALID_HASH_1,
            "designFingerprint": VALID_HASH_2,
            "status": "aligned",
            "costGuardOutcome": "positive",
        },
    }
    doc.update(overrides)
    return doc


def _make_org_c37() -> dict[str, Any]:
    return {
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
        },
    }


def _make_stamp_c37() -> dict[str, Any]:
    return {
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


def _invoke_ps_converter(
    work_dir: Path,
    intake_path: Path,
    params: dict[str, Any],
    *,
    expect_fail: bool = False,
) -> dict[str, Any]:
    toolkit_deploy_root = _resolve_toolkit_deploy_root()
    if toolkit_deploy_root is None:
        raise RuntimeError("avd-toolkit/deploy checkout (or AVD_TOOLKIT_DEPLOY_ROOT) is required.")
    ps_module = toolkit_deploy_root / "scripts" / "deploy" / "FederalAvdDeploy.psm1"
    ps_converter = toolkit_deploy_root / "scripts" / "deploy" / "ConvertFrom-AvdIntakeToDeployConfig.ps1"

    def _ps_sq(path: Path) -> str:
        return path.as_posix().replace("'", "''")

    params_path = work_dir / "ps-params.json"
    out_path = work_dir / "ps-result.json"
    params_path.write_text(json.dumps(params, indent=2), encoding="utf-8")

    ps_code = f"""
$ErrorActionPreference = 'Stop'
Import-Module -Name '{_ps_sq(ps_module)}' -Force
$raw = [System.IO.File]::ReadAllText('{_ps_sq(params_path)}', [System.Text.UTF8Encoding]::new($false))
$pObj = ConvertFrom-Json -InputObject $raw -AsHashtable -DateKind String
$splat = @{{}}
foreach ($k in $pObj.Keys) {{
    $splat[$k] = $pObj[$k]
}}
$splat['Path'] = '{_ps_sq(intake_path)}'
$splat['RepoRoot'] = '{_ps_sq(toolkit_deploy_root)}'
$cfg = & '{_ps_sq(ps_converter)}' @splat
$res = [ordered]@{{
    config = $cfg
    jcs = (ConvertTo-AvdJcsJson -InputObject $cfg)
    sha256 = (Get-AvdJcsSha256 -InputObject $cfg)
}}
$json = [System.Text.Json.JsonSerializer]::Serialize($res, [object])
[System.IO.File]::WriteAllText('{out_path.as_posix()}', $json, [System.Text.UTF8Encoding]::new($false))
"""
    proc = subprocess.run(
        ["pwsh", "-NoProfile", "-NonInteractive", "-Command", ps_code],
        cwd=toolkit_deploy_root,
        capture_output=True,
        text=True,
        check=False,
    )
    if expect_fail:
        if proc.returncode == 0:
            raise AssertionError("Expected PowerShell compiler to fail closed, but it exited 0.")
        return {"stderr": proc.stderr, "returncode": proc.returncode}
    if proc.returncode != 0:
        raise AssertionError(f"PowerShell compiler failed ({proc.returncode}):\n{proc.stderr}\n{proc.stdout}")
    return json.loads(out_path.read_text(encoding="utf-8"))


class CompilerParityAndCapstoneTests(unittest.TestCase):
    def setUp(self) -> None:
        self.contract = json.loads(DEPLOY_CONTRACT_PATH.read_text(encoding="utf-8"))

    def _assert_parity(
        self,
        label: str,
        intake: dict[str, Any],
        py_kwargs: dict[str, Any],
        ps_params: dict[str, Any],
    ) -> tuple[dict[str, Any], Path]:
        with tempfile.TemporaryDirectory(prefix="avdops-parity-") as tmp:
            tmp_dir = Path(tmp)
            intake_path = tmp_dir / "intake-v2.json"
            intake_path.write_text(json.dumps(intake, indent=2), encoding="utf-8")

            py_cfg = compile_deploy_config(
                intake,
                strict_interrogation=True,
                now_utc=SYNTHETIC_NOW_UTC,
                resolve_estimate_ceilings=True,
                **py_kwargs,
            )
            validate_deploy_config(py_cfg)

            ps_res = _invoke_ps_converter(tmp_dir, intake_path, ps_params)
            ps_cfg = ps_res["config"]
            py_jcs = jcs_dumps(py_cfg)
            py_sha = f"sha256:{sha256_jcs(py_cfg)}"

            self.assertEqual(py_cfg, ps_cfg, f"{label}: config dict mismatch")
            self.assertEqual(py_jcs, ps_res["jcs"], f"{label}: RFC 8785 JCS mismatch")
            self.assertEqual(py_sha, ps_res["sha256"], f"{label}: RFC 8785 SHA-256 mismatch")
            return py_cfg, tmp_dir

    @unittest.skipUnless(_can_run_ps_parity(), "pwsh and avd-toolkit/deploy are required for PowerShell parity tests")
    def test_parity_automated_lab_customermanaged_overrides_and_vm_apps(self) -> None:
        auto_lab_intake = _make_intake_v2(
            preferredRegions=["eastus2"],
            existingHub="none",
            identityConstraints="hybrid-ad",
            infraPosture="enterprise",
            licenseTier="e5",
            profileStorageType="azure-files",
            sampleBand="26-100",
        )
        vm_apps = [
            {
                "packageReferenceId": (
                    f"/subscriptions/{SYNTHETIC_SUB_A}/resourceGroups/rg-gal/providers/Microsoft.Compute"
                    "/galleries/gal1/applications/guest/versions/1.0.0"
                ),
                "order": 1,
                "treatFailureAsDeploymentFailure": True,
            }
        ]
        # 1. Automated lab default -> CustomerManaged, helperVm priced, LA >= 0.5, sessionHostVmApplications parity
        cfg_default, _ = self._assert_parity(
            "automated-lab-cm-default",
            auto_lab_intake,
            {
                "tenant_id": SYNTHETIC_TENANT,
                "target_subscription_id": SYNTHETIC_SUB_A,
                "approved_subscriptions": [SYNTHETIC_SUB_A],
                "lab_run_id": "lab-20261227-autocm",
                "identifier": "avdacm",
                "vm_prefix": "avdacm1",
                "location_override": "eastus2",
                "deadline_utc": SYNTHETIC_DEADLINE_UTC,
                "is_lab": True,
                "path_override": "automated",
                "identity_solution": "EntraKerberos-Hybrid",
                "session_host_vm_applications": vm_apps,
            },
            {
                "TenantId": SYNTHETIC_TENANT,
                "TargetSubscriptionId": SYNTHETIC_SUB_A,
                "ApprovedSubscriptions": [SYNTHETIC_SUB_A],
                "Location": "eastus2",
                "Identifier": "avdacm",
                "VirtualMachineNamePrefix": "avdacm1",
                "TeardownDeadlineUtc": SYNTHETIC_DEADLINE_UTC,
                "FederalAvdRef": self.contract["pinnedSha40"],
                "LabRunId": "lab-20261227-autocm",
                "NowUtc": SYNTHETIC_NOW_UTC,
                "PathOverride": "automated",
                "IdentitySolution": "EntraKerberos-Hybrid",
                "IsLab": True,
                "SessionHostVmApplications": vm_apps,
            },
        )
        self.assertEqual(cfg_default["keyManagementDisks"], "CustomerManaged")
        self.assertEqual(cfg_default["fslogixKeyManagementStorage"], "PlatformManaged")
        self.assertNotIn("hsmRetentionDays", cfg_default)
        self.assertGreaterEqual(cfg_default["logAnalyticsDailyQuotaGb"], 0.5)
        self.assertEqual(cfg_default["sessionHostVmApplications"], vm_apps)

        # 2. Explicit CustomerManagedHSM override on automated lab and CustomerManaged on standard lab
        cfg_hsm_ov, _ = self._assert_parity(
            "automated-lab-hsm-override",
            auto_lab_intake,
            {
                "tenant_id": SYNTHETIC_TENANT,
                "target_subscription_id": SYNTHETIC_SUB_A,
                "approved_subscriptions": [SYNTHETIC_SUB_A],
                "lab_run_id": "lab-20261227-autohsm",
                "identifier": "avdahsm",
                "vm_prefix": "avdahsm1",
                "location_override": "eastus2",
                "deadline_utc": SYNTHETIC_DEADLINE_UTC,
                "is_lab": True,
                "path_override": "automated",
                "identity_solution": "EntraKerberos-Hybrid",
                "key_management_disks": "CustomerManagedHSM",
            },
            {
                "TenantId": SYNTHETIC_TENANT,
                "TargetSubscriptionId": SYNTHETIC_SUB_A,
                "ApprovedSubscriptions": [SYNTHETIC_SUB_A],
                "Location": "eastus2",
                "Identifier": "avdahsm",
                "VirtualMachineNamePrefix": "avdahsm1",
                "TeardownDeadlineUtc": SYNTHETIC_DEADLINE_UTC,
                "FederalAvdRef": self.contract["pinnedSha40"],
                "LabRunId": "lab-20261227-autohsm",
                "NowUtc": SYNTHETIC_NOW_UTC,
                "PathOverride": "automated",
                "IdentitySolution": "EntraKerberos-Hybrid",
                "IsLab": True,
                "KeyManagementDisks": "CustomerManagedHSM",
            },
        )
        self.assertEqual(cfg_hsm_ov["keyManagementDisks"], "CustomerManagedHSM")
        self.assertEqual(cfg_hsm_ov["hsmRetentionDays"], 90)

        cfg_std_cm, _ = self._assert_parity(
            "standard-lab-cm-override",
            auto_lab_intake,
            {
                "tenant_id": SYNTHETIC_TENANT,
                "target_subscription_id": SYNTHETIC_SUB_A,
                "approved_subscriptions": [SYNTHETIC_SUB_A],
                "lab_run_id": "lab-20261227-stdcm",
                "identifier": "avdscm",
                "vm_prefix": "avdscm1",
                "location_override": "eastus2",
                "deadline_utc": SYNTHETIC_DEADLINE_UTC,
                "is_lab": True,
                "path_override": "standard",
                "identity_solution": "EntraKerberos-Hybrid",
                "key_management_disks": "CustomerManaged",
            },
            {
                "TenantId": SYNTHETIC_TENANT,
                "TargetSubscriptionId": SYNTHETIC_SUB_A,
                "ApprovedSubscriptions": [SYNTHETIC_SUB_A],
                "Location": "eastus2",
                "Identifier": "avdscm",
                "VirtualMachineNamePrefix": "avdscm1",
                "TeardownDeadlineUtc": SYNTHETIC_DEADLINE_UTC,
                "FederalAvdRef": self.contract["pinnedSha40"],
                "LabRunId": "lab-20261227-stdcm",
                "NowUtc": SYNTHETIC_NOW_UTC,
                "PathOverride": "standard",
                "IdentitySolution": "EntraKerberos-Hybrid",
                "IsLab": True,
                "KeyManagementDisks": "CustomerManaged",
            },
        )
        self.assertEqual(cfg_std_cm["keyManagementDisks"], "CustomerManaged")

        cfg_dep_vm, _ = self._assert_parity(
            "automated-lab-deployment-vm-size-override",
            auto_lab_intake,
            {
                "tenant_id": SYNTHETIC_TENANT,
                "target_subscription_id": SYNTHETIC_SUB_A,
                "approved_subscriptions": [SYNTHETIC_SUB_A],
                "lab_run_id": "lab-20261228-depvm",
                "identifier": "avddep",
                "vm_prefix": "avddep1",
                "location_override": "centralus",
                "deadline_utc": SYNTHETIC_DEADLINE_UTC,
                "is_lab": True,
                "path_override": "automated",
                "identity_solution": "EntraKerberos-Hybrid",
                "vm_size": "Standard_D2as_v6",
                "deployment_vm_size": "Standard_D2ds_v5",
                "key_management_disks": "CustomerManaged",
            },
            {
                "TenantId": SYNTHETIC_TENANT,
                "TargetSubscriptionId": SYNTHETIC_SUB_A,
                "ApprovedSubscriptions": [SYNTHETIC_SUB_A],
                "Location": "centralus",
                "Identifier": "avddep",
                "VirtualMachineNamePrefix": "avddep1",
                "TeardownDeadlineUtc": SYNTHETIC_DEADLINE_UTC,
                "FederalAvdRef": self.contract["pinnedSha40"],
                "LabRunId": "lab-20261228-depvm",
                "NowUtc": SYNTHETIC_NOW_UTC,
                "PathOverride": "automated",
                "IdentitySolution": "EntraKerberos-Hybrid",
                "IsLab": True,
                "VirtualMachineSize": "Standard_D2as_v6",
                "DeploymentVirtualMachineSize": "Standard_D2ds_v5",
                "KeyManagementDisks": "CustomerManaged",
            },
        )
        self.assertEqual(cfg_dep_vm["deploymentVirtualMachineSize"], "Standard_D2ds_v5")

        # 3. Fail-closed parity: PlatformManaged on automated, CustomerManaged on poc, and invalid sessionHostVmApplications
        with tempfile.TemporaryDirectory(prefix="avdops-vmapp-fail-") as tmp:
            tmp_dir = Path(tmp)
            auto_path = tmp_dir / "auto-intake.json"
            auto_path.write_text(json.dumps(auto_lab_intake), encoding="utf-8")
            poc_path = tmp_dir / "poc-intake.json"
            poc_path.write_text(json.dumps(_make_intake_v2()), encoding="utf-8")

            with self.assertRaises(CompileConfigError):
                compile_deploy_config(
                    auto_lab_intake,
                    tenant_id=SYNTHETIC_TENANT,
                    target_subscription_id=SYNTHETIC_SUB_A,
                    approved_subscriptions=[SYNTHETIC_SUB_A],
                    lab_run_id="lab-20261227-badpm",
                    identifier="avdbad",
                    vm_prefix="avdbad1",
                    location_override="eastus2",
                    deadline_utc=SYNTHETIC_DEADLINE_UTC,
                    is_lab=True,
                    path_override="automated",
                    identity_solution="EntraKerberos-Hybrid",
                    key_management_disks="PlatformManaged",
                    strict_interrogation=True,
                    now_utc=SYNTHETIC_NOW_UTC,
                )
            _invoke_ps_converter(
                tmp_dir,
                auto_path,
                {
                    "TenantId": SYNTHETIC_TENANT,
                    "TargetSubscriptionId": SYNTHETIC_SUB_A,
                    "ApprovedSubscriptions": [SYNTHETIC_SUB_A],
                    "Location": "eastus2",
                    "Identifier": "avdbad",
                    "VirtualMachineNamePrefix": "avdbad1",
                    "TeardownDeadlineUtc": SYNTHETIC_DEADLINE_UTC,
                    "FederalAvdRef": self.contract["pinnedSha40"],
                    "LabRunId": "lab-20261227-badpm",
                    "NowUtc": SYNTHETIC_NOW_UTC,
                    "PathOverride": "automated",
                    "IdentitySolution": "EntraKerberos-Hybrid",
                    "IsLab": True,
                    "KeyManagementDisks": "PlatformManaged",
                },
                expect_fail=True,
            )

            bad_latest = [
                {
                    "packageReferenceId": (
                        f"/subscriptions/{SYNTHETIC_SUB_A}/resourceGroups/rg-gal/providers/Microsoft.Compute"
                        "/galleries/gal1/applications/guest/versions/latest"
                    ),
                    "order": 1,
                    "treatFailureAsDeploymentFailure": True,
                }
            ]
            with self.assertRaises(CompileConfigError):
                compile_deploy_config(
                    auto_lab_intake,
                    tenant_id=SYNTHETIC_TENANT,
                    target_subscription_id=SYNTHETIC_SUB_A,
                    approved_subscriptions=[SYNTHETIC_SUB_A],
                    lab_run_id="lab-20261227-badlat",
                    identifier="avdbad",
                    vm_prefix="avdbad1",
                    location_override="eastus2",
                    deadline_utc=SYNTHETIC_DEADLINE_UTC,
                    is_lab=True,
                    path_override="automated",
                    identity_solution="EntraKerberos-Hybrid",
                    session_host_vm_applications=bad_latest,
                    strict_interrogation=True,
                    now_utc=SYNTHETIC_NOW_UTC,
                )
            _invoke_ps_converter(
                tmp_dir,
                auto_path,
                {
                    "TenantId": SYNTHETIC_TENANT,
                    "TargetSubscriptionId": SYNTHETIC_SUB_A,
                    "ApprovedSubscriptions": [SYNTHETIC_SUB_A],
                    "Location": "eastus2",
                    "Identifier": "avdbad",
                    "VirtualMachineNamePrefix": "avdbad1",
                    "TeardownDeadlineUtc": SYNTHETIC_DEADLINE_UTC,
                    "FederalAvdRef": self.contract["pinnedSha40"],
                    "LabRunId": "lab-20261227-badlat",
                    "NowUtc": SYNTHETIC_NOW_UTC,
                    "PathOverride": "automated",
                    "IdentitySolution": "EntraKerberos-Hybrid",
                    "IsLab": True,
                    "SessionHostVmApplications": bad_latest,
                },
                expect_fail=True,
            )

            with self.assertRaises(CompileConfigError):
                compile_deploy_config(
                    _make_intake_v2(),
                    tenant_id=SYNTHETIC_TENANT,
                    target_subscription_id=SYNTHETIC_SUB_A,
                    approved_subscriptions=[SYNTHETIC_SUB_A],
                    lab_run_id="lab-20261227-badpoc",
                    identifier="avdbad",
                    vm_prefix="avdbad1",
                    location_override="centralus",
                    deadline_utc=SYNTHETIC_DEADLINE_UTC,
                    is_lab=True,
                    identity_solution="EntraKerberos-CloudOnly",
                    key_management_disks="CustomerManaged",
                    strict_interrogation=True,
                    now_utc=SYNTHETIC_NOW_UTC,
                )
            _invoke_ps_converter(
                tmp_dir,
                poc_path,
                {
                    "TenantId": SYNTHETIC_TENANT,
                    "TargetSubscriptionId": SYNTHETIC_SUB_A,
                    "ApprovedSubscriptions": [SYNTHETIC_SUB_A],
                    "Location": "centralus",
                    "Identifier": "avdbad",
                    "VirtualMachineNamePrefix": "avdbad1",
                    "TeardownDeadlineUtc": SYNTHETIC_DEADLINE_UTC,
                    "FederalAvdRef": self.contract["pinnedSha40"],
                    "LabRunId": "lab-20261227-badpoc",
                    "NowUtc": SYNTHETIC_NOW_UTC,
                    "IdentitySolution": "EntraKerberos-CloudOnly",
                    "IsLab": True,
                    "KeyManagementDisks": "CustomerManaged",
                },
                expect_fail=True,
            )

    @unittest.skipUnless(_can_run_ps_parity(), "pwsh and avd-toolkit/deploy are required for PowerShell parity tests")
    def test_parity_poc_standard_itar_c37_and_automated_enterprise(self) -> None:
        # 1. PoC near-zero
        poc_intake = _make_intake_v2()
        self._assert_parity(
            "poc-near-zero",
            poc_intake,
            {
                "tenant_id": SYNTHETIC_TENANT,
                "target_subscription_id": SYNTHETIC_SUB_A,
                "approved_subscriptions": [SYNTHETIC_SUB_A],
                "lab_run_id": "lab-20261227-poc",
                "identifier": "avdpoc",
                "vm_prefix": "avdpoc",
                "location_override": "centralus",
                "deadline_utc": SYNTHETIC_DEADLINE_UTC,
                "is_lab": True,
                "identity_solution": "EntraKerberos-CloudOnly",
            },
            {
                "TenantId": SYNTHETIC_TENANT,
                "TargetSubscriptionId": SYNTHETIC_SUB_A,
                "ApprovedSubscriptions": [SYNTHETIC_SUB_A],
                "Location": "centralus",
                "Identifier": "avdpoc",
                "VirtualMachineNamePrefix": "avdpoc",
                "TeardownDeadlineUtc": SYNTHETIC_DEADLINE_UTC,
                "FederalAvdRef": self.contract["pinnedSha40"],
                "LabRunId": "lab-20261227-poc",
                "NowUtc": SYNTHETIC_NOW_UTC,
                "IdentitySolution": "EntraKerberos-CloudOnly",
                "IsLab": True,
            },
        )

        # 2. Standard ITAR + C37 + active waiver + extended audit retention
        with tempfile.TemporaryDirectory(prefix="avdops-c37-") as tmp:
            tmp_dir = Path(tmp)
            org_path = tmp_dir / "org.json"
            stamp_path = tmp_dir / "stamp.json"
            org_path.write_text(json.dumps(_make_org_c37()), encoding="utf-8")
            stamp_path.write_text(json.dumps(_make_stamp_c37()), encoding="utf-8")

            std_intake = _make_intake_v2(
                complianceProfile="itar-cui",
                isolationClass="regulated-itar-cui",
                residency={"required": True, "regions": ["eastus2", "centralus"]},
                preferredRegions=["eastus2"],
                existingHub="azure-hub",
                identityConstraints="hybrid-ad",
                infraPosture="enterprise",
                licenseTier="e5",
                profileStorageType="anf",
                sampleBand="26-100",
                auditRetentionDays=365,
                waivers=[
                    {
                        "checkId": "asm-files-private-endpoint",
                        "scopeId": "sub-1a2b3c4d",
                        "reasonCode": "third-party-equivalent",
                        "approverRole": "security-architect",
                        "expiryDays": 30,
                        "approvedOn": "2026-12-10",
                        "evidenceHash": VALID_WAIVER_HASH,
                    }
                ],
            )
            std_intake_path = tmp_dir / "std-intake.json"
            std_intake_path.write_text(json.dumps(std_intake), encoding="utf-8")

            py_std = compile_deploy_config(
                std_intake,
                lab_run_id="prod-20261227-std",
                deadline_utc=SYNTHETIC_DEADLINE_UTC,
                now_utc=SYNTHETIC_NOW_UTC,
                is_lab=False,
                location_override="eastus2",
                identity_solution="EntraKerberos-Hybrid",
                org_caf_binding=org_path,
                caf_binding=stamp_path,
                estimated_monthly_ingestion_gb=10.0,
                strict_interrogation=True,
                resolve_estimate_ceilings=True,
            )
            ps_std_res = _invoke_ps_converter(
                tmp_dir,
                std_intake_path,
                {
                    "Location": "eastus2",
                    "TeardownDeadlineUtc": SYNTHETIC_DEADLINE_UTC,
                    "FederalAvdRef": self.contract["pinnedSha40"],
                    "LabRunId": "prod-20261227-std",
                    "NowUtc": SYNTHETIC_NOW_UTC,
                    "IdentitySolution": "EntraKerberos-Hybrid",
                    "IsLab": False,
                    "NonLabOptIn": True,
                    "OrgCafBindingPath": str(org_path),
                    "CafBindingPath": str(stamp_path),
                    "EstimatedMonthlyIngestionGb": 10.0,
                },
            )
            self.assertEqual(py_std, ps_std_res["config"])
            self.assertEqual(jcs_dumps(py_std), ps_std_res["jcs"])
            self.assertEqual(f"sha256:{sha256_jcs(py_std)}", ps_std_res["sha256"])
            self.assertEqual(py_std["unknownCeilings"]["logAnalytics:ExtendedRetention"], 1.0)
            self.assertEqual(py_std["readOnlyPlatformSubscriptions"], [SYNTHETIC_SUB_RO])

        # 3. Automated enterprise
        auto_intake = _make_intake_v2(
            preferredRegions=["eastus2"],
            existingHub="none",
            identityConstraints="hybrid-ad",
            infraPosture="enterprise",
            licenseTier="e5",
            profileStorageType="azure-files",
            sampleBand="100+",
        )
        self._assert_parity(
            "automated-enterprise",
            auto_intake,
            {
                "tenant_id": SYNTHETIC_TENANT,
                "target_subscription_id": SYNTHETIC_SUB_A,
                "approved_subscriptions": [SYNTHETIC_SUB_A],
                "lab_run_id": "prod-20261227-auto",
                "identifier": "avdauto",
                "vm_prefix": "avdauto1",
                "location_override": "eastus2",
                "deadline_utc": SYNTHETIC_DEADLINE_UTC,
                "is_lab": False,
                "path_override": "automated",
                "identity_solution": "EntraKerberos-Hybrid",
                "default_routing": "nva",
                "nva_ip_address": "10.10.0.4",
            },
            {
                "TenantId": SYNTHETIC_TENANT,
                "TargetSubscriptionId": SYNTHETIC_SUB_A,
                "ApprovedSubscriptions": [SYNTHETIC_SUB_A],
                "Location": "eastus2",
                "Identifier": "avdauto",
                "VirtualMachineNamePrefix": "avdauto1",
                "TeardownDeadlineUtc": SYNTHETIC_DEADLINE_UTC,
                "FederalAvdRef": self.contract["pinnedSha40"],
                "LabRunId": "prod-20261227-auto",
                "NowUtc": SYNTHETIC_NOW_UTC,
                "PathOverride": "automated",
                "IdentitySolution": "EntraKerberos-Hybrid",
                "DefaultRouting": "nva",
                "NvaIpAddress": "10.10.0.4",
                "IsLab": False,
                "NonLabOptIn": True,
            },
        )

    @unittest.skipUnless(_can_run_ps_parity(), "pwsh and avd-toolkit/deploy are required for PowerShell parity tests")
    def test_parity_fail_closed_expired_waiver_and_unacknowledged_cost_guard(self) -> None:
        with tempfile.TemporaryDirectory(prefix="avdops-fail-") as tmp:
            tmp_dir = Path(tmp)
            common_py = {
                "tenant_id": SYNTHETIC_TENANT,
                "target_subscription_id": SYNTHETIC_SUB_A,
                "approved_subscriptions": [SYNTHETIC_SUB_A],
                "lab_run_id": "lab-20261227-fail",
                "identifier": "avdfail",
                "vm_prefix": "avdfail",
                "location_override": "centralus",
                "deadline_utc": SYNTHETIC_DEADLINE_UTC,
                "is_lab": True,
                "identity_solution": "EntraKerberos-CloudOnly",
                "strict_interrogation": True,
                "now_utc": SYNTHETIC_NOW_UTC,
            }
            common_ps = {
                "TenantId": SYNTHETIC_TENANT,
                "TargetSubscriptionId": SYNTHETIC_SUB_A,
                "ApprovedSubscriptions": [SYNTHETIC_SUB_A],
                "Location": "centralus",
                "Identifier": "avdfail",
                "VirtualMachineNamePrefix": "avdfail",
                "TeardownDeadlineUtc": SYNTHETIC_DEADLINE_UTC,
                "FederalAvdRef": self.contract["pinnedSha40"],
                "LabRunId": "lab-20261227-fail",
                "NowUtc": SYNTHETIC_NOW_UTC,
                "IdentitySolution": "EntraKerberos-CloudOnly",
                "IsLab": True,
            }

            # 1. Expired waiver fails closed in both Python and PowerShell
            expired_intake = _make_intake_v2(
                waivers=[
                    {
                        "checkId": "asm-files-private-endpoint",
                        "scopeId": "sub-1a2b3c4d",
                        "reasonCode": "accepted-risk",
                        "approverRole": "risk-owner",
                        "expiryDays": 30,
                        "approvedOn": "2026-11-01",
                        "evidenceHash": VALID_WAIVER_HASH,
                    }
                ]
            )
            exp_path = tmp_dir / "expired-waiver.json"
            exp_path.write_text(json.dumps(expired_intake), encoding="utf-8")
            with self.assertRaises(CompileConfigError):
                compile_deploy_config(expired_intake, **common_py)
            _invoke_ps_converter(tmp_dir, exp_path, common_ps, expect_fail=True)

            # 2. Unacknowledged costGuardOutcome fails closed, acknowledged passes with matching JCS
            cg_intake = _make_intake_v2()
            cg_intake["interrogation"]["costGuardOutcome"] = "non-positive"
            cg_path = tmp_dir / "cg-tension.json"
            cg_path.write_text(json.dumps(cg_intake), encoding="utf-8")
            with self.assertRaises(CompileConfigError):
                compile_deploy_config(cg_intake, **common_py)
            _invoke_ps_converter(tmp_dir, cg_path, common_ps, expect_fail=True)

            py_ack = compile_deploy_config(cg_intake, acknowledge_cost_guard_tension=True, **common_py)
            ps_ack_params = copy.deepcopy(common_ps)
            ps_ack_params["AcknowledgeCostGuardTension"] = True
            ps_ack = _invoke_ps_converter(tmp_dir, cg_path, ps_ack_params)
            self.assertEqual(f"sha256:{sha256_jcs(py_ack)}", ps_ack["sha256"])

    def test_capstone_t6_to_t2_to_t1_offline_estimate_pipeline(self) -> None:
        answers = {
            "cloud": "commercial",
            "isolationClass": "standard",
            "hostPlacement": "azure",
            "connectivity": "connected",
            "identityLane": "entra-only",
            "legacyAuthRequired": "entra-kerberos-only",
            "licenseSku": "m365-e3",
            "licenseTier": "floor",
            "infraPosture": "near-zero",
            "availabilityClass": "best-effort",
            "regulatedData": False,
            "endpointPosture": "managed",
            "appMultiSessionCompat": "compatible",
            "poolType": "pooled",
            "hostAgent": "none",
            "gpuVendor": "none",
            "profileAuth": "aadkerb",
            "bcdrModel": "cloud-cache",
            "mediaTier": "ssd",
            "externalB2B": False,
        }
        with tempfile.TemporaryDirectory(prefix="avdops-capstone-") as tmp:
            tmp_dir = Path(tmp)
            ans_path = tmp_dir / "answers.json"
            bundle_path = tmp_dir / "bundle.json"
            intake_path = tmp_dir / "intake-v2.json"
            py_cfg_path = tmp_dir / "deploy-config-py.json"
            est_out_dir = tmp_dir / "est-out"

            ans_path.write_text(json.dumps(answers), encoding="utf-8")

            # T6: interrogate.py -> C19 avd-intake/v2
            subprocess.run(
                [
                    sys.executable,
                    str(INTERROGATION_DIR / "interrogate.py"),
                    "--answers",
                    str(ans_path),
                    "--cohort-users",
                    "25",
                    "--now",
                    "2026-12-27",
                    "--estate",
                    "est-0a1b2c3d",
                    "--answered-on",
                    "2026-12-27",
                    "--existing-hub",
                    "none",
                    "--preferred-regions",
                    "centralus",
                    "--out",
                    str(bundle_path),
                    "--out-intake",
                    str(intake_path),
                ],
                cwd=REPO_ROOT,
                capture_output=True,
                text=True,
                check=True,
            )
            intake_doc = json.loads(intake_path.read_text(encoding="utf-8"))
            self.assertEqual(intake_doc["schema"], "avd-intake/v2")
            self.assertEqual(intake_doc["interrogation"]["status"], "aligned")
            self.assertEqual(intake_doc["interrogation"]["costGuardOutcome"], "positive")

            # T2 (Python CLI)
            subprocess.run(
                [
                    sys.executable,
                    str(INTERROGATION_DIR / "compile_deploy_config.py"),
                    "--c19",
                    str(intake_path),
                    "--tenant-id",
                    SYNTHETIC_TENANT,
                    "--subscription-id",
                    SYNTHETIC_SUB_A,
                    "--approved-subscriptions",
                    SYNTHETIC_SUB_A,
                    "--lab-run-id",
                    "lab-20261227-cap",
                    "--identifier",
                    "avdcap",
                    "--vm-prefix",
                    "avdcap",
                    "--location",
                    "centralus",
                    "--deadline-utc",
                    SYNTHETIC_DEADLINE_UTC,
                    "--now-utc",
                    SYNTHETIC_NOW_UTC,
                    "--identity-solution",
                    "EntraKerberos-CloudOnly",
                    "--strict-interrogation",
                    "--resolve-estimate-ceilings",
                    "--out",
                    str(py_cfg_path),
                ],
                cwd=REPO_ROOT,
                capture_output=True,
                text=True,
                check=True,
            )
            py_cfg = json.loads(py_cfg_path.read_text(encoding="utf-8"))
            validate_deploy_config(py_cfg)

            if _can_run_ps_parity():
                toolkit_deploy_root = _resolve_toolkit_deploy_root()
                assert toolkit_deploy_root is not None
                ps_module = toolkit_deploy_root / "scripts" / "deploy" / "FederalAvdDeploy.psm1"
                ps_deploy = toolkit_deploy_root / "scripts" / "deploy" / "Invoke-FederalAvdDeploy.ps1"

                # T2 (PowerShell) + JCS SHA-256 parity
                ps_res = _invoke_ps_converter(
                    tmp_dir,
                    intake_path,
                    {
                        "TenantId": SYNTHETIC_TENANT,
                        "TargetSubscriptionId": SYNTHETIC_SUB_A,
                        "ApprovedSubscriptions": [SYNTHETIC_SUB_A],
                        "Location": "centralus",
                        "Identifier": "avdcap",
                        "VirtualMachineNamePrefix": "avdcap",
                        "TeardownDeadlineUtc": SYNTHETIC_DEADLINE_UTC,
                        "FederalAvdRef": self.contract["pinnedSha40"],
                        "LabRunId": "lab-20261227-cap",
                        "NowUtc": SYNTHETIC_NOW_UTC,
                        "IdentitySolution": "EntraKerberos-CloudOnly",
                        "IsLab": True,
                    },
                )
                self.assertEqual(f"sha256:{sha256_jcs(py_cfg)}", ps_res["sha256"])

                # T1: Invoke-FederalAvdDeploy.ps1 -EstimateOnly using Python-compiled deploy-config.json
                ps_est_cmd = (
                    f"$ErrorActionPreference = 'Stop'; "
                    f"Import-Module -Name '{ps_module.as_posix()}' -Force; "
                    f"$hardDir = New-HardenedDirectory -Path '{est_out_dir.as_posix()}'; "
                    f"& '{ps_deploy.as_posix()}' -ConfigFile '{py_cfg_path.as_posix()}' -EstimateOnly "
                    f"-NowUtc '{SYNTHETIC_NOW_UTC}' -OutputPath $hardDir"
                )
                est_proc = subprocess.run(
                    ["pwsh", "-NoProfile", "-NonInteractive", "-Command", ps_est_cmd],
                    cwd=toolkit_deploy_root,
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(est_proc.returncode, 0, f"-EstimateOnly failed:\n{est_proc.stderr}\n{est_proc.stdout}")
                written_est = json.loads((est_out_dir / "written-cost-estimate.json").read_text(encoding="utf-8"))
                self.assertEqual(written_est["schema"], "written-cost-estimate/v2")
                self.assertGreater(written_est["totalCeilingUsd"], 0)
                self.assertRegex(written_est["estimateDigest"], r"^[0-9a-f]{64}$")

    def test_usgov_entra_only_fslogix_fails_closed_without_implicit_cloud_only_fallback(self) -> None:
        intake = _make_intake_v2(
            cloud="usgov",
            isolationClass="sovereign-usgov",
            preferredRegions=["usgovvirginia"],
            identityConstraints="entra-only",
            profileSolution="fslogix",
        )
        intake.pop("profileAuth", None)
        with self.assertRaises(CompileConfigError) as ctx:
            compile_deploy_config(
                intake,
                tenant_id=SYNTHETIC_TENANT,
                target_subscription_id=SYNTHETIC_SUB_A,
                approved_subscriptions=[SYNTHETIC_SUB_A],
                location_override="usgovvirginia",
                identifier="govchk",
                vm_prefix="govchk",
                deadline_utc=SYNTHETIC_DEADLINE_UTC,
                lab_run_id="lab-20261227-gov",
                is_lab=True,
                strict_interrogation=False,
                now_utc=SYNTHETIC_NOW_UTC,
                _allow_test_repo_fixtures=True,
            )
        msg = str(ctx.exception)
        self.assertIn("UNSAT", msg)
        self.assertIn("'cloud', 'usgov'", msg)
        self.assertIn("'profileAuth', 'aadkerb'", msg)

    def test_non_azure_host_placement_and_storage_fail_closed_in_both_compilers(self) -> None:
        base_ps_params = {
            "TenantId": SYNTHETIC_TENANT,
            "TargetSubscriptionId": SYNTHETIC_SUB_A,
            "ApprovedSubscriptions": [SYNTHETIC_SUB_A],
            "Location": "centralus",
            "Identifier": "hpchk",
            "VirtualMachineNamePrefix": "hpchk",
            "TeardownDeadlineUtc": SYNTHETIC_DEADLINE_UTC,
            "FederalAvdRef": self.contract["pinnedSha40"],
            "LabRunId": "lab-20261227-hpchk",
            "NowUtc": SYNTHETIC_NOW_UTC,
            "IdentitySolution": "EntraKerberos-CloudOnly",
            "IsLab": True,
        }
        # Python library compile_deploy_config() demands deploy-config/v2 and fails closed on non-Azure hostPlacement.
        for non_az_hp in ("azure-local", "avd-hybrid", "mixed"):
            intake = _make_intake_v2(hostPlacement=non_az_hp, profileStorageType="azure-files")
            with self.assertRaises(CompileConfigError) as py_ctx:
                compile_deploy_config(
                    intake,
                    tenant_id=SYNTHETIC_TENANT,
                    target_subscription_id=SYNTHETIC_SUB_A,
                    approved_subscriptions=[SYNTHETIC_SUB_A],
                    location_override="centralus",
                    identifier="hpchk",
                    vm_prefix="hpchk",
                    deadline_utc=SYNTHETIC_DEADLINE_UTC,
                    lab_run_id="lab-20261227-hpchk",
                    is_lab=True,
                    strict_interrogation=False,
                    now_utc=SYNTHETIC_NOW_UTC,
                    _allow_test_repo_fixtures=True,
                )
            self.assertIn("hostPlacement", str(py_ctx.exception))

        # Both Python and PowerShell fail closed (exit 1) on azure + local-smb, unknown literals, and L3 disconnected.
        fail_closed_cases = [
            ({"hostPlacement": "azure", "profileStorageType": "local-smb"}, "local-smb"),
            ({"hostPlacement": "azure", "profileStorageType": "custom-smb"}, "profileStorageType"),
            ({"hostPlacement": "azure-local", "connectivity": "disconnected"}, "disconnected"),
            ({"hostPlacement": "unknown-plane"}, "hostPlacement"),
        ]
        with tempfile.TemporaryDirectory(prefix="avdops-h1-allowlist-") as tmp:
            tmp_dir = Path(tmp)
            for idx, (overrides, token) in enumerate(fail_closed_cases):
                intake = _make_intake_v2(**overrides)
                with self.assertRaises(CompileConfigError) as py_ctx:
                    compile_deploy_or_handoff(
                        intake,
                        tenant_id=SYNTHETIC_TENANT,
                        target_subscription_id=SYNTHETIC_SUB_A,
                        approved_subscriptions=[SYNTHETIC_SUB_A],
                        location_override="centralus",
                        identifier="hpchk",
                        vm_prefix="hpchk",
                        deadline_utc=SYNTHETIC_DEADLINE_UTC,
                        lab_run_id="lab-20261227-hpchk",
                        is_lab=True,
                        strict_interrogation=True,
                        now_utc=SYNTHETIC_NOW_UTC,
                        _allow_test_repo_fixtures=True,
                    )
                self.assertIn(token, str(py_ctx.exception))

                if _can_run_ps_parity():
                    case_dir = tmp_dir / f"case-{idx}"
                    case_dir.mkdir()
                    intake_path = case_dir / "intake.json"
                    intake_path.write_text(json.dumps(intake), encoding="utf-8")
                    ps_res = _invoke_ps_converter(case_dir, intake_path, base_ps_params, expect_fail=True)
                    self.assertIn(token, ps_res["stderr"])

            for valid_hp, valid_pst in [(None, "azure-files"), ("azure", "azure-files"), ("azure", "azureFiles"), ("azure", "anf")]:
                intake = _make_intake_v2(profileStorageType=valid_pst)
                if valid_hp is None:
                    intake.pop("hostPlacement", None)
                else:
                    intake["hostPlacement"] = valid_hp
                py_cfg = compile_deploy_config(
                    intake,
                    tenant_id=SYNTHETIC_TENANT,
                    target_subscription_id=SYNTHETIC_SUB_A,
                    approved_subscriptions=[SYNTHETIC_SUB_A],
                    location_override="centralus",
                    identifier="hpchk",
                    vm_prefix="hpchk",
                    deadline_utc=SYNTHETIC_DEADLINE_UTC,
                    lab_run_id="lab-20261227-hpchk",
                    is_lab=True,
                    strict_interrogation=False,
                    now_utc=SYNTHETIC_NOW_UTC,
                    _allow_test_repo_fixtures=True,
                )
                validate_deploy_config(py_cfg)

    def test_byo_deployer_handoff_cli_parity_exit_codes_and_streams(self) -> None:
        py_script = INTERROGATION_DIR / "compile_deploy_config.py"
        toolkit_deploy_root = _resolve_toolkit_deploy_root() if _can_run_ps_parity() else None
        ps_converter = (
            toolkit_deploy_root / "scripts" / "deploy" / "ConvertFrom-AvdIntakeToDeployConfig.ps1"
            if toolkit_deploy_root is not None
            else None
        )
        with tempfile.TemporaryDirectory(prefix="avdops-byo-parity-") as tmp:
            tmp_dir = Path(tmp)
            cases = [
                ("azure-local", "local-smb", "local-smb", "commercial", "connected"),
                ("avd-hybrid", "azureFiles", "azure-files", "commercial", "intermittent"),
                ("mixed", "anf", "anf", "usgov", "connected"),
            ]
            for idx, (hp, raw_pst, norm_pst, cloud, conn) in enumerate(cases):
                case_dir = tmp_dir / f"byo-{idx}"
                case_dir.mkdir()
                intake = _make_intake_v2(
                    hostPlacement=hp,
                    profileStorageType=raw_pst,
                    cloud=cloud,
                    connectivity=conn,
                    preferredRegions=["usgovvirginia"] if cloud == "usgov" else ["centralus"],
                )
                intake_path = case_dir / "intake.json"
                intake_path.write_text(json.dumps(intake, indent=2), encoding="utf-8")

                # Pre-create sentinel --out files to prove exit 3 leaves pre-existing --out untouched.
                py_stale_out = case_dir / "py-stale-deploy.json"
                stale_sentinel = '{"stale":"must-not-be-overwritten"}\n'
                py_stale_out.write_text(stale_sentinel, encoding="utf-8")

                py_handoff_out = case_dir / "py-handoff.json"

                py_proc = subprocess.run(
                    [
                        sys.executable,
                        str(py_script),
                        "--c19",
                        str(intake_path),
                        "--strict-interrogation",
                        "--now-utc",
                        SYNTHETIC_NOW_UTC,
                        "--out",
                        str(py_stale_out),
                        "--handoff-out",
                        str(py_handoff_out),
                    ],
                    cwd=REPO_ROOT,
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(py_proc.returncode, 3, f"{hp}: Python exit {py_proc.returncode}\n{py_proc.stderr}")
                self.assertEqual(py_proc.stdout.strip(), "", "stdout must be empty when --handoff-out is provided")
                self.assertIn("byo-deployer-handoff/v1", py_proc.stderr)
                self.assertEqual(py_stale_out.read_text(encoding="utf-8"), stale_sentinel)

                py_doc = json.loads(py_handoff_out.read_text(encoding="utf-8"))
                validate_byo_deployer_handoff(py_doc)
                self.assertEqual(py_doc["deployerContract"], "none")
                self.assertEqual(py_doc["hostPlacement"], hp)
                self.assertEqual(py_doc["profileStorageType"], norm_pst)
                self.assertEqual(py_doc["connectivity"], conn)
                self.assertEqual(len(py_doc["billingDisclosures"]), 5)
                self.assertEqual(len(py_doc["teardownDisclosures"]), 10)

                if ps_converter is not None and toolkit_deploy_root is not None:
                    ps_stale_out = case_dir / "ps-stale-deploy.json"
                    ps_stale_out.write_text(stale_sentinel, encoding="utf-8")
                    ps_handoff_out = case_dir / "ps-handoff.json"
                    ps_proc = subprocess.run(
                        [
                            "pwsh",
                            "-NoProfile",
                            "-NonInteractive",
                            "-File",
                            str(ps_converter),
                            "-Path",
                            str(intake_path),
                            "-NowUtc",
                            SYNTHETIC_NOW_UTC,
                            "-OutputPath",
                            str(ps_stale_out),
                            "-HandoffOutputPath",
                            str(ps_handoff_out),
                            "-RepoRoot",
                            str(toolkit_deploy_root),
                        ],
                        cwd=toolkit_deploy_root,
                        capture_output=True,
                        text=True,
                        check=False,
                    )
                    self.assertEqual(ps_proc.returncode, 3, f"{hp}: PS exit {ps_proc.returncode}\n{ps_proc.stderr}")
                    self.assertEqual(ps_proc.stdout.strip(), "", "PS stdout must be empty when -HandoffOutputPath is set")
                    self.assertIn("byo-deployer-handoff/v1", ps_proc.stderr)
                    self.assertEqual(ps_stale_out.read_text(encoding="utf-8"), stale_sentinel)
                    ps_doc = json.loads(ps_handoff_out.read_text(encoding="utf-8"))
                    self.assertEqual(py_doc, ps_doc, f"{hp}: Python/PS handoff dict mismatch")
                    self.assertEqual(jcs_dumps(py_doc), jcs_dumps(ps_doc), f"{hp}: JCS mismatch")
                    self.assertEqual(sha256_jcs(py_doc), sha256_jcs(ps_doc), f"{hp}: SHA-256 mismatch")

                # Verify JS buildByoDeployerHandoff produces identical JCS/SHA-256
                js_json = subprocess.check_output(
                    [
                        "node",
                        "-e",
                        (
                            "const D = require('./site/deploy/deploy-core.js'); "
                            "const fs = require('node:fs'); "
                            f"const intake = D.parseIntake(fs.readFileSync({json.dumps(str(intake_path))}, 'utf8')); "
                            f"const h = D.buildByoDeployerHandoff({{ cloud: {json.dumps(cloud)} }}, intake); "
                            "console.log(JSON.stringify(h));"
                        ),
                    ],
                    cwd=REPO_ROOT,
                    text=True,
                )
                js_doc = json.loads(js_json)
                self.assertEqual(py_doc, js_doc, f"{hp}: Python/JS handoff dict mismatch")
                self.assertEqual(sha256_jcs(py_doc), sha256_jcs(js_doc))

            # Verify stdout-only emission + --allow-byo-handoff / -AllowByoHandoff exit 0
            sample_intake = tmp_dir / "byo-0" / "intake.json"
            py_stdout_proc = subprocess.run(
                [
                    sys.executable,
                    str(py_script),
                    "--c19",
                    str(sample_intake),
                    "--strict-interrogation",
                    "--now-utc",
                    SYNTHETIC_NOW_UTC,
                    "--allow-byo-handoff",
                ],
                cwd=REPO_ROOT,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(py_stdout_proc.returncode, 0)
            self.assertEqual(json.loads(py_stdout_proc.stdout)["schema"], "byo-deployer-handoff/v1")
            self.assertIn("byo-deployer-handoff/v1", py_stdout_proc.stderr)

            # Verify --out == --handoff-out collision fails closed with exit 1
            collide_path = tmp_dir / "collide.json"
            py_collide = subprocess.run(
                [
                    sys.executable,
                    str(py_script),
                    "--c19",
                    str(sample_intake),
                    "--strict-interrogation",
                    "--now-utc",
                    SYNTHETIC_NOW_UTC,
                    "--out",
                    str(collide_path),
                    "--handoff-out",
                    str(collide_path),
                ],
                cwd=REPO_ROOT,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(py_collide.returncode, 1)
            self.assertFalse(collide_path.exists())

            if ps_converter is not None and toolkit_deploy_root is not None:
                ps_stdout_proc = subprocess.run(
                    [
                        "pwsh",
                        "-NoProfile",
                        "-NonInteractive",
                        "-File",
                        str(ps_converter),
                        "-Path",
                        str(sample_intake),
                        "-NowUtc",
                        SYNTHETIC_NOW_UTC,
                        "-AllowByoHandoff",
                        "-RepoRoot",
                        str(toolkit_deploy_root),
                    ],
                    cwd=toolkit_deploy_root,
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(ps_stdout_proc.returncode, 0)
                self.assertEqual(json.loads(ps_stdout_proc.stdout)["schema"], "byo-deployer-handoff/v1")
                self.assertIn("byo-deployer-handoff/v1", ps_stdout_proc.stderr)

                ps_collide = subprocess.run(
                    [
                        "pwsh",
                        "-NoProfile",
                        "-NonInteractive",
                        "-File",
                        str(ps_converter),
                        "-Path",
                        str(sample_intake),
                        "-NowUtc",
                        SYNTHETIC_NOW_UTC,
                        "-OutputPath",
                        str(collide_path),
                        "-HandoffOutputPath",
                        str(collide_path),
                        "-RepoRoot",
                        str(toolkit_deploy_root),
                    ],
                    cwd=toolkit_deploy_root,
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(ps_collide.returncode, 1)
                self.assertIn("same path", ps_collide.stderr.lower())
                self.assertFalse(collide_path.exists())

            # Verify pre-branch waiver validation still fails closed BEFORE BYO handoff branch
            expired_waiver_intake = _make_intake_v2(
                hostPlacement="azure-local",
                waivers=[
                    {
                        "checkId": "asm-files-private-endpoint",
                        "scopeId": "sub-1a2b3c4d",
                        "reasonCode": "third-party-equivalent",
                        "approverRole": "security-architect",
                        "expiryDays": 30,
                        "approvedOn": "2026-10-01",
                        "evidenceHash": VALID_WAIVER_HASH,
                    }
                ],
            )
            with self.assertRaises(CompileConfigError) as w_ctx:
                compile_byo_deployer_handoff(
                    expired_waiver_intake,
                    strict_interrogation=True,
                    now_utc=SYNTHETIC_NOW_UTC,
                )
            self.assertIn("expired", str(w_ctx.exception))

            # Verify Python argparse syntax error still exits 2
            py_syntax_err = subprocess.run(
                [sys.executable, str(py_script), "--unknown-flag"],
                cwd=REPO_ROOT,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(py_syntax_err.returncode, 2)


if __name__ == "__main__":
    unittest.main()
