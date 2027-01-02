#!/usr/bin/env python3
"""Central 1-click organization release dispatcher for avd-ops repositories.

Pure Python 3 stdlib (Guardrail 6). Computes the next SemVer tag from conventional commits,
verifies default-branch CI checks are green, creates annotated release tags via the scoped
avd-ops-release GitHub App token, waits for published releases, and syncs Makefile pins.

Personal project, not for production, as is; not affiliated with the author's employer or Microsoft.
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import re
import sys
import time
import tomllib
import urllib.error
import urllib.parse
import urllib.request
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

REST_URL = "https://api.github.com"
SEMVER_RE = re.compile(r"^v(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$")
COMPONENT_TAG_RE = re.compile(r"^([a-z0-9-]+/)v(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$")
PLATFORM_TAG_RE = re.compile(r"^platform-v(20\d{2})\.(0[1-9]|1[0-2])\.(0|[1-9]\d*)$")
BREAKING_SUBJECT_RE = re.compile(r"^[a-z]+(\([^)]+\))?!:")
FEAT_SUBJECT_RE = re.compile(r"^(feat|obs|evidence|refs?)(\([^)]+\))?:")
BAD_CONCLUSIONS = {"failure", "cancelled", "timed_out", "action_required", "stale"}
TOOLKIT_COMPONENTS = ("standards", "deploy", "benchmark", "workbench")
MAKEFILE_MAP = {
    "avd-toolkit:deploy": "LZ_REF",
    "avd-inspect": "CS_REF",
    "avd-toolkit:standards": "ASSESS_REF",
    "avd-landing-zone": "LZ_REF",
    "avd-current-state": "CS_REF",
    "avd-assess": "ASSESS_REF",
}
VERSION_PARITY_MAP: dict[str, tuple[str, str]] = {
    "avd-inspect": ("VERSION", "plain"),
    "avd-toolkit:workbench": ("workbench/pyproject.toml", "pyproject"),
}


def check_version_parity(
    name: str,
    repo: str,
    head_sha: str,
    next_tag: str,
    tag_prefix: str,
    token: str,
) -> tuple[bool, str]:
    """Verify repo version file matches next_tag before waiting on CI or tagging."""
    spec = VERSION_PARITY_MAP.get(name)
    if spec is None:
        return True, ""
    file_path, kind = spec
    expected = next_tag.removeprefix(f"{tag_prefix}v")
    enc_path = urllib.parse.quote(file_path, safe="/")
    enc_ref = urllib.parse.quote(head_sha, safe="")
    obj = github_request(f"/repos/{repo}/contents/{enc_path}?ref={enc_ref}", token)
    if not isinstance(obj, dict) or "content" not in obj:
        return False, f"{file_path} missing or unreadable at {head_sha[:12]}"
    try:
        raw = base64.b64decode(str(obj["content"])).decode("utf-8")
    except (ValueError, UnicodeDecodeError) as exc:
        return False, f"{file_path} decode error: {exc}"
    if kind == "plain":
        actual = raw.strip()
    elif kind == "pyproject":
        try:
            data = tomllib.loads(raw)
            actual = str((data.get("project") or {}).get("version") or "").strip()
        except (tomllib.TOMLDecodeError, AttributeError, TypeError) as exc:
            return False, f"{file_path} parse error: {exc}"
    else:
        return False, f"unsupported parity kind '{kind}' for {file_path}"
    if not actual:
        return False, f"{file_path} missing version"
    if actual != expected:
        return False, f"{file_path} version '{actual}' != '{expected}' for {next_tag}"
    return True, f"{file_path}=={actual}"


def parse_semver(tag: str | None, prefix: str = "") -> tuple[int, int, int] | None:
    """Parse strict [prefix]vMAJOR.MINOR.PATCH tag into a 3-tuple, else None."""
    if not tag:
        return None
    clean = tag.strip()
    if prefix:
        if not clean.startswith(prefix):
            return None
        clean = clean[len(prefix) :]
    m = SEMVER_RE.match(clean)
    if not m:
        return None
    return (int(m.group(1)), int(m.group(2)), int(m.group(3)))


def detect_bump_from_commits(messages: list[str]) -> str:
    """Determine SemVer bump (major, minor, patch) from conventional commit messages."""
    has_minor = False
    for msg in messages:
        lines = msg.splitlines()
        subject = lines[0].strip() if lines else ""
        if BREAKING_SUBJECT_RE.match(subject) or any(
            line.strip().startswith("BREAKING CHANGE:") for line in lines[1:]
        ):
            return "major"
        if FEAT_SUBJECT_RE.match(subject):
            has_minor = True
    return "minor" if has_minor else "patch"


def compute_next_tag(
    latest_tag: str | None,
    messages: list[str],
    bump: str = "auto",
    version_override: str = "",
    tag_prefix: str = "",
) -> str:
    """Compute and validate the next [tag_prefix]vMAJOR.MINOR.PATCH SemVer tag."""
    if version_override:
        override = version_override.strip()
        override_v = parse_semver(override, prefix=tag_prefix)
        if override_v is None:
            raise ValueError(
                f"Invalid version override '{override}': expected {tag_prefix}vMAJOR.MINOR.PATCH"
            )
        if latest_tag:
            latest_v = parse_semver(latest_tag, prefix=tag_prefix)
            if latest_v is not None and override_v <= latest_v:
                raise ValueError(
                    f"Version override '{override}' must be greater than latest tag '{latest_tag}'"
                )
        return override

    latest_v = parse_semver(latest_tag, prefix=tag_prefix)
    if latest_v is None:
        return f"{tag_prefix}v0.1.0"

    effective_bump = detect_bump_from_commits(messages) if bump == "auto" else bump
    major, minor, patch = latest_v
    if effective_bump == "major":
        return f"{tag_prefix}v{major + 1}.0.0"
    if effective_bump == "minor":
        return f"{tag_prefix}v{major}.{minor + 1}.0"
    if effective_bump == "patch":
        return f"{tag_prefix}v{major}.{minor}.{patch + 1}"
    raise ValueError(f"Unsupported bump '{bump}'")


def compute_next_platform_tag(
    existing_tags: list[str],
    today: date | None = None,
    version_override: str = "",
) -> tuple[str, str]:
    """Compute the next CalVer platform-vYYYY.MM.PATCH tag and bare version."""
    existing = {t.strip() for t in existing_tags if t and t.strip()}
    if version_override:
        override = version_override.strip()
        if not PLATFORM_TAG_RE.match(override):
            raise ValueError(
                f"Invalid platform version override '{override}': expected platform-vYYYY.MM.PATCH"
            )
        if override in existing:
            raise ValueError(f"Platform tag '{override}' already exists")
        return override, override.removeprefix("platform-v")

    d = today or datetime.now(UTC).date()
    prefix = f"platform-v{d.year}.{d.month:02d}."
    patches: list[int] = []
    for tag in existing:
        if tag.startswith(prefix):
            m = PLATFORM_TAG_RE.match(tag)
            if m:
                patches.append(int(m.group(3)))
    next_patch = (max(patches) + 1) if patches else 0
    version = f"{d.year}.{d.month:02d}.{next_patch}"
    return f"platform-v{version}", version


def classify_check_runs(
    check_runs: list[dict[str, Any]],
    ignore_run_id: str = "",
    ignore_names: set[str] | None = None,
) -> tuple[bool, bool, str]:
    """Return (all_green, has_failure, note) distinguishing pending checks from real failures."""
    failed_items: list[str] = []
    pending_items: list[str] = []
    self_marker = f"/actions/runs/{ignore_run_id}" if ignore_run_id else ""
    skip_names = ignore_names or set()
    for run in check_runs:
        name = str(run.get("name") or "unknown")
        if name in skip_names:
            continue
        if self_marker:
            details_url = str(run.get("details_url") or "")
            html_url = str(run.get("html_url") or "")
            if self_marker in details_url or self_marker in html_url:
                continue
        status = str(run.get("status") or "")
        conclusion = str(run.get("conclusion") or "")
        if status != "completed":
            pending_items.append(f"{name} ({status or 'pending'})")
        elif conclusion in BAD_CONCLUSIONS:
            failed_items.append(f"{name} ({conclusion})")
    bad = failed_items + pending_items
    if not bad:
        return True, False, "all-green"
    return False, bool(failed_items), ", ".join(bad)


def evaluate_check_runs(
    check_runs: list[dict[str, Any]],
    ignore_run_id: str = "",
    ignore_names: set[str] | None = None,
) -> tuple[bool, str]:
    """Return (True, 'all-green') if every check run is completed without failing conclusions."""
    all_green, _, note = classify_check_runs(
        check_runs,
        ignore_run_id=ignore_run_id,
        ignore_names=ignore_names,
    )
    return all_green, note


def wait_for_green_ci(
    repo: str,
    head_sha: str,
    token: str,
    timeout_sec: int = 0,
    poll_sec: int = 15,
    ignore_run_id: str = "",
    ignore_names: set[str] | None = None,
) -> tuple[bool, str]:
    """Poll check-runs until all-green, failing fast on real failures or timeout."""
    deadline = time.monotonic() + max(0, timeout_sec)
    while True:
        ci_data = github_request(f"/repos/{repo}/commits/{head_sha}/check-runs?per_page=100", token) or {}
        all_green, has_failure, note = classify_check_runs(
            ci_data.get("check_runs") or [],
            ignore_run_id=ignore_run_id,
            ignore_names=ignore_names,
        )
        if all_green or has_failure or timeout_sec <= 0:
            return all_green, note
        if time.monotonic() + poll_sec > deadline:
            return False, note
        time.sleep(poll_sec)


def update_makefile_refs(makefile_text: str, manifest: dict[str, Any]) -> str:
    """Update LZ_REF, CS_REF, and ASSESS_REF in Makefile from platform-release.json."""
    tags: dict[str, str] = {}
    for entry in manifest.get("repos") or []:
        name = str(entry.get("name") or "")
        tag = str(entry.get("tag") or "")
        if name in MAKEFILE_MAP and tag:
            tags[MAKEFILE_MAP[name]] = tag
        components = entry.get("components")
        if isinstance(components, dict):
            for comp_name, comp_tag in components.items():
                comp_key = f"{name}:{comp_name}"
                if comp_key in MAKEFILE_MAP and comp_tag:
                    tags[MAKEFILE_MAP[comp_key]] = str(comp_tag)
    updated = makefile_text
    for var_name, tag in tags.items():
        pat = re.compile(rf"^({re.escape(var_name)}\s*\?=\s*)\S+(.*)$", re.MULTILINE)
        updated = pat.sub(lambda m, t=tag: f"{m.group(1)}{t}{m.group(2)}", updated)
    return updated


def github_request(
    path: str,
    token: str,
    method: str = "GET",
    payload: dict[str, Any] | None = None,
) -> Any:
    """Execute a GitHub REST API call, returning None on 404 for GET requests."""
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "avd-ops-cut-release",
        "Authorization": f"Bearer {token}",
    }
    data = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(f"{REST_URL}{path}", data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=25) as resp:
            raw = resp.read().decode("utf-8").strip()
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as err:
        if method == "GET" and err.code == 404:
            return None
        body = err.read().decode("utf-8", errors="replace").strip()
        raise RuntimeError(f"GitHub {method} {path} failed (HTTP {err.code}): {body}") from err


def create_annotated_tag(repo: str, sha: str, tag: str, token: str) -> dict[str, Any]:
    """Create an annotated git tag object and ref using the GitHub Git Data API."""
    repo_short = repo.split("/")[-1]
    now_iso = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    try:
        tag_obj = github_request(
            f"/repos/{repo}/git/tags",
            token,
            method="POST",
            payload={
                "tag": tag,
                "message": f"{repo_short} {tag}",
                "object": sha,
                "type": "commit",
                "tagger": {
                    "name": "avd-ops-release[bot]",
                    "email": "avd-ops-release[bot]@users.noreply.github.com",
                    "date": now_iso,
                },
            },
        )
        return github_request(
            f"/repos/{repo}/git/refs",
            token,
            method="POST",
            payload={
                "ref": f"refs/tags/{tag}",
                "sha": tag_obj["sha"],
            },
        )
    except RuntimeError as err:
        if "HTTP 403" in str(err) or "HTTP 422" in str(err):
            raise RuntimeError(
                f"{err}\nHint: ensure 'avd-ops-release' (actor_id 6354490, Integration) is listed "
                f"in bypass_actors on the 'Protect release tags (v*)' ruleset for {repo}."
            ) from err
        raise


def wait_for_published_release(
    repo: str,
    tag: str,
    token: str,
    timeout_sec: int = 360,
    poll_sec: int = 15,
) -> bool:
    """Poll until the non-draft GitHub Release for tag is published."""
    deadline = time.monotonic() + timeout_sec
    enc_tag = urllib.parse.quote(tag, safe="")
    while time.monotonic() <= deadline:
        rel = github_request(f"/repos/{repo}/releases/tags/{enc_tag}", token)
        if isinstance(rel, dict) and rel.get("draft") is False:
            return True
        if time.monotonic() + poll_sec > deadline:
            break
        time.sleep(poll_sec)
    return False


def load_lifecycle_doc(path: Path) -> dict[str, Any]:
    """Load and validate lifecycle.json."""
    doc = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(doc, dict) or doc.get("schema") != "avd-ops-lifecycle/v1":
        raise ValueError(f"Invalid lifecycle manifest schema in {path}")
    if not isinstance(doc.get("repos"), list):
        raise TypeError(f"Invalid lifecycle manifest 'repos' list in {path}")
    return doc


def _expand_release_targets(entry: dict[str, Any]) -> list[dict[str, Any]]:
    if entry.get("name") == "avd-toolkit":
        return [
            {
                **entry,
                "name": f"avd-toolkit:{comp}",
                "component": comp,
                "tag_prefix": f"{comp}/",
            }
            for comp in TOOLKIT_COMPONENTS
        ]
    return [{**entry, "component": "", "tag_prefix": ""}]


def select_repos(
    repos_doc: dict[str, Any],
    target: str,
    lifecycle_doc: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Return active non-parked public release targets matching target (excluding avd-ops itself)."""
    if target == "platform-only":
        return []
    lc_by_name: dict[str, str] = {}
    if lifecycle_doc is not None:
        for item in lifecycle_doc.get("repos") or []:
            if isinstance(item, dict) and item.get("name"):
                lc_by_name[str(item["name"])] = str(item.get("lifecycle") or "")

    non_archived = [
        r
        for r in repos_doc.get("repos") or []
        if r.get("maturity") != "parked"
        and r.get("name") != "avd-ops"
        and lc_by_name.get(str(r.get("name"))) != "archived"
    ]
    if target == "all-changed":
        selected: list[dict[str, Any]] = []
        for r in non_archived:
            if lc_by_name.get(str(r.get("name"))) in ("maintenance", "dormant"):
                continue
            selected.extend(_expand_release_targets(r))
        return selected

    expanded_all = [t for r in non_archived for t in _expand_release_targets(r)]
    if target == "avd-toolkit":
        toolkit_targets = [t for t in expanded_all if t.get("repo") == "avd-ops/avd-toolkit" or t.get("name", "").startswith("avd-toolkit:")]
        if toolkit_targets:
            return toolkit_targets

    matched = [t for t in expanded_all if t.get("name") == target]
    if not matched:
        valid = ", ".join(str(t.get("name")) for t in expanded_all)
        raise ValueError(f"Unknown or parked/archived target repo '{target}'. Valid targets: {valid}")
    return matched


