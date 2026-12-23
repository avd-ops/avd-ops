# Personal project, not for production, as is, not affiliated with the author's employer, Liquidware or Microsoft.
"""Stage 2 (GATE): evaluates decision readiness across the 10 C14 target-state decisions."""

from __future__ import annotations

import json
import pathlib
from typing import Any

from avdmf.core.contracts import load_fact_register, validate_contract


def run_decision_gate(
    engagement_dir: pathlib.Path,
    *,
    repo_root: pathlib.Path | None = None,
) -> dict[str, Any]:
    """Evaluate the joined estate model in ``engagement_dir`` against C15 decision-readiness rules."""
    model_path = engagement_dir / "estate-model.json"
    if not model_path.exists():
        raise FileNotFoundError(f"Missing estate-model.json at {model_path}; run JOIN first.")

    model = json.loads(model_path.read_text(encoding="utf-8"))
    register = load_fact_register(repo_root=repo_root)

    telemetry_tier = model["telemetryTier"]
    has_azure = bool(model.get("c11") or model.get("sourcePools"))
    has_intake = bool(model.get("intake"))
    measured_gate = model.get("measuredGate")
    measurement_gate_passed = bool(
        telemetry_tier in ("tier-2-insights", "tier-3-external")
        and measured_gate
        and measured_gate.get("passed")
        and model.get("measuredGroups")
    )

    present_tiers: set[str] = set()
    if has_azure:
        present_tiers.add("azure")
    if has_intake:
        present_tiers.add("intake")
    if measurement_gate_passed:
        present_tiers.add("forensic")

    # Map built facts by decision ID from the pinned fact register
    facts_by_decision: dict[str, list[dict[str, Any]]] = {}
    for fact in register.get("facts", []):
        for dec_id in fact.get("evidences", []):
            facts_by_decision.setdefault(dec_id, []).append(fact)

    decision_rows: list[dict[str, Any]] = []
    any_low_confidence = False
    any_blocked = False

    for dec in register.get("decisions", []):
        dec_id = dec["id"]
        decidable_from: list[str] = dec.get("decidableFrom", [])
        avail_tiers = sorted(t for t in decidable_from if t in present_tiers)
        missing_tiers = sorted(t for t in decidable_from if t not in present_tiers)

        evidence_facts: list[str] = []
        for f in facts_by_decision.get(dec_id, []):
            if f.get("tier") in avail_tiers:
                evidence_facts.append(f["id"])

        # Synthetic fallback citations when a tier is present
        if not evidence_facts:
            if "forensic" in avail_tiers:
                evidence_facts.append(f"c12.measured.{dec_id}")
            if "azure" in avail_tiers:
                evidence_facts.append(f"c11.pool.{dec_id}")
            if "intake" in avail_tiers:
                evidence_facts.append(f"intake.{dec_id}")

        if "forensic" in decidable_from and "forensic" in avail_tiers:
            status = "ready"
            if telemetry_tier == "tier-3-external":
                confidence = "high"
            elif dec_id == "identity":
                confidence = "medium"
            else:
                confidence = "high"
        elif avail_tiers:
            status = "ready" if "forensic" not in decidable_from else "needs-measurement-or-prior"
            confidence = "high" if "forensic" not in decidable_from else "medium"
            if status != "ready":
                any_low_confidence = True
        else:
            # Forensic-only decision (vmSize, maxSessions, hosts, profileQuotaGiB) in Tier 1 config-only mode:
            # Uses avd-assess baselines.yaml and use-cases.yaml priors at low confidence.
            if has_azure and has_intake:
                status = "needs-measurement-or-prior"
                confidence = "low"
                evidence_facts = ["c11.hostPools.type", "intake.hostSharing"]
                any_low_confidence = True
            else:
                status = "missing-evidence"
                confidence = "low"
                any_blocked = True

        decision_rows.append(
            {
                "id": dec_id,
                "label": dec["label"],
                "manifestPath": dec["manifestPath"],
                "status": status,
                "confidence": confidence,
                "availableTiers": avail_tiers,
                "evidenceFacts": sorted(set(evidence_facts))[:10],
                "missingTiers": missing_tiers,
            }
        )

    if any_blocked:
        overall_status = "blocked"
    elif any_low_confidence:
        overall_status = "ready-needs-low-confidence-approval"
    else:
        overall_status = "ready-high-confidence"

    report: dict[str, Any] = {
        "schema": "avd-gate-report/v1",
        "estate": model["estate"],
        "generatedUtc": "2026-10-27T12:00:00Z",
        "telemetryTier": telemetry_tier,
        "measurementGatePassed": measurement_gate_passed,
        "overallStatus": overall_status,
        "decisions": decision_rows,
    }
    validate_contract(report, "avd-gate-report/v1", repo_root=repo_root)

    out_path = engagement_dir / "gate-report.json"
    out_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report
