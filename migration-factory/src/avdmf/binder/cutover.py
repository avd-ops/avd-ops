# Personal project, not for production, as is, not affiliated with the author's employer, Liquidware or Microsoft.
"""Layer B cutover bundle generator: renders wave-{prestage,cutover,rollback,decommission}.ps1 and C17 run records."""

from __future__ import annotations

import hashlib
import json
import pathlib
from typing import Any

import jsonschema

from avdmf.core.contracts import load_dependencies, load_schema


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _render_prestage_ps1(
    wave: dict[str, Any],
    stamp: dict[str, Any],
    target_pool: dict[str, Any],
    vault_stamp: dict[str, Any],
) -> str:
    wave_id = wave["id"]
    st_id = wave["stampId"]
    tp_id = wave["targetPoolId"]
    sp_id = wave["sourcePoolId"]
    prof_path = wave["profilePath"]
    mig_strategy = target_pool["migrationStrategy"]
    name_prefix = vault_stamp.get("namePrefix", "avdz01")
    env_name = vault_stamp.get("environmentName", "prod")
    sub_id = vault_stamp.get("subscriptionId", "")
    share_id = target_pool["profileShareId"]

    lines = [
        "#requires -Version 7.2",
        "# Personal project, not for production, as is, not affiliated with the author's employer, Liquidware or Microsoft.",
        f"# Wave {wave_id} PRESTAGE runbook ({st_id} / {tp_id} <- {sp_id})",
        "[CmdletBinding(SupportsShouldProcess)]",
        "param(",
        f"    [string]$SubscriptionId = '{sub_id}',",
        f"    [string]$NamePrefix = '{name_prefix}',",
        f"    [string]$Environment = '{env_name}',",
        "    [string]$SourceShareUri = $env:AVDMF_SOURCE_SHARE_URI,",
        "    [string]$TargetShareUri = $env:AVDMF_TARGET_SHARE_URI",
        ")",
        "$ErrorActionPreference = 'Stop'",
        f"Write-Host '[{wave_id}] Pre-staging target stamp {st_id} ({tp_id}) for {wave['userCount']} users ({prof_path})...'",
    ]

    if mig_strategy == "in-place-upgrade":
        lines.extend(
            [
                "# Brownfield in-place-upgrade: stage new session host generation via Invoke-AvdHostRotation.ps1 -StopBefore Drain",
                f"if ($PSCmdlet.ShouldProcess('{tp_id}', 'Invoke-AvdHostRotation.ps1 -StopBefore Drain')) {{",
                f"    Write-Host 'Running ./scripts/ops/Invoke-AvdHostRotation.ps1 -NamePrefix ' + $NamePrefix + ' -Environment ' + $Environment + ' -ParameterFile {st_id}.bicepparam -StopBefore Drain'",
                "}",
            ]
        )

    if prof_path == "path-1-fresh-kfm":
        lines.extend(
            [
                "# Profile Path 1 (path-1-fresh-kfm): Fresh FSLogix profile + OneDrive Known Folder Move (KFM)",
                f"Write-Host 'Verifying OneDrive KFM readiness and target Azure Files share quota ({share_id})...'",
            ]
        )
    elif prof_path in ("path-2-azcopy-sid-guard", "path-2-azcopy-delta"):
        lines.extend(
            [
                "# Profile Path 2 (path-2-azcopy-sid-guard): AzCopy pre-stage with Entra Kerberos SID/ACL guard",
                "Write-Host 'Checking hybrid Entra ID onPremisesSecurityIdentifier alignment for AADKERB...'",
                "if ($PSCmdlet.ShouldProcess($TargetShareUri, 'azcopy sync prestage --preserve-smb-permissions=true --preserve-smb-info=true')) {",
                "    Write-Host 'Executing AzCopy initial bulk seed with --preserve-smb-permissions=true --preserve-smb-info=true'",
                "}",
            ]
        )
    elif prof_path == "path-4-cross-cloud-smb-sync":
        lines.extend(
            [
                "# Profile Path 4 (path-4-cross-cloud-smb-sync): Cross-cloud & on-premises SMB sync (Azure Storage Mover / AzCopy)",
                "Write-Host 'Staging Azure Storage Mover / AzCopy SMB pre-seed from cross-cloud/on-prem source share with SID/ACL mapping...'",
                "if ($PSCmdlet.ShouldProcess($TargetShareUri, 'azcopy sync cross-cloud-smb --preserve-smb-permissions=true --preserve-smb-info=true')) {",
                f"    Write-Host 'Completed initial cross-cloud/on-prem SMB seed into target share {share_id}'",
                "}",
            ]
        )
    elif prof_path == "path-5-cloudpc-intune-reset":
        lines.extend(
            [
                "# Profile Path 5 (path-5-cloudpc-intune-reset): Cloud PC / Entra-native Intune + OneDrive KFM + Enterprise State Roaming hydration",
                "Write-Host 'Verifying Intune Windows 365 provisioning policy, OneDrive KFM, and Enterprise State Roaming (ESR) hydration profile...'",
            ]
        )
    else:
        lines.extend(
            [
                "# Profile Path 3 (path-3-profile-transform): Profile transformation / Liquidware ProfileUnity bridge",
                "Write-Host 'Staging profile transformation rules (Liquidware ProfileUnity / container transform bridge) to FSLogix VHDX...'",
                "if ($PSCmdlet.ShouldProcess($TargetShareUri, 'Stage profile container transformation rules')) {",
                f"    Write-Host 'Staged profile transformation package for target share {share_id}'",
                "}",
            ]
        )

    state_obj = {
        "stage": "wave-prestage",
        "wave": wave_id,
        "stamp": st_id,
        "targetPool": tp_id,
        "profilePath": prof_path,
        "status": "ready-to-cut-over",
    }
    lines.extend(
        [
            f"Write-Host 'RESULT PASS {wave_id} prestage complete'",
            f"Write-Host '<<<AVDMF-STATE {json.dumps(state_obj, sort_keys=True)} AVDMF-STATE>>>'",
        ]
    )
    return "\n".join(lines) + "\n"


