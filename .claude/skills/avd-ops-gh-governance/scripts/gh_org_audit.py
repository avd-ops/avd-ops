#!/usr/bin/env python3
"""Static and online GitHub governance, Dependabot/SBOM, and workflow durability audit.

Stdlib-only helper (Guardrail 6). Offline by default; pass --online to include GitHub API
settings, rulesets, labels, rate-limit, and failing Dependabot PR checks.
Personal project, not for production, as is; not affiliated with the author's employer or Microsoft.
"""

from __future__ import annotations

import argparse
import fnmatch
import importlib.util
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
from collections.abc import Callable
from pathlib import Path
from typing import Any

REST_URL = "https://api.github.com"
PR_HEAD_REF_RE = re.compile(r"(?:pull_request\.head|head_ref)")
SHA40_RE = re.compile(r"^[0-9a-fA-F]{40}$")
DOCKER_SHA_RE = re.compile(r"^docker://.+@sha256:[0-9a-f]{64}$")
REQUIRED_LABELS = ("no-kb", "handoff")
EXPECTED_TAG_SAMPLES: dict[str, tuple[tuple[str, str], ...]] = {
    "avd-ops": (
        ("platform-v*", "refs/tags/platform-v2027.01.0"),
        ("pe-v*", "refs/tags/pe-v1.0.0"),
        ("ds-v*", "refs/tags/ds-v1.0.0"),
    ),
    "avd-inspect": (
        ("v*", "refs/tags/v1.0.0"),
    ),
    "avd-toolkit": (
        ("standards/v*", "refs/tags/standards/v1.0.0"),
        ("deploy/v*", "refs/tags/deploy/v1.0.0"),
        ("benchmark/v*", "refs/tags/benchmark/v1.0.0"),
        ("workbench/v*", "refs/tags/workbench/v1.0.0"),
    ),
}
_HYGIENE_SCRIPT = Path(__file__).resolve().parents[4] / "scripts" / "ops" / "check_hygiene.py"
_HYGIENE_MOD_CACHE: dict[Path, Any] = {}


def _load_hygiene_module(repo_dir: Path | None = None) -> Any | None:
    candidates = [_HYGIENE_SCRIPT]
    if repo_dir is not None:
        candidates.append(repo_dir / "scripts" / "ops" / "check_hygiene.py")
    for path in candidates:
        resolved = path.resolve()
        if resolved in _HYGIENE_MOD_CACHE:
            return _HYGIENE_MOD_CACHE[resolved]
        if resolved.is_file():
            spec = importlib.util.spec_from_file_location("_avd_ops_check_hygiene", resolved)
            if spec is not None and spec.loader is not None:
                mod = importlib.util.module_from_spec(spec)
                sys.modules[spec.name] = mod
                spec.loader.exec_module(mod)
                _HYGIENE_MOD_CACHE[resolved] = mod
                return mod
    return None


_REQUIRED_DEPENDABOT_GUARDS = frozenset({"actor", "pr_user", "same_repo"})


def _satisfied_dependabot_guards(node: Any, hygiene_mod: Any) -> frozenset[str]:
    """Return the Dependabot pull_request_target guard IDs guaranteed on all truthy AST paths."""
    if isinstance(node, hygiene_mod._AstOr):
        if not node.children:
            return frozenset()
        common: set[str] | None = None
        for child in node.children:
            child_guards = set(_satisfied_dependabot_guards(child, hygiene_mod))
            common = child_guards if common is None else (common & child_guards)
        return frozenset(common or ())
    if isinstance(node, hygiene_mod._AstAnd):
        found: set[str] = set()
        for child in node.children:
            found.update(_satisfied_dependabot_guards(child, hygiene_mod))
        return frozenset(found)
    if isinstance(node, hygiene_mod._AstNot):
        return frozenset()
    if isinstance(node, hygiene_mod._AstCmp) and node.op == "==":
        for left, right in ((node.left, node.right), (node.right, node.left)):
            if isinstance(left, hygiene_mod._AstIdent) and isinstance(right, hygiene_mod._AstStr):
                ident = left.name.lower()
                if ident == "github.actor" and right.value == "dependabot[bot]":
                    return frozenset({"actor"})
                if ident == "github.event.pull_request.user.login" and right.value == "dependabot[bot]":
                    return frozenset({"pr_user"})
        if isinstance(node.left, hygiene_mod._AstIdent) and isinstance(node.right, hygiene_mod._AstIdent):
            pair = {node.left.name.lower(), node.right.name.lower()}
            if pair == {"github.event.pull_request.head.repo.full_name", "github.repository"}:
                return frozenset({"same_repo"})
    return frozenset()


