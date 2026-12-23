#!/usr/bin/env python3
"""Release readiness preflight for ADR 0029 single-repo cuts and monthly release trains.

Stdlib-only helper (Guardrail 6). Offline by default; pass --online to query GitHub Releases.
Personal project, not for production, as is; not affiliated with the author's employer,
Liquidware, ServiceNow or Microsoft.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

OPS_DIR = Path(__file__).resolve().parents[4] / "scripts" / "ops"
if str(OPS_DIR) not in sys.path:
    sys.path.insert(0, str(OPS_DIR))

import release_train  # type: ignore[import-not-found]

UNRELEASED_RE = re.compile(r"^##\s+\[?Unreleased\]?\s*$", re.IGNORECASE | re.MULTILINE)
HEADING_RE = re.compile(r"^##\s+\[?([^\]\s]+)\]?(?:\s*-\s*(\d{4}-\d{2}-\d{2}))?.*$", re.MULTILINE)
MAKEFILE_REF_RE = re.compile(r"^(LZ_REF|CS_REF|ASSESS_REF)\s*\?=\s*(\S+)\s*$", re.MULTILINE)

SPECIALIZED_GATES: dict[str, str] = {
    "avd-assess": "strict 3-part SemVer (no -rc); run build_bundle.py --check --ref HEAD and dual verifiers",
    "avd-current-state": "release-local.yml Windows runner for Azure Artifact Signing + main-ancestry/leak scan",
    "avd-swarm": "standalone contents:write-only release.yml (W1 guard: no id-token:write, SHA-pinned actions)",
    "avd-landing-zone": "default branch is master (not main); check Makefile LZ_REF after tagging",
    "avd-ops": "multi-artifact component tag prefixes (ds-v*, pe-v*); platform-v* for monthly BOM",
    "avd-hcl": "parked read-only reference; skip routine train cuts",
}


def specialized_gate_for(repo_name: str) -> str:
    """Return specialized release gate note for a repo, or the standard ADR 0029 default."""
    return SPECIALIZED_GATES.get(repo_name, "standard reusable-release.yml")


def inspect_changelog(changelog_path: Path) -> dict[str, Any]:
    """Inspect CHANGELOG.md for Unreleased entries and latest released version header."""
    if not changelog_path.is_file():
        return {
            "exists": False,
            "hasUnreleased": False,
            "unreleasedLines": 0,
            "latestVersion": None,
        }
    text = changelog_path.read_text(encoding="utf-8", errors="replace")
    unreleased_match = UNRELEASED_RE.search(text)
    unreleased_lines = 0
    if unreleased_match:
        tail = text[unreleased_match.end() :]
        next_h = re.search(r"^##\s+", tail, re.MULTILINE)
        section = tail[: next_h.start()] if next_h else tail
        unreleased_lines = sum(
            1
            for line in section.splitlines()
            if line.strip() and not line.strip().startswith("<!--")
        )

    latest_version = None
    for m in HEADING_RE.finditer(text):
        ver = m.group(1)
        if ver.lower() == "unreleased":
            continue
        latest_version = ver
        break

    return {
        "exists": True,
        "hasUnreleased": unreleased_match is not None,
        "unreleasedLines": unreleased_lines,
        "latestVersion": latest_version,
    }


def parse_makefile_pins(makefile_path: Path) -> dict[str, str]:
    """Parse LZ_REF, CS_REF, and ASSESS_REF defaults from Makefile."""
    if not makefile_path.is_file():
        return {}
    text = makefile_path.read_text(encoding="utf-8", errors="replace")
    return {m.group(1): m.group(2) for m in MAKEFILE_REF_RE.finditer(text)}


def _git_count_ahead(repo_dir: Path, tag: str | None, branch: str) -> int | None:
    if not (repo_dir / ".git").exists() or not tag:
        return None
    proc = subprocess.run(
        ["git", "-C", str(repo_dir), "rev-list", "--count", f"{tag}..{branch}"],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        proc = subprocess.run(
            ["git", "-C", str(repo_dir), "rev-list", "--count", f"{tag}..HEAD"],
            capture_output=True,
            text=True,
            check=False,
        )
    if proc.returncode != 0:
        return None
    try:
        return int(proc.stdout.strip())
    except ValueError:
        return None


def _has_release_workflow(repo_dir: Path) -> bool | None:
    wf_dir = repo_dir / ".github" / "workflows"
    if not wf_dir.is_dir():
        return None
    return any("release" in p.name.lower() for p in wf_dir.glob("*.y*ml"))


def build_tag_commands(repo_entries: list[dict[str, Any]]) -> list[str]:
    """Emit owner-only copy-paste git tag/push commands for active repos with unreleased commits."""
    commands: list[str] = []
    for r in repo_entries:
        if r.get("maturity") == "parked":
            continue
        ahead = r.get("aheadBy")
        next_tag = r.get("suggestedTag")
        cur_tag = r.get("tag")
        branch = r.get("branch") or "main"
        if not next_tag or (ahead == 0) or (cur_tag and next_tag == cur_tag):
            continue
        if ahead is None and cur_tag is not None:
            continue
        name = r["name"]
        commands.append(
            f"# {name} ({branch}): {specialized_gate_for(name)}\n"
            f'git -C ../{name} checkout {branch} && git -C ../{name} pull --ff-only origin {branch} '
            f'&& git -C ../{name} tag -a {next_tag} -m "{name} {next_tag}" '
            f"&& git -C ../{name} push origin {next_tag}"
        )
    return commands


def render_markdown(payload: dict[str, Any]) -> str:
    lines = [
        f"## Release Preflight ({payload['date']})",
        "",
        (
            f"Train window today (Patch Tuesday + 7d): **{'yes' if payload['isTrainDay'] else 'no'}** "
            f"| Next window: `{payload['nextTrainDate']}` | Mode: `{payload['mode']}`"
        ),
        "",
        "| Repo | Branch | Maturity | Current Tag | Ahead | Next Tag | Changelog (Unreleased) | Release WF | Specialized Gate |",
        "|---|---|---|---|---:|---|---|---|---|",
    ]
    for r in payload["repos"]:
        cur = f"`{r['tag']}`" if r.get("tag") else "_none_"
        ahead = str(r["aheadBy"]) if r.get("aheadBy") is not None else "?"
        nxt = f"`{r['suggestedTag']}`" if r.get("aheadBy") != 0 else "_unchanged_"
        cl = r.get("changelog") or {}
        if not cl.get("exists"):
            cl_str = "missing"
        elif cl.get("hasUnreleased"):
            cl_str = f"yes ({cl['unreleasedLines']} lines)"
        else:
            cl_str = "no Unreleased"
        wf = "yes" if r.get("hasReleaseWorkflow") else ("no" if r.get("hasReleaseWorkflow") is False else "?")
        lines.append(
            f"| `{r['name']}` | `{r['branch']}` | {r['maturity']} | {cur} | {ahead} | {nxt} | "
            f"{cl_str} | {wf} | {r['specializedGate']} |"
        )

    if payload["makefilePins"]:
        pins_fmt = ", ".join(f"`{k}={v}`" for k, v in payload["makefilePins"].items())
        lines.extend(["", f"Makefile pins: {pins_fmt}"])

    if payload["tagCommands"]:
        lines.extend(
            [
                "",
                "### Preferred: 1-click central Cut Release (avd-ops/avd-ops)",
                "",
                "```bash",
                "gh workflow run cut-release.yml -R avd-ops/avd-ops -f target=all-changed -f dry_run=false",
                "```",
                "",
                "### Fallback owner-only tag commands",
                "",
                "```bash",
            ]
        )
        lines.extend(payload["tagCommands"])
        lines.append("```")
    else:
        lines.extend(["", "No active repositories currently queued for a new tag command."])

    return "\n".join(lines) + "\n"


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repos-file", default="repos.json")
    ap.add_argument("--manifest", default="platform-release.json")
    ap.add_argument("--makefile", default="Makefile")
    ap.add_argument("--workspace", default="..", help="Directory holding checked-out sibling repos.")
    ap.add_argument("--repo", action="append", default=[], help="Filter to specific repo name (repeatable).")
    ap.add_argument("--online", action="store_true", help="Query GitHub Releases API via release_train.py.")
    ap.add_argument("--format", choices=("markdown", "json"), default="markdown")
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    today = datetime.now(UTC).date()
    repos_doc = json.loads(Path(args.repos_file).read_text(encoding="utf-8"))
    manifest_path = Path(args.manifest)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.is_file() else {}
    manifest_by_name = {r["name"]: r for r in manifest.get("repos", []) if isinstance(r, dict) and r.get("name")}
    workspace = Path(args.workspace).resolve()
    filter_set = {name.lower() for name in args.repo}
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")

    rows: list[dict[str, Any]] = []
    for entry in repos_doc.get("repos", []):
        name = entry["name"]
        if filter_set and name.lower() not in filter_set:
            continue
        branch = entry.get("branch") or "main"
        repo_dir = workspace / name
        cl_info = inspect_changelog(repo_dir / "CHANGELOG.md")

        if args.online:
            info = release_train.inspect_repo(entry, token)
            tag = info.get("tag")
            ahead = info.get("aheadBy")
            has_wf = info.get("hasReleaseWorkflow")
            suggested = info.get("suggestedTag")
        else:
            m = manifest_by_name.get(name, {})
            tag = m.get("tag")
            ahead = _git_count_ahead(repo_dir, tag, branch)
            has_wf = _has_release_workflow(repo_dir)
            suggested = (
                release_train.suggest_next_tag(tag)
                if (ahead is None or ahead > 0)
                else tag
            )

        rows.append(
            {
                "name": name,
                "repo": entry["repo"],
                "branch": branch,
                "maturity": entry.get("maturity", ""),
                "tag": tag,
                "aheadBy": ahead,
                "suggestedTag": suggested,
                "hasReleaseWorkflow": has_wf,
                "changelog": cl_info,
                "specializedGate": specialized_gate_for(name),
            }
        )

    payload = {
        "date": today.isoformat(),
        "isTrainDay": release_train.is_release_train_day(today),
        "nextTrainDate": release_train.next_patch_tuesday_plus_7(today).isoformat(),
        "mode": "online" if args.online else "offline",
        "makefilePins": parse_makefile_pins(Path(args.makefile)),
        "repos": rows,
        "tagCommands": build_tag_commands(rows),
    }

    if args.format == "json":
        print(json.dumps(payload, indent=2))
    else:
        print(render_markdown(payload), end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