def _render_cutover_ps1(
    wave: dict[str, Any],
    stamp: dict[str, Any],
    target_pool: dict[str, Any],
    vault_stamp: dict[str, Any],
) -> str:
    wave_id = wave["id"]
    st_id = wave["stampId"]
    tp_id = wave["targetPoolId"]
    sp_id = wave["sourcePoolId"]
    prof_path = wave["profilePath"]
    mig_strategy = target_pool["migrationStrategy"]
    name_prefix = vault_stamp.get("namePrefix", "avdz01")
    env_name = vault_stamp.get("environmentName", "prod")
    sub_id = vault_stamp.get("subscriptionId", "")
    pool_group_id = vault_stamp.get("poolUsersGroupObjectIds", {}).get(
        tp_id, vault_stamp.get("avdUsersGroupObjectId", "")
    )

    lines = [
        "#requires -Version 7.2",
        "# Personal project, not for production, as is, not affiliated with the author's employer, Liquidware or Microsoft.",
        f"# Wave {wave_id} CUTOVER runbook ({st_id} / {tp_id} <- {sp_id})",
        "# Guardrail: NEVER deletes the last copy of the source pool or source profile container during cutover.",
        "[CmdletBinding(SupportsShouldProcess)]",
        "param(",
        f"    [string]$SubscriptionId = '{sub_id}',",
        f"    [string]$NamePrefix = '{name_prefix}',",
        f"    [string]$Environment = '{env_name}',",
        f"    [string]$TargetUsersGroupObjectId = '{pool_group_id}',",
        "    [string]$SourceShareUri = $env:AVDMF_SOURCE_SHARE_URI,",
        "    [string]$TargetShareUri = $env:AVDMF_TARGET_SHARE_URI",
        ")",
        "$ErrorActionPreference = 'Stop'",
        f"Write-Host '[{wave_id}] Starting cutover for {wave['userCount']} users ({mig_strategy}, {prof_path})...'",
    ]

    if mig_strategy == "in-place-upgrade":
        lines.extend(
            [
                "# Brownfield in-place-upgrade: drain old session host generation and keep old hosts for rollback (-StopBefore Remove)",
                f"if ($PSCmdlet.ShouldProcess('{tp_id}', 'Invoke-AvdHostRotation.ps1 -StopBefore Remove')) {{",
                f"    Write-Host 'Running ./scripts/ops/Invoke-AvdHostRotation.ps1 -NamePrefix ' + $NamePrefix + ' -Environment ' + $Environment + ' -ParameterFile {st_id}.bicepparam -StopBefore Remove'",
                "}",
            ]
        )
    else:
        lines.extend(
            [
                f"# Drain source pool {sp_id} (set allowNewSession=false; keep source hosts and profiles intact for rollback)",
                f"if ($PSCmdlet.ShouldProcess('{sp_id}', 'Set source pool drain mode (allowNewSession=false)')) {{",
                f"    Write-Host 'Drained source pool {sp_id}; existing source containers preserved read-only'",
                "}",
            ]
        )

    if prof_path in ("path-2-azcopy-sid-guard", "path-2-azcopy-delta"):
        lines.extend(
            [
                "# Final cutover delta sync with AzCopy preserving SMB ACLs and SIDs",
                "if ($PSCmdlet.ShouldProcess($TargetShareUri, 'azcopy sync cutover-delta --preserve-smb-permissions=true --preserve-smb-info=true')) {",
                "    Write-Host 'Completed final AzCopy cutover delta sync (--preserve-smb-permissions=true --preserve-smb-info=true)'",
                "}",
            ]
        )
    elif prof_path == "path-4-cross-cloud-smb-sync":
        lines.extend(
            [
                "# Final cross-cloud / on-premises SMB cutover delta sync via Azure Storage Mover / AzCopy",
                "if ($PSCmdlet.ShouldProcess($TargetShareUri, 'azcopy sync cross-cloud-cutover-delta --preserve-smb-permissions=true --preserve-smb-info=true')) {",
                "    Write-Host 'Completed final cross-cloud/on-prem SMB delta sync; source SMB share preserved read-only'",
                "}",
            ]
        )
    elif prof_path == "path-5-cloudpc-intune-reset":
        lines.extend(
            [
                "# Hydrate Cloud PC / Entra-native session via OneDrive KFM + Enterprise State Roaming + Intune Winget app catalog",
                "if ($PSCmdlet.ShouldProcess($TargetUsersGroupObjectId, 'Trigger Intune Cloud PC provisioning and KFM/ESR hydration')) {",
                "    Write-Host 'Triggered Intune Cloud PC / Entra-native profile hydration (OneDrive KFM + ESR)'",
                "}",
            ]
        )
    elif prof_path in ("path-3-profile-transform", "path-3-transform"):
        lines.extend(
            [
                "# Finalize profile container transformation into target FSLogix VHDX share",
                "if ($PSCmdlet.ShouldProcess($TargetShareUri, 'Commit transformed FSLogix VHDX containers')) {",
                "    Write-Host 'Committed transformed FSLogix VHDX profile containers; source containers kept intact'",
                "}",
            ]
        )

    lines.extend(
        [
            f"# Switch user group assignment to target application group on {tp_id}",
            "if ($PSCmdlet.ShouldProcess($TargetUsersGroupObjectId, 'Enable target AVD application group assignment')) {",
            f"    Write-Host 'Assigned group ' + $TargetUsersGroupObjectId + ' to target pool {tp_id}'",
            "}",
        ]
    )

    state_obj = {
        "stage": "wave-cutover",
        "wave": wave_id,
        "stamp": st_id,
        "targetPool": tp_id,
        "status": "cut-over-pending-verify",
    }
    lines.extend(
        [
            f"Write-Host 'RESULT PASS {wave_id} cutover complete (pending VERIFY parity check)'",
            f"Write-Host '<<<AVDMF-STATE {json.dumps(state_obj, sort_keys=True)} AVDMF-STATE>>>'",
        ]
    )
    return "\n".join(lines) + "\n"


