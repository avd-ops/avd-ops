#!/usr/bin/env python3
"""Unified local checkout + GitHub org cadence snapshot for avd-ops.

Stdlib-only helper (Guardrail 6). Offline by default; pass --online to include org_sweep.py
PR/CI scorecard and open tracking issues.
Personal project, not for production, as is; not affiliated with the author's employer,
Liquidware, ServiceNow or Microsoft.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import urllib.error
from pathlib import Path
from typing import Any

OPS_DIR = Path(__file__).resolve().parents[4] / "scripts" / "ops"
if str(OPS_DIR) not in sys.path:
    sys.path.insert(0, str(OPS_DIR))

import org_sweep  # type: ignore[import-not-found]

TRACKING_LABELS: tuple[str, ...] = ("handoff", "kb-digest", "kb-freshness", "org-sweep")


def _git_out(repo_dir: Path, *args: str) -> tuple[int, str]:
    proc = subprocess.run(
        ["git", "-C", str(repo_dir), *args],
        capture_output=True,
        text=True,
        check=False,
    )
    return proc.returncode, proc.stdout.strip()


def inspect_local_repo(repo_dir: Path, name: str, default_branch: str = "main") -> dict[str, Any]:
    """Inspect a local git checkout's branch, dirty file count, and ahead/behind vs origin."""
    if not (repo_dir / ".git").exists():
        return {
            "name": name,
            "present": False,
            "branch": None,
            "dirtyCount": 0,
            "ahead": None,
            "behind": None,
            "status": "missing",
        }
    _, branch = _git_out(repo_dir, "rev-parse", "--abbrev-ref", "HEAD")
    _, porcelain = _git_out(repo_dir, "status", "--porcelain")
    dirty_count = sum(1 for line in porcelain.splitlines() if line.strip())

    ahead: int | None = None
    behind: int | None = None
    rc, lr = _git_out(repo_dir, "rev-list", "--left-right", "--count", f"origin/{default_branch}...HEAD")
    if rc == 0:
        parts = lr.split()
        if len(parts) == 2 and parts[0].isdigit() and parts[1].isdigit():
            behind, ahead = int(parts[0]), int(parts[1])

    if dirty_count > 0:
        status = "dirty"
    elif behind and behind > 0:
        status = "behind"
    elif branch != default_branch:
        status = "branch"
    else:
        status = "clean"

    return {
        "name": name,
        "present": True,
        "branch": branch or None,
        "dirtyCount": dirty_count,
        "ahead": ahead,
        "behind": behind,
        "status": status,
    }


def fetch_tracking_issues(
    repo_full: str,
    token: str,
    labels: tuple[str, ...] = TRACKING_LABELS,
) -> list[dict[str, Any]]:
    """Fetch open tracking issues by label and release-train title prefix."""
    found: dict[int, dict[str, Any]] = {}
    url = f"{org_sweep.REST_URL}/repos/{repo_full}/issues?state=open&per_page=100"
    try:
        items = org_sweep.api_request(url, token)
    except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError):
        return []
    if not isinstance(items, list):
        return []
    label_set = set(labels)
    for item in items:
        if "pull_request" in item:
            continue
        item_labels = [lb.get("name", "") for lb in item.get("labels") or []]
        title = str(item.get("title") or "")
        matched_labels = sorted(label_set.intersection(item_labels))
        if matched_labels or title.lower().startswith("release train readiness"):
            found[int(item["number"])] = {
                "number": int(item["number"]),
                "title": org_sweep.sanitize_title(title),
                "labels": matched_labels or ["release-train"],
                "url": item.get("html_url", ""),
            }
    return sorted(found.values(), key=lambda x: x["number"])


def render_markdown(payload: dict[str, Any]) -> str:
    lines = [
        f"## avd-ops Cadence Snapshot (`{payload['mode']}`)",
        "",
        "### Local Sibling Checkouts",
        "",
        "| Repo | Branch | Dirty | Behind/Ahead | Status |",
        "|---|---|---:|---|---|",
    ]
    for r in payload["localRepos"]:
        if not r["present"]:
            lines.append(f"| `{r['name']}` | - | - | - | missing |")
            continue
        ba = (
            f"{r['behind']}/{r['ahead']}"
            if r["behind"] is not None and r["ahead"] is not None
            else "?"
        )
        lines.append(f"| `{r['name']}` | `{r['branch']}` | {r['dirtyCount']} | {ba} | {r['status']} |")

    if payload.get("trackingIssues") is not None:
        lines.extend(["", "### Open Tracking Issues (`avd-ops/avd-ops`)", ""])
        if payload["trackingIssues"]:
            for iss in payload["trackingIssues"]:
                lbl = ", ".join(iss["labels"])
                lines.append(f"- [#{iss['number']} {iss['title']}]({iss['url']}) (`{lbl}`)")
        else:
            lines.append("- None open.")

    if payload.get("sweep"):
        lines.extend(["", org_sweep.render_markdown(payload["sweep"])])

    return "\n".join(lines).rstrip() + "\n"


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repos-file", default="repos.json")
    ap.add_argument("--workspace", default="..", help="Parent directory containing sibling checkouts.")
    ap.add_argument("--host-repo", default="avd-ops/avd-ops", help="Hub repo for tracking issues.")
    ap.add_argument("--online", action="store_true", help="Include GitHub org_sweep and tracking issues.")
    ap.add_argument("--stale-days", type=int, default=7)
    ap.add_argument("--bot-stale-days", type=int, default=14)
    ap.add_argument("--lookback-days", type=int, default=7)
    ap.add_argument("--format", choices=("markdown", "json"), default="markdown")
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    repos_doc = json.loads(Path(args.repos_file).read_text(encoding="utf-8"))
    workspace = Path(args.workspace).resolve()
    local_rows = [
        inspect_local_repo(workspace / r["name"], r["name"], r.get("branch") or "main")
        for r in repos_doc.get("repos", [])
    ]

    sweep_report: dict[str, Any] | None = None
    tracking: list[dict[str, Any]] | None = None
    if args.online:
        token = org_sweep.resolve_token()
        repos_list = [r["repo"] for r in repos_doc.get("repos", []) if r.get("repo")]
        sweep_report = org_sweep.run_sweep(
            repos_list,
            token,
            stale_days=args.stale_days,
            bot_stale_days=args.bot_stale_days,
            lookback_days=args.lookback_days,
        )
        tracking = fetch_tracking_issues(args.host_repo, token)

    payload = {
        "mode": "online" if args.online else "offline",
        "localRepos": local_rows,
        "trackingIssues": tracking,
        "sweep": sweep_report,
    }

    if args.format == "json":
        print(json.dumps(payload, indent=2))
    else:
        print(render_markdown(payload), end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
