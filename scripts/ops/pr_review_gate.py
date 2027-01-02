#!/usr/bin/env python3
"""Centralized advisory GitHub code review gate for avd-ops (ADR 0076, ADR 0046).

Stdlib-only helper (Guardrail 6). Runs cleanly on Windows (py -3) and Linux/Cloud Shell (python3).
Exposes four subcommands:
  - classify: Deterministic committed-diff or remote-PR classification.
  - request:  Fail-closed advisory Copilot review request with duplicate suppression.
  - triage:   Bounded check-watch + paginated GraphQL review thread triage with strict
              untrusted-input containment.
  - resolve:  Fail-closed GraphQL review thread reply and resolution helper.

Personal project, not for production, as is; not affiliated with the author's employer or Microsoft.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import secrets
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

try:
    from scripts.ops import check_hygiene
except ModuleNotFoundError:
    _OPS_DIR = str(Path(__file__).resolve().parent)
    if _OPS_DIR not in sys.path:
        sys.path.insert(0, _OPS_DIR)
    import check_hygiene  # type: ignore[no-redef]


DEFAULT_ALLOW_REPOS: tuple[str, ...] = ("avd-ops/avd-ops",)
DISABLE_ENV_VAR = "AVD_OPS_PR_REVIEW_GATE_DISABLED"
AUTO_REQUEST_ENV_VAR = "AVD_OPS_PR_REVIEW_GATE_AUTO"
REPO_SLUG_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
THREAD_ID_RE = re.compile(r"^PRRT_[A-Za-z0-9_-]+$")

COPILOT_REVIEWER_LOGINS: frozenset[str] = frozenset(
    {
        "copilot-pull-request-reviewer",
        "copilot-pull-request-reviewer[bot]",
        "app/copilot-pull-request-reviewer",
        "copilot",
    }
)

KNOWN_BOT_AUTHORS: frozenset[str] = frozenset(
    {
        "dependabot[bot]",
        "app/dependabot",
        "avd-ops-release[bot]",
        "app/avd-ops-release",
        "github-actions[bot]",
        "app/github-actions",
    }
)

SENSITIVE_PATH_PATTERNS: tuple[str, ...] = (
    ".github/workflows/**",
    ".github/hooks/**",
    "workers/**",
    "site/deploy/**",
    "site/assets/webmcp.js",
    "scripts/ops/check_hygiene.py",
    "scripts/ops/pr_review_gate.py",
    "scripts/ops/scan_issue_leaks.py",
    "scripts/privacy_check.py",
    "package.json",
    "package-lock.json",
    "sbom.spdx.json",
    "requirements*.txt",
    "**/requirements*.txt",
    "pyproject.toml",
    ".npmrc",
    "*.tf",
    "*.tfvars",
    "**/*.tf",
    "**/*.tfvars",
    ".gitmodules",
    ".gitattributes",
    "Dockerfile*",
    "**/Dockerfile*",
    "AGENTS.md",
    "CLAUDE.md",
    "GEMINI.md",
    "SECURITY.md",
    "docs/guardrails.md",
    "docs/outside-agents.md",
    ".claude/settings.json",
    ".claude/hooks/**",
    ".agents/skills.json",
)

GENERATED_EXCLUDED_PATTERNS: tuple[str, ...] = (
    "docs/knowledge/**",
    "docs/blog/**",
    "site/docs/**",
    "site/blog/**",
    "site/sitemap.xml",
    "site/releases.html",
    "site/releases-feed.xml",
    "site/data/releases.json",
    "site/data/standards/**",
    "site/data/library.json",
    "site/data/agent-readiness.json",
    "site/data/*.lock.json",
    "site/.well-known/**",
    "llms.txt",
)

_COMPILED_SENSITIVE: tuple[re.Pattern[str], ...] = tuple(
    check_hygiene.compile_glob(pat) for pat in SENSITIVE_PATH_PATTERNS
)
_COMPILED_GENERATED_EXCLUDED: tuple[re.Pattern[str], ...] = tuple(
    check_hygiene.compile_glob(pat) for pat in GENERATED_EXCLUDED_PATTERNS
)

IMPORTANT_SEVERITY_RE = re.compile(r"(?:\*\*important\*\*|\[important\]|\bimportant\b)", re.IGNORECASE)
NIT_SEVERITY_RE = re.compile(r"(?:\*\*nit\*\*|\[nit\]|\bnit\b)", re.IGNORECASE)

GRAPHQL_THREADS_QUERY = """query($owner: String!, $repo: String!, $pr: Int!, $cursor: String) {
  repository(owner: $owner, name: $repo) {
    pullRequest(number: $pr) {
      reviewThreads(first: 50, after: $cursor) {
        pageInfo {
          hasNextPage
          endCursor
        }
        nodes {
          id
          isResolved
          isOutdated
          path
          line
          originalLine
          comments(first: 20) {
            pageInfo {
              hasNextPage
              endCursor
            }
            nodes {
              author { login }
              authorAssociation
              body
              url
              createdAt
            }
          }
        }
      }
    }
  }
}"""

GRAPHQL_THREAD_REPO_QUERY = """query($threadId: ID!) {
  node(id: $threadId) {
    ... on PullRequestReviewThread {
      id
      pullRequest {
        repository {
          nameWithOwner
        }
      }
    }
  }
}"""

GRAPHQL_REPLY_THREAD_MUTATION = """mutation($threadId: ID!, $body: String!) {
  addPullRequestReviewThreadReply(input: {pullRequestReviewThreadId: $threadId, body: $body}) {
    comment {
      id
      url
    }
  }
}"""

GRAPHQL_RESOLVE_THREAD_MUTATION = """mutation($threadId: ID!) {
  resolveReviewThread(input: {threadId: $threadId}) {
    thread {
      id
      isResolved
    }
  }
}"""


class ReviewGateError(RuntimeError):
    """Fail-closed operational error for git/gh/input failures."""


def _configure_utf8_streams() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except (OSError, ValueError):
                pass


def is_copilot_reviewer(login: str | None) -> bool:
    """Return True if login matches any known GitHub Copilot reviewer identity."""
    normalized = (login or "").strip().lower()
    if not normalized:
        return False
    return normalized in COPILOT_REVIEWER_LOGINS or normalized.startswith(
        "copilot-pull-request-reviewer"
    )


def is_bot_author(login: str | None) -> bool:
    """Return True if login represents an automated/bot PR author."""
    normalized = (login or "").strip().lower()
    if not normalized:
        return False
    return (
        normalized in KNOWN_BOT_AUTHORS
        or normalized.endswith("[bot]")
        or normalized.startswith("app/")
    )


def _normalize_repo_path(raw: str) -> str:
    path = raw.strip().replace("\\", "/")
    if len(path) >= 2 and path[0] == '"' and path[-1] == '"':
        path = path[1:-1]
    while path.startswith("./"):
        path = path[2:]
    return path


def _is_sensitive_path(rel_posix: str) -> bool:
    return any(rx.match(rel_posix) for rx in _COMPILED_SENSITIVE)


def _is_generated_excluded(rel_posix: str) -> bool:
    return any(rx.match(rel_posix) for rx in _COMPILED_GENERATED_EXCLUDED)


def _split_repo(repo: str) -> tuple[str, str]:
    clean = repo.strip()
    if not REPO_SLUG_RE.match(clean):
        raise ReviewGateError(f"invalid repository slug {repo!r}; expected owner/repo")
    owner, name = clean.split("/", 1)
    return owner, name


def _run_cmd(
    cmd: list[str],
    *,
    cwd: Path | None = None,
    timeout: float = 60.0,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        cmd,
        cwd=str(cwd) if cwd is not None else None,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        check=False,
    )


def _git_rev_parse(root: Path, ref: str) -> str:
    proc = _run_cmd(["git", "-C", str(root), "rev-parse", "--verify", ref])
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout).strip() or f"exit {proc.returncode}"
        raise ReviewGateError(f"git rev-parse {ref!r} failed: {detail}")
    sha = proc.stdout.strip().splitlines()[0].strip() if proc.stdout.strip() else ""
    if not sha:
        raise ReviewGateError(f"git rev-parse {ref!r} returned empty SHA")
    return sha


def _parse_name_status_lines(output: str) -> list[tuple[list[str], str]]:
    entries: list[tuple[list[str], str]] = []
    for raw_line in output.splitlines():
        line = raw_line.rstrip("\r\n")
        if not line.strip():
            continue
        parts = line.split("\t")
        if len(parts) < 2:
            raise ReviewGateError(f"unexpected git diff --name-status line: {line!r}")
        status = parts[0].strip()
        if status.startswith(("R", "C")) and len(parts) >= 3:
            old_path = _normalize_repo_path(parts[1])
            new_path = _normalize_repo_path(parts[2])
            paths = [p for p in (old_path, new_path) if p]
            primary = new_path or old_path
            entries.append((paths, primary))
        else:
            path = _normalize_repo_path(parts[1])
            entries.append(([path] if path else [], path))
    return entries


def _parse_numstat_lines(output: str) -> tuple[int, int]:
    non_generated_diff_lines = 0
    binary_file_count = 0
    for raw_line in output.splitlines():
        line = raw_line.rstrip("\r\n")
        if not line.strip():
            continue
        parts = line.split("\t", 2)
        if len(parts) != 3:
            raise ReviewGateError(f"unexpected git diff --numstat line: {line!r}")
        added_raw, deleted_raw, path_raw = parts
        path = _normalize_repo_path(path_raw)
        if added_raw == "-" or deleted_raw == "-":
            binary_file_count += 1
            continue
        try:
            total_lines = int(added_raw) + int(deleted_raw)
        except ValueError as exc:
            raise ReviewGateError(f"invalid numstat counts in line: {line!r}") from exc
        if not _is_generated_excluded(path):
            non_generated_diff_lines += total_lines
    return non_generated_diff_lines, binary_file_count


def _build_classification_result(
    *,
    entries: list[tuple[list[str], str]],
    non_generated_diff_lines: int,
    binary_file_count: int,
    files_expected: int,
    files_observed: int,
    classification_complete: bool,
    base_sha: str,
    head_sha: str,
    auto_request: bool = False,
) -> dict[str, Any]:
    matched_files: list[str] = []
    matched_seen: set[str] = set()
    reasons: list[str] = []
    non_generated_file_count = 0
    threshold_eligible_file_count = 0

    for entry_paths, _primary in entries:
        for path in entry_paths:
            if _is_sensitive_path(path) and path not in matched_seen:
                matched_seen.add(path)
                matched_files.append(path)
                reasons.append(f"sensitive_path:{path}")

        is_generated = bool(entry_paths) and all(_is_generated_excluded(p) for p in entry_paths)
        if not is_generated:
            non_generated_file_count += 1
            if not all(p.lower().endswith(".md") for p in entry_paths):
                threshold_eligible_file_count += 1

    if not classification_complete:
        reasons.append("incomplete_file_list_fail_closed")

    review_recommended = bool(matched_files) or (not classification_complete)
    review_mode = "auto" if auto_request else "opt-in"
    request_copilot_review = review_recommended if auto_request else False
    diff_size_warning = non_generated_diff_lines > 2500

    return {
        "review_mode": review_mode,
        "review_recommended": review_recommended,
        "request_copilot_review": request_copilot_review,
        "reasons": reasons,
        "matched_files": matched_files,
        "changed_file_count": len(entries),
        "non_generated_file_count": non_generated_file_count,
        "threshold_eligible_file_count": threshold_eligible_file_count,
        "non_generated_diff_lines": non_generated_diff_lines,
        "binary_file_count": binary_file_count,
        "diff_size_warning": diff_size_warning,
        "classification_complete": classification_complete,
        "files_expected": files_expected,
        "files_observed": files_observed,
        "base_sha": base_sha,
        "head_sha": head_sha,
        "recommended_effort": "lite",
    }


def classify_local(
    root: Path,
    base: str = "origin/main",
    head: str = "HEAD",
    *,
    auto_request: bool = False,
) -> dict[str, Any]:
    """Classify committed diff base...head under root without reading working-tree state."""
    base_sha = _git_rev_parse(root, base)
    head_sha = _git_rev_parse(root, head)

    ns_proc = _run_cmd(
        ["git", "-C", str(root), "diff", "--name-status", "-M", f"{base_sha}...{head_sha}"]
    )
    if ns_proc.returncode != 0:
        detail = (ns_proc.stderr or ns_proc.stdout).strip() or f"exit {ns_proc.returncode}"
        raise ReviewGateError(f"git diff --name-status failed: {detail}")

    num_proc = _run_cmd(
        ["git", "-C", str(root), "diff", "--no-renames", "--numstat", f"{base_sha}...{head_sha}"]
    )
    if num_proc.returncode != 0:
        detail = (num_proc.stderr or num_proc.stdout).strip() or f"exit {num_proc.returncode}"
        raise ReviewGateError(f"git diff --numstat failed: {detail}")

    entries = _parse_name_status_lines(ns_proc.stdout)
    non_gen_lines, binary_count = _parse_numstat_lines(num_proc.stdout)
    observed = len(entries)
    return _build_classification_result(
        entries=entries,
        non_generated_diff_lines=non_gen_lines,
        binary_file_count=binary_count,
        files_expected=observed,
        files_observed=observed,
        classification_complete=True,
        base_sha=base_sha,
        head_sha=head_sha,
        auto_request=auto_request,
    )


def classify_pr(
    repo: str,
    pr_number: int,
    *,
    auto_request: bool = False,
) -> tuple[dict[str, Any], int]:
    """Classify a remote GitHub PR using paginated files API with fail-closed completeness."""
    owner, name = _split_repo(repo)
    repo_slug = f"{owner}/{name}"

    pr_proc = _run_cmd(
        [
            "gh",
            "pr",
            "view",
            str(pr_number),
            "--repo",
            repo_slug,
            "--json",
            "baseRefOid,headRefOid,changedFiles",
        ]
    )
    if pr_proc.returncode != 0:
        detail = (pr_proc.stderr or pr_proc.stdout).strip() or f"exit {pr_proc.returncode}"
        raise ReviewGateError(f"gh pr view failed: {detail}")

    try:
        pr_meta = json.loads(pr_proc.stdout)
    except json.JSONDecodeError as exc:
        raise ReviewGateError(f"invalid JSON from gh pr view: {exc}") from exc
    if not isinstance(pr_meta, dict):
        raise ReviewGateError("unexpected non-object JSON from gh pr view")

    base_sha = str(pr_meta.get("baseRefOid") or "")
    head_sha = str(pr_meta.get("headRefOid") or "")
    try:
        files_expected = int(pr_meta.get("changedFiles") or 0)
    except (TypeError, ValueError) as exc:
        raise ReviewGateError(f"invalid changedFiles count in gh pr view: {exc}") from exc

    files_proc = _run_cmd(
        [
            "gh",
            "api",
            "--paginate",
            "--slurp",
            f"repos/{owner}/{name}/pulls/{pr_number}/files?per_page=100",
        ]
    )
    if files_proc.returncode != 0:
        detail = (files_proc.stderr or files_proc.stdout).strip() or f"exit {files_proc.returncode}"
        raise ReviewGateError(f"gh api pulls/files failed: {detail}")

    try:
        raw_pages = json.loads(files_proc.stdout)
    except json.JSONDecodeError as exc:
        raise ReviewGateError(f"invalid JSON from gh api pulls/files: {exc}") from exc

    if not isinstance(raw_pages, list):
        raise ReviewGateError("unexpected non-list JSON from gh api pulls/files")

    if raw_pages and all(isinstance(page, list) for page in raw_pages):
        file_items: list[Any] = [item for page in raw_pages for item in page]
    else:
        file_items = raw_pages

    entries: list[tuple[list[str], str]] = []
    non_generated_diff_lines = 0
    binary_file_count = 0

    for item in file_items:
        if not isinstance(item, dict):
            raise ReviewGateError("unexpected non-object file entry from gh api pulls/files")
        filename = _normalize_repo_path(str(item.get("filename") or ""))
        prev_raw = item.get("previous_filename")
        prev_name = _normalize_repo_path(str(prev_raw)) if prev_raw else ""
        entry_paths = [p for p in (prev_name, filename) if p]
        primary = filename or prev_name
        entries.append((entry_paths, primary))

        status = str(item.get("status") or "").lower()
        additions = int(item.get("additions") or 0)
        deletions = int(item.get("deletions") or 0)
        has_patch = item.get("patch") is not None

        if not has_patch and additions == 0 and deletions == 0 and status != "renamed":
            binary_file_count += 1
        elif not (bool(entry_paths) and all(_is_generated_excluded(p) for p in entry_paths)):
            non_generated_diff_lines += additions + deletions

    files_observed = len(entries)
    classification_complete = files_observed >= files_expected
    if not classification_complete:
        print(
            f"WARNING: incomplete PR file list ({files_observed} observed < {files_expected} expected); failing closed.",
            file=sys.stderr,
        )

    result = _build_classification_result(
        entries=entries,
        non_generated_diff_lines=non_generated_diff_lines,
        binary_file_count=binary_file_count,
        files_expected=files_expected,
        files_observed=files_observed,
        classification_complete=classification_complete,
        base_sha=base_sha,
        head_sha=head_sha,
        auto_request=auto_request,
    )
    return result, (0 if classification_complete else 1)


def _classify_gh_error(stderr: str) -> str:
    lower = (stderr or "").lower()
    if any(tok in lower for tok in ("rate limit", "429", "secondary rate limit", "abuse")):
        return "failed_rate_limit"
    if any(tok in lower for tok in ("quota", "limit exceeded", "entitlement", "billing")) or (
        "copilot" in lower and ("enable" in lower or "plan" in lower)
    ):
        return "failed_entitlement_or_quota"
    if any(
        tok in lower
        for tok in ("422", "not found", "could not add", "cannot be requested", "unprocessable")
    ):
        return "failed_validation_422"
    return "failed_unknown"


def _has_pending_copilot_request(pr_data: dict[str, Any]) -> bool:
    for req in pr_data.get("reviewRequests") or []:
        if not isinstance(req, dict):
            continue
        req_login = req.get("login") or req.get("name") or req.get("slug")
        if is_copilot_reviewer(req_login):
            return True
    return False


def _has_copilot_review_for_head(pr_data: dict[str, Any]) -> bool:
    head_sha = str(pr_data.get("headRefOid") or "")
    if not head_sha:
        return False
    for rev in pr_data.get("reviews") or []:
        if not isinstance(rev, dict):
            continue
        author_login = (rev.get("author") or {}).get("login")
        if not is_copilot_reviewer(author_login):
            continue
        if (rev.get("commit") or {}).get("oid") == head_sha:
            return True
    return False


def _is_copilot_work_in_progress_timeline(owner: str, repo_name: str, pr_number: int) -> bool:
    try:
        proc = _run_cmd(
            [
                "gh",
                "api",
                "--paginate",
                "--slurp",
                f"repos/{owner}/{repo_name}/issues/{pr_number}/timeline?per_page=100",
            ]
        )
    except subprocess.TimeoutExpired as exc:
        print(
            f"WARNING: unable to inspect PR timeline for Copilot review status: timed out after {exc.timeout}s",
            file=sys.stderr,
        )
        return False
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout).strip() or f"exit {proc.returncode}"
        print(
            f"WARNING: unable to inspect PR timeline for Copilot review status: {detail}",
            file=sys.stderr,
        )
        return False
    try:
        payload = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        print(
            f"WARNING: invalid JSON from PR timeline API: {exc}",
            file=sys.stderr,
        )
        return False
    if not isinstance(payload, list):
        print(
            "WARNING: unexpected non-list JSON from PR timeline API",
            file=sys.stderr,
        )
        return False

    events: list[dict[str, Any]] = []
    for entry in payload:
        if isinstance(entry, list):
            for ev in entry:
                if isinstance(ev, dict):
                    events.append(ev)
        elif isinstance(entry, dict):
            events.append(entry)

    in_progress = False
    for ev in events:
        event_name = str(ev.get("event") or "").lower()
        if event_name == "copilot_work_started":
            in_progress = True
        elif event_name == "copilot_work_finished_failure":
            in_progress = False
        elif event_name == "review_requested":
            req_user = ev.get("requested_reviewer") or {}
            if isinstance(req_user, dict) and is_copilot_reviewer(req_user.get("login")):
                in_progress = True
        elif event_name == "review_request_removed":
            req_user = ev.get("requested_reviewer") or {}
            if isinstance(req_user, dict) and is_copilot_reviewer(req_user.get("login")):
                in_progress = False
        elif event_name == "reviewed":
            rev_user = ev.get("user") or ev.get("actor") or {}
            if isinstance(rev_user, dict) and is_copilot_reviewer(rev_user.get("login")):
                in_progress = False
    return in_progress


def _is_copilot_review_pending(
    pr_data: dict[str, Any],
    *,
    owner: str,
    repo_name: str,
    pr_number: int,
    expect_copilot_review: bool,
    check_timeline: bool,
) -> bool:
    if _has_copilot_review_for_head(pr_data):
        return False
    if _has_pending_copilot_request(pr_data):
        return True
    if expect_copilot_review:
        return True
    if check_timeline:
        return _is_copilot_work_in_progress_timeline(owner, repo_name, pr_number)
    return False


def request_review(
    *,
    repo: str,
    pr_number: int,
    allow_repos: list[str] | None = None,
    disable_flag_file: str | None = None,
) -> tuple[dict[str, Any], int]:
    """Advisory, fail-closed Copilot PR review request with duplicate suppression."""
    def _resp(
        outcome: str,
        *,
        requested: bool = False,
        head_sha: str = "",
        review_state: str = "none",
        detail: str = "",
    ) -> tuple[dict[str, Any], int]:
        return (
            {
                "repo": repo,
                "pr": pr_number,
                "outcome": outcome,
                "requested": requested,
                "head_sha": head_sha,
                "review_state": review_state,
                "detail": detail,
            },
            0,
        )

    env_disabled = os.environ.get(DISABLE_ENV_VAR, "").strip().lower() in {"1", "true", "yes"}
    file_disabled = bool(disable_flag_file and Path(disable_flag_file).exists())
    if env_disabled or file_disabled:
        return _resp(
            "skipped_disabled",
            detail="Kill switch active; Copilot review request skipped.",
        )

    allowed = {
        r.strip().lower()
        for r in (allow_repos if allow_repos else list(DEFAULT_ALLOW_REPOS))
        if r.strip()
    }
    if not REPO_SLUG_RE.match(repo.strip()) or repo.strip().lower() not in allowed:
        return _resp(
            "skipped_repo_not_allowed",
            detail=f"Repository {repo!r} is not in allowlist.",
        )

    vis_proc = _run_cmd(["gh", "repo", "view", repo, "--json", "visibility"])
    if vis_proc.returncode != 0:
        detail = (vis_proc.stderr or vis_proc.stdout).strip() or f"exit {vis_proc.returncode}"
        print(f"WARNING: unable to verify repo visibility for {repo}: {detail}", file=sys.stderr)
        return _resp("skipped_non_public_repo", detail=f"Visibility check failed: {detail}")

    try:
        vis_data = json.loads(vis_proc.stdout)
    except json.JSONDecodeError as exc:
        print(f"WARNING: invalid JSON from gh repo view for {repo}: {exc}", file=sys.stderr)
        return _resp("skipped_non_public_repo", detail="Invalid visibility JSON response.")

    visibility = str((vis_data or {}).get("visibility") or "").upper()
    if visibility != "PUBLIC":
        return _resp(
            "skipped_non_public_repo",
            detail=f"Repository visibility is {visibility or 'UNKNOWN'}; only PUBLIC repos allowed.",
        )

    pr_proc = _run_cmd(
        [
            "gh",
            "pr",
            "view",
            str(pr_number),
            "--repo",
            repo,
            "--json",
            "state,isDraft,author,headRefOid,reviewRequests,reviews",
        ]
    )
    if pr_proc.returncode != 0:
        err_text = (pr_proc.stderr or pr_proc.stdout).strip()
        outcome = _classify_gh_error(err_text)
        print(f"WARNING: gh pr view failed ({outcome}): {err_text}", file=sys.stderr)
        return _resp(outcome, detail=err_text or f"gh pr view exited {pr_proc.returncode}")

    try:
        pr_data = json.loads(pr_proc.stdout)
    except json.JSONDecodeError as exc:
        print(f"WARNING: invalid JSON from gh pr view: {exc}", file=sys.stderr)
        return _resp("failed_unknown", detail=f"Invalid PR metadata JSON: {exc}")

    if not isinstance(pr_data, dict):
        return _resp("failed_unknown", detail="Unexpected non-object PR metadata JSON.")

    head_sha = str(pr_data.get("headRefOid") or "")
    state = str(pr_data.get("state") or "").upper()
    if state != "OPEN":
        return _resp(
            "skipped_closed",
            head_sha=head_sha,
            detail=f"PR state is {state or 'UNKNOWN'}.",
        )

    if bool(pr_data.get("isDraft")):
        return _resp("skipped_draft", head_sha=head_sha, detail="PR is a draft.")

    author_login = str((pr_data.get("author") or {}).get("login") or "")
    if is_bot_author(author_login):
        return _resp(
            "skipped_bot_author",
            head_sha=head_sha,
            detail=f"PR author {author_login!r} is a bot account.",
        )

    if _has_pending_copilot_request(pr_data):
        return _resp(
            "skipped_already_requested",
            head_sha=head_sha,
            review_state="already_requested",
            detail="Copilot review request is already pending.",
        )

    copilot_reviews = [
        rev
        for rev in (pr_data.get("reviews") or [])
        if isinstance(rev, dict)
        and is_copilot_reviewer((rev.get("author") or {}).get("login"))
    ]
    if copilot_reviews:
        on_current_head = any(
            head_sha and ((rev.get("commit") or {}).get("oid") == head_sha)
            for rev in copilot_reviews
        )
        review_state = (
            "already_reviewed_current_head"
            if on_current_head
            else "already_reviewed_stale_head"
        )
        return _resp(
            "skipped_already_reviewed",
            head_sha=head_sha,
            review_state=review_state,
            detail="Copilot has already reviewed this PR (best-effort duplicate suppression).",
        )

    edit_proc = _run_cmd(
        ["gh", "pr", "edit", str(pr_number), "--repo", repo, "--add-reviewer", "@copilot"]
    )
    if edit_proc.returncode == 0:
        return _resp(
            "requested",
            requested=True,
            head_sha=head_sha,
            review_state="none",
            detail="Requested advisory Copilot code review.",
        )

    err_text = (edit_proc.stderr or edit_proc.stdout).strip()
    outcome = _classify_gh_error(err_text)
    print(f"WARNING: advisory Copilot review request failed ({outcome}): {err_text}", file=sys.stderr)
    return _resp(
        outcome,
        requested=False,
        head_sha=head_sha,
        review_state="none",
        detail=err_text or f"gh pr edit exited {edit_proc.returncode}",
    )


def _fetch_pr_view_triage(repo: str, pr_number: int) -> dict[str, Any]:
    proc = _run_cmd(
        [
            "gh",
            "pr",
            "view",
            str(pr_number),
            "--repo",
            repo,
            "--json",
            "state,headRefOid,mergeStateStatus,reviewRequests,reviews,statusCheckRollup",
        ]
    )
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout).strip() or f"exit {proc.returncode}"
        raise ReviewGateError(f"gh pr view failed: {detail}")
    try:
        data = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise ReviewGateError(f"invalid JSON from gh pr view: {exc}") from exc
    if not isinstance(data, dict):
        raise ReviewGateError("unexpected non-object JSON from gh pr view")
    return data


def _summarize_checks(rollup: Any) -> dict[str, Any]:
    if isinstance(rollup, dict):
        contexts = ((rollup.get("contexts") or {}).get("nodes")) or []
    elif isinstance(rollup, list):
        contexts = rollup
    else:
        contexts = []

    passed = 0
    failed = 0
    pending = 0
    failed_names: list[str] = []
    pending_names: list[str] = []

    for item in contexts:
        if not isinstance(item, dict):
            continue
        typename = str(item.get("__typename") or "")
        if typename == "StatusContext" or ("context" in item and "status" not in item):
            name = str(item.get("context") or item.get("name") or "unnamed-status")
            state = str(item.get("state") or "").upper()
            if state == "SUCCESS":
                passed += 1
            elif state in {"PENDING", "EXPECTED", ""}:
                pending += 1
                pending_names.append(name)
            else:
                failed += 1
                failed_names.append(name)
        else:
            name = str(item.get("name") or "unnamed-check")
            status = str(item.get("status") or "").upper()
            conclusion = str(item.get("conclusion") or "").upper()
            if status != "COMPLETED" or not conclusion:
                pending += 1
                pending_names.append(name)
            elif conclusion in {"SUCCESS", "NEUTRAL", "SKIPPED"}:
                passed += 1
            else:
                failed += 1
                failed_names.append(name)

    return {
        "total": passed + failed + pending,
        "passed": passed,
        "failed": failed,
        "pending": pending,
        "failed_names": failed_names,
        "pending_names": pending_names,
    }


def _neutralize_fences(text: str) -> str:
    return text.replace("```", "'''")


def _neutralize_wrapper_tokens(text: str, nonce: str) -> str:
    cleaned = text.replace("UNTRUSTED_PR_REVIEW_DATA", "UNTRUSTED_PR_REVIEW_DATA_ESCAPED")
    if nonce:
        cleaned = cleaned.replace(nonce, "[REDACTED_NONCE]")
    return cleaned


def _truncate_utf8_boundary(text: str, max_bytes: int) -> tuple[str, bool]:
    """Truncate text on a valid UTF-8 codepoint boundary to <= max_bytes."""
    if max_bytes <= 0:
        return ("", bool(text))
    encoded = text.encode("utf-8")
    if len(encoded) <= max_bytes:
        return (text, False)

    suffix = "..."
    suffix_bytes = len(suffix.encode("utf-8"))
    if max_bytes <= suffix_bytes:
        budget = max_bytes
        suffix_to_use = ""
    else:
        budget = max_bytes - suffix_bytes
        suffix_to_use = suffix

    out_chars: list[str] = []
    used = 0
    for ch in text:
        ch_len = len(ch.encode("utf-8"))
        if used + ch_len > budget:
            break
        out_chars.append(ch)
        used += ch_len
    return ("".join(out_chars) + suffix_to_use, True)


def _classify_thread_severity(sanitized_body: str) -> str:
    if IMPORTANT_SEVERITY_RE.search(sanitized_body):
        return "Important"
    if NIT_SEVERITY_RE.search(sanitized_body):
        return "Nit"
    return "Unclassified"


def _fetch_review_threads_graphql(
    *,
    owner: str,
    repo_name: str,
    pr_number: int,
    max_thread_pages: int,
) -> tuple[list[dict[str, Any]], bool]:
    all_nodes: list[dict[str, Any]] = []
    cursor: str | None = None
    threads_complete = True

    for _ in range(max_thread_pages):
        cmd = [
            "gh",
            "api",
            "graphql",
            "-f",
            f"query={GRAPHQL_THREADS_QUERY}",
            "-f",
            f"owner={owner}",
            "-f",
            f"repo={repo_name}",
            "-F",
            f"pr={pr_number}",
        ]
        if cursor is not None:
            cmd.extend(["-f", f"cursor={cursor}"])

        proc = _run_cmd(cmd)
        if proc.returncode != 0:
            detail = (proc.stderr or proc.stdout).strip() or f"exit {proc.returncode}"
            raise ReviewGateError(f"gh api graphql failed: {detail}")

        try:
            payload = json.loads(proc.stdout)
        except json.JSONDecodeError as exc:
            raise ReviewGateError(f"invalid JSON from gh api graphql: {exc}") from exc

        if not isinstance(payload, dict):
            raise ReviewGateError("unexpected non-object JSON from gh api graphql")
        if payload.get("errors") and not payload.get("data"):
            raise ReviewGateError(f"GraphQL error: {payload['errors']}")

        pr_obj = (
            ((payload.get("data") or {}).get("repository") or {}).get("pullRequest") or {}
        )
        threads_obj = pr_obj.get("reviewThreads") or {}
        nodes = threads_obj.get("nodes") or []
        for node in nodes:
            if isinstance(node, dict):
                all_nodes.append(node)

        page_info = threads_obj.get("pageInfo") or {}
        has_next = bool(page_info.get("hasNextPage"))
        end_cursor = page_info.get("endCursor")
        if not has_next:
            threads_complete = True
            break
        if not end_cursor:
            threads_complete = False
            break
        cursor = str(end_cursor)
    else:
        threads_complete = False

    return all_nodes, threads_complete


def _sanitize_external_field(value: Any, nonce: str, flags_acc: list[str]) -> str:
    raw = "" if value is None else str(value)
    redacted, flags = check_hygiene.scan_and_redact_untrusted_text(raw)
    flags_acc.extend(flags)
    return _neutralize_wrapper_tokens(redacted, nonce)


def triage_pr(
    *,
    repo: str,
    pr_number: int,
    poll_timeout: float = 135.0,
    poll_interval: float = 45.0,
    no_poll: bool = False,
    watch_checks: bool = False,
    checks_timeout: float = 600.0,
    expect_copilot_review: bool = False,
    max_threads: int = 25,
    max_excerpt_bytes: int = 500,
    max_thread_pages: int = 5,
) -> tuple[dict[str, Any], int]:
    """Optionally watch checks, bounded-poll Copilot, and triage unresolved review threads."""
    owner, repo_name = _split_repo(repo)
    repo_slug = f"{owner}/{repo_name}"

    if max_threads < 0:
        raise ReviewGateError("--max-threads must be >= 0")
    if max_excerpt_bytes < 1:
        raise ReviewGateError("--max-excerpt-bytes must be >= 1")
    if max_thread_pages < 1:
        raise ReviewGateError("--max-thread-pages must be >= 1")

    watch_exit_code: int | None = None
    watch_timed_out = False
    if watch_checks:
        try:
            wproc = _run_cmd(
                [
                    "gh",
                    "pr",
                    "checks",
                    str(pr_number),
                    "--repo",
                    repo_slug,
                    "--watch",
                    "--interval",
                    "10",
                ],
                timeout=checks_timeout,
            )
            watch_exit_code = wproc.returncode
        except subprocess.TimeoutExpired:
            watch_exit_code = 124
            watch_timed_out = True
            print(
                f"WARNING: gh pr checks --watch timed out after {checks_timeout}s",
                file=sys.stderr,
            )

    pr_data = _fetch_pr_view_triage(repo_slug, pr_number)
    should_poll = (not no_poll) and (poll_timeout > 0)
    copilot_pending = _is_copilot_review_pending(
        pr_data,
        owner=owner,
        repo_name=repo_name,
        pr_number=pr_number,
        expect_copilot_review=expect_copilot_review,
        check_timeline=should_poll,
    )
    review_pending_timeout = False

    if copilot_pending and should_poll:
        deadline = time.monotonic() + poll_timeout
        while copilot_pending:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                review_pending_timeout = True
                print(
                    "WARNING: Copilot review still pending after bounded poll deadline; "
                    "late Copilot reviews can arrive after merge-readiness checks.",
                    file=sys.stderr,
                )
                break
            sleep_for = min(max(0.0, poll_interval), remaining)
            time.sleep(sleep_for)
            pr_data = _fetch_pr_view_triage(repo_slug, pr_number)
            copilot_pending = _is_copilot_review_pending(
                pr_data,
                owner=owner,
                repo_name=repo_name,
                pr_number=pr_number,
                expect_copilot_review=expect_copilot_review,
                check_timeline=True,
            )

    all_threads, threads_complete = _fetch_review_threads_graphql(
        owner=owner,
        repo_name=repo_name,
        pr_number=pr_number,
        max_thread_pages=max_thread_pages,
    )

    unresolved_threads = [t for t in all_threads if not bool(t.get("isResolved"))]
    comments_complete = True
    for thread in unresolved_threads:
        comments_obj = thread.get("comments") or {}
        if bool((comments_obj.get("pageInfo") or {}).get("hasNextPage")):
            comments_complete = False

    unresolved_observed = len(unresolved_threads)
    displayed_raw = unresolved_threads[:max_threads]
    unresolved_displayed = len(displayed_raw)
    unresolved_omitted = max(0, unresolved_observed - unresolved_displayed)
    truncated = (not threads_complete) or (not comments_complete) or (unresolved_omitted > 0)

    nonce = secrets.token_hex(8)
    groups: dict[str, list[dict[str, Any]]] = {
        "Important": [],
        "Unclassified": [],
        "Nit": [],
    }

    for thread in displayed_raw:
        thread_flags: list[str] = []
        comments_obj = thread.get("comments") or {}
        comments_truncated = bool((comments_obj.get("pageInfo") or {}).get("hasNextPage"))
        comment_nodes = [
            node for node in (comments_obj.get("nodes") or []) if isinstance(node, dict)
        ]

        primary_comment = comment_nodes[0] if comment_nodes else {}
        raw_author = (primary_comment.get("author") or {}).get("login")
        raw_assoc = primary_comment.get("authorAssociation")
        raw_url = primary_comment.get("url")
        raw_path = thread.get("path")

        # Exact 5-step sanitization order:
        # 1. JSON already parsed strictly in Python.
        # 2. Scan & redact ALL external fields via check_hygiene.scan_and_redact_untrusted_text.
        safe_path = _sanitize_external_field(raw_path, nonce, thread_flags)
        safe_author = _sanitize_external_field(raw_author, nonce, thread_flags)
        safe_assoc = _sanitize_external_field(raw_assoc, nonce, thread_flags)
        safe_url = _sanitize_external_field(raw_url, nonce, thread_flags)

        sanitized_bodies: list[str] = []
        for idx, cnode in enumerate(comment_nodes):
            if idx > 0:
                _sanitize_external_field((cnode.get("author") or {}).get("login"), nonce, thread_flags)
                _sanitize_external_field(cnode.get("authorAssociation"), nonce, thread_flags)
                _sanitize_external_field(cnode.get("url"), nonce, thread_flags)
            cbody = _sanitize_external_field(cnode.get("body"), nonce, thread_flags)
            if cbody:
                sanitized_bodies.append(cbody)

        combined_body = "\n---\n".join(sanitized_bodies)

        # 3. Neutralize triple-backtick fences (including ```suggestion).
        fences_neutralized = _neutralize_fences(combined_body)

        # 4. Truncate on valid UTF-8 character boundary within max_excerpt_bytes.
        excerpt_body, excerpt_truncated = _truncate_utf8_boundary(
            fences_neutralized, max_excerpt_bytes
        )

        # 5. Wrap rendered excerpt in per-run random nonce delimiter.
        wrapped_excerpt = (
            f"<<<UNTRUSTED_PR_REVIEW_DATA_{nonce}\n"
            f"{excerpt_body}\n"
            f"</UNTRUSTED_PR_REVIEW_DATA_{nonce}>>>"
        )

        severity = _classify_thread_severity(fences_neutralized)
        deduped_flags = list(dict.fromkeys(thread_flags))
        line_no = thread.get("line") if thread.get("line") is not None else thread.get("originalLine")

        groups[severity].append(
            {
                "id": str(thread.get("id") or ""),
                "severity": severity,
                "author": safe_author,
                "author_association": safe_assoc,
                "path": safe_path,
                "line": line_no,
                "is_outdated": bool(thread.get("isOutdated")),
                "url": safe_url,
                "hygiene_flags": deduped_flags,
                "comments_count": len(comment_nodes),
                "comments_truncated": comments_truncated,
                "excerpt_truncated": excerpt_truncated,
                "excerpt": wrapped_excerpt,
            }
        )

    checks_summary = _summarize_checks(pr_data.get("statusCheckRollup"))
    result = {
        "repo": repo_slug,
        "pr": pr_number,
        "state": str(pr_data.get("state") or ""),
        "head_sha": str(pr_data.get("headRefOid") or ""),
        "merge_state_status": str(pr_data.get("mergeStateStatus") or "UNKNOWN"),
        "checks_summary": checks_summary,
        "watch_checks_enabled": watch_checks,
        "watch_exit_code": watch_exit_code,
        "watch_timed_out": watch_timed_out,
        "copilot_review_pending": copilot_pending,
        "review_pending_timeout": review_pending_timeout,
        "threads_complete": threads_complete,
        "comments_complete": comments_complete,
        "unresolved_observed": unresolved_observed,
        "unresolved_displayed": unresolved_displayed,
        "unresolved_omitted": unresolved_omitted,
        "truncated": truncated,
        "untrusted_data_nonce": nonce,
        "group_counts": {
            "Important": len(groups["Important"]),
            "Unclassified": len(groups["Unclassified"]),
            "Nit": len(groups["Nit"]),
        },
        "groups": groups,
    }

    rc = 0
    if watch_checks and watch_exit_code is not None and watch_exit_code != 0:
        rc = watch_exit_code
    return result, rc


def _run_graphql_mutation(
    cmd: list[str],
    *,
    action: str,
) -> dict[str, Any]:
    proc = _run_cmd(cmd)
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout).strip() or f"exit {proc.returncode}"
        raise ReviewGateError(f"gh api graphql {action} failed: {detail}")
    try:
        payload = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise ReviewGateError(f"invalid JSON from gh api graphql {action}: {exc}") from exc
    if not isinstance(payload, dict):
        raise ReviewGateError(f"unexpected non-object JSON from gh api graphql {action}")
    if payload.get("errors"):
        raise ReviewGateError(f"GraphQL {action} error: {payload['errors']}")
    return payload


def resolve_review_thread(
    *,
    repo: str,
    thread_id: str,
    reply: str | None = None,
    allow_repos: list[str] | None = None,
) -> tuple[dict[str, Any], int]:
    """Optionally reply to and resolve a PR review thread via fail-closed GraphQL mutations."""
    owner, name = _split_repo(repo)
    repo_slug = f"{owner}/{name}"
    allowed = {
        r.strip().lower()
        for r in (allow_repos if allow_repos else list(DEFAULT_ALLOW_REPOS))
        if r.strip()
    }
    if repo_slug.lower() not in allowed:
        raise ReviewGateError(f"repository {repo_slug!r} is not in allowlist")

    clean_thread_id = (thread_id or "").strip()
    if not THREAD_ID_RE.match(clean_thread_id):
        raise ReviewGateError(
            f"invalid review thread ID {thread_id!r}; expected PRRT_<id>"
        )

    clean_reply: str | None = None
    if reply is not None:
        clean_reply = reply.strip()
        if not clean_reply:
            raise ReviewGateError("--reply must be non-empty when provided")

    verify_payload = _run_graphql_mutation(
        [
            "gh",
            "api",
            "graphql",
            "-f",
            f"query={GRAPHQL_THREAD_REPO_QUERY}",
            "-f",
            f"threadId={clean_thread_id}",
        ],
        action="verifyReviewThreadRepo",
    )
    node = (verify_payload.get("data") or {}).get("node") or {}
    pr_obj = node.get("pullRequest") or {} if isinstance(node, dict) else {}
    repo_obj = pr_obj.get("repository") or {} if isinstance(pr_obj, dict) else {}
    actual_repo = str(repo_obj.get("nameWithOwner") or "").strip() if isinstance(repo_obj, dict) else ""
    if not actual_repo:
        raise ReviewGateError(
            f"could not resolve repository ownership for thread {clean_thread_id!r}"
        )
    if actual_repo.lower() != repo_slug.lower():
        raise ReviewGateError(
            f"thread {clean_thread_id!r} belongs to {actual_repo!r}, not {repo_slug!r}"
        )

    reply_url = ""
    if clean_reply is not None:
        reply_payload = _run_graphql_mutation(
            [
                "gh",
                "api",
                "graphql",
                "-f",
                f"query={GRAPHQL_REPLY_THREAD_MUTATION}",
                "-f",
                f"threadId={clean_thread_id}",
                "-f",
                f"body={clean_reply}",
            ],
            action="addPullRequestReviewThreadReply",
        )
        comment = (
            (
                ((reply_payload.get("data") or {}).get("addPullRequestReviewThreadReply") or {})
            ).get("comment")
            or {}
        )
        if not isinstance(comment, dict) or not comment.get("id"):
            raise ReviewGateError(
                "GraphQL addPullRequestReviewThreadReply returned no comment id"
            )
        reply_url = str(comment.get("url") or "")

    resolve_payload = _run_graphql_mutation(
        [
            "gh",
            "api",
            "graphql",
            "-f",
            f"query={GRAPHQL_RESOLVE_THREAD_MUTATION}",
            "-f",
            f"threadId={clean_thread_id}",
        ],
        action="resolveReviewThread",
    )
    thread = (
        (((resolve_payload.get("data") or {}).get("resolveReviewThread") or {})).get("thread")
        or {}
    )
    if not isinstance(thread, dict) or not bool(thread.get("isResolved")):
        raise ReviewGateError("GraphQL resolveReviewThread did not confirm isResolved=true")

    return (
        {
            "repo": repo_slug,
            "thread_id": clean_thread_id,
            "replied": clean_reply is not None,
            "resolved": True,
            "reply_url": reply_url,
        },
        0,
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    subparsers = parser.add_subparsers(dest="subcommand", required=True)

    p_classify = subparsers.add_parser(
        "classify",
        help="Classify committed local diff or remote PR files for advisory review.",
    )
    p_classify.add_argument("--root", default=".", help="Git repository root for local mode.")
    p_classify.add_argument("--base", default="origin/main", help="Base ref for local diff.")
    p_classify.add_argument("--head", default="HEAD", help="Head ref for local diff.")
    p_classify.add_argument("--pr", type=int, default=None, help="PR number for remote mode.")
    p_classify.add_argument("--repo", default="", help="owner/repo (required with --pr).")
    p_classify.add_argument(
        "--auto-request",
        action="store_true",
        help=(
            "Enable automatic request_copilot_review=true for trust-boundary diffs "
            f"(default is opt-in; also enabled via {AUTO_REQUEST_ENV_VAR}=1)."
        ),
    )

    p_request = subparsers.add_parser(
        "request",
        help="Request advisory GitHub Copilot PR review with fail-closed scope and duplicate checks.",
    )
    p_request.add_argument("--pr", type=int, required=True, help="Pull request number.")
    p_request.add_argument("--repo", required=True, help="Target owner/repo slug.")
    p_request.add_argument(
        "--allow-repo",
        action="append",
        default=None,
        help="Allowed owner/repo slug (repeatable; defaults to avd-ops/avd-ops).",
    )
    p_request.add_argument(
        "--disable-flag-file",
        default=None,
        help="Optional kill-switch file path; skips request when present.",
    )

    p_triage = subparsers.add_parser(
        "triage",
        help="Watch checks (optional), bounded-poll Copilot, and triage unresolved PR review threads.",
    )
    p_triage.add_argument("--pr", type=int, required=True, help="Pull request number.")
    p_triage.add_argument("--repo", required=True, help="Target owner/repo slug.")
    p_triage.add_argument("--poll-timeout", type=float, default=135.0, help="Max poll seconds.")
    p_triage.add_argument("--poll-interval", type=float, default=45.0, help="Seconds between polls.")
    p_triage.add_argument("--no-poll", action="store_true", help="Do not poll pending Copilot reviews.")
    p_triage.add_argument(
        "--watch-checks",
        action="store_true",
        help="Run bounded gh pr checks --watch before triage and preserve non-zero check exit code.",
    )
    p_triage.add_argument("--checks-timeout", type=float, default=600.0, help="Max watch-checks seconds.")
    p_triage.add_argument(
        "--expect-copilot-review",
        action="store_true",
        help="Treat Copilot review as pending until a Copilot review lands on head_sha (or bounded poll times out), covering GitHub's mid-review window when reviewRequests is cleared.",
    )
    p_triage.add_argument("--max-threads", type=int, default=25, help="Max unresolved threads rendered.")
    p_triage.add_argument("--max-excerpt-bytes", type=int, default=500, help="Max UTF-8 excerpt bytes.")
    p_triage.add_argument("--max-thread-pages", type=int, default=5, help="Max GraphQL thread pages.")

    p_resolve = subparsers.add_parser(
        "resolve",
        help="Optionally reply to and resolve a PR review thread via GraphQL (-f safe args).",
    )
    p_resolve.add_argument("--repo", required=True, help="Target owner/repo slug.")
    p_resolve.add_argument("--thread-id", required=True, help="GraphQL review thread ID (PRRT_...).")
    p_resolve.add_argument("--reply", default=None, help="Optional evidence-backed reply body.")
    p_resolve.add_argument(
        "--allow-repo",
        action="append",
        default=None,
        help="Allowed owner/repo slug (repeatable; defaults to avd-ops/avd-ops).",
    )

    return parser


def main(argv: list[str] | None = None) -> int:
    _configure_utf8_streams()
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if args.subcommand == "classify":
            auto_request = bool(args.auto_request) or (
                os.environ.get(AUTO_REQUEST_ENV_VAR, "").strip().lower() in {"1", "true", "yes"}
            )
            if args.pr is not None:
                if not args.repo.strip():
                    parser.error("--repo is required when --pr is specified")
                payload, rc = classify_pr(args.repo, args.pr, auto_request=auto_request)
            else:
                payload = classify_local(
                    Path(args.root).resolve(),
                    base=args.base,
                    head=args.head,
                    auto_request=auto_request,
                )
                rc = 0
            print(json.dumps(payload, indent=2, ensure_ascii=False))
            return rc

        if args.subcommand == "request":
            payload, rc = request_review(
                repo=args.repo,
                pr_number=args.pr,
                allow_repos=args.allow_repo,
                disable_flag_file=args.disable_flag_file,
            )
            print(json.dumps(payload, indent=2, ensure_ascii=False))
            return rc

        if args.subcommand == "triage":
            payload, rc = triage_pr(
                repo=args.repo,
                pr_number=args.pr,
                poll_timeout=args.poll_timeout,
                poll_interval=args.poll_interval,
                no_poll=args.no_poll,
                watch_checks=args.watch_checks,
                checks_timeout=args.checks_timeout,
                expect_copilot_review=args.expect_copilot_review,
                max_threads=args.max_threads,
                max_excerpt_bytes=args.max_excerpt_bytes,
                max_thread_pages=args.max_thread_pages,
            )
            print(json.dumps(payload, indent=2, ensure_ascii=False))
            return rc

        if args.subcommand == "resolve":
            payload, rc = resolve_review_thread(
                repo=args.repo,
                thread_id=args.thread_id,
                reply=args.reply,
                allow_repos=args.allow_repo,
            )
            print(json.dumps(payload, indent=2, ensure_ascii=False))
            return rc
    except ReviewGateError as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 1

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
