# Personal project, not for production, as is, not affiliated with the author's employer, Liquidware, ServiceNow or Microsoft.
"""Layer B Wave Runbook Package renderer: materializes MOP, CAB, comms, and hypercare packs per wave."""

from __future__ import annotations

import hashlib
import json
import pathlib
import re
from typing import Any

from avdmf.core.contracts import get_repo_root, validate_contract
from avdmf.core.delivery import STATEFUL_PROFILE_PATHS
from avdmf.core.redact_guard import assert_clean_payload

DEFAULT_LINECHECK_URL = "https://avd-ops.app/linecheck/"
UNREPLACED_TOKEN_RE = re.compile(r"\{\{[A-Z0-9_]+\}\}")


def get_templates_dir(repo_root: pathlib.Path | None = None) -> pathlib.Path:
    """Resolve ``templates/migration-runbooks`` at the repository root."""
    base = repo_root if repo_root is not None else get_repo_root()
    templates_dir = base.parent / "templates" / "migration-runbooks"
    if not templates_dir.is_dir():
        raise FileNotFoundError(
            f"Missing Wave Runbook Package templates directory at {templates_dir}"
        )
    return templates_dir


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _format_constraints(constraints: dict[str, Any]) -> str:
    return (
        f"affinity={constraints.get('affinity', 'enforce')}, "
        f"bandwidth={constraints.get('bandwidth', 'enforce')}, "
        f"capacity={constraints.get('capacity', 'enforce')}, "
        f"stampReady={constraints.get('stampReady', 'enforce')}"
    )


def _format_waivers_markdown(waivers: list[dict[str, Any]]) -> str:
    if not waivers:
        return "None recorded for this wave plan."
    lines = [
        "| Gate ID | Owner Role | Reason Code | Expires On | Evidence Hash |",
        "|---|---|---|---|---|",
    ]
    for w in waivers:
        lines.append(
            f"| `{w['gateId']}` | `{w['ownerRole']}` | `{w['reasonCode']}` "
            f"| `{w['expiresOn']}` | `{w['evidenceHash']}` |"
        )
    return "\n".join(lines)


def _format_warnings_markdown(warnings: list[str]) -> str:
    if not warnings:
        return "None reported by the wave solver."
    return "\n".join(f"- {msg}" for msg in warnings)


def _ponr_details(profile_path: str) -> tuple[bool, str, bool, str]:
    """Return ``(stateful, ponr_trigger, write_fencing_required, policy_text)`` for ``profile_path``."""
    if profile_path in STATEFUL_PROFILE_PATHS:
        return (
            True,
            "first-target-profile-write",
            True,
            (
                "Stateful profile path: PONR triggers at the first target profile write "
                "(FSLogix, OneDrive, or redirected folders). Post-PONR rollback requires "
                "write fencing, authoritative-profile selection, delta reconciliation, and "
                "approved data-loss sign-off."
            ),
        )
    return (
        False,
        "no-stateful-profile-copy",
        False,
        (
            "Non-stateful / fresh-profile path: no legacy profile container copy occurs on cutover. "
            "Confirm KFM/ESR cloud sync state before cutover; rollback re-enables the source pool "
            "and removes the target assignment."
        ),
    )


def _replace_tokens(template_text: str, replacements: dict[str, str], *, label: str) -> str:
    rendered = template_text
    for key, value in replacements.items():
        rendered = rendered.replace(f"{{{{{key}}}}}", value)
    leftover = sorted(set(UNREPLACED_TOKEN_RE.findall(rendered)))
    if leftover:
        raise ValueError(
            f"Unreplaced template token(s) in {label}: {', '.join(leftover)}"
        )
    return rendered


