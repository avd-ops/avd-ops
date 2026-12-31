"""Monthly Patch Tuesday + 7 days release train readiness audit and BOM updater.

Stdlib-only helper that checks every public repository in repos.json:
  - Whether today is the monthly release train window (3rd Tuesday, day 15..21)
  - Latest published GitHub Release tag and commits ahead on the default branch
  - Presence of CHANGELOG.md and a release workflow
  - Emits a Markdown readiness report and optionally updates platform-release.json
    or posts a deduplicated tracking issue in avd-ops/avd-ops.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import urllib.error
import urllib.request
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
REST_URL = "https://api.github.com"
TRAIN_HASH_RE = re.compile(r"<!--\s*release-train-hash:([a-f0-9]+)\s*-->")
TOOLKIT_COMPONENTS = ("standards", "deploy", "benchmark", "workbench")


def extract_component_tags(
    releases: list[dict[str, Any]],
    components: tuple[str, ...] = TOOLKIT_COMPONENTS,
) -> dict[str, str | None]:
    """Return latest non-draft tag per V2 component prefix (<component>/vMAJOR.MINOR.PATCH)."""
    out: dict[str, str | None] = {c: None for c in components}
    for rel in releases:
        if not isinstance(rel, dict) or rel.get("draft"):
            continue
        tag = str(rel.get("tag_name") or "")
        for comp in components:
            if out[comp] is not None:
                continue
            if re.match(rf"^{re.escape(comp)}/v\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?$", tag):
                out[comp] = tag
    return out


def third_tuesday_of_month(year: int, month: int) -> date:
    """Return the 3rd Tuesday (Patch Tuesday + 7 days) of the given year and month."""
    first = date(year, month, 1)
    offset = (1 - first.weekday()) % 7
    return date(year, month, 1 + offset + 14)


def is_release_train_day(today: date | None = None) -> bool:
    """Return True if today is the 3rd Tuesday of the month (Patch Tuesday + 7 days)."""
    d = today or datetime.now(UTC).date()
    return d.weekday() == 1 and 15 <= d.day <= 21


def is_release_train_window(today: date | None = None, grace_days: int = 2) -> bool:
    """Return True during the 3rd Tuesday plus grace_days cron-drift window (default Tue-Thu)."""
    d = today or datetime.now(UTC).date()
    third_tue = third_tuesday_of_month(d.year, d.month)
    return third_tue <= d <= third_tue + timedelta(days=grace_days)


def next_patch_tuesday_plus_7(today: date | None = None) -> date:
    """Compute the next 3rd Tuesday on or after today."""
    d = today or datetime.now(UTC).date()
    year, month = d.year, d.month
    for _ in range(3):
        first = date(year, month, 1)
        # Tuesday is weekday() == 1
        offset = (1 - first.weekday()) % 7
        third_tue = date(year, month, 1 + offset + 14)
        if third_tue >= d:
            return third_tue
        month += 1
        if month > 12:
            month = 1
            year += 1
    return d


def github_get(path: str, token: str | None) -> Any:
    """Perform a GET against the GitHub REST API, returning None on 404."""
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "avd-ops-release-train",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(f"{REST_URL}{path}", headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        if err.code == 404:
            return None
        raise


def github_post(path: str, token: str, payload: dict[str, Any], method: str = "POST") -> Any:
    """Perform a POST/PATCH against the GitHub REST API."""
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "avd-ops-release-train",
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(f"{REST_URL}{path}", data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def suggest_next_tag(current_tag: str | None) -> str:
    """Suggest the next SemVer tag given the current tag."""
    if not current_tag:
        return "v0.1.0"
    m = re.match(r"^(.*?)(\d+)\.(\d+)\.(\d+)(?:-[0-9A-Za-z.-]+)?$", current_tag)
    if not m:
        return "v0.1.0"
    prefix, major, minor, _patch = m.groups()
    return f"{prefix}{major}.{int(minor) + 1}.0"


def load_lifecycle_states(path: Path) -> dict[str, str]:
    """Load and validate lifecycle.json, returning {name: lifecycle}."""
    doc = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(doc, dict) or doc.get("schema") != "avd-ops-lifecycle/v1":
        raise ValueError(f"Invalid lifecycle manifest schema in {path}")
    repos = doc.get("repos")
    if not isinstance(repos, list):
        raise TypeError(f"Invalid lifecycle manifest 'repos' list in {path}")
    return {
        str(item["name"]): str(item.get("lifecycle") or "")
        for item in repos
        if isinstance(item, dict) and item.get("name")
    }


def inspect_repo(
    entry: dict[str, Any],
    token: str | None,
    lifecycle_state: str = "active",
) -> dict[str, Any]:
    """Inspect one repository's release state via GitHub REST API."""
    full = entry["repo"]
    branch = entry.get("branch") or "main"
    latest = github_get(f"/repos/{full}/releases/latest", token)
    components: dict[str, str | None] | None = None
    if entry.get("name") == "avd-toolkit":
        all_rels = github_get(f"/repos/{full}/releases?per_page=100", token) or []
        components = extract_component_tags(all_rels)
        if not latest and all_rels:
            latest = all_rels[0]
    elif not latest:
        rels = github_get(f"/repos/{full}/releases?per_page=1", token) or []
        latest = rels[0] if rels else None

    tag = latest["tag_name"] if latest else None
    published_at = (latest.get("published_at") or "")[:10] if latest else None
    release_url = latest.get("html_url") if latest else None

    ahead_by = None
    if tag:
        cmp = github_get(f"/repos/{full}/compare/{tag}...{branch}", token)
        if cmp:
            ahead_by = cmp.get("ahead_by", 0)

    has_changelog = github_get(f"/repos/{full}/contents/CHANGELOG.md?ref={branch}", token) is not None
    wfs = github_get(f"/repos/{full}/contents/.github/workflows?ref={branch}", token) or []
    wf_names = [w.get("name", "") for w in wfs if isinstance(w, dict)]
    has_release_wf = any("release" in n.lower() for n in wf_names)

    suggest = (
        tag
        if lifecycle_state in ("maintenance", "dormant")
        else (suggest_next_tag(tag) if (ahead_by is None or ahead_by > 0) else tag)
    )

    result = {
        "name": entry["name"],
        "repo": full,
        "layer": entry.get("layer", ""),
        "maturity": entry.get("maturity", ""),
        "lifecycle": lifecycle_state,
        "branch": branch,
        "tag": tag,
        "publishedAt": published_at,
        "releaseUrl": release_url,
        "aheadBy": ahead_by,
        "suggestedTag": suggest,
        "hasChangelog": has_changelog,
        "hasReleaseWorkflow": has_release_wf,
    }
    if components is not None:
        result["components"] = components
    return result


