# Personal project, not for production, as is, not affiliated with the author's employer, Liquidware or Microsoft.
"""Deterministic migration-delivery gap mechanics (avd-assess/gaps/migration-delivery.md, ADR 0063)."""

from __future__ import annotations

import collections
import datetime as dt
import hashlib
import math
import re
import secrets
from typing import Any

from avdmf.core.redact_guard import assert_clean_payload

UNCLASSIFIED_APP_POLICIES = ("block", "warn", "defer-to-remediated")
CAPACITY_STATES = (
    "quota-requested",
    "quota-granted",
    "capacity-validated",
    "capacity-consumed",
)
WAIVER_REASON_CODES = (
    "executive-deadline",
    "compensating-control",
    "pre-validated-offline",
    "emergency-change",
)
COHORT_STATES = (
    "not-scheduled",
    "deferred",
    "attempted",
    "partial",
    "accepted",
    "rolled-back",
    "unresolved",
)
EVIDENCE_HASH_RE = re.compile(r"^sha256:[0-9a-f]{64}$")
STATEFUL_PROFILE_PATHS = (
    "path-2-azcopy-sid-guard",
    "path-2-azcopy-delta",
    "path-3-profile-transform",
    "path-3-transform",
    "path-4-cross-cloud-smb-sync",
)
WEEKS_PER_MONTH = 52.0 / 12.0

PROFILE_PATH_FAMILIES: dict[str, str] = {
    "path-1-fresh-kfm": "fresh-cloud",
    "path-5-cloudpc-intune-reset": "fresh-cloud",
    "path-2-azcopy-sid-guard": "stateful-smb",
    "path-2-azcopy-delta": "stateful-smb",
    "path-4-cross-cloud-smb-sync": "stateful-smb",
    "path-3-profile-transform": "stateful-transform",
    "path-3-transform": "stateful-transform",
}

MACRO_REGION_MAP: dict[str, str] = {
    "eastus": "us",
    "eastus2": "us",
    "centralus": "us",
    "northcentralus": "us",
    "southcentralus": "us",
    "westus": "us",
    "westus2": "us",
    "westus3": "us",
    "usgovvirginia": "us",
    "usgovarizona": "us",
    "usgovtexas": "us",
    "canadacentral": "us",
    "canadaeast": "us",
    "northeurope": "eu",
    "westeurope": "eu",
    "uksouth": "eu",
    "ukwest": "eu",
    "francecentral": "eu",
    "germanywestcentral": "eu",
    "swedencentral": "eu",
    "eastasia": "apac",
    "southeastasia": "apac",
    "japaneast": "apac",
    "japanwest": "apac",
    "australiaeast": "apac",
    "australiasoutheast": "apac",
}


def _parse_iso_date(value: str, field_name: str) -> dt.date:
    try:
        return dt.date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(f"Invalid ISO date for {field_name}: {value!r}") from exc


def _parse_iso_utc(value: str, field_name: str) -> dt.datetime:
    try:
        normalized = value[:-1] + "+00:00" if value.endswith("Z") else value
        parsed = dt.datetime.fromisoformat(normalized)
    except ValueError as exc:
        raise ValueError(f"Invalid ISO UTC timestamp for {field_name}: {value!r}") from exc
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=dt.timezone.utc)
    return parsed.astimezone(dt.timezone.utc)


def compute_wave00_size(total_users: int) -> int:
    """Exact ADR 0062 pilot sizing formula: min(N, min(250, max(5, ceil(0.03 * N))))."""
    n = max(1, int(total_users))
    return min(n, min(250, max(5, int(math.ceil(0.03 * n)))))