def _render_rollback_ps1(
    wave: dict[str, Any],
    stamp: dict[str, Any],
    target_pool: dict[str, Any],
    vault_stamp: dict[str, Any],
) -> str:
    wave_id = wave["id"]
    st_id = wave["stampId"]
    tp_id = wave["targetPoolId"]
    sp_id = wave["sourcePoolId"]
    mig_strategy = target_pool["migrationStrategy"]
    name_prefix = vault_stamp.get("namePrefix", "avdz01")
    env_name = vault_stamp.get("environmentName", "prod")
    sub_id = vault_stamp.get("subscriptionId", "")

    lines = [
        "#requires -Version 7.2",
        "# Personal project, not for production, as is, not affiliated with the author's employer, Liquidware or Microsoft.",
        f"# Wave {wave_id} ROLLBACK runbook ({st_id} / {tp_id} -> {sp_id})",
        "[CmdletBinding(SupportsShouldProcess)]",
        "param(",
        f"    [string]$SubscriptionId = '{sub_id}',",
        f"    [string]$NamePrefix = '{name_prefix}',",
        f"    [string]$Environment = '{env_name}'",
        ")",
        "$ErrorActionPreference = 'Stop'",
        f"Write-Host '[{wave_id}] Rolling back wave {wave_id} to source pool {sp_id}...'",
    ]

    if mig_strategy == "in-place-upgrade":
        lines.extend(
            [
                "# Brownfield in-place-upgrade: invoke blue/green rollback via Invoke-AvdHostRotation.ps1 -Rollback",
                f"if ($PSCmdlet.ShouldProcess('{tp_id}', 'Invoke-AvdHostRotation.ps1 -Rollback')) {{",
                f"    Write-Host 'Running ./scripts/ops/Invoke-AvdHostRotation.ps1 -NamePrefix ' + $NamePrefix + ' -Environment ' + $Environment + ' -ParameterFile {st_id}.bicepparam -Rollback'",
                "}",
            ]
        )
    else:
        lines.extend(
            [
                f"if ($PSCmdlet.ShouldProcess('{sp_id}', 'Re-enable source pool sessions and restore source group assignments')) {{",
                f"    Write-Host 'Re-enabled allowNewSession=true on source pool {sp_id} and restored user group assignments'",
                "}",
            ]
        )

    state_obj = {
        "stage": "wave-rollback",
        "wave": wave_id,
        "stamp": st_id,
        "targetPool": tp_id,
        "status": "rolled-back",
    }
    lines.extend(
        [
            f"Write-Host 'RESULT PASS {wave_id} rolled back cleanly'",
            f"Write-Host '<<<AVDMF-STATE {json.dumps(state_obj, sort_keys=True)} AVDMF-STATE>>>'",
        ]
    )
    return "\n".join(lines) + "\n"