def _is_safe_pull_request_target_job(job: Any, top_permissions: Any = None) -> bool:
    checks_out_pr_head = any(
        co.ref_expr and PR_HEAD_REF_RE.search(co.ref_expr)
        for co in job.checkouts
    )
    if checks_out_pr_head:
        return False
    runs_auto_merge = any(
        step.run_text and "scripts/kb/auto_merge.py" in step.run_text
        for step in job.steps
    )
    if runs_auto_merge:
        return True
    if top_permissions is None or not getattr(top_permissions, "is_empty", False):
        return False
    if not job.if_expr:
        return False
    hygiene_mod = _load_hygiene_module()
    if hygiene_mod is None:
        return False
    stripped = hygiene_mod._strip_outer_gha_wrapper(job.if_expr)
    if not stripped or len(stripped) > hygiene_mod.MAX_EXPR_LENGTH:
        return False
    try:
        tokens = hygiene_mod._tokenize_gha_expr(stripped)
        if not tokens:
            return False
        ast = hygiene_mod._GhaExprParser(tokens).parse()
    except hygiene_mod._ExprParseError:
        return False
    return _REQUIRED_DEPENDABOT_GUARDS <= _satisfied_dependabot_guards(ast, hygiene_mod)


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
    wf_files = sorted(list(wf_dir.glob("*.yml")) + list(wf_dir.glob("*.yaml")))
    hygiene_mod = _load_hygiene_module(repo_dir) if wf_files else None

    for wf_path in wf_files:
        rel = f".github/workflows/{wf_path.name}"
        if hygiene_mod is None:
            try:
                raw_text = wf_path.read_text(encoding="utf-8", errors="replace")
                if "check-sbom-sync: true" in raw_text:
                    saw_sbom_sync = True
            except OSError:
                pass
            findings.append(
                {
                    "repo": repo_name,
                    "severity": "warn",
                    "check": "workflow-parser-unavailable",
                    "detail": f"{rel}: unable to locate scripts/ops/check_hygiene.py for workflow audit",
                }
            )
            continue

        try:
            raw = wf_path.read_bytes()
            if b"\x00" in raw:
                raise ValueError("workflow contains NUL byte")
            text = raw.decode("utf-8")
        except (OSError, UnicodeDecodeError, ValueError) as exc:
            findings.append(
                {
                    "repo": repo_name,
                    "severity": "warn",
                    "check": "workflow-parse-error",
                    "detail": f"{rel}: {exc}",
                }
            )
            continue

        if "check-sbom-sync: true" in text:
            saw_sbom_sync = True

        try:
            wf = hygiene_mod.parse_workflow_yaml(text)
        except hygiene_mod.WorkflowParseError as exc:
            findings.append(
                {
                    "repo": repo_name,
                    "severity": "warn",
                    "check": "workflow-parse-error",
                    "detail": f"{rel}: {exc}",
                }
            )
            continue

        triggers_cost_or_pr = (
            wf.has_cost_gated_trigger
            or ("pull_request" in wf.triggers)
            or ("pull_request_target" in wf.triggers)
        )

        for job_id, job in wf.jobs.items():
            for target, _ in job.uses_refs:
                if target.startswith("./"):
                    continue
                if target.startswith("docker://"):
                    if not DOCKER_SHA_RE.match(target):
                        if "@" not in target:
                            findings.append(
                                {
                                    "repo": repo_name,
                                    "severity": "high",
                                    "check": "unpinned-action",
                                    "detail": f"{rel}: unpinned action '{target}'",
                                }
                            )
                        else:
                            findings.append(
                                {
                                    "repo": repo_name,
                                    "severity": "warn",
                                    "check": "unpinned-action",
                                    "detail": f"{rel}: non-SHA ref '{target}'",
                                }
                            )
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

            has_macos = any(
                hygiene_mod.MACOS_RUNNER_RE.search(tok) for tok, _ in job.runs_on_tokens
            )
            if triggers_cost_or_pr and (has_macos or job.runs_on_unresolved) and not hygiene_mod.evaluate_if_gate(job.if_expr):
                findings.append(
                    {
                        "repo": repo_name,
                        "severity": "warn",
                        "check": "macos-pr-runner",
                        "detail": (
                            f"{rel}: job '{job_id}' uses macOS runner on cost-gated trigger "
                            "without a valid workflow_dispatch/tag-ref job-level if: gate"
                        ),
                    }
                )

        if "pull_request_target" in wf.triggers:
            unsafe_prt = (not wf.jobs) or any(
                not _is_safe_pull_request_target_job(job, top_permissions=wf.top_permissions)
                for job in wf.jobs.values()
            )
            if unsafe_prt:
                findings.append(
                    {
                        "repo": repo_name,
                        "severity": "high",
                        "check": "pull-request-target",
                        "detail": (
                            f"{rel}: pull_request_target without top-level permissions: {{}} and strict "
                            "dependabot[bot] actor/PR-author/same-repo guards, or base-branch-only auto_merge.py check"
                        ),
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

    is_private = False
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
                pvr = api_fn(f"/repos/{repo_full}/private-vulnerability-reporting", token)
                if isinstance(pvr, dict) and pvr.get("enabled") is False:
                    findings.append(
                        {
                            "repo": short,
                            "severity": "warn",
                            "check": "private-vulnerability-reporting",
                            "detail": "private vulnerability reporting is disabled",
                        }
                    )
            except urllib.error.HTTPError as exc:
                if exc.code != 404:
                    findings.append(
                        {
                            "repo": short,
                            "severity": "info",
                            "check": "private-vulnerability-reporting-access",
                            "detail": f"unable to check private vulnerability reporting (HTTP {exc.code})",
                        }
                    )

    try:
        rulesets = api_fn(f"/repos/{repo_full}/rulesets", token)
        if isinstance(rulesets, list):
            active_branch_rulesets = [
                r for r in rulesets
                if isinstance(r, dict) and r.get("target") == "branch" and r.get("enforcement") == "active"
            ]
            active_tag_rulesets = [
                r for r in rulesets
                if isinstance(r, dict) and r.get("target") == "tag" and r.get("enforcement") == "active"
            ]
            if not active_branch_rulesets:
                findings.append(
                    {
                        "repo": short,
                        "severity": "warn",
                        "check": "branch-ruleset",
                        "detail": f"no active branch ruleset found for '{default_branch}'",
                    }
                )
            else:
                for rs in active_branch_rulesets:
                    rs_detail = rs
                    if not isinstance(rs.get("rules"), list) and rs.get("id") is not None:
                        try:
                            fetched = api_fn(f"/repos/{repo_full}/rulesets/{rs['id']}", token)
                            if isinstance(fetched, dict):
                                rs_detail = fetched
                        except urllib.error.HTTPError:
                            pass
                    rs_name = str(rs_detail.get("name") or rs.get("name") or rs_detail.get("id") or "default")
                    bypass_actors = rs_detail.get("bypass_actors")
                    if isinstance(bypass_actors, list) and bypass_actors:
                        non_pr_bypass = [
                            ba for ba in bypass_actors
                            if isinstance(ba, dict) and ba.get("bypass_mode") != "pull_request"
                        ]
                        if non_pr_bypass:
                            findings.append(
                                {
                                    "repo": short,
                                    "severity": "warn",
                                    "check": "ruleset-bypass",
                                    "detail": (
                                        f"ruleset '{rs_name}' has {len(non_pr_bypass)} bypass actor(s) "
                                        "with bypass_mode != 'pull_request'"
                                    ),
                                }
                            )
                        else:
                            findings.append(
                                {
                                    "repo": short,
                                    "severity": "info",
                                    "check": "ruleset-bypass",
                                    "detail": (
                                        f"ruleset '{rs_name}' has {len(bypass_actors)} "
                                        "pull_request-only bypass actor(s)"
                                    ),
                                }
                            )
                    rules = rs_detail.get("rules")
                    if isinstance(rules, list):
                        required_contexts: set[str] = set()
                        for rule in rules:
                            if not isinstance(rule, dict):
                                continue
                            rtype = rule.get("type")
                            params = rule.get("parameters")
                            if not isinstance(params, dict):
                                continue
                            if rtype == "pull_request":
                                if params.get("require_extra_approval_for_unattributed_changes") is False:
                                    findings.append(
                                        {
                                            "repo": short,
                                            "severity": "warn",
                                            "check": "ruleset-unattributed-changes",
                                            "detail": (
                                                f"ruleset '{rs_name}' has "
                                                "require_extra_approval_for_unattributed_changes=false"
                                            ),
                                        }
                                    )
                                if params.get("required_review_thread_resolution") is False:
                                    findings.append(
                                        {
                                            "repo": short,
                                            "severity": "info",
                                            "check": "ruleset-thread-resolution",
                                            "detail": (
                                                f"ruleset '{rs_name}' has "
                                                "required_review_thread_resolution=false"
                                            ),
                                        }
                                    )
                                if params.get("dismiss_stale_reviews_on_push") is False:
                                    findings.append(
                                        {
                                            "repo": short,
                                            "severity": "info",
                                            "check": "ruleset-dismiss-stale-reviews",
                                            "detail": (
                                                f"ruleset '{rs_name}' has "
                                                "dismiss_stale_reviews_on_push=false"
                                            ),
                                        }
                                    )
                                if params.get("required_approving_review_count") == 0:
                                    findings.append(
                                        {
                                            "repo": short,
                                            "severity": "info",
                                            "check": "ruleset-approving-reviews",
                                            "detail": (
                                                f"ruleset '{rs_name}' has "
                                                "required_approving_review_count=0"
                                            ),
                                        }
                                    )
                            elif rtype == "required_status_checks":
                                for chk in params.get("required_status_checks") or []:
                                    if isinstance(chk, dict) and chk.get("context"):
                                        required_contexts.add(str(chk["context"]).strip().lower())
                        if not is_private:
                            missing_checks = [
                                req
                                for req in ("gitleaks", "privacy")
                                if not any(
                                    ctx == req or ctx.endswith(f" / {req}")
                                    for ctx in required_contexts
                                )
                            ]
                            if missing_checks:
                                findings.append(
                                    {
                                        "repo": short,
                                        "severity": "warn",
                                        "check": "ruleset-required-checks",
                                        "detail": (
                                            f"ruleset '{rs_name}' missing required status check(s): "
                                            f"{', '.join(missing_checks)}"
                                        ),
                                    }
                                )
            if not active_tag_rulesets:
                findings.append(
                    {
                        "repo": short,
                        "severity": "warn",
                        "check": "tag-ruleset",
                        "detail": "no active tag ruleset found (ADR 0029 recommends v* owner-only protection)",
                    }
                )
            else:
                tag_conditions_seen = False
                tag_ruleset_matchers: list[tuple[list[str], list[str]]] = []
                for trs in active_tag_rulesets:
                    trs_detail = trs
                    if (
                        (not isinstance(trs.get("rules"), list) or not isinstance(trs.get("conditions"), dict))
                        and trs.get("id") is not None
                    ):
                        try:
                            fetched = api_fn(f"/repos/{repo_full}/rulesets/{trs['id']}", token)
                            if isinstance(fetched, dict):
                                trs_detail = fetched
                        except urllib.error.HTTPError:
                            pass
                    trs_name = str(trs_detail.get("name") or trs.get("name") or trs_detail.get("id") or "tags")
                    trules = trs_detail.get("rules")
                    if isinstance(trules, list) and not any(
                        isinstance(r, dict) and r.get("type") == "creation" for r in trules
                    ):
                        findings.append(
                            {
                                "repo": short,
                                "severity": "info",
                                "check": "tag-ruleset-creation",
                                "detail": f"tag ruleset '{trs_name}' does not restrict tag creation",
                            }
                        )
                    cond = trs_detail.get("conditions")
                    if isinstance(cond, dict):
                        ref_cond = cond.get("ref_name") or {}
                        includes = [str(p) for p in (ref_cond.get("include") or []) if isinstance(p, str)]
                        excludes = [str(p) for p in (ref_cond.get("exclude") or []) if isinstance(p, str)]
                        if includes:
                            tag_conditions_seen = True
                            tag_ruleset_matchers.append((includes, excludes))

                expected_samples = EXPECTED_TAG_SAMPLES.get(short)
                if expected_samples and tag_conditions_seen:
                    uncovered: list[str] = []
                    for label, sample_ref in expected_samples:
                        covered = False
                        for includes, excludes in tag_ruleset_matchers:
                            inc_hit = any(
                                pat == "~ALL" or fnmatch.fnmatchcase(sample_ref, pat)
                                for pat in includes
                            )
                            exc_hit = any(
                                fnmatch.fnmatchcase(sample_ref, pat) for pat in excludes
                            )
                            if inc_hit and not exc_hit:
                                covered = True
                                break
                        if not covered:
                            uncovered.append(label)
                    if uncovered:
                        findings.append(
                            {
                                "repo": short,
                                "severity": "warn",
                                "check": "tag-ruleset-prefixes",
                                "detail": f"active tag rulesets do not cover expected prefix(es): {', '.join(uncovered)}",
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

    try:
        wf_runs_doc = api_fn(f"/repos/{repo_full}/actions/runs?per_page=30", token)
        if isinstance(wf_runs_doc, dict) and isinstance(wf_runs_doc.get("workflow_runs"), list):
            by_wf: dict[str, list[str]] = {}
            for run in wf_runs_doc["workflow_runs"]:
                if not isinstance(run, dict):
                    continue
                wf_key = str(run.get("path") or run.get("name") or "unknown")
                conclusion = str(run.get("conclusion") or "").lower()
                if not conclusion:
                    continue
                by_wf.setdefault(wf_key, []).append(conclusion)
            for wf_key, conclusions in by_wf.items():
                streak = 0
                for c in conclusions:
                    if c == "startup_failure":
                        streak += 1
                    else:
                        break
                if streak >= 3 or (streak >= 2 and streak == len(conclusions)):
                    findings.append(
                        {
                            "repo": short,
                            "severity": "high",
                            "check": "workflow-startup-failure-streak",
                            "detail": f"{wf_key}: {streak} consecutive recent run(s) ended in startup_failure",
                        }
                    )
    except urllib.error.HTTPError:
        pass

    return findings


def audit_org_actions_permissions(
    org: str,
    token: str,
    api_fn: Callable[[str, str], Any] = _default_api_get,
) -> list[dict[str, Any]]:
    """Audit live GitHub organization Actions permissions policy."""
    try:
        doc = api_fn(f"/orgs/{org}/actions/permissions", token)
    except urllib.error.HTTPError:
        return []
    if isinstance(doc, dict) and doc.get("sha_pinning_required") is False:
        return [
            {
                "repo": org,
                "severity": "info",
                "check": "org-sha-pinning",
                "detail": "org Actions policy has sha_pinning_required=false",
            }
        ]
    return []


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
    seen_orgs: list[str] = []
    scanned = 0
    for entry in repos_doc.get("repos", []):
        name = entry["name"]
        if filter_set and name.lower() not in filter_set:
            continue
        scanned += 1
        findings.extend(audit_repo_workflows_static(workspace / name, name, entry.get("maturity", "")))
        if args.online and entry.get("maturity") != "parked" and entry.get("repo"):
            org = entry["repo"].split("/", 1)[0]
            if org not in seen_orgs:
                seen_orgs.append(org)
            findings.extend(
                audit_repo_governance_online(entry["repo"], entry.get("branch") or "main", "", api_fn=_api)
            )

    if args.online:
        for org in seen_orgs:
            findings.extend(audit_org_actions_permissions(org, "", api_fn=_api))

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