def evaluate_app_readiness(
    apps: list[dict[str, Any]],
    *,
    as_of_date: str,
    unclassified_policy: str = "block",
) -> dict[str, Any]:
    """Gap 1: Evaluate application readiness, backward schedule lead time, and unclassified-app policy."""
    if unclassified_policy not in UNCLASSIFIED_APP_POLICIES:
        raise ValueError(
            f"unclassified_policy must be one of {UNCLASSIFIED_APP_POLICIES}, got {unclassified_policy!r}"
        )

    today = _parse_iso_date(as_of_date, "as_of_date")
    max_lead_days = 0
    blockers: list[str] = []
    warnings: list[str] = []
    has_unresolved = False
    has_block = False

    for app in apps:
        app_id = str(app.get("appId", "app-unknown"))
        criticality = str(app.get("criticality", "unclassified"))
        if criticality not in ("critical", "standard", "unclassified"):
            raise ValueError(f"Unsupported criticality {criticality!r} for {app_id}")
        packaging = str(app.get("packagingState", "in-progress"))
        if packaging not in ("ready", "in-progress", "blocked"):
            raise ValueError(f"Unsupported packagingState {packaging!r} for {app_id}")
        uat_signed = bool(app.get("uatSignedOff", False))
        uat_expires_raw = app.get("uatExpiresOn")
        lead_days = max(0, int(app.get("remediationLeadDays", 0)))
        if lead_days > max_lead_days:
            max_lead_days = lead_days

        uat_expired = False
        if uat_expires_raw is not None:
            uat_exp = _parse_iso_date(str(uat_expires_raw), f"{app_id}.uatExpiresOn")
            if uat_exp < today:
                uat_expired = True

        if criticality == "unclassified":
            if unclassified_policy == "block":
                has_block = True
                blockers.append(
                    f"{app_id}: unclassified criticality blocked by default policy (unclassified_policy=block)"
                )
            elif unclassified_policy == "defer-to-remediated":
                has_unresolved = True
                blockers.append(
                    f"{app_id}: unclassified criticality deferred to remediated ring"
                )
            else:
                warnings.append(
                    f"{app_id}: unclassified criticality requires owner classification (unclassified_policy=warn)"
                )

        if packaging == "blocked":
            if criticality in ("critical", "unclassified"):
                has_block = True
                blockers.append(f"{app_id}: packaging blocked (lead={lead_days}d)")
            else:
                warnings.append(f"{app_id}: standard app packaging blocked (lead={lead_days}d)")
        elif packaging == "in-progress":
            if criticality == "critical":
                has_block = True
                blockers.append(f"{app_id}: critical app packaging incomplete (lead={lead_days}d)")
            else:
                has_unresolved = True
                warnings.append(f"{app_id}: packaging in progress (lead={lead_days}d)")

        if criticality == "critical":
            if not uat_signed:
                has_block = True
                blockers.append(f"{app_id}: critical app missing UAT sign-off")
            elif uat_expired:
                has_block = True
                blockers.append(f"{app_id}: critical app UAT sign-off expired ({uat_expires_raw})")
        elif uat_expired and uat_signed:
            has_unresolved = True
            warnings.append(f"{app_id}: UAT sign-off expired ({uat_expires_raw})")

    if has_block:
        status = "blocked"
    elif has_unresolved:
        status = "unresolved"
    else:
        status = "ready"

    earliest = (today + dt.timedelta(days=max_lead_days)).isoformat()
    return {
        "status": status,
        "asOfDate": today.isoformat(),
        "unclassifiedPolicy": unclassified_policy,
        "earliestEligibleDate": earliest,
        "maxLeadDays": max_lead_days,
        "blockers": blockers,
        "warnings": warnings,
    }