def build_cab_change_package(
    manifest: dict[str, Any],
    wave_plan: dict[str, Any],
    wave: dict[str, Any],
    target_pool: dict[str, Any],
    *,
    change_ticket_id: str = "<change-ticket-id>",
    cutover_window_utc: str = "<TBD-cutover-window-UTC>",
    itsm_provider: str = "github-native",
    linecheck_url: str = DEFAULT_LINECHECK_URL,
) -> dict[str, Any]:
    """Build the canonical zero-PII ``avd-cab-change-package/v1`` evidence JSON for a wave."""
    wave_id = str(wave["id"])
    profile_path = str(wave["profilePath"])
    stateful, ponr_trigger, write_fencing, _ = _ponr_details(profile_path)
    waivers = list(wave_plan.get("waivers", []))
    constraints = dict(wave_plan.get("constraints", {}))

    payload: dict[str, Any] = {
        "schema": "avd-cab-change-package/v1",
        "adapterInterface": "itsm-change-gate-5plus2",
        "estate": str(manifest["estate"]),
        "engagement": str(manifest["engagement"]),
        "waveId": wave_id,
        "ring": str(wave["ring"]),
        "stampId": str(wave["stampId"]),
        "targetPoolId": str(wave["targetPoolId"]),
        "sourcePoolId": str(wave["sourcePoolId"]),
        "userCount": int(wave["userCount"]),
        "profilePath": profile_path,
        "migrationStrategy": str(target_pool["migrationStrategy"]),
        "manifestSha256": str(wave_plan["manifestSha256"]),
        "changeTicketRef": {
            "provider": str(itsm_provider),
            "ticketId": str(change_ticket_id),
            "changeWindowUtc": str(cutover_window_utc),
        },
        "preconditions": {
            "gateStatus": "verify-before-cab",
            "capacityState": "verify-capacity-validated",
            "appReadinessPolicy": "block-unclassified-default",
            "constraints": constraints,
            "waivers": waivers,
        },
        "rollback": {
            "statefulProfile": stateful,
            "ponrTrigger": ponr_trigger,
            "writeFencingRequired": write_fencing,
            "rollbackScript": f"waves/{wave_id}-rollback.ps1",
        },
        "verification": {
            "verifyStageRequired": True,
            "c30Contract": "avd-verify-report/v1",
            "linecheckUrl": str(linecheck_url),
        },
        "signOff": {
            "cabStatus": "pending",
            "changeOwnerRole": "change-manager",
            "serviceOwnerRole": "service-owner",
            "recordedUtc": None,
        },
    }
    assert_clean_payload(payload, context=f"cab-change-package:{wave_id}")
    return payload


