#!/usr/bin/env python3
"""Unified local checkout + GitHub org cadence snapshot for avd-ops.

Stdlib-only helper (Guardrail 6). Offline by default; pass --online to include org_sweep.py
PR/CI scorecard and open tracking issues.
Personal project, not for production, as is; not affiliated with the author's employer or Microsoft.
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
        encoding="utf-8",
        errors="replace",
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


def fetch_review_stalls(
    repos_with_open_prs: list[str],
    token: str,
    api_fn: Any = org_sweep.api_request,
) -> list[dict[str, Any]]:
    """Surface open PRs stalled on auto-merge or unresolved review threads via one batched GraphQL call."""
    valid: list[tuple[int, str, str]] = []
    for repo in repos_with_open_prs:
        if "/" not in repo:
            continue
        owner, name = repo.split("/", 1)
        if owner and name:
            valid.append((len(valid), owner, name))
    if not valid:
        return []

    var_defs = ", ".join(f"$o{i}: String!, $n{i}: String!" for i, _, _ in valid)
    aliases: list[str] = []
    variables: dict[str, str] = {}
    for i, owner, name in valid:
        variables[f"o{i}"] = owner
        variables[f"n{i}"] = name
        aliases.append(
            f"""  r{i}: repository(owner: $o{i}, name: $n{i}) {{
    nameWithOwner
    pullRequests(states: OPEN, first: 25, orderBy: {{field: UPDATED_AT, direction: DESC}}) {{
      nodes {{
        number
        title
        url
        isDraft
        author {{ login }}
        autoMergeRequest {{ enabledAt }}
        reviews(first: 1) {{ totalCount }}
        reviewThreads(first: 20) {{
          totalCount
          nodes {{ isResolved }}
        }}
      }}
    }}
  }}"""
        )
    query = f"query({var_defs}) {{\n" + "\n".join(aliases) + "\n}"
    try:
        resp = api_fn(
            org_sweep.GRAPHQL_URL,
            token,
            method="POST",
            payload={"query": query, "variables": variables},
        )
    except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, ValueError):
        return []

    if not isinstance(resp, dict):
        return []
    data = resp.get("data")
    if not isinstance(data, dict):
        return []

    stalls: list[dict[str, Any]] = []
    for i, owner, name in valid:
        repo_node = data.get(f"r{i}")
        if not isinstance(repo_node, dict):
            continue
        repo_name = str(repo_node.get("nameWithOwner") or f"{owner}/{name}")
        pr_nodes = ((repo_node.get("pullRequests") or {}).get("nodes")) or []
        for pr in pr_nodes:
            if not isinstance(pr, dict):
                continue
            reviews_count = int((pr.get("reviews") or {}).get("totalCount") or 0)
            auto_merge = pr.get("autoMergeRequest")
            if reviews_count == 0 and auto_merge is None:
                continue
            threads_obj = pr.get("reviewThreads") or {}
            thread_nodes = threads_obj.get("nodes") or []
            unresolved_count = sum(
                1 for t in thread_nodes if isinstance(t, dict) and not t.get("isResolved")
            )
            threads_total = int(threads_obj.get("totalCount") or 0)
            if auto_merge is None and unresolved_count == 0:
                continue
            stalls.append(
                {
                    "repo": repo_name,
                    "number": int(pr["number"]),
                    "title": org_sweep.sanitize_title(str(pr.get("title") or "")),
                    "url": str(pr.get("url") or ""),
                    "author": str((pr.get("author") or {}).get("login") or "unknown"),
                    "isDraft": bool(pr.get("isDraft")),
                    "autoMerge": auto_merge is not None,
                    "autoMergeEnabledAt": (
                        auto_merge.get("enabledAt") if isinstance(auto_merge, dict) else None
                    ),
                    "reviewCount": reviews_count,
                    "unresolvedThreads": unresolved_count,
                    "threadsTruncated": threads_total > len(thread_nodes),
                }
            )
    return stalls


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

    if payload.get("reviewStalls"):
        lines.extend(["", "### Review / Auto-Merge Stalls", ""])
        for st in payload["reviewStalls"]:
            flags: list[str] = []
            if st.get("autoMerge"):
                flags.append("auto-merge armed")
            if st.get("unresolvedThreads", 0) > 0:
                suffix = "+" if st.get("threadsTruncated") else ""
                flags.append(f"{st['unresolvedThreads']}{suffix} unresolved thread(s)")
            detail = ", ".join(flags) or "review activity"
            lines.append(
                f"- **{st['repo']}** [#{st['number']} {st['title']}]({st['url']}) — {detail}"
            )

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
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    repos_doc = json.loads(Path(args.repos_file).read_text(encoding="utf-8"))
    workspace = Path(args.workspace).resolve()
    local_rows = [
        inspect_local_repo(workspace / r["name"], r["name"], r.get("branch") or "main")
        for r in repos_doc.get("repos", [])
    ]

    sweep_report: dict[str, Any] | None = None
    tracking: list[dict[str, Any]] | None = None
    review_stalls: list[dict[str, Any]] | None = None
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
        repos_with_open_prs = [
            m["repo"]
            for m in (sweep_report or {}).get("metrics", [])
            if (m.get("open_prs_human", 0) + m.get("open_prs_bot", 0)) > 0
        ]
        review_stalls = fetch_review_stalls(repos_with_open_prs, token)

    payload = {
        "mode": "online" if args.online else "offline",
        "localRepos": local_rows,
        "trackingIssues": tracking,
        "reviewStalls": review_stalls,
        "sweep": sweep_report,
    }

    if args.format == "json":
        print(json.dumps(payload, indent=2))
    else:
        print(render_markdown(payload), end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