def evaluate_capacity_state(
    capacity_record: dict[str, Any],
    *,
    cutover_utc: str,
    recheck_lead_hours: int = 72,
) -> dict[str, Any]:
    """Gap 2: Enforce three-state capacity tracking (quota-granted != capacity-validated)."""
    state = str(capacity_record.get("state", "quota-requested"))
    if state not in CAPACITY_STATES:
        raise ValueError(f"state must be one of {CAPACITY_STATES}, got {state!r}")
    validated_at_raw = capacity_record.get("validatedAtUtc")
    stable_util = bool(capacity_record.get("stableUtilizationObserved", False))
    allocation_failed = bool(capacity_record.get("allocationFailed", False))
    cutover_dt = _parse_iso_utc(cutover_utc, "cutover_utc")

    recheck_required = False
    cutover_ready = False
    reason = "ok"

    if allocation_failed:
        reason = "allocation-failed"
        recheck_required = True
    elif state == "quota-requested":
        reason = "quota-not-granted"
    elif state == "quota-granted":
        reason = "capacity-not-validated-for-window"
    elif state in ("capacity-validated", "capacity-consumed"):
        if validated_at_raw is None:
            recheck_required = True
            reason = "missing-capacity-validation-timestamp"
        else:
            val_dt = _parse_iso_utc(str(validated_at_raw), "validatedAtUtc")
            age_hours = (cutover_dt - val_dt).total_seconds() / 3600.0
            if age_hours > float(recheck_lead_hours):
                recheck_required = True
                reason = "capacity-validation-stale"
            else:
                cutover_ready = True
                reason = "capacity-validated-for-window"

    allow_commitment = (
        state in ("capacity-validated", "capacity-consumed")
        and not allocation_failed
        and not recheck_required
        and stable_util
    )
    return {
        "state": state,
        "cutoverReady": cutover_ready,
        "recheckRequired": recheck_required,
        "allowCommitmentProcurement": allow_commitment,
        "reason": reason,
    }


def compute_dual_run_finops(
    waves: list[dict[str, Any]],
    *,
    target_var_usd_per_user_mo: float,
    source_var_usd_per_user_mo: float,
    migration_cost_per_wave_usd: float,
    fixed_obligations: list[dict[str, Any]],
    stall_weeks: int = 0,
    stall_after_wave_index: int = 0,
) -> dict[str, Any]:
    """Gap 3: Compare step-function dual-run cost against linear per-user retirement under wave stalls."""
    if not waves:
        raise ValueError("waves must not be empty")
    if stall_weeks < 0:
        raise ValueError("stall_weeks must be >= 0")

    def _simulate(extra_stall_weeks: int) -> dict[str, Any]:
        adjusted: list[dict[str, Any]] = []
        total_users = 0
        for idx, w in enumerate(waves):
            pw = int(w["plannedWeek"])
            if idx >= stall_after_wave_index:
                pw += extra_stall_weeks
            watch = max(0, int(w.get("watchWindowWeeks", 2)))
            users = max(0, int(w["userCount"]))
            total_users += users
            adjusted.append(
                {
                    "id": str(w["id"]),
                    "userCount": users,
                    "plannedWeek": pw,
                    "watchWindowWeeks": watch,
                    "retiredWeek": pw + watch,
                }
            )

        horizon_weeks = max(w["retiredWeek"] for w in adjusted)
        for ob in fixed_obligations:
            if ob.get("contractEndWeek") is not None:
                horizon_weeks = max(horizon_weeks, int(ob["contractEndWeek"]))
        horizon_weeks = max(1, horizon_weeks)

        target_var_wk = target_var_usd_per_user_mo / WEEKS_PER_MONTH
        source_var_wk = source_var_usd_per_user_mo / WEEKS_PER_MONTH
        by_id = {w["id"]: w for w in adjusted}

        total_fixed_mo_all = sum(float(ob["monthlyUsd"]) for ob in fixed_obligations)
        total_fixed_wk_all = total_fixed_mo_all / WEEKS_PER_MONTH

        step_total = float(len(adjusted)) * float(migration_cost_per_wave_usd)
        linear_total = float(len(adjusted)) * float(migration_cost_per_wave_usd)
        fixed_step_total = 0.0
        fixed_linear_total = 0.0

        for wk in range(1, horizon_weeks + 1):
            migrated_users = sum(w["userCount"] for w in adjusted if w["plannedWeek"] <= wk)
            retired_users = sum(w["userCount"] for w in adjusted if w["retiredWeek"] <= wk)
            remaining_users = max(0, total_users - retired_users)
            rem_frac = (remaining_users / total_users) if total_users > 0 else 0.0

            var_target = migrated_users * target_var_wk
            var_source = remaining_users * source_var_wk

            wk_fixed_step = 0.0
            for ob in fixed_obligations:
                deps = [str(d) for d in ob.get("dependentWaveIds", [])]
                contract_end = ob.get("contractEndWeek")
                all_deps_retired = bool(deps) and all(
                    by_id[d]["retiredWeek"] <= wk for d in deps if d in by_id
                )
                active_by_deps = not all_deps_retired
                active_by_contract = contract_end is not None and wk <= int(contract_end)
                if active_by_deps or active_by_contract:
                    wk_fixed_step += float(ob["monthlyUsd"]) / WEEKS_PER_MONTH

            wk_fixed_linear = total_fixed_wk_all * rem_frac
            fixed_step_total += wk_fixed_step
            fixed_linear_total += wk_fixed_linear
            step_total += var_target + var_source + wk_fixed_step
            linear_total += var_target + var_source + wk_fixed_linear

        return {
            "horizonWeeks": horizon_weeks,
            "totalUsers": total_users,
            "stepTotalUsd": round(step_total, 2),
            "linearTotalUsd": round(linear_total, 2),
            "fixedStepUsd": round(fixed_step_total, 2),
            "fixedLinearUsd": round(fixed_linear_total, 2),
        }

    base = _simulate(0)
    stalled = _simulate(stall_weeks)
    cost_of_delay = round(stalled["stepTotalUsd"] - base["stepTotalUsd"], 2)
    linear_gap = round(stalled["stepTotalUsd"] - stalled["linearTotalUsd"], 2)
    return {
        "stallWeeks": stall_weeks,
        "base": base,
        "stalled": stalled,
        "stallCostOfDelayUsd": cost_of_delay,
        "linearUnderstatementUsd": linear_gap,
    }


