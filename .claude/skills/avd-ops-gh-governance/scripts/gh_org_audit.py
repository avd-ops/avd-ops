#!/usr/bin/env python3
"""Static and online GitHub governance, Dependabot/SBOM, and workflow durability audit.

Stdlib-only helper (Guardrail 6). Offline by default; pass --online to include GitHub API
settings, rulesets, labels, rate-limit, and failing Dependabot PR checks.
Personal project, not for production, as is; not affiliated with the author's employer,
Liquidware, ServiceNow or Microsoft.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import urllib.error
import urllib.request
from collections.abc import Callable
from pathlib import Path
from typing import Any

REST_URL = "https://api.github.com"
USES_ACTION_RE = re.compile(r"^\s*(?:-\s*)?uses:\s*['\"]?([^'\"\s#]+)['\"]?", re.MULTILINE)
PR_HEAD_CHECKOUT_RE = re.compile(r"^\s*ref:\s*.*(?:pull_request\.head|head_ref)", re.MULTILINE)
SHA40_RE = re.compile(r"^[0-9a-fA-F]{40}$")
REQUIRED_LABELS = ("no-kb", "handoff")


def _default_resolve_token() -> str:
    for var in ("GITHUB_TOKEN", "GH_TOKEN"):
        if os.environ.get(var):
            return os.environ[var]
    try:
        proc = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True, check=True, timeout=5)
        return proc.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def _default_api_get(path: str, token: str) -> Any:
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "avd-ops-gh-org-audit"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(f"{REST_URL}{path}", headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        raw = resp.read().decode("utf-8")
        return json.loads(raw) if raw else {}


def audit_repo_workflows_static(
    repo_dir: Path,
    repo_name: str,
    maturity: str = "pre-beta",
) -> list[dict[str, Any]]:
    """Audit a local checkout's Dependabot config, SBOM sync flag, and workflow hardening."""
    findings: list[dict[str, Any]] = []
    if maturity == "parked" or not repo_dir.is_dir():
        return findings

    if not (repo_dir / ".github" / "dependabot.yml").is_file():
        findings.append(
            {
                "repo": repo_name,
                "severity": "warn",
                "check": "dependabot-config",
                "detail": "missing .github/dependabot.yml",
            }
        )

    wf_dir = repo_dir / ".github" / "workflows"
    if not wf_dir.is_dir():
        return findings

    has_sbom_file = (repo_dir / "sbom.spdx.json").is_file()
    saw_sbom_sync = False

    for wf_path in sorted(list(wf_dir.glob("*.yml")) + list(wf_dir.glob("*.yaml"))):
        text = wf_path.read_text(encoding="utf-8", errors="replace")
        rel = f".github/workflows/{wf_path.name}"

        if "check-sbom-sync: true" in text:
            saw_sbom_sync = True

        for m in USES_ACTION_RE.finditer(text):
            target = m.group(1)
            if target.startswith("./"):
                continue
            if "@" not in target:
                findings.append(
                    {
                        "repo": repo_name,
                        "severity": "high",
                        "check": "unpinned-action",
                        "detail": f"{rel}: unpinned action '{target}'",
                    }
                )
                continue
            _, ref = target.rsplit("@", 1)
            if not SHA40_RE.match(ref):
                findings.append(
                    {
                        "repo": repo_name,
                        "severity": "warn",
                        "check": "unpinned-action",
                        "detail": f"{rel}: non-SHA ref '{target}'",
                    }
                )

        if "macos-latest" in text and "pull_request" in text:
            gated = "startsWith(github.ref, 'refs/tags/')" in text or 'startsWith(github.ref, "refs/tags/")' in text
            if not gated:
                findings.append(
                    {
                        "repo": repo_name,
                        "severity": "warn",
                        "check": "macos-pr-runner",
                        "detail": f"{rel}: macos-latest used in workflow with pull_request trigger and no tag gate",
                    }
                )

        if "pull_request_target" in text and "dependabot[bot]" not in text:
            is_base_only_auto_merge = (
                "scripts/kb/auto_merge.py" in text
                and not PR_HEAD_CHECKOUT_RE.search(text)
            )
            if not is_base_only_auto_merge:
                findings.append(
                    {
                        "repo": repo_name,
                        "severity": "high",
                        "check": "pull-request-target",
                        "detail": f"{rel}: pull_request_target without explicit dependabot[bot] actor guard or base-branch-only auto_merge.py check",
                    }
                )

    if has_sbom_file and not saw_sbom_sync:
        findings.append(
            {
                "repo": repo_name,
                "severity": "info",
                "check": "sbom-sync-missing",
                "detail": "sbom.spdx.json present without check-sbom-sync: true in any workflow",
            }
        )

    return findings