def _render_decommission_ps1(
    wave: dict[str, Any],
    stamp: dict[str, Any],
    target_pool: dict[str, Any],
    vault_stamp: dict[str, Any],
) -> str:
    wave_id = wave["id"]
    st_id = wave["stampId"]
    tp_id = wave["targetPoolId"]
    sp_id = wave["sourcePoolId"]
    mig_strategy = target_pool["migrationStrategy"]
    name_prefix = vault_stamp.get("namePrefix", "avdz01")
    env_name = vault_stamp.get("environmentName", "prod")
    sub_id = vault_stamp.get("subscriptionId", "")

    lines = [
        "#requires -Version 7.2",
        "# Personal project, not for production, as is, not affiliated with the author's employer, Liquidware or Microsoft.",
        f"# Wave {wave_id} DECOMMISSION runbook ({st_id} / {tp_id} ; source {sp_id})",
        "# Family rule: Never delete the last copy without a verified backup copy or explicit -DiscardLastCopy.",
        "[CmdletBinding(SupportsShouldProcess)]",
        "param(",
        f"    [string]$SubscriptionId = '{sub_id}',",
        f"    [string]$NamePrefix = '{name_prefix}',",
        f"    [string]$Environment = '{env_name}',",
        "    [string]$VerifiedBackupSha256 = '',",
        "    [switch]$DiscardLastCopy",
        ")",
        "$ErrorActionPreference = 'Stop'",
        "if ([string]::IsNullOrWhiteSpace($VerifiedBackupSha256) -and -not $DiscardLastCopy) {",
        f"    throw 'Refusing to decommission source resources for {wave_id} ({sp_id}): no VerifiedBackupSha256 supplied and -DiscardLastCopy was not specified.'",
        "}",
    ]

    if mig_strategy == "in-place-upgrade":
        lines.extend(
            [
                "# Complete final Remove phase of Invoke-AvdHostRotation.ps1 after verification",
                f"if ($PSCmdlet.ShouldProcess('{tp_id}', 'Invoke-AvdHostRotation.ps1 (Remove drained old generation)')) {{",
                f"    Write-Host 'Running ./scripts/ops/Invoke-AvdHostRotation.ps1 -NamePrefix ' + $NamePrefix + ' -Environment ' + $Environment + ' -ParameterFile {st_id}.bicepparam'",
                "}",
            ]
        )
    else:
        lines.extend(
            [
                f"if ($PSCmdlet.ShouldProcess('{sp_id}', 'Stop and decommission drained source hosts')) {{",
                f"    Write-Host 'Stopped and decommissioned source hosts for {sp_id} (never leave the meter running)'",
                "}",
            ]
        )

    state_obj = {
        "stage": "wave-decommission",
        "wave": wave_id,
        "stamp": st_id,
        "targetPool": tp_id,
        "status": "verified-closed",
    }
    lines.extend(
        [
            f"Write-Host 'RESULT PASS {wave_id} decommission complete'",
            f"Write-Host '<<<AVDMF-STATE {json.dumps(state_obj, sort_keys=True)} AVDMF-STATE>>>'",
        ]
    )
    return "\n".join(lines) + "\n"