def render_wave_runbook_package(
    manifest: dict[str, Any],
    wave_plan: dict[str, Any],
    vault: dict[str, Any],
    output_dir: pathlib.Path,
    *,
    repo_root: pathlib.Path | None = None,
    templates_dir: pathlib.Path | None = None,
    linecheck_url: str = DEFAULT_LINECHECK_URL,
) -> list[dict[str, Any]]:
    """Render all 5 Wave Runbook Package files per wave under ``output_dir/runbooks/<wave-id>/``."""
    tpl_dir = templates_dir if templates_dir is not None else get_templates_dir(repo_root)
    tpl_mop = (tpl_dir / "wave-mop.md").read_text(encoding="utf-8")
    tpl_cab_md = (tpl_dir / "cab-change-package.md").read_text(encoding="utf-8")
    tpl_comms = (tpl_dir / "rollout-communications.md").read_text(encoding="utf-8")
    tpl_hypercare = (tpl_dir / "hypercare-bau-handoff.md").read_text(encoding="utf-8")

    stamps_by_id = {st["id"]: st for st in manifest.get("stamps", [])}
    ops_cfg = vault.get("operations", {}) if isinstance(vault, dict) else {}
    if not isinstance(ops_cfg, dict):
        ops_cfg = {}

    default_helpdesk = str(ops_cfg.get("helpdeskContact") or "<service-desk-contact>")
    default_owners = str(ops_cfg.get("dailyOpsOwners") or "<owner-1>, <owner-2>")
    default_provider = str(ops_cfg.get("itsmProvider") or "github-native")
    effective_linecheck = str(ops_cfg.get("linecheckUrl") or linecheck_url)
    wave_schedules = ops_cfg.get("waveSchedules", {})
    if not isinstance(wave_schedules, dict):
        wave_schedules = {}

    waivers = list(wave_plan.get("waivers", []))
    constraints_summary = _format_constraints(dict(wave_plan.get("constraints", {})))
    waivers_md = _format_waivers_markdown(waivers)

    rendered_packages: list[dict[str, Any]] = []
    runbooks_root = output_dir / "runbooks"

    for wave in wave_plan.get("waves", []):
        wave_id = str(wave["id"])
        st_id = str(wave["stampId"])
        tp_id = str(wave["targetPoolId"])
        stamp = stamps_by_id.get(st_id)
        if not stamp:
            raise KeyError(f"Wave {wave_id} references unknown stamp '{st_id}'")
        pools_by_id = {hp["id"]: hp for hp in stamp.get("hostPools", [])}
        target_pool = pools_by_id.get(tp_id)
        if not target_pool:
            raise KeyError(f"Wave {wave_id} references unknown target pool '{tp_id}' in {st_id}")

        sched = wave_schedules.get(wave_id, {})
        if not isinstance(sched, dict):
            sched = {}
        ticket_id = str(sched.get("changeTicketId") or "<change-ticket-id>")
        window_utc = str(sched.get("cutoverWindowUtc") or "<TBD-cutover-window-UTC>")
        hypercare_window = str(sched.get("hypercareWindow") or "T+0 to T+5 business days")

        profile_path = str(wave["profilePath"])
        _, ponr_trigger, _, ponr_policy = _ponr_details(profile_path)
        warnings_md = _format_warnings_markdown(list(wave.get("warnings", [])))

        replacements: dict[str, str] = {
            "ESTATE_ID": str(manifest["estate"]),
            "ENGAGEMENT_ID": str(manifest["engagement"]),
            "WAVE_ID": wave_id,
            "RING": str(wave["ring"]),
            "STAMP_ID": st_id,
            "TARGET_POOL_ID": tp_id,
            "SOURCE_POOL_ID": str(wave["sourcePoolId"]),
            "USER_COUNT": str(int(wave["userCount"])),
            "PROFILE_PATH": profile_path,
            "MIGRATION_STRATEGY": str(target_pool["migrationStrategy"]),
            "MANIFEST_SHA256": str(wave_plan["manifestSha256"]),
            "ITSM_PROVIDER": default_provider,
            "CHANGE_TICKET_ID": ticket_id,
            "CUTOVER_WINDOW_UTC": window_utc,
            "HYPERCARE_WINDOW": hypercare_window,
            "DAILY_OPS_OWNERS": default_owners,
            "HELPDESK_CONTACT": default_helpdesk,
            "LINECHECK_URL": effective_linecheck,
            "CONSTRAINTS_SUMMARY": constraints_summary,
            "WAIVERS_SECTION": waivers_md,
            "WARNINGS_SECTION": warnings_md,
            "PONR_TRIGGER": ponr_trigger,
            "PONR_POLICY": ponr_policy,
            "PRESTAGE_SCRIPT": f"waves/{wave_id}-prestage.ps1",
            "CUTOVER_SCRIPT": f"waves/{wave_id}-cutover.ps1",
            "ROLLBACK_SCRIPT": f"waves/{wave_id}-rollback.ps1",
            "DECOMMISSION_SCRIPT": f"waves/{wave_id}-decommission.ps1",
            "C30_VERIFY_STATUS": str(wave.get("status", "planned")),
        }

        cab_payload = build_cab_change_package(
            manifest,
            wave_plan,
            wave,
            target_pool,
            change_ticket_id=ticket_id,
            cutover_window_utc=window_utc,
            itsm_provider=default_provider,
            linecheck_url=effective_linecheck,
        )
        cab_json_text = json.dumps(cab_payload, indent=2) + "\n"
        leftover_json = sorted(set(UNREPLACED_TOKEN_RE.findall(cab_json_text)))
        if leftover_json:
            raise ValueError(
                f"Unreplaced template token(s) in {wave_id}/cab-change-package.json: "
                + ", ".join(leftover_json)
            )

        wave_dir = runbooks_root / wave_id
        wave_dir.mkdir(parents=True, exist_ok=True)

        rendered_files = {
            "wave-mop.md": _replace_tokens(tpl_mop, replacements, label=f"{wave_id}/wave-mop.md"),
            "cab-change-package.md": _replace_tokens(
                tpl_cab_md, replacements, label=f"{wave_id}/cab-change-package.md"
            ),
            "cab-change-package.json": cab_json_text,
            "rollout-communications.md": _replace_tokens(
                tpl_comms, replacements, label=f"{wave_id}/rollout-communications.md"
            ),
            "hypercare-bau-handoff.md": _replace_tokens(
                tpl_hypercare, replacements, label=f"{wave_id}/hypercare-bau-handoff.md"
            ),
        }

        for fname, content in rendered_files.items():
            fpath = wave_dir / fname
            fpath.write_text(content, encoding="utf-8", newline="\n")

        rendered_packages.append(
            {
                "waveId": wave_id,
                "packageDir": f"runbooks/{wave_id}",
                "files": sorted(rendered_files.keys()),
                "cabPackageSha256": _sha256_bytes(cab_json_text.encode("utf-8")),
            }
        )

    return rendered_packages