def _published_platform_tags(repo: str, token: str) -> list[str]:
    rels = github_request(f"/repos/{repo}/releases?per_page=50", token) or []
    tags: list[str] = []
    for rel in rels:
        if rel.get("draft") or rel.get("prerelease"):
            continue
        t = str(rel.get("tag_name") or "")
        if PLATFORM_TAG_RE.match(t):
            tags.append(t)
    return tags


def _latest_platform_tag(tags: list[str]) -> str | None:
    best_tag: str | None = None
    best_ver: tuple[int, int, int] | None = None
    for t in tags:
        m = PLATFORM_TAG_RE.match(t)
        if not m:
            continue
        ver = (int(m.group(1)), int(m.group(2)), int(m.group(3)))
        if best_ver is None or ver > best_ver:
            best_ver = ver
            best_tag = t
    return best_tag


def _latest_published_tag(repo: str, token: str, tag_prefix: str = "") -> str | None:
    rels = github_request(f"/repos/{repo}/releases?per_page=100", token) or []
    best_tag = None
    best_ver: tuple[int, int, int] | None = None
    for rel in rels:
        if rel.get("draft") or rel.get("prerelease"):
            continue
        t = str(rel.get("tag_name") or "")
        v = parse_semver(t, prefix=tag_prefix)
        if v is not None and (best_ver is None or v > best_ver):
            best_ver = v
            best_tag = t
    return best_tag


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repos-file", default="repos.json")
    ap.add_argument("--lifecycle-file", default="")
    ap.add_argument("--target", default="all-changed")
    ap.add_argument("--bump", choices=("auto", "patch", "minor", "major"), default="auto")
    ap.add_argument("--version-override", default="")
    ap.add_argument(
        "--cut-platform-release",
        action="store_true",
        default=False,
        help="Also cut monthly platform-vYYYY.MM.PATCH release on avd-ops.",
    )
    ap.add_argument("--platform-repo", default="avd-ops/avd-ops")
    ap.add_argument("--apply", action="store_true", help="Create tags (default is dry-run).")
    ap.add_argument("--require-green-ci", action="store_true", default=True)
    ap.add_argument("--no-require-green-ci", dest="require_green_ci", action="store_false")
    ap.add_argument("--wait-ci-seconds", type=int, default=0, help="Seconds to wait for in-progress default-branch CI checks before failing (0 = no wait).")
    ap.add_argument("--wait-releases-seconds", type=int, default=-1)
    ap.add_argument("--summary-out", default="")
    ap.add_argument("--github-output", default="")
    ap.add_argument("--sync-makefile", default="")
    ap.add_argument("--manifest", default="platform-release.json")
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.sync_makefile:
        mf_path = Path(args.sync_makefile)
        manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
        before = mf_path.read_text(encoding="utf-8")
        after = update_makefile_refs(before, manifest)
        if after != before:
            mf_path.write_text(after, encoding="utf-8")
            print(f"Updated {mf_path} refs from {args.manifest}.")
        else:
            print(f"{mf_path} already matches {args.manifest}.")
        return 0

    if args.target == "all-changed" and args.version_override:
        print("ERROR: --version-override cannot be used with --target all-changed.", file=sys.stderr)
        return 2

    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN") or ""
    if not token:
        print("ERROR: GH_TOKEN or GITHUB_TOKEN is required.", file=sys.stderr)
        return 2

    wait_sec = args.wait_releases_seconds
    if wait_sec < 0:
        wait_sec = 360 if args.apply else 0

    repos_doc = json.loads(Path(args.repos_file).read_text(encoding="utf-8"))
    lifecycle_doc: dict[str, Any] | None = None
    if args.lifecycle_file:
        lc_path = Path(args.lifecycle_file)
        if not lc_path.is_file():
            print(f"ERROR: lifecycle file not found: {lc_path}", file=sys.stderr)
            return 2
        try:
            lifecycle_doc = load_lifecycle_doc(lc_path)
        except (OSError, json.JSONDecodeError, ValueError, TypeError) as exc:
            print(f"ERROR: invalid lifecycle file {lc_path}: {exc}", file=sys.stderr)
            return 2
    else:
        inferred_lc = Path(args.repos_file).with_name("lifecycle.json")
        if inferred_lc.is_file():
            try:
                lifecycle_doc = load_lifecycle_doc(inferred_lc)
            except (OSError, json.JSONDecodeError, ValueError, TypeError) as exc:
                print(f"ERROR: invalid lifecycle file {inferred_lc}: {exc}", file=sys.stderr)
                return 2

    try:
        selected = select_repos(repos_doc, args.target, lifecycle_doc=lifecycle_doc)
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    mode = "apply" if args.apply else "dry-run"
    lines = [
        f"## Central Cut Release ({mode})",
        "",
        "| Repo | Branch | Current | Ahead | Next Tag | CI | Action |",
        "|---|---|---|---:|---|---|---|",
    ]
    tagged_repos: list[str] = []
    platform_tag = ""
    platform_version = ""
    failed = False
    self_run_id = os.environ.get("GITHUB_RUN_ID", "")

    for entry in selected:
        name = str(entry["name"])
        repo = str(entry["repo"])
        branch = str(entry.get("branch") or "main")
        component = str(entry.get("component") or "")
        tag_prefix = str(entry.get("tag_prefix") or "")

        latest_tag = _latest_published_tag(repo, token, tag_prefix=tag_prefix)
        branch_obj = github_request(f"/repos/{repo}/branches/{urllib.parse.quote(branch, safe='')}", token)
        if not branch_obj or "commit" not in branch_obj:
            lines.append(f"| `{name}` | `{branch}` | `{latest_tag or 'none'}` | ? | - | error | branch-not-found |")
            failed = True
            continue
        head_sha = str(branch_obj["commit"]["sha"])

        ahead = 0
        messages: list[str] = []
        if latest_tag:
            cmp_obj = github_request(
                f"/repos/{repo}/compare/{urllib.parse.quote(latest_tag, safe='')}...{head_sha}",
                token,
            )
            ahead = int((cmp_obj or {}).get("ahead_by") or 0)
            if component and ahead > 0:
                comp_files = [
                    str(f.get("filename") or "")
                    for f in (cmp_obj or {}).get("files") or []
                ]
                if comp_files and not any(fn.startswith(f"{component}/") for fn in comp_files):
                    ahead = 0
            messages = [
                str((c.get("commit") or {}).get("message") or "")
                for c in (cmp_obj or {}).get("commits") or []
            ]
        else:
            ahead = 1

        if ahead == 0 and not args.version_override:
            lines.append(f"| `{name}` | `{branch}` | `{latest_tag}` | 0 | - | skipped | up-to-date |")
            continue

        try:
            next_tag = compute_next_tag(
                latest_tag,
                messages,
                bump=args.bump,
                version_override=args.version_override,
                tag_prefix=tag_prefix,
            )
        except ValueError as err:
            lines.append(f"| `{name}` | `{branch}` | `{latest_tag or 'none'}` | {ahead} | invalid | skipped | `{err}` |")
            failed = True
            continue

        parity_ok, parity_note = check_version_parity(
            name,
            repo,
            head_sha,
            next_tag,
            tag_prefix,
            token,
        )
        if not parity_ok:
            lines.append(
                f"| `{name}` | `{branch}` | `{latest_tag or 'none'}` | {ahead} | `{next_tag}` | skipped | blocked ({parity_note}) |"
            )
            print(f"ERROR: version parity check failed for {name}: {parity_note}", file=sys.stderr)
            failed = True
            continue

        ci_wait = args.wait_ci_seconds if args.require_green_ci else 0
        ci_ok, ci_note = wait_for_green_ci(repo, head_sha, token, timeout_sec=ci_wait)
        if args.require_green_ci and not ci_ok:
            lines.append(
                f"| `{name}` | `{branch}` | `{latest_tag or 'none'}` | {ahead} | `{next_tag}` | fail | blocked ({ci_note}) |"
            )
            failed = True
            continue

        if not args.apply:
            lines.append(
                f"| `{name}` | `{branch}` | `{latest_tag or 'none'}` | {ahead} | `{next_tag}` | {ci_note} | would-tag `{head_sha[:12]}` |"
            )
            continue

        try:
            create_annotated_tag(repo, head_sha, next_tag, token)
            published = True
            if wait_sec > 0:
                published = wait_for_published_release(repo, next_tag, token, timeout_sec=wait_sec)
            if published:
                tagged_repos.append(f"{name}@{next_tag}")
                action_note = f"tagged `{next_tag}` (published)"
            else:
                failed = True
                action_note = f"tagged `{next_tag}` (publish-pending)"
                print(
                    f"ERROR: timed out waiting for published release {repo} {next_tag} after {wait_sec}s",
                    file=sys.stderr,
                )
            lines.append(
                f"| `{name}` | `{branch}` | `{latest_tag or 'none'}` | {ahead} | `{next_tag}` | {ci_note} | {action_note} |"
            )
        except RuntimeError as err:
            lines.append(
                f"| `{name}` | `{branch}` | `{latest_tag or 'none'}` | {ahead} | `{next_tag}` | {ci_note} | tag-failed |"
            )
            print(f"ERROR tagging {repo} {next_tag}: {err}", file=sys.stderr)
            failed = True

    if args.cut_platform_release or args.target == "platform-only":
        p_repo = args.platform_repo
        p_override = args.version_override if args.target == "platform-only" else ""
        p_tags = _published_platform_tags(p_repo, token)
        latest_ptag = _latest_platform_tag(p_tags)
        p_branch_obj = github_request(f"/repos/{p_repo}/branches/main", token)
        if not p_branch_obj or "commit" not in p_branch_obj:
            lines.append(f"| `avd-ops` | `main` | `{latest_ptag or 'none'}` | ? | - | error | branch-not-found |")
            failed = True
        else:
            p_head_sha = str(p_branch_obj["commit"]["sha"])
            p_ahead = 1
            if latest_ptag:
                p_cmp = github_request(
                    f"/repos/{p_repo}/compare/{urllib.parse.quote(latest_ptag, safe='')}...{p_head_sha}",
                    token,
                )
                p_ahead = int((p_cmp or {}).get("ahead_by") or 0)
            try:
                next_ptag, next_pver = compute_next_platform_tag(
                    p_tags,
                    version_override=p_override,
                )
            except ValueError as err:
                lines.append(
                    f"| `avd-ops` | `main` | `{latest_ptag or 'none'}` | {p_ahead} | invalid | skipped | `{err}` |"
                )
                failed = True
            else:
                p_ci_wait = args.wait_ci_seconds if args.require_green_ci else 0
                p_ci_ok, p_ci_note = wait_for_green_ci(
                    p_repo,
                    p_head_sha,
                    token,
                    timeout_sec=p_ci_wait,
                    ignore_run_id=self_run_id,
                    ignore_names={"cut"},
                )
                if args.require_green_ci and not p_ci_ok:
                    lines.append(
                        f"| `avd-ops` | `main` | `{latest_ptag or 'none'}` | {p_ahead} | `{next_ptag}` | fail | blocked ({p_ci_note}) |"
                    )
                    failed = True
                elif not args.apply:
                    lines.append(
                        f"| `avd-ops` | `main` | `{latest_ptag or 'none'}` | {p_ahead} | `{next_ptag}` | {p_ci_note} | would-tag `{p_head_sha[:12]}` |"
                    )
                elif failed:
                    lines.append(
                        f"| `avd-ops` | `main` | `{latest_ptag or 'none'}` | {p_ahead} | `{next_ptag}` | {p_ci_note} | skipped (component-failed) |"
                    )
                else:
                    try:
                        create_annotated_tag(p_repo, p_head_sha, next_ptag, token)
                        published = True
                        if wait_sec > 0:
                            published = wait_for_published_release(p_repo, next_ptag, token, timeout_sec=wait_sec)
                        if published:
                            platform_tag = next_ptag
                            platform_version = next_pver
                            tagged_repos.append(f"avd-ops@{next_ptag}")
                            action_note = f"tagged `{next_ptag}` (published)"
                        else:
                            failed = True
                            action_note = f"tagged `{next_ptag}` (publish-pending)"
                            print(
                                f"ERROR: timed out waiting for published release {p_repo} {next_ptag} after {wait_sec}s",
                                file=sys.stderr,
                            )
                        lines.append(
                            f"| `avd-ops` | `main` | `{latest_ptag or 'none'}` | {p_ahead} | `{next_ptag}` | {p_ci_note} | {action_note} |"
                        )
                    except RuntimeError as err:
                        lines.append(
                            f"| `avd-ops` | `main` | `{latest_ptag or 'none'}` | {p_ahead} | `{next_ptag}` | {p_ci_note} | tag-failed |"
                        )
                        print(f"ERROR tagging {p_repo} {next_ptag}: {err}", file=sys.stderr)
                        failed = True

    summary = "\n".join(lines) + "\n"
    print(summary)
    if args.summary_out:
        Path(args.summary_out).write_text(summary, encoding="utf-8")
    if args.github_output:
        with Path(args.github_output).open("a", encoding="utf-8") as out:
            out.write(f"tagged_count={len(tagged_repos)}\n")
            out.write(f"tagged_repos={','.join(tagged_repos)}\n")
            out.write(f"platform_tag={platform_tag}\n")
            out.write(f"platform_version={platform_version}\n")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