def validate_wave_waivers(
    constraints: dict[str, str],
    waivers: list[dict[str, Any]] | None,
    *,
    as_of_date: str,
    strict_waivers: bool = False,
) -> dict[str, Any]:
    """Gap 4: Validate expiring auditable waivers and flag deprecated silent 'off' factor bypasses."""
    today = _parse_iso_date(as_of_date, "as_of_date")
    waiver_list = list(waivers or [])
    valid_by_gate: dict[str, dict[str, Any]] = {}
    errors: list[str] = []
    warnings: list[str] = []

    for w in waiver_list:
        gate_id = str(w.get("gateId", "")).strip()
        owner_role = str(w.get("ownerRole", "")).strip()
        reason_code = str(w.get("reasonCode", "")).strip()
        expires_raw = str(w.get("expiresOn", "")).strip()
        ev_hash = str(w.get("evidenceHash", "")).strip()
        if not gate_id or not owner_role:
            errors.append("Waiver missing required gateId or ownerRole")
            continue
        if reason_code not in WAIVER_REASON_CODES:
            errors.append(f"Waiver for {gate_id!r} has invalid reasonCode {reason_code!r}")
            continue
        if not EVIDENCE_HASH_RE.match(ev_hash):
            errors.append(f"Waiver for {gate_id!r} has invalid evidenceHash format")
            continue
        try:
            exp_date = _parse_iso_date(expires_raw, f"waiver.{gate_id}.expiresOn")
        except ValueError as exc:
            errors.append(str(exc))
            continue
        if exp_date < today:
            errors.append(f"Waiver for {gate_id!r} expired on {exp_date.isoformat()}")
            continue
        valid_by_gate[gate_id] = dict(w)

    bypassed_without_waiver: list[str] = []
    for factor_name, mode in sorted(constraints.items()):
        if mode == "off":
            if factor_name in valid_by_gate:
                warnings.append(
                    f"Gate '{factor_name}' bypassed under active waiver until {valid_by_gate[factor_name]['expiresOn']}"
                )
            else:
                bypassed_without_waiver.append(factor_name)
                msg = f"Deprecated: factor '{factor_name}=off' bypasses gate without an expiring waiver (ADR 0063)"
                if strict_waivers:
                    errors.append(msg)
                else:
                    warnings.append(msg)

    return {
        "valid": len(errors) == 0,
        "validWaiverCount": len(valid_by_gate),
        "bypassedWithoutWaiver": bypassed_without_waiver,
        "errors": errors,
        "warnings": warnings,
    }


