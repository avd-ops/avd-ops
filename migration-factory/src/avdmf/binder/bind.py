# Personal project, not for production, as is, not affiliated with the author's employer, Liquidware or Microsoft.
"""Layer B local binder: verifies manifest approval, binds local vault IDs, and renders per-stamp .bicepparam files."""

from __future__ import annotations

import hashlib
import json
import pathlib
import uuid
from typing import Any

from avdmf.binder.cutover import render_wave_cutover_bundles
from avdmf.binder.runbook import render_wave_runbook_package
from avdmf.core.contracts import validate_contract
from avdmf.renderers.hci_bicepparam import (
    build_hci_stamp_parameters,
    render_hci_stamp_bicepparam,
)
from avdmf.renderers.lz_bicepparam import (
    build_stamp_lz_parameters,
    render_stamp_bicepparam,
    validate_bicepparam_against_lz,
)
from avdmf.renderers.lza_hybrid import (
    build_lza_hybrid_parameters,
    render_lza_hybrid_bicepparam,
)
from avdmf.renderers.win365_intune import (
    build_win365_intune_bundle,
    render_win365_provisioning_ps1,
)


def _deterministic_guid(seed_text: str) -> str:
    digest = hashlib.sha256(seed_text.encode("utf-8")).digest()[:16]
    return str(uuid.UUID(bytes=digest, version=4))


def generate_synthetic_vault(
    engagement_dir: pathlib.Path,
    vault_dir: pathlib.Path,
    *,
    seed: int = 42,
) -> pathlib.Path:
    """Generate a synthetic operator vault in ``vault_dir`` for offline testing of Layer B binding."""
    manifest_path = engagement_dir / "manifest.json"
    if not manifest_path.exists():
        raise FileNotFoundError(f"Missing manifest.json at {manifest_path}; run DESIGN first.")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    estate_id = manifest["estate"]
    vault_dir.mkdir(parents=True, exist_ok=True)

    hub_sub_guid = _deterministic_guid(f"vault:{seed}:{estate_id}:hub-sub")
    hub_vnet_id = "/".join(
        [
            "",
            "subscriptions",
            hub_sub_guid,
            "resourceGroups",
            "rg-hub-network",
            "providers",
            "Microsoft.Network",
            "virtualNetworks",
            "vnet-hub",
        ]
    )
    fw_ip = ".".join(["10", "0", "1", "4"])
    dns_ip = ".".join(["10", "0", "1", "5"])

    stamps_map: dict[str, Any] = {}
    for idx, st in enumerate(manifest.get("stamps", []), start=1):
        st_id = st["id"]
        sub_guid = _deterministic_guid(f"vault:{seed}:{estate_id}:{st_id}:sub")
        users_grp = _deterministic_guid(f"vault:{seed}:{estate_id}:{st_id}:users")
        admins_grp = _deterministic_guid(f"vault:{seed}:{estate_id}:{st_id}:admins")
        sp_obj = _deterministic_guid(f"vault:{seed}:{estate_id}:avd-sp")

        pool_groups: dict[str, str] = {}
        for hp in st.get("hostPools", []):
            pool_groups[hp["id"]] = _deterministic_guid(
                f"vault:{seed}:{estate_id}:{st_id}:{hp['id']}:users"
            )

        stamps_map[st_id] = {
            "subscriptionId": sub_guid,
            "namePrefix": f"avdz{idx:02d}",
            "environmentName": "prod",
            "avdUsersGroupObjectId": users_grp,
            "avdAdminsGroupObjectId": admins_grp,
            "avdServicePrincipalObjectId": sp_obj,
            "poolUsersGroupObjectIds": pool_groups,
            "hubVnetResourceId": hub_vnet_id if st["networkMode"] == "HubPeered" else "",
            "hubFirewallPrivateIp": fw_ip if st["networkMode"] == "HubPeered" else "",
            "dnsServers": [dns_ip] if st["networkMode"] == "HubPeered" else [],
            "centralPrivateDnsZoneResourceIds": {},
        }

    vault_payload = {
        "schema": "avdmf-local-vault/v1",
        "estate": estate_id,
        "stamps": stamps_map,
    }
    vault_file = vault_dir / "vault.json"
    vault_file.write_text(json.dumps(vault_payload, indent=2) + "\n", encoding="utf-8")
    return vault_file