def audit_repo_governance_online(
    repo_full: str,
    default_branch: str,
    token: str,
    api_fn: Callable[[str, str], Any] = _default_api_get,
) -> list[dict[str, Any]]:
    """Audit live GitHub repository settings, rulesets, labels, and open Dependabot PRs."""
    short = repo_full.split("/", 1)[-1]
    findings: list[dict[str, Any]] = []

    try:
        meta = api_fn(f"/repos/{repo_full}", token)
    except urllib.error.HTTPError as exc:
        return [
            {
                "repo": short,
                "severity": "info",
                "check": "repo-api",
                "detail": f"unable to read repo metadata (HTTP {exc.code})",
            }
        ]

    if isinstance(meta, dict):
        is_private = bool(meta.get("private"))
        if not meta.get("delete_branch_on_merge"):
            findings.append(
                {
                    "repo": short,
                    "severity": "info",
                    "check": "delete-branch-on-merge",
                    "detail": "delete_branch_on_merge is disabled",
                }
            )
        if not is_private:
            sec = meta.get("security_and_analysis") or {}
            pp_block = sec.get("secret_scanning_push_protection") or {}
            if pp_block.get("status") and pp_block.get("status") != "enabled":
                findings.append(
                    {
                        "repo": short,
                        "severity": "warn",
                        "check": "push-protection",
                        "detail": "secret scanning push protection is not enabled",
                    }
                )

    try:
        rulesets = api_fn(f"/repos/{repo_full}/rulesets", token)
        if isinstance(rulesets, list):
            active_branch = any(
                r.get("target") == "branch" and r.get("enforcement") == "active" for r in rulesets if isinstance(r, dict)
            )
            active_tag = any(
                r.get("target") == "tag" and r.get("enforcement") == "active" for r in rulesets if isinstance(r, dict)
            )
            if not active_branch:
                findings.append(
                    {
                        "repo": short,
                        "severity": "warn",
                        "check": "branch-ruleset",
                        "detail": f"no active branch ruleset found for '{default_branch}'",
                    }
                )
            if not active_tag:
                findings.append(
                    {
                        "repo": short,
                        "severity": "warn",
                        "check": "tag-ruleset",
                        "detail": "no active tag ruleset found (ADR 0029 recommends v* owner-only protection)",
                    }
                )
    except urllib.error.HTTPError as exc:
        findings.append(
            {
                "repo": short,
                "severity": "info",
                "check": "rulesets-access",
                "detail": f"rulesets unavailable (HTTP {exc.code}; check token scope or plan)",
            }
        )

    try:
        labels_raw = api_fn(f"/repos/{repo_full}/labels?per_page=100", token)
        if isinstance(labels_raw, list):
            present = {str(lb.get("name", "")).lower() for lb in labels_raw if isinstance(lb, dict)}
            missing = [lb for lb in REQUIRED_LABELS if lb not in present]
            if missing:
                findings.append(
                    {
                        "repo": short,
                        "severity": "info",
                        "check": "labels",
                        "detail": f"missing label(s): {', '.join(missing)}",
                    }
                )
    except urllib.error.HTTPError:
        pass

    try:
        prs = api_fn(f"/repos/{repo_full}/pulls?state=open&per_page=30", token)
        if isinstance(prs, list):
            for pr in prs:
                if not isinstance(pr, dict):
                    continue
                author = str((pr.get("user") or {}).get("login") or "").lower()
                if author != "dependabot[bot]":
                    continue
                sha = (pr.get("head") or {}).get("sha")
                if not sha:
                    continue
                try:
                    runs = api_fn(f"/repos/{repo_full}/commits/{sha}/check-runs?per_page=30", token)
                except urllib.error.HTTPError:
                    continue
                failed_names = [
                    str(cr.get("name", ""))
                    for cr in (runs.get("check_runs") or [])
                    if isinstance(cr, dict) and cr.get("conclusion") in {"failure", "timed_out"}
                ]
                if failed_names:
                    sbom_hint = " (likely needs sbom.spdx.json regen)" if any("sbom" in n.lower() for n in failed_names) else ""
                    findings.append(
                        {
                            "repo": short,
                            "severity": "warn",
                            "check": "dependabot-failing",
                            "detail": f"PR #{pr.get('number')} failing: {', '.join(sorted(set(failed_names)))}{sbom_hint}",
                        }
                    )
    except urllib.error.HTTPError:
        pass

    return findings