def generate_wave_runbook_packages(
    engagement_dir: pathlib.Path,
    output_dir: pathlib.Path,
    *,
    vault_dir: pathlib.Path | None = None,
    repo_root: pathlib.Path | None = None,
    templates_dir: pathlib.Path | None = None,
    linecheck_url: str = DEFAULT_LINECHECK_URL,
) -> dict[str, Any]:
    """Standalone entry point: verify approved manifest and wave plan, then render Wave Runbook Packages."""
    # Deferred import avoids a circular import between bind.py and runbook.py.
    from avdmf.binder.bind import verify_manifest_approval

    manifest_path = engagement_dir / "manifest.json"
    approval_path = engagement_dir / "manifest.approval.json"
    manifest, approval = verify_manifest_approval(manifest_path, approval_path, repo_root=repo_root)

    wave_plan_path = engagement_dir / "wave-plan.json"
    if not wave_plan_path.exists():
        raise FileNotFoundError(
            f"Missing wave-plan.json at {wave_plan_path}; run WAVES before rendering runbooks."
        )
    wave_plan = json.loads(wave_plan_path.read_text(encoding="utf-8"))
    validate_contract(wave_plan, "avd-wave-plan/v1", repo_root=repo_root)
    if wave_plan["manifestSha256"].lower() != approval["manifestSha256"].lower():
        raise ValueError(
            f"wave-plan.json manifestSha256 ({wave_plan['manifestSha256']}) does not match "
            f"approved manifest ({approval['manifestSha256']})"
        )

    vault: dict[str, Any] = {}
    if vault_dir is not None:
        vault_file = vault_dir / "vault.json"
        if vault_file.exists():
            vault = json.loads(vault_file.read_text(encoding="utf-8"))

    output_dir.mkdir(parents=True, exist_ok=True)
    packages = render_wave_runbook_package(
        manifest,
        wave_plan,
        vault,
        output_dir,
        repo_root=repo_root,
        templates_dir=templates_dir,
        linecheck_url=linecheck_url,
    )
    summary = {
        "estate": manifest["estate"],
        "engagement": manifest["engagement"],
        "manifestSha256": approval["manifestSha256"],
        "runbookPackages": packages,
    }
    (output_dir / "runbook-packages-summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    return summary