def verify_manifest_approval(
    manifest_path: pathlib.Path,
    approval_path: pathlib.Path,
    *,
    repo_root: pathlib.Path | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Verify that ``manifest_path`` and ``approval_path`` exist, match schemas, and match SHA-256."""
    if not manifest_path.exists():
        raise FileNotFoundError(f"Missing manifest file at {manifest_path}")
    if not approval_path.exists():
        raise FileNotFoundError(f"Missing approval file at {approval_path}")

    raw_bytes = manifest_path.read_bytes().replace(b"\r\n", b"\n")
    actual_sha = hashlib.sha256(raw_bytes).hexdigest()

    manifest = json.loads(raw_bytes.decode("utf-8"))
    validate_contract(manifest, manifest.get("schema"), repo_root=repo_root)

    approval = json.loads(approval_path.read_text(encoding="utf-8"))
    validate_contract(approval, "avd-target-approval/v1", repo_root=repo_root)

    if approval["manifestSha256"].lower() != actual_sha.lower():
        raise ValueError(
            f"Approval SHA-256 mismatch for {manifest_path.name}: "
            f"approval pins {approval['manifestSha256']}, actual is {actual_sha}"
        )

    # Check that any low-confidence pools in v1.1 have been explicitly accepted in acceptLowConfidence
    accepted_ptrs = set(approval.get("acceptLowConfidence", []))
    for s_idx, st in enumerate(manifest.get("stamps", [])):
        for p_idx, hp in enumerate(st.get("hostPools", [])):
            if hp.get("confidence") == "low":
                ptr = f"/stamps/{s_idx}/hostPools/{p_idx}"
                if ptr not in accepted_ptrs:
                    raise ValueError(
                        f"Low-confidence target pool {hp['id']} at {ptr} is not listed in approval.acceptLowConfidence"
                    )

    return manifest, approval


def bind_target_state(
    engagement_dir: pathlib.Path,
    vault_dir: pathlib.Path,
    output_dir: pathlib.Path,
    *,
    repo_root: pathlib.Path | None = None,
) -> dict[str, Any]:
    """Bind the approved C14 manifest in ``engagement_dir`` with ``vault_dir`` and render ``.bicepparam`` files."""
    manifest_path = engagement_dir / "manifest.json"
    approval_path = engagement_dir / "manifest.approval.json"
    manifest, approval = verify_manifest_approval(manifest_path, approval_path, repo_root=repo_root)

    vault_file = vault_dir / "vault.json"
    if not vault_file.exists():
        generate_synthetic_vault(engagement_dir, vault_dir)
    vault = json.loads(vault_file.read_text(encoding="utf-8"))

    if vault.get("estate") and vault["estate"] != manifest["estate"]:
        raise ValueError(
            f"Vault estate mismatch: manifest is {manifest['estate']} but vault is {vault.get('estate')}"
        )

    output_dir.mkdir(parents=True, exist_ok=True)
    engagement_id = manifest["engagement"]
    telemetry_tier = manifest["evidence"]["telemetryTier"]

    rendered_stamps: list[dict[str, Any]] = []
    for idx, stamp in enumerate(manifest.get("stamps", []), start=1):
        st_id = stamp["id"]
        st_binding = vault.get("stamps", {}).get(st_id)
        if not st_binding:
            raise KeyError(f"Vault is missing stamp binding for '{st_id}'")

        renderer = stamp["renderer"]
        extra_artifacts: list[str] = []
        if renderer == "lz-cloudnative":
            params = build_stamp_lz_parameters(
                stamp,
                stamp_index=idx,
                engagement_id=engagement_id,
                telemetry_tier=telemetry_tier,
                vault_stamp_binding=st_binding,
            )
            text = render_stamp_bicepparam(params)
            errors = validate_bicepparam_against_lz(text, params, repo_root=repo_root)
            if errors:
                raise ValueError(f"{st_id} .bicepparam validation failed: {'; '.join(errors)}")
            bicepparam_file = output_dir / f"{st_id}.bicepparam"
            bicepparam_file.write_text(text, encoding="utf-8")
            artifact_name = bicepparam_file.name
        elif renderer == "azure-local-hci":
            params = build_hci_stamp_parameters(
                stamp,
                stamp_index=idx,
                engagement_id=engagement_id,
                vault_stamp_binding=st_binding,
            )
            text = render_hci_stamp_bicepparam(params)
            bicepparam_file = output_dir / f"{st_id}.bicepparam"
            bicepparam_file.write_text(text, encoding="utf-8")
            artifact_name = bicepparam_file.name
            if stamp.get("hciClusterBom"):
                bom_file = output_dir / f"{st_id}-hci-cluster-bom.json"
                bom_file.write_text(
                    json.dumps(stamp["hciClusterBom"], indent=2) + "\n",
                    encoding="utf-8",
                )
                extra_artifacts.append(bom_file.name)
        elif renderer == "windows-365":
            bundle = build_win365_intune_bundle(
                stamp,
                engagement_id=engagement_id,
                manifest_sha256=approval["manifestSha256"],
                vault_stamp_binding=st_binding,
            )
            bundle_file = output_dir / f"win365-{st_id}-intune-bundle.json"
            bundle_file.write_text(json.dumps(bundle, indent=2) + "\n", encoding="utf-8")
            ps1_file = output_dir / f"Invoke-Win365Provisioning-{st_id}.ps1"
            ps1_file.write_text(
                render_win365_provisioning_ps1(bundle, bundle_filename=bundle_file.name),
                encoding="utf-8",
            )
            artifact_name = bundle_file.name
            extra_artifacts.append(ps1_file.name)
        else:
            params = build_lza_hybrid_parameters(
                stamp,
                stamp_index=idx,
                engagement_id=engagement_id,
                vault_stamp_binding=st_binding,
            )
            text = render_lza_hybrid_bicepparam(params)
            bicepparam_file = output_dir / f"{st_id}.bicepparam"
            bicepparam_file.write_text(text, encoding="utf-8")
            artifact_name = bicepparam_file.name

        stamp_summary: dict[str, Any] = {
            "stampId": st_id,
            "renderer": renderer,
            "region": stamp["region"],
            "subscriptionId": st_binding.get("subscriptionId", ""),
            "bicepparamFile": artifact_name,
            "hostPoolCount": len(stamp["hostPools"]),
            "profileShareCount": len(stamp["profileShares"]),
            "totalHosts": stamp["totalHosts"],
            "totalUsers": stamp["totalUsers"],
        }
        if extra_artifacts:
            stamp_summary["extraArtifacts"] = extra_artifacts
        rendered_stamps.append(stamp_summary)

    rendered_waves: list[dict[str, Any]] = []
    rendered_runbooks: list[dict[str, Any]] = []
    wave_plan_path = engagement_dir / "wave-plan.json"
    if wave_plan_path.exists():
        wave_plan = json.loads(wave_plan_path.read_text(encoding="utf-8"))
        validate_contract(wave_plan, "avd-wave-plan/v1", repo_root=repo_root)
        if wave_plan["manifestSha256"].lower() != approval["manifestSha256"].lower():
            raise ValueError(
                f"wave-plan.json manifestSha256 ({wave_plan['manifestSha256']}) does not match approved manifest ({approval['manifestSha256']})"
            )
        rendered_waves = render_wave_cutover_bundles(
            manifest,
            wave_plan,
            vault,
            output_dir,
            repo_root=repo_root,
        )
        rendered_runbooks = render_wave_runbook_package(
            manifest,
            wave_plan,
            vault,
            output_dir,
            repo_root=repo_root,
        )

    summary = {
        "estate": manifest["estate"],
        "engagement": engagement_id,
        "manifestSha256": approval["manifestSha256"],
        "stamps": rendered_stamps,
        "waves": rendered_waves,
        "runbookPackages": rendered_runbooks,
    }
    (output_dir / "bind-summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    return summary
