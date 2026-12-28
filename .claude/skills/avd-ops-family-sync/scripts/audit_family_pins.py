#!/usr/bin/env python3
"""Audit reusable workflow SHA pins, L0 contract pins, and Makefile/BOM drift across avd-ops repos.

Stdlib-only helper (Guardrail 6). Offline-first; reads local sibling checkouts under --workspace.
Personal project, not for production, as is; not affiliated with the author's employer or Microsoft.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

KB_DIR = Path(__file__).resolve().parents[4] / "scripts" / "kb"
if str(KB_DIR) not in sys.path:
    sys.path.insert(0, str(KB_DIR))

import pin_graph  # type: ignore[import-not-found]

REUSABLE_WF_RE = re.compile(
    r"uses:\s*['\"]?avd-ops/avd-ops/\.github/workflows/(reusable-[\w-]+\.yml)@([^\s'\"#]+)['\"]?"
)
TOOLS_REF_RE = re.compile(r"^\s*tools-ref:\s*['\"]?([^\s'\"#]+)['\"]?", re.MULTILINE)
SHA40_RE = re.compile(r"^[0-9a-f]{40}$")
MAKEFILE_MAP: dict[str, str] = {
    "LZ_REF": "avd-landing-zone",
    "CS_REF": "avd-current-state",
    "ASSESS_REF": "avd-assess",
}
MAKEFILE_REF_RE = re.compile(r"^(LZ_REF|CS_REF|ASSESS_REF)\s*\?=\s*(\S+)\s*$", re.MULTILINE)
L0_METADATA_ONLY_PREFIXES: tuple[str, ...] = (".github/",)
L0_METADATA_ONLY_FILES: set[str] = {
    "sbom.spdx.json",
    "CHANGELOG.md",
    "AGENTS.md",
    "CLAUDE.md",
    "README.md",
}


def has_substantive_upstream_changes(
    upstream_dir: Path,
    pinned_sha: str,
    head_sha: str,
) -> bool | None:
    """Return False if commits between pinned_sha and head_sha touch only CI/SBOM/docs metadata."""
    if not (upstream_dir / ".git").exists():
        return None
    proc = subprocess.run(
        ["git", "-C", str(upstream_dir), "diff", "--name-only", pinned_sha, head_sha],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        return None
    changed = [line.strip().replace("\\", "/") for line in proc.stdout.splitlines() if line.strip()]
    if not changed:
        return False
    for path in changed:
        if path in L0_METADATA_ONLY_FILES or path.startswith(L0_METADATA_ONLY_PREFIXES):
            continue
        return True
    return False
WORKFLOW_OWNED_PATHS: dict[str, list[str]] = {
    "reusable-hygiene.yml": [
        ".github/workflows/reusable-hygiene.yml",
        "scripts/ops/check_hygiene.py",
        "scripts/ops/Check-PsHelpParity.ps1",
        "lifecycle.json",
    ],
    "reusable-kb-capture.yml": [
        ".github/workflows/reusable-kb-capture.yml",
        "scripts/kb/capture_check.py",
    ],
    "reusable-release.yml": [
        ".github/workflows/reusable-release.yml",
    ],
    "reusable-security.yml": [
        ".github/workflows/reusable-security.yml",
        "scripts/ops/sbom.py",
    ],
}


def resolve_workflow_latest_shas(avd_ops_dir: Path, base_ref: str = "origin/main") -> dict[str, str]:
    """Resolve the most recent commit SHA touching each reusable workflow or its owned scripts."""
    latest: dict[str, str] = {}
    for wf_name, paths in WORKFLOW_OWNED_PATHS.items():
        proc = subprocess.run(
            ["git", "-C", str(avd_ops_dir), "log", "-n", "1", "--format=%H", base_ref, "--", *paths],
            capture_output=True,
            text=True,
            check=False,
        )
        sha = proc.stdout.strip().lower()
        if proc.returncode == 0 and SHA40_RE.match(sha):
            latest[wf_name] = sha
    return latest


def is_commit_ancestor(avd_ops_dir: Path, ancestor: str, descendant: str) -> bool:
    """Return True if `ancestor` is an ancestor of (or equal to) `descendant` in `avd_ops_dir`."""
    if not (SHA40_RE.match(ancestor.lower()) and SHA40_RE.match(descendant.lower())):
        return False
    proc = subprocess.run(
        ["git", "-C", str(avd_ops_dir), "merge-base", "--is-ancestor", ancestor, descendant],
        capture_output=True,
        text=True,
        check=False,
    )
    return proc.returncode == 0


def _resolve_target_sha(avd_ops_dir: Path, explicit: str | None) -> str | None:
    if explicit:
        return explicit.strip().lower()
    for ref in ("origin/main", "HEAD"):
        proc = subprocess.run(
            ["git", "-C", str(avd_ops_dir), "rev-parse", ref],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode == 0 and SHA40_RE.match(proc.stdout.strip().lower()):
            return proc.stdout.strip().lower()
    return None


def scan_reusable_workflows(
    repo_dir: Path,
    repo_name: str,
    target_sha: str | None,
    workflow_min_shas: dict[str, str] | None = None,
    ancestor_fn: Callable[[str, str], bool] | None = None,
) -> list[dict[str, Any]]:
    """Scan a repo's workflow files for external avd-ops reusable workflow refs and tools-ref drift.

    When `workflow_min_shas` and `ancestor_fn` are supplied, a 40-char pinned SHA is treated as
    `in-sync` if it equals `target_sha` OR contains the last commit touching that reusable workflow
    and its owned scripts (preventing false drift on unrelated docs/site commits).
    """
    wf_dir = repo_dir / ".github" / "workflows"
    if not wf_dir.is_dir():
        return []
    findings: list[dict[str, Any]] = []
    for wf_path in sorted(list(wf_dir.glob("*.yml")) + list(wf_dir.glob("*.yaml"))):
        text = wf_path.read_text(encoding="utf-8", errors="replace")
        tools_refs = [m.group(1) for m in TOOLS_REF_RE.finditer(text)]
        for m in REUSABLE_WF_RE.finditer(text):
            wf_name, ref = m.group(1), m.group(2)
            ref_low = ref.lower()
            min_sha = workflow_min_shas.get(wf_name) if workflow_min_shas else None
            if not SHA40_RE.match(ref_low):
                status = "unpinned"
            elif any(tr.lower() != ref_low for tr in tools_refs):
                status = "tools-ref-mismatch"
            elif (target_sha and ref_low == target_sha) or (
                min_sha and ancestor_fn and ancestor_fn(min_sha, ref_low)
            ):
                status = "in-sync"
            elif target_sha or min_sha:
                status = "behind"
            else:
                status = "in-sync"
            findings.append(
                {
                    "repo": repo_name,
                    "file": f".github/workflows/{wf_path.name}",
                    "workflow": wf_name,
                    "ref": ref,
                    "toolsRefs": tools_refs,
                    "targetSha": target_sha,
                    "minSha": min_sha,
                    "status": status,
                }
            )
    return findings


def compare_makefile_to_manifest(makefile_path: Path, manifest_path: Path) -> list[dict[str, Any]]:
    """Compare Makefile LZ_REF/CS_REF/ASSESS_REF values against platform-release.json tags."""
    if not makefile_path.is_file() or not manifest_path.is_file():
        return []
    mf_text = makefile_path.read_text(encoding="utf-8", errors="replace")
    mf_pins = {m.group(1): m.group(2) for m in MAKEFILE_REF_RE.finditer(mf_text)}
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    by_name = {r["name"]: r.get("tag") for r in manifest.get("repos", []) if isinstance(r, dict) and r.get("name")}
    rows: list[dict[str, Any]] = []
    for var, repo_name in MAKEFILE_MAP.items():
        if var not in mf_pins:
            continue
        mf_val = mf_pins[var]
        bom_val = by_name.get(repo_name)
        in_sync = bool(bom_val and mf_val == bom_val)
        rows.append(
            {
                "var": var,
                "repo": repo_name,
                "makefileRef": mf_val,
                "manifestTag": bom_val,
                "status": "in-sync" if in_sync else "drift",
            }
        )
    return rows


def render_markdown(payload: dict[str, Any]) -> str:
    target = payload["targetSha"][:12] if payload.get("targetSha") else "unknown"
    lines = [
        "## Family Pin & Reusable Workflow Audit",
        "",
        f"Target `avd-ops` SHA: `{target}` | Drift items: **{payload['driftCount']}**",
        "",
        "### Reusable Workflow Callers",
        "",
        "| Repo | File | Workflow | Pinned Ref | tools-ref | Status |",
        "|---|---|---|---|---|---|",
    ]
    for w in payload["workflows"]:
        ref_disp = f"`{w['ref'][:12]}`" if SHA40_RE.match(w["ref"].lower()) else f"`{w['ref']}`"
        tr_disp = ", ".join(f"`{t[:12]}`" if SHA40_RE.match(t.lower()) else f"`{t}`" for t in w["toolsRefs"]) or "-"
        lines.append(
            f"| `{w['repo']}` | `{w['file']}` | `{w['workflow']}` | {ref_disp} | {tr_disp} | {w['status']} |"
        )
    if not payload["workflows"]:
        lines.append("| _none found_ | - | - | - | - | - |")

    lines.extend(["", "### L0 Contract & Asset Pin Lag", "", "| Consumer | Upstream | Manifest | Pinned | Local HEAD | Release | Status |", "|---|---|---|---|---|---|---|"])
    for p in payload["pinLag"]:
        st = "in-sync" if p["inSync"] else "behind"
        rel = p["release"] or "-"
        lines.append(
            f"| `{p['consumer']}` | `{p['upstream']}` | `{p['manifest']}` | `{p['pinnedCommit']}` | `{p['upstreamHead']}` | `{rel}` | {st} |"
        )
    if not payload["pinLag"]:
        lines.append("| _none_ | - | - | - | - | - | - |")

    lines.extend(["", "### Makefile vs platform-release.json", "", "| Variable | Repo | Makefile | Manifest | Status |", "|---|---|---|---|---|"])
    for m in payload["makefileDrift"]:
        lines.append(
            f"| `{m['var']}` | `{m['repo']}` | `{m['makefileRef']}` | `{m['manifestTag'] or '-'}` | {m['status']} |"
        )
    if not payload["makefileDrift"]:
        lines.append("| _none_ | - | - | - | - |")

    return "\n".join(lines) + "\n"


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repos-file", default="repos.json")
    ap.add_argument("--manifest", default="platform-release.json")
    ap.add_argument("--makefile", default="Makefile")
    ap.add_argument("--workspace", default="..", help="Parent directory containing sibling checkouts.")
    ap.add_argument("--target-sha", default="", help="Override target 40-char SHA for avd-ops reusable workflows.")
    ap.add_argument("--format", choices=("markdown", "json"), default="markdown")
    ap.add_argument("--fail-on-drift", action="store_true", help="Exit 1 when any drift is detected.")
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    repos_path = Path(args.repos_file)
    repos_doc = json.loads(repos_path.read_text(encoding="utf-8"))
    lifecycle_path = repos_path.with_name("lifecycle.json")
    lifecycle_by_name: dict[str, str] = {}
    if lifecycle_path.is_file():
        lc_doc = json.loads(lifecycle_path.read_text(encoding="utf-8"))
        lifecycle_by_name = {
            str(item.get("name")): str(item.get("lifecycle", ""))
            for item in lc_doc.get("repos", [])
            if isinstance(item, dict) and item.get("name")
        }
    workspace = Path(args.workspace).resolve()
    avd_ops_dir = repos_path.resolve().parent
    target_sha = _resolve_target_sha(avd_ops_dir, args.target_sha or None)
    wf_min_shas = resolve_workflow_latest_shas(avd_ops_dir, target_sha or "origin/main")

    workflow_rows: list[dict[str, Any]] = []
    repo_names: list[str] = []
    for entry in repos_doc.get("repos", []):
        name = entry["name"]
        repo_names.append(name)
        lc_state = lifecycle_by_name.get(name)
        if name == "avd-ops" or entry.get("maturity") == "parked" or lc_state == "archived":
            continue
        repo_dir = workspace / name
        if repo_dir.is_dir():
            workflow_rows.extend(
                scan_reusable_workflows(
                    repo_dir,
                    name,
                    target_sha,
                    workflow_min_shas=wf_min_shas,
                    ancestor_fn=lambda anc, desc: is_commit_ancestor(avd_ops_dir, anc, desc),
                )
            )

    graph = pin_graph.build_pin_graph(workspace, repo_names=sorted(set(repo_names)))
    for row in graph["pinLag"]:
        if row["inSync"]:
            continue
        substantive = has_substantive_upstream_changes(
            workspace / row["upstream"], row["pinnedCommit"], row["upstreamHead"]
        )
        if substantive is False:
            row["inSync"] = True
            row["note"] = "upstream diff is metadata/CI/SBOM-only"
    mf_rows = compare_makefile_to_manifest(Path(args.makefile), Path(args.manifest))

    wf_drift = sum(1 for w in workflow_rows if w["status"] != "in-sync")
    pin_drift = sum(1 for p in graph["pinLag"] if not p["inSync"])
    mf_drift = sum(1 for m in mf_rows if m["status"] != "in-sync")
    total_drift = wf_drift + pin_drift + mf_drift

    payload = {
        "targetSha": target_sha,
        "driftCount": total_drift,
        "workflows": workflow_rows,
        "pinLag": graph["pinLag"],
        "coChangeSet": graph["coChangeSet"],
        "makefileDrift": mf_rows,
    }

    if args.format == "json":
        print(json.dumps(payload, indent=2))
    else:
        print(render_markdown(payload), end="")

    return 1 if (args.fail_on_drift and total_drift > 0) else 0


if __name__ == "__main__":
    raise SystemExit(main())
