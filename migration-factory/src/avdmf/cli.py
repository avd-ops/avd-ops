# Personal project, not for production, as is, not affiliated with the author's employer or Microsoft.
"""Command-line interface for avd-migration-factory (avdmf)."""

from __future__ import annotations

import argparse
import json
import pathlib
import sys

from avdmf.binder.bind import bind_target_state
from avdmf.binder.runbook import DEFAULT_LINECHECK_URL, generate_wave_runbook_packages
from avdmf.core.analyze import analyze_estate
from avdmf.core.contracts import check_pinned_dependencies
from avdmf.core.delivery import harden_shared_c29_export
from avdmf.core.design import design_target_state
from avdmf.core.gate import run_decision_gate
from avdmf.core.join import join_estate_model
from avdmf.core.synthetic import (
    ALL_ARCHETYPES,
    TELEMETRY_TIERS,
    generate_synthetic_estate,
)
from avdmf.core.t5_simulator import run_t5_validation_suite
from avdmf.core.verify import verify_migration_parity
from avdmf.core.waves import FACTOR_MODES, solve_migration_waves


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="avdmf",
        description="avd-migration-factory: current-state to target-state AVD migration engine (research only).",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("check-pins", help="Verify pinned contract files against dependencies.json")

    for syn_name in ("synthetic", "generate-synthetic"):
        p_syn = sub.add_parser(syn_name, help="Generate a deterministic synthetic estate")
        p_syn.add_argument("--output", "-o", "--engagement", "-e", dest="output", type=pathlib.Path, required=True, help="Output engagement directory")
        p_syn.add_argument("--archetype", "--size", dest="archetype", choices=(*ALL_ARCHETYPES, "small-rds"), default="small-avd")
        p_syn.add_argument("--tier", "--telemetry-tier", dest="tier", choices=(*TELEMETRY_TIERS, "tier-1-none"), default="tier-3-external")
        p_syn.add_argument("--seed", type=int, default=42)
        p_syn.add_argument("--vault", type=pathlib.Path, default=None, help="Optional vault directory (populated during bind)")

    p_join = sub.add_parser("join", help="Join pseudonymous estate inputs into the estate model")
    p_join.add_argument("--engagement", "-e", type=pathlib.Path, required=True, help="Engagement directory")
    p_join.add_argument("--evaluation-date", dest="evaluation_date", default=None, help="ISO-8601 evaluation date (YYYY-MM-DD or UTC timestamp) for waiver expiry checks (defaults to current UTC)")

    p_gate = sub.add_parser("gate", help="Run the decision-readiness gate over the joined estate model")
    p_gate.add_argument("--engagement", "-e", type=pathlib.Path, required=True, help="Engagement directory")

    p_analyze = sub.add_parser(
        "analyze",
        help="Match personas/overlays (use-cases.yaml), rationalize apps, run AD-to-Entra gate, and classify pools",
    )
    p_analyze.add_argument("--engagement", "-e", type=pathlib.Path, required=True, help="Engagement directory")
    p_analyze.add_argument("--catalog", type=pathlib.Path, default=None, help="Optional extra app catalog JSON path")
    p_analyze.add_argument("--evaluation-date", dest="evaluation_date", default=None, help="ISO-8601 evaluation date (YYYY-MM-DD or UTC timestamp) for waiver expiry checks (defaults to current UTC)")

    p_design = sub.add_parser(
        "design",
        help="Shard pools into Azure Files shares and subscription stamps, compute sizing/cost, and emit C14 manifests",
    )
    p_design.add_argument("--engagement", "-e", type=pathlib.Path, required=True, help="Engagement directory")
    p_design.add_argument("--evaluation-date", dest="evaluation_date", default=None, help="ISO-8601 evaluation date (YYYY-MM-DD or UTC timestamp) for waiver expiry checks (defaults to current UTC)")

    p_waves = sub.add_parser(
        "waves",
        help="Run the configurable 4-factor Wave Solver and select profile migration paths (wave-plan.json)",
    )
    p_waves.add_argument("--engagement", "-e", type=pathlib.Path, required=True, help="Engagement directory")
    p_waves.add_argument("--affinity", choices=FACTOR_MODES, default=None, help="Affinity constraint mode")
    p_waves.add_argument("--bandwidth", choices=FACTOR_MODES, default=None, help="Bandwidth constraint mode")
    p_waves.add_argument("--capacity", choices=FACTOR_MODES, default=None, help="Capacity constraint mode")
    p_waves.add_argument("--stamp-ready", dest="stamp_ready", choices=FACTOR_MODES, default=None, help="Stamp readiness mode")
    p_waves.add_argument("--evaluation-date", dest="evaluation_date", default=None, help="ISO-8601 evaluation date (YYYY-MM-DD or UTC timestamp) for waiver expiry checks (defaults to current UTC)")

    p_approve = sub.add_parser(
        "approve",
        help="Record human sign-off on the exact SHA-256 of manifest.json (manifest.approval.json)",
    )
    p_approve.add_argument("--engagement", "-e", type=pathlib.Path, required=True, help="Engagement directory")
    p_approve.add_argument("--reviewer", default="lead-architect", help="Pseudonymous reviewer role")
    p_approve.add_argument("--decision", choices=("approved", "rejected"), default="approved")
    p_approve.add_argument("--rationale", default="Approved via CLI", help="Approval rationale")
    p_approve.add_argument("--accept-low-confidence", action="store_true", help="Accept all low-confidence pool sizing decisions")

    p_bind = sub.add_parser(
        "bind",
        help="Bind approved C14 manifest and wave plan with local operator vault to emit .bicepparam, cutover bundles, and Wave Runbook Packages (Layer B)",
    )
    p_bind.add_argument("--engagement", "-e", type=pathlib.Path, required=True, help="Engagement directory")
    p_bind.add_argument("--vault", "-v", type=pathlib.Path, required=True, help="Local operator vault directory")
    p_bind.add_argument("--output", "-o", type=pathlib.Path, required=True, help="Output directory for bound bundles")

    p_runbooks = sub.add_parser(
        "runbooks",
        help="Render Layer B Wave Runbook Packages (MOP, CAB change package, comms, hypercare/BAU) from approved manifest and wave plan",
    )
    p_runbooks.add_argument("--engagement", "-e", type=pathlib.Path, required=True, help="Engagement directory")
    p_runbooks.add_argument("--output", "-o", type=pathlib.Path, required=True, help="Output directory for runbook packages")
    p_runbooks.add_argument("--vault", "-v", type=pathlib.Path, default=None, help="Optional local operator vault directory")
    p_runbooks.add_argument(
        "--linecheck-url",
        dest="linecheck_url",
        default=DEFAULT_LINECHECK_URL,
        help="Client network self-check URL embedded in templates",
    )

    p_verify = sub.add_parser(
        "verify",
        help="Compare before-and-after measured usage per persona, emit C4/C12, recalibrate stamps (>15%% drift), and gate Wave N+1",
    )
    p_verify.add_argument("--engagement", "-e", type=pathlib.Path, required=True, help="Engagement directory")
    p_verify.add_argument("--post-usage", "--after", dest="post_usage", type=pathlib.Path, default=None, help="Path to post-cutover measured-usage.json")
    p_verify.add_argument("--wave", type=int, default=0, help="Wave number being verified (default: 0)")
    p_verify.add_argument("--evaluation-date", dest="evaluation_date", default=None, help="ISO-8601 evaluation date (YYYY-MM-DD or UTC timestamp) for waiver expiry checks (defaults to current UTC)")

    p_t5 = sub.add_parser(
        "t5-eval",
        help="Run offline T5 validation harness (H5.2 gate simulator, H5.3 dual-run FinOps sweep, H5.4 privacy red-team)",
    )
    p_t5.add_argument("--out", type=pathlib.Path, default=None, help="Optional JSON output path")

    p_export_waves = sub.add_parser(
        "export-shared-waves",
        help="Export a hardened, salt-rotated, k-anonymous shared C29 wave summary (avd-wave-plan-shared-export/v1)",
    )
    p_export_waves.add_argument("--engagement", "-e", type=pathlib.Path, required=True, help="Engagement directory")
    p_export_waves.add_argument("--out", "-o", type=pathlib.Path, default=None, help="Optional JSON output path")
    p_export_waves.add_argument("--min-cohort-k", dest="min_cohort_k", type=int, default=3, help="Minimum cohort k-anonymity (default: 3)")
    p_export_waves.add_argument("--min-users", dest="min_users", type=int, default=10, help="Minimum users per cohort before suppression (default: 10)")

    args = parser.parse_args(argv)

    if args.command == "check-pins":
        failures = check_pinned_dependencies()
        if failures:
            for f in failures:
                print(f"FAIL: {f}", file=sys.stderr)
            return 1
        print("RESULT PASS all pinned dependencies match SHA-256 hashes")
        return 0

    if args.command in ("synthetic", "generate-synthetic"):
        norm_arch = "small-avd" if args.archetype == "small-rds" else args.archetype
        norm_tier = "tier-1-config" if args.tier == "tier-1-none" else args.tier
        files = generate_synthetic_estate(
            args.output,
            archetype=norm_arch,
            telemetry_tier=norm_tier,
            seed=args.seed,
        )
        if args.vault is not None:
            args.vault.mkdir(parents=True, exist_ok=True)
        print(
            f"RESULT PASS generated synthetic estate ({norm_arch}, {norm_tier}): "
            + ", ".join(sorted(files.keys()))
        )
        return 0

    if args.command == "join":
        model = join_estate_model(args.engagement, evaluation_date=args.evaluation_date)
        print(
            f"RESULT PASS joined estate {model['estate']} "
            f"({len(model['sourcePools'])} source pools, {len(model['measuredGroups'])} measured groups, {model['telemetryTier']})"
        )
        return 0

    if args.command == "gate":
        report = run_decision_gate(args.engagement)
        state = {
            "stage": "gate",
            "estate": report["estate"],
            "telemetryTier": report["telemetryTier"],
            "overallStatus": report["overallStatus"],
        }
        print(f"RESULT PASS gate {report['estate']}: {report['overallStatus']}")
        print(f"<<<AVDMF-STATE {json.dumps(state, sort_keys=True)} AVDMF-STATE>>>")
        return 0

    if args.command == "analyze":
        report = analyze_estate(
            args.engagement,
            extra_catalog_path=args.catalog,
            evaluation_date=args.evaluation_date,
        )
        in_place = sum(1 for p in report["pools"] if p["migrationStrategy"] == "in-place-upgrade")
        side_by_side = sum(1 for p in report["pools"] if p["migrationStrategy"] == "side-by-side-migrate")
        state = {
            "stage": "analyze",
            "estate": report["estate"],
            "pools": len(report["pools"]),
            "inPlace": in_place,
            "sideBySide": side_by_side,
        }
        print(
            f"RESULT PASS analyze {report['estate']}: {len(report['pools'])} pools "
            f"({in_place} in-place, {side_by_side} side-by-side)"
        )
        print(f"<<<AVDMF-STATE {json.dumps(state, sort_keys=True)} AVDMF-STATE>>>")
        return 0

    if args.command == "design":
        result = design_target_state(args.engagement, evaluation_date=args.evaluation_date)
        manifest = result["manifest"]
        total_pools = sum(len(s["hostPools"]) for s in manifest["stamps"])
        total_shares = sum(len(s["profileShares"]) for s in manifest["stamps"])
        state = {
            "stage": "design",
            "estate": manifest["estate"],
            "stamps": len(manifest["stamps"]),
            "targetPools": total_pools,
            "profileShares": total_shares,
            "monthlyTotalUsd": manifest["cost"]["monthlyTotal"],
        }
        print(
            f"RESULT PASS design {manifest['estate']}: {len(manifest['stamps'])} stamps, "
            f"{total_pools} target pools, {total_shares} profile shares, ${manifest['cost']['monthlyTotal']:.2f}/mo"
        )
        print(f"<<<AVDMF-STATE {json.dumps(state, sort_keys=True)} AVDMF-STATE>>>")
        return 0

    if args.command == "waves":
        plan = solve_migration_waves(
            args.engagement,
            affinity=args.affinity,
            bandwidth=args.bandwidth,
            capacity=args.capacity,
            stamp_ready=args.stamp_ready,
            evaluation_date=args.evaluation_date,
        )
        total_warnings = sum(len(w["warnings"]) for w in plan["waves"])
        state = {
            "stage": "waves",
            "estate": plan["estate"],
            "waves": len(plan["waves"]),
            "constraints": plan["constraints"],
            "warnings": total_warnings,
        }
        print(
            f"RESULT PASS waves {plan['estate']}: {len(plan['waves'])} waves scheduled ({total_warnings} warning(s))"
        )
        print(f"<<<AVDMF-STATE {json.dumps(state, sort_keys=True)} AVDMF-STATE>>>")
        return 0

    if args.command == "approve":
        if args.decision != "approved":
            print(f"FAIL: manifest rejected by {args.reviewer}", file=sys.stderr)
            return 1
        manifest_path = args.engagement / "manifest.json"
        approval_path = args.engagement / "manifest.approval.json"
        if not manifest_path.exists() or not approval_path.exists():
            print(f"FAIL: missing manifest.json or manifest.approval.json in {args.engagement}", file=sys.stderr)
            return 1
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        approval = json.loads(approval_path.read_text(encoding="utf-8"))
        if args.accept_low_confidence:
            ptrs = set(approval.get("acceptLowConfidence", []))
            for s_idx, st in enumerate(manifest.get("stamps", [])):
                for p_idx, hp in enumerate(st.get("hostPools", [])):
                    if hp.get("confidence") == "low":
                        ptrs.add(f"/stamps/{s_idx}/hostPools/{p_idx}")
            approval["acceptLowConfidence"] = sorted(ptrs)
            approval_path.write_text(json.dumps(approval, indent=2) + "\n", encoding="utf-8")
        state = {
            "stage": "approve",
            "estate": manifest["estate"],
            "decision": args.decision,
            "manifestSha256": approval["manifestSha256"],
        }
        print(f"RESULT PASS approve {manifest['estate']}: {approval['manifestSha256']}")
        print(f"<<<AVDMF-STATE {json.dumps(state, sort_keys=True)} AVDMF-STATE>>>")
        return 0

    if args.command == "bind":
        summary = bind_target_state(args.engagement, args.vault, args.output)
        state = {
            "stage": "bind",
            "estate": summary["estate"],
            "stamps": len(summary["stamps"]),
            "waves": len(summary.get("waves", [])),
            "runbookPackages": len(summary.get("runbookPackages", [])),
            "manifestSha256": summary["manifestSha256"],
        }
        print(
            f"RESULT PASS bind {summary['estate']}: rendered {len(summary['stamps'])} stamp .bicepparam files, "
            f"{len(summary.get('waves', []))} wave bundles, and {len(summary.get('runbookPackages', []))} runbook packages"
        )
        print(f"<<<AVDMF-STATE {json.dumps(state, sort_keys=True)} AVDMF-STATE>>>")
        return 0

    if args.command == "runbooks":
        summary = generate_wave_runbook_packages(
            args.engagement,
            args.output,
            vault_dir=args.vault,
            linecheck_url=args.linecheck_url,
        )
        pkg_count = len(summary.get("runbookPackages", []))
        state = {
            "stage": "runbooks",
            "estate": summary["estate"],
            "runbookPackages": pkg_count,
            "manifestSha256": summary["manifestSha256"],
        }
        print(f"RESULT PASS runbooks {summary['estate']}: rendered {pkg_count} wave runbook packages")
        print(f"<<<AVDMF-STATE {json.dumps(state, sort_keys=True)} AVDMF-STATE>>>")
        return 0

    if args.command == "verify":
        result = verify_migration_parity(
            args.engagement,
            post_usage_path=args.post_usage,
            wave_number=args.wave,
            evaluation_date=args.evaluation_date,
        )
        rep = result["verifyReport"]
        state = {
            "stage": "verify",
            "estate": rep["estate"],
            "wave": rep["wave"],
            "overallVerdict": rep["overallVerdict"],
            "gateWaveNext": rep["gateWaveNext"],
            "recalibrations": len(rep["recalibrations"]),
        }
        print(
            f"RESULT PASS verify {rep['estate']} (wave-{rep['wave']:02d}): "
            f"verdict={rep['overallVerdict']}, next={rep['gateWaveNext']}"
        )
        print(f"<<<AVDMF-STATE {json.dumps(state, sort_keys=True)} AVDMF-STATE>>>")
        return 0

    if args.command == "t5-eval":
        report = run_t5_validation_suite()
        rendered = json.dumps(report, indent=2) + "\n"
        if args.out is not None:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(rendered, encoding="utf-8", newline="\n")
            print(f"RESULT PASS t5-eval wrote {args.out}")
        else:
            print(rendered, end="")
        return 0

    if args.command == "export-shared-waves":
        wp_path = args.engagement / "wave-plan.json"
        if not wp_path.exists():
            print(f"FAIL: missing wave-plan.json at {wp_path}", file=sys.stderr)
            return 1
        wave_plan = json.loads(wp_path.read_text(encoding="utf-8"))
        region_map: dict[str, str] = {}
        manifest_path = args.engagement / "manifest.json"
        if manifest_path.exists():
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            for st in manifest.get("stamps", []):
                if st.get("id") and st.get("region"):
                    region_map[str(st["id"])] = str(st["region"])
        exported = harden_shared_c29_export(
            wave_plan,
            region_map=region_map,
            min_users_per_cohort=args.min_users,
            min_cohort_k=args.min_cohort_k,
        )
        rendered = json.dumps(exported, indent=2) + "\n"
        if args.out is not None:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(rendered, encoding="utf-8", newline="\n")
        else:
            print(rendered, end="")
        pr = exported["privacyReport"]
        state = {
            "stage": "export-shared-waves",
            "schema": exported["schema"],
            "exportedRecords": pr["exportedRecords"],
            "suppressedForKAnonymity": pr["suppressedForKAnonymity"],
            "minEquivalenceClassSize": pr["minEquivalenceClassSize"],
            "uniqueRecords": pr["uniqueRecords"],
        }
        print(
            f"RESULT PASS export-shared-waves: exported={pr['exportedRecords']}, "
            f"generalized={pr['generalizedRecords']}, suppressedForK={pr['suppressedForKAnonymity']}, "
            f"minK={pr['minEquivalenceClassSize']}"
        )
        print(f"<<<AVDMF-STATE {json.dumps(state, sort_keys=True)} AVDMF-STATE>>>")
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