def render_report(results: list[dict[str, Any]], platform_version: str, train_date: str) -> str:
    """Render a Markdown release-train readiness report."""
    lines = [
        f"# Release Train Readiness — `platform-v{platform_version}` ({train_date})",
        "",
        "Cadence: **Patch Tuesday + 7 days** (3rd Tuesday of each month).",
        "",
        "| Repo | Maturity | Current Tag | Ahead | Next Tag | Changelog | Release WF |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in results:
        cur = f"`{r['tag']}`" if r["tag"] else "_none_"
        ahead = str(r["aheadBy"]) if r["aheadBy"] is not None else "unreleased"
        lc = r.get("lifecycle", "active")
        if lc in ("maintenance", "dormant"):
            nxt = f"_{lc} (no routine minor)_"
            mat = f"{r['maturity']} ({lc})" if r.get("maturity") else lc
        else:
            nxt = f"`{r['suggestedTag']}`" if (r["aheadBy"] is None or r["aheadBy"] > 0) else "_unchanged_"
            mat = r["maturity"]
        cl = "yes" if r["hasChangelog"] else "no"
        wf = "yes" if r["hasReleaseWorkflow"] else "no"
        lines.append(f"| `{r['name']}` | {mat} | {cur} | {ahead} | {nxt} | {cl} | {wf} |")

    needs_action = [
        r
        for r in results
        if r.get("lifecycle", "active") not in ("maintenance", "dormant", "archived")
        and (not r["hasReleaseWorkflow"] or not r["hasChangelog"] or r["tag"] is None)
    ]
    lines.extend(["", f"Repositories needing baseline release setup or initial tag: **{len(needs_action)}** of {len(results)}."])
    digest = hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()[:12]
    lines.append(f"\n<!-- release-train-hash:{digest} -->")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit monthly Patch Tuesday + 7 days release train readiness.")
    parser.add_argument("--repos-file", default=str(ROOT / "repos.json"))
    parser.add_argument("--lifecycle-file", default="")
    parser.add_argument("--manifest", default=str(ROOT / "platform-release.json"))
    parser.add_argument("--check-day", action="store_true", help="Exit 0 early if today is not the 3rd Tuesday")
    parser.add_argument("--force", action="store_true", help="Run even if today is not the 3rd Tuesday")
    parser.add_argument("--dry-run", action="store_true", help="Do not write manifest or post issues")
    parser.add_argument("--write-manifest", action="store_true", help="Update platform-release.json from live releases")
    parser.add_argument(
        "--platform-version",
        default="",
        help="Set platformVersion and releasedAt in platform-release.json (use 'auto' for current YYYY.MM.0)",
    )
    parser.add_argument("--post-issue", default="", help="Owner/repo to post/update a deduplicated tracking issue")
    args = parser.parse_args(argv)

    today = datetime.now(UTC).date()
    if args.check_day and not args.force and not is_release_train_window(today):
        nxt = next_patch_tuesday_plus_7(today)
        print(f"Today ({today.isoformat()}) is outside the Patch Tuesday + 7 days window (next: {nxt.isoformat()}). Skipping.")
        return 0

    repos_doc = json.loads(Path(args.repos_file).read_text(encoding="utf-8"))
    lc_by_name: dict[str, str] = {}
    if args.lifecycle_file:
        lc_path = Path(args.lifecycle_file)
        if not lc_path.is_file():
            print(f"ERROR: lifecycle file not found: {lc_path}", file=sys.stderr)
            return 2
        try:
            lc_by_name = load_lifecycle_states(lc_path)
        except (OSError, json.JSONDecodeError, ValueError, TypeError) as exc:
            print(f"ERROR: invalid lifecycle file {lc_path}: {exc}", file=sys.stderr)
            return 2
    else:
        inferred_lc = Path(args.repos_file).with_name("lifecycle.json")
        if inferred_lc.is_file():
            try:
                lc_by_name = load_lifecycle_states(inferred_lc)
            except (OSError, json.JSONDecodeError, ValueError, TypeError) as exc:
                print(f"ERROR: invalid lifecycle file {inferred_lc}: {exc}", file=sys.stderr)
                return 2

    manifest_path = Path(args.manifest)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
    platform_version = f"{today.year}.{today.month:02d}.0"
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")

    results = []
    for r in repos_doc.get("repos", []):
        lc_state = lc_by_name.get(str(r.get("name")), "active")
        if lc_state == "archived":
            continue
        if lc_state == "active":
            results.append(inspect_repo(r, token))
        else:
            results.append(inspect_repo(r, token, lifecycle_state=lc_state))
    report = render_report(results, platform_version, today.isoformat())
    print(report)

    if args.write_manifest and not args.dry_run:
        target_pv = manifest.get("platformVersion", platform_version)
        target_released_at = manifest.get("releasedAt", today.isoformat())
        if args.platform_version:
            target_pv = platform_version if args.platform_version == "auto" else args.platform_version
            target_released_at = today.isoformat()
        updated = {
            "schema": "avd-ops-platform-release/v1",
            "platformVersion": target_pv,
            "cadence": "patch-tuesday-plus-7",
            "releasedAt": target_released_at,
            "repos": [
                {
                    "name": r["name"],
                    "repo": r["repo"],
                    "layer": r["layer"],
                    "maturity": r["maturity"],
                    "tag": r["tag"],
                    "publishedAt": r["publishedAt"],
                    "releaseUrl": r["releaseUrl"],
                    **({"components": r["components"]} if "components" in r else {}),
                }
                for r in results
            ],
        }
        manifest_path.write_text(json.dumps(updated, indent=2) + "\n", encoding="utf-8")

    if args.post_issue and not args.dry_run and token:
        if args.check_day and not args.force:
            month_prefix = f"platform-v{today.year}.{today.month:02d}."
            avd_ops_entry = next((r for r in results if r.get("name") == "avd-ops"), None)
            avd_ops_tag = str((avd_ops_entry or {}).get("tag") or "")
            if avd_ops_tag == f"platform-v{platform_version}" or avd_ops_tag.startswith(month_prefix):
                print(f"{avd_ops_tag} already published; skipping readiness issue.")
                return 0
        title = f"Release train readiness: platform-v{platform_version}"
        open_issues = github_get(f"/repos/{args.post_issue}/issues?state=open&per_page=50", token) or []
        existing = next((i for i in open_issues if i.get("title") == title), None)
        if existing:
            m_new = TRAIN_HASH_RE.search(report)
            m_old = TRAIN_HASH_RE.search(existing.get("body") or "")
            if not (m_new and m_old and m_new.group(1) == m_old.group(1)):
                github_post(f"/repos/{args.post_issue}/issues/{existing['number']}", token, {"body": report}, method="PATCH")
        else:
            github_post(f"/repos/{args.post_issue}/issues", token, {"title": title, "body": report})

    return 0


if __name__ == "__main__":
    sys.exit(main())