def evaluate_ponr_rollback(
    profile_path: str,
    *,
    target_write_count: int,
    rollback_attestation: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Gap 5: Enforce first-target-write Point of No Return (PONR) for stateful profile cohorts."""
    att = rollback_attestation or {}
    is_stateful = profile_path in STATEFUL_PROFILE_PATHS
    writes = max(0, int(target_write_count))
    ponr_reached = is_stateful and writes > 0

    if not ponr_reached:
        return {
            "profilePath": profile_path,
            "statefulProfile": is_stateful,
            "ponrReached": False,
            "rollbackAllowed": True,
            "requiresReconciliation": False,
            "reason": "pre-ponr-no-target-writes",
        }

    write_fenced = bool(att.get("writeFenced", False))
    rec_mode = str(att.get("reconciliationMode", "none"))
    approver = str(att.get("dataLossApprovedByRole", "")).strip()

    if not write_fenced:
        return {
            "profilePath": profile_path,
            "statefulProfile": True,
            "ponrReached": True,
            "rollbackAllowed": False,
            "requiresReconciliation": True,
            "reason": "post-ponr-target-writes-not-fenced",
        }
    if rec_mode == "reverse-sync":
        return {
            "profilePath": profile_path,
            "statefulProfile": True,
            "ponrReached": True,
            "rollbackAllowed": True,
            "requiresReconciliation": True,
            "reason": "post-ponr-fenced-reverse-sync-approved",
        }
    if rec_mode == "accept-data-loss" and approver:
        return {
            "profilePath": profile_path,
            "statefulProfile": True,
            "ponrReached": True,
            "rollbackAllowed": True,
            "requiresReconciliation": True,
            "reason": "post-ponr-fenced-data-loss-approved",
        }
    return {
        "profilePath": profile_path,
        "statefulProfile": True,
        "ponrReached": True,
        "rollbackAllowed": False,
        "requiresReconciliation": True,
        "reason": "post-ponr-missing-reconciliation-or-data-loss-approval",
    }


def evaluate_wave_completion(
    planned_users: int,
    *,
    cohort_counts: dict[str, int],
    zombie_dual_access_users: int,
    watch_window_clear: bool,
) -> dict[str, Any]:
    """Gap 6: Evaluate partial-wave completion, straggler carry-over, and zombie dual-access decommission gate."""
    unknown_states = sorted(set(cohort_counts.keys()) - set(COHORT_STATES))
    if unknown_states:
        raise ValueError(f"Unsupported cohort states: {unknown_states}")

    planned = max(1, int(planned_users))
    accepted = max(0, int(cohort_counts.get("accepted", 0)))
    deferred = max(0, int(cohort_counts.get("deferred", 0)))
    partial = max(0, int(cohort_counts.get("partial", 0)))
    rolled_back = max(0, int(cohort_counts.get("rolled-back", 0)))
    unresolved = max(0, int(cohort_counts.get("unresolved", 0)))
    not_scheduled = max(0, int(cohort_counts.get("not-scheduled", 0)))
    zombies = max(0, int(zombie_dual_access_users))

    completion_rate = round(accepted / planned, 4)
    carry_over = deferred + partial + rolled_back + unresolved + not_scheduled
    decomm_blockers: list[str] = []
    if zombies > 0:
        decomm_blockers.append(f"zombie-dual-access-users:{zombies}")
    if not watch_window_clear:
        decomm_blockers.append("inactivity-watch-window-not-clear")
    if unresolved > 0:
        decomm_blockers.append(f"unresolved-cohort-users:{unresolved}")

    return {
        "plannedUsers": planned,
        "acceptedUsers": accepted,
        "completionRate": completion_rate,
        "carryOverUsers": carry_over,
        "zombieDualAccessUsers": zombies,
        "decommissionAllowed": len(decomm_blockers) == 0,
        "decommissionBlockers": decomm_blockers,
    }


def classify_verify_hold_cause(
    pool_result: dict[str, Any],
    *,
    condition_deltas: dict[str, Any] | None = None,
    identity_parity: dict[str, bool] | None = None,
    bau_signoff: dict[str, bool] | None = None,
) -> dict[str, Any]:
    """Gap 7: Separate sizing prediction error from external drift, check identity parity, and gate BAU handoff."""
    deltas = condition_deltas or {}
    id_p = identity_parity or {}
    bau = bau_signoff or {}

    c30_infra_pass = str(pool_result.get("verdict", "hold-regression")) == "pass"
    drift_causes: list[str] = []
    if abs(float(deltas.get("workloadDeltaPct", 0.0))) > 10.0:
        drift_causes.append("workload-drift")
    if bool(deltas.get("imageChanged", False)):
        drift_causes.append("image-change-drift")
    if abs(float(deltas.get("networkRttDeltaMs", 0.0))) > 20.0:
        drift_causes.append("network-condition-drift")

    identity_gaps: list[str] = []
    for key in ("kerberosReady", "aclSidParity", "conditionalAccessParity", "gpoToIntuneParity"):
        if key in id_p and not bool(id_p[key]):
            identity_gaps.append(key)
    identity_parity_pass = len(identity_gaps) == 0

    if not identity_parity_pass:
        hold_classification = "identity-policy-parity-gap"
    elif c30_infra_pass:
        hold_classification = "none"
    elif drift_causes:
        hold_classification = "external-condition-drift"
    else:
        hold_classification = "sizing-prediction-error"

    service_owner_accepted = bool(bau.get("serviceOwnerAccepted", False))
    help_desk_ready = bool(bau.get("helpDeskReady", False))
    bau_handoff_ready = (
        c30_infra_pass
        and identity_parity_pass
        and service_owner_accepted
        and help_desk_ready
    )

    return {
        "c30InfraPass": c30_infra_pass,
        "identityParityPass": identity_parity_pass,
        "identityGaps": identity_gaps,
        "driftCauses": drift_causes,
        "holdClassification": hold_classification,
        "bauHandoffReady": bau_handoff_ready,
    }


def _short_salted_hash(salt: str, value: str) -> str:
    return hashlib.sha256(f"{salt}:{value}".encode("utf-8")).hexdigest()[:12]


def enforce_cohort_k_anonymity(
    records: list[dict[str, Any]],
    *,
    qi_hierarchy: tuple[str, ...],
    wildcard_values: dict[str, str],
    min_k: int = 3,
) -> dict[str, Any]:
    """Deterministically generalize and fail-closed suppress records to satisfy cohort k-anonymity."""
    if min_k < 2:
        raise ValueError(f"min_k must be >= 2, got {min_k}")

    working = [dict(r) for r in records]
    generalized_indices: set[int] = set()

    def _key(rec: dict[str, Any]) -> tuple[str, ...]:
        return tuple(str(rec.get(field, "")) for field in qi_hierarchy)

    for field in qi_hierarchy:
        counts = collections.Counter(_key(r) for r in working)
        wildcard = str(wildcard_values[field])
        for idx, rec in enumerate(working):
            if counts[_key(rec)] < min_k and str(rec.get(field, "")) != wildcard:
                rec[field] = wildcard
                generalized_indices.add(idx)

    final_counts = collections.Counter(_key(r) for r in working)
    exported = [r for r in working if final_counts[_key(r)] >= min_k]
    suppressed_for_k = len(working) - len(exported)

    exported.sort(key=_key)
    post_counts = collections.Counter(_key(r) for r in exported)
    min_eq = min(post_counts.values()) if post_counts else 0
    unique_count = sum(1 for cnt in post_counts.values() if cnt == 1)

    return {
        "records": exported,
        "exportedCount": len(exported),
        "generalizedCount": len(generalized_indices),
        "suppressedForKCount": suppressed_for_k,
        "minEquivalenceClassSize": min_eq,
        "uniqueCount": unique_count,
    }


def harden_shared_c29_export(
    wave_plan: dict[str, Any],
    *,
    region_map: dict[str, str] | None = None,
    min_users_per_cohort: int = 10,
    min_cohort_k: int = 3,
    export_salt: str | None = None,
) -> dict[str, Any]:
    """Produce a hardened, unlinkable shared C29 export (`avd-wave-plan-shared-export/v1`).

    Rotates estate/engagement pseudonyms with a per-export salt, strips high-entropy
    quasi-identifiers (`groupIds`, `sourcePoolId`, `targetPoolId`, `stampId`, `warnings`,
    exact `userCount`, exact `estimatedDeltaSyncHours`, and per-cohort app lists), drops
    small waves below ``min_users_per_cohort``, and enforces cohort k-anonymity via
    hierarchical generalization plus fail-closed suppression.
    """
    if min_users_per_cohort < 10:
        raise ValueError(f"min_users_per_cohort must be >= 10, got {min_users_per_cohort}")
    if min_cohort_k < 2:
        raise ValueError(f"min_cohort_k must be >= 2, got {min_cohort_k}")

    salt = export_salt if export_salt is not None else secrets.token_hex(16)
    stamp_regions = region_map or {}
    waves = list(wave_plan.get("waves", []))

    suppressed_under_min_users = 0
    candidates: list[dict[str, Any]] = []
    for wave in waves:
        user_count = int(wave.get("userCount", 0))
        if user_count < min_users_per_cohort:
            suppressed_under_min_users += 1
            continue
        raw_region = str(stamp_regions.get(str(wave.get("stampId", "")), "")).strip().lower()
        macro_geo = MACRO_REGION_MAP.get(raw_region, "global")
        ring = str(wave.get("ring", "bulk"))
        size_band = "10-99" if user_count < 100 else "100+"
        profile_family = PROFILE_PATH_FAMILIES.get(str(wave.get("profilePath", "")), "other")
        candidates.append(
            {
                "macroGeo": macro_geo,
                "ring": ring,
                "sizeBand": size_band,
                "profileFamily": profile_family,
            }
        )

    qi_hierarchy = ("profileFamily", "sizeBand", "macroGeo", "ring")
    wildcards = {
        "profileFamily": "any",
        "sizeBand": "10+",
        "macroGeo": "global",
        "ring": "any",
    }
    anon = enforce_cohort_k_anonymity(
        candidates,
        qi_hierarchy=qi_hierarchy,
        wildcard_values=wildcards,
        min_k=min_cohort_k,
    )

    result: dict[str, Any] = {
        "schema": "avd-wave-plan-shared-export/v1",
        "exportEstateHash": f"exp-est-{_short_salted_hash(salt, str(wave_plan.get('estate', '')))}",
        "exportEngagementHash": f"exp-eng-{_short_salted_hash(salt, str(wave_plan.get('engagement', '')))}",
        "constraints": dict(wave_plan.get("constraints", {})),
        "waiverCount": len(list(wave_plan.get("waivers", []))),
        "records": anon["records"],
        "privacyReport": {
            "minUsersPerCohort": min_users_per_cohort,
            "minCohortKTarget": min_cohort_k,
            "inputWaves": len(waves),
            "suppressedUnderMinUsers": suppressed_under_min_users,
            "suppressedForKAnonymity": anon["suppressedForKCount"],
            "generalizedRecords": anon["generalizedCount"],
            "exportedRecords": anon["exportedCount"],
            "minEquivalenceClassSize": anon["minEquivalenceClassSize"],
            "uniqueRecords": anon["uniqueCount"],
        },
    }
    assert_clean_payload(result, context="avd-wave-plan-shared-export/v1")
    return result