def _safe_int(val: Any) -> int | None:
    try:
        return int(val) if val is not None else None
    except (TypeError, ValueError):
        return None


def check_rate_limit(
    token: str,
    api_fn: Callable[[str, str], Any] = _default_api_get,
) -> dict[str, Any]:
    """Return compact REST core and GraphQL rate-limit remaining/limit counts."""
    try:
        doc = api_fn("/rate_limit", token)
    except urllib.error.HTTPError as exc:
        return {"error": f"HTTP {int(exc.code)}"}
    res = (doc.get("resources") or {}) if isinstance(doc, dict) else {}
    core = res.get("core") or {}
    gql = res.get("graphql") or {}
    return {
        "coreRemaining": _safe_int(core.get("remaining")),
        "coreLimit": _safe_int(core.get("limit")),
        "graphqlRemaining": _safe_int(gql.get("remaining")),
        "graphqlLimit": _safe_int(gql.get("limit")),
    }


def render_markdown(payload: dict[str, Any]) -> str:
    lines = [
        f"## GitHub Governance & Actions Audit (`{payload['mode']}`)",
        "",
        f"Repos scanned: **{payload['repoCount']}** | Findings: **{len(payload['findings'])}**",
    ]
    rl = payload.get("rateLimit")
    if rl and not rl.get("error"):
        lines.append(
            f"API quota: core `{rl['coreRemaining']}/{rl['coreLimit']}`, GraphQL `{rl['graphqlRemaining']}/{rl['graphqlLimit']}`"
        )
    lines.extend(["", "| Repo | Severity | Check | Detail |", "|---|---|---|---|"])
    if payload["findings"]:
        for f in payload["findings"]:
            lines.append(f"| `{f['repo']}` | {f['severity']} | `{f['check']}` | {f['detail']} |")
    else:
        lines.append("| _all clean_ | - | - | - |")
    return "\n".join(lines) + "\n"


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repos-file", default="repos.json")
    ap.add_argument("--workspace", default="..", help="Parent directory containing sibling checkouts.")
    ap.add_argument("--repo", action="append", default=[], help="Filter to specific repo name (repeatable).")
    ap.add_argument("--online", action="store_true", help="Include live GitHub API governance checks.")
    ap.add_argument("--format", choices=("markdown", "json"), default="markdown")
    ap.add_argument("--fail-on-findings", action="store_true", help="Exit 1 when high/warn findings exist.")
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    repos_doc = json.loads(Path(args.repos_file).read_text(encoding="utf-8"))
    workspace = Path(args.workspace).resolve()
    filter_set = {r.lower() for r in args.repo}
    auth_token = _default_resolve_token() if args.online else ""

    def _api(path: str, _unused: str) -> Any:
        return _default_api_get(path, auth_token)

    findings: list[dict[str, Any]] = []
    scanned = 0
    for entry in repos_doc.get("repos", []):
        name = entry["name"]
        if filter_set and name.lower() not in filter_set:
            continue
        scanned += 1
        findings.extend(audit_repo_workflows_static(workspace / name, name, entry.get("maturity", "")))
        if args.online and entry.get("maturity") != "parked" and entry.get("repo"):
            findings.extend(
                audit_repo_governance_online(entry["repo"], entry.get("branch") or "main", "", api_fn=_api)
            )

    rate_limit = check_rate_limit("", api_fn=_api) if args.online else None
    payload = {
        "mode": "online" if args.online else "offline",
        "repoCount": scanned,
        "rateLimit": rate_limit,
        "findings": findings,
    }
    if args.format == "json":
        print(json.dumps(payload, indent=2))
    else:
        print(render_markdown(payload), end="")

    actionable = [f for f in findings if f["severity"] in {"high", "warn"}]
    return 1 if (args.fail_on_findings and actionable) else 0


if __name__ == "__main__":
    raise SystemExit(main())