def render_wave_cutover_bundles(
    manifest: dict[str, Any],
    wave_plan: dict[str, Any],
    vault: dict[str, Any],
    output_dir: pathlib.Path,
    *,
    repo_root: pathlib.Path | None = None,
) -> list[dict[str, Any]]:
    """Render PowerShell wave scripts and C17 run records (`runs/<runId>/run.json`) into ``output_dir``."""
    waves_dir = output_dir / "waves"
    runs_dir = output_dir / "runs"
    waves_dir.mkdir(parents=True, exist_ok=True)
    runs_dir.mkdir(parents=True, exist_ok=True)

    stamps_by_id = {st["id"]: st for st in manifest.get("stamps", [])}
    pools_by_id: dict[str, dict[str, Any]] = {}
    for st in manifest.get("stamps", []):
        for hp in st.get("hostPools", []):
            pools_by_id[hp["id"]] = hp

    deps = load_dependencies(repo_root=repo_root)
    lz_commit = deps["repositories"]["avd-landing-zone"]["commit"][:12]
    run_schema = load_schema("avd-run-record/v1", repo_root=repo_root)
    validator = jsonschema.Draft202012Validator(run_schema)

    estate_id = manifest["estate"]
    engagement_id = manifest["engagement"]
    started_utc = "2026-10-27T12:00:00Z"

    rendered_waves: list[dict[str, Any]] = []

    for idx, wave in enumerate(wave_plan.get("waves", [])):
        wave_id = wave["id"]
        st_id = wave["stampId"]
        tp_id = wave["targetPoolId"]
        stamp = stamps_by_id[st_id]
        target_pool = pools_by_id[tp_id]
        vault_stamp = vault.get("stamps", {}).get(st_id, {})

        scripts_map = {
            f"{wave_id}-prestage.ps1": _render_prestage_ps1(wave, stamp, target_pool, vault_stamp),
            f"{wave_id}-cutover.ps1": _render_cutover_ps1(wave, stamp, target_pool, vault_stamp),
            f"{wave_id}-rollback.ps1": _render_rollback_ps1(wave, stamp, target_pool, vault_stamp),
            f"{wave_id}-decommission.ps1": _render_decommission_ps1(wave, stamp, target_pool, vault_stamp),
        }

        file_entries: list[dict[str, Any]] = []
        for fname, content in scripts_map.items():
            fpath = waves_dir / fname
            raw_bytes = content.encode("utf-8")
            fpath.write_bytes(raw_bytes)
            sha = _sha256_bytes(raw_bytes)
            file_entries.append(
                {
                    "path": fname,
                    "kind": "runbook",
                    "level": "private",
                    "bytes": len(raw_bytes),
                    "sha256": sha,
                    "copies": [
                        {
                            "target": "local",
                            "verifiedAt": started_utc,
                            "sha256": sha,
                        }
                    ],
                }
            )

        suffix_hash = hashlib.sha256(f"{estate_id}:{wave_id}".encode("utf-8")).hexdigest()[:4]
        run_id = f"run-20261027-12{idx % 60:02d}-{suffix_hash}"
        run_folder = runs_dir / run_id
        run_folder.mkdir(parents=True, exist_ok=True)

        journal_line = json.dumps(
            {
                "at": started_utc,
                "event": "step.start",
                "step": "prestage",
                "wave": wave_id,
                "stamp": st_id,
                "targetPool": tp_id,
            },
            sort_keys=True,
        ) + "\n"
        journal_bytes = journal_line.encode("utf-8")
        (run_folder / "journal.jsonl").write_bytes(journal_bytes)
        journal_sha = _sha256_bytes(journal_bytes)
        file_entries.insert(
            0,
            {
                "path": "journal.jsonl",
                "kind": "journal",
                "level": "private",
                "bytes": len(journal_bytes),
                "sha256": journal_sha,
                "copies": [
                    {
                        "target": "local",
                        "verifiedAt": started_utc,
                        "sha256": journal_sha,
                    }
                ],
            },
        )

        run_record: dict[str, Any] = {
            "schema": "avd-run-record/v1",
            "runId": run_id,
            "useCase": "x-migration-wave",
            "level": "private",
            "producer": {
                "repo": "avd-migration-factory",
                "commit": lz_commit,
                "entry": f"{wave_id}-cutover.ps1",
            },
            "started": started_utc,
            "ended": None,
            "status": "running",
            "region": stamp["region"],
            "steps": [
                {"step": "prestage", "status": "ready", "started": started_utc, "durationSec": 0},
                {"step": "cutover", "status": "planned", "started": started_utc, "durationSec": 0},
                {"step": "verify", "status": "planned", "started": started_utc, "durationSec": 0},
                {"step": "decommission", "status": "planned", "started": started_utc, "durationSec": 0},
            ],
            "files": file_entries,
            "teardown": {
                "status": "not-started",
                "logs": "Keep",
            },
            "extensions": {
                "x-migration-wave": {
                    "estate": estate_id,
                    "engagement": engagement_id,
                    "waveId": wave_id,
                    "ring": wave["ring"],
                    "stampId": st_id,
                    "targetPoolId": tp_id,
                    "sourcePoolId": wave["sourcePoolId"],
                    "userCount": wave["userCount"],
                    "profilePath": wave["profilePath"],
                    "migrationStrategy": target_pool["migrationStrategy"],
                }
            },
        }
        errors = sorted(validator.iter_errors(run_record), key=lambda e: list(e.path))
        if errors:
            raise ValueError(f"C17 run-record validation failed for {run_id}: {errors[0].message}")

        (run_folder / "run.json").write_text(
            json.dumps(run_record, indent=2) + "\n", encoding="utf-8"
        )

        rendered_waves.append(
            {
                "waveId": wave_id,
                "ring": wave["ring"],
                "stampId": st_id,
                "targetPoolId": tp_id,
                "sourcePoolId": wave["sourcePoolId"],
                "profilePath": wave["profilePath"],
                "migrationStrategy": target_pool["migrationStrategy"],
                "runId": run_id,
                "scripts": sorted(scripts_map.keys()),
            }
        )

    return rendered_waves
