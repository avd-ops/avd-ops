#!/usr/bin/env python3
"""Ordered rebuild, offline CI verification, and PR-text/kb-capture preflight for avd-ops.

Stdlib-only helper (Guardrail 6). Runs cleanly on Windows (py -3) and Linux/Cloud Shell (python3).
Personal project, not for production, as is; not affiliated with the author's employer or Microsoft.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

# Canonical topological order of generator steps.
ORDERED_STEPS: tuple[tuple[str, list[str]], ...] = (
    ("kb-build", ["{py}", "scripts/kb/build.py"]),
    ("brand-lockups", ["{py}", "scripts/site/brand_lockups.py"]),
    ("sync-disclaimer", ["node", "scripts/site/sync-disclaimer.mjs"]),
    ("design-manifest", ["node", "scripts/site/design-manifest.mjs"]),
    ("build-kit", ["node", "scripts/site/build-kit.mjs"]),
    ("build-credits", ["node", "scripts/site/build-credits.mjs"]),
    ("apply-shell", ["node", "scripts/site/apply-shell.mjs"]),
    ("build-docs", ["node", "scripts/site/build-docs.mjs"]),
    ("build-blog", ["node", "scripts/site/build-blog.mjs"]),
    ("build-releases", ["node", "scripts/site/build-releases.mjs"]),
    ("build-roadmap", ["node", "scripts/site/build-roadmap.mjs"]),
    ("build-security", ["node", "scripts/site/build-security.mjs"]),
    ("build-agent-readiness", ["node", "scripts/site/build-agent-readiness.mjs"]),
    ("build-llms", ["node", "scripts/site/build-llms.mjs"]),
)


def _norm(path: str) -> str:
    norm = path.replace("\\", "/")
    while norm.startswith("./"):
        norm = norm[2:]
    return norm


def _materialize(cmd: list[str], python_exe: str | None = None) -> list[str]:
    py = python_exe or sys.executable
    return [py if part == "{py}" else part for part in cmd]


def plan_build_steps(
    changed_files: list[str],
    python_exe: str | None = None,
) -> list[tuple[str, list[str]]]:
    """Return deduplicated rebuild commands in topological order for the given changed paths."""
    needed: set[str] = set()
    for raw in changed_files:
        f = _norm(raw)
        if f.startswith("docs/knowledge/") or f == "scripts/kb/build.py":
            needed.update({"kb-build", "build-docs", "build-agent-readiness", "build-llms"})
        if f.startswith("docs/blog/") or f == "scripts/site/build-blog.mjs":
            needed.update({"build-blog", "build-agent-readiness"})
        if f == "scripts/site/build-docs.mjs":
            needed.update({"build-docs", "build-agent-readiness", "build-llms"})
        if f in {"credits.json", "scripts/site/build-credits.mjs"}:
            needed.update({"build-credits", "apply-shell"})
        if f == "scripts/site/shell.mjs":
            needed.update(
                {
                    "apply-shell",
                    "build-docs",
                    "build-blog",
                    "build-releases",
                    "build-roadmap",
                    "build-security",
                    "build-agent-readiness",
                    "build-llms",
                }
            )
        if f in {"platform-release.json", "site/data/releases.json", "scripts/site/build-releases.mjs"}:
            needed.update({"build-releases", "build-agent-readiness"})
        if f in {"roadmap.json", "scripts/site/build-roadmap.mjs"}:
            needed.update({"build-roadmap", "build-agent-readiness"})
        if f in {
            "scripts/site/build-security.mjs",
            "site/data/security-review.json",
            "site/data/security-review.lock.json",
            "site/data/threat-register.json",
            "site/data/threat-register.lock.json",
        }:
            needed.update({"build-security", "build-agent-readiness"})
        if f == "repos.json":
            needed.update({"build-docs", "build-releases", "build-security", "build-agent-readiness", "build-llms"})
        if f in {"disclaimer.json", "scripts/site/disclaimer.mjs"}:
            needed.update({"sync-disclaimer", "build-kit", "apply-shell", "build-agent-readiness", "build-llms"})
        if f.startswith("site/assets/") or f == "scripts/site/design-manifest.mjs":
            needed.update({"design-manifest", "build-kit"})
        if f == "scripts/site/build-kit.mjs":
            needed.add("build-kit")
        if f == "scripts/site/build-agent-readiness.mjs":
            needed.add("build-agent-readiness")
        if f.startswith("brand/") or f == "scripts/site/brand_lockups.py":
            needed.add("brand-lockups")
        if f in {"llms.txt", "scripts/site/build-llms.mjs"}:
            needed.add("build-llms")
        if f.startswith("site/") and f.endswith(".html"):
            needed.add("build-agent-readiness")

    return [
        (name, _materialize(cmd, python_exe=python_exe))
        for name, cmd in ORDERED_STEPS
        if name in needed
    ]


def _git_lines(root: Path, *args: str) -> list[str]:
    proc = subprocess.run(
        ["git", "-C", str(root), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if proc.returncode != 0:
        return []
    return [_norm(line.strip()) for line in proc.stdout.splitlines() if line.strip()]


def evaluate_review_gate(root: Path, base: str = "origin/main") -> dict[str, Any]:
    """Classify the committed base...HEAD diff via scripts/ops/pr_review_gate.py without failing preflight."""
    gate_script = root / "scripts" / "ops" / "pr_review_gate.py"
    if not gate_script.is_file():
        return {
            "available": False,
            "review_mode": "opt-in",
            "review_recommended": False,
            "request_copilot_review": False,
            "reasons": [],
            "detail": "scripts/ops/pr_review_gate.py not present",
        }
    try:
        proc = subprocess.run(
            [sys.executable, str(gate_script), "classify", "--root", str(root), "--base", base],
            cwd=str(root),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return {
            "available": False,
            "review_mode": "opt-in",
            "review_recommended": False,
            "request_copilot_review": False,
            "reasons": [],
            "detail": f"invocation error: {exc}",
        }
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or f"exit {proc.returncode}").strip()
        return {
            "available": False,
            "review_mode": "opt-in",
            "review_recommended": False,
            "request_copilot_review": False,
            "reasons": [],
            "detail": detail.splitlines()[-1] if detail else f"exit {proc.returncode}",
        }
    try:
        data = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        return {
            "available": False,
            "review_mode": "opt-in",
            "review_recommended": False,
            "request_copilot_review": False,
            "reasons": [],
            "detail": f"invalid JSON: {exc}",
        }
    if not isinstance(data, dict):
        return {
            "available": False,
            "review_mode": "opt-in",
            "review_recommended": False,
            "request_copilot_review": False,
            "reasons": [],
            "detail": "unexpected non-object JSON",
        }
    data.setdefault("available", True)
    return data


def detect_changed_files(root: Path, base: str = "origin/main") -> list[str]:
    """Collect changed files from base...HEAD, staged, unstaged, and untracked entries."""
    files: set[str] = set()
    files.update(_git_lines(root, "diff", "--name-only", f"{base}...HEAD"))
    files.update(_git_lines(root, "diff", "--name-only", "--cached"))
    files.update(_git_lines(root, "diff", "--name-only"))
    files.update(_git_lines(root, "ls-files", "--others", "--exclude-standard"))
    return sorted(files)


def _load_capture_check(root: Path) -> Any | None:
    kb_dir = str(root / "scripts" / "kb")
    if not (root / "scripts" / "kb" / "capture_check.py").is_file():
        return None
    if kb_dir not in sys.path:
        sys.path.insert(0, kb_dir)
    import capture_check  # type: ignore[import-not-found]

    return capture_check


def check_kb_capture_local(
    root: Path,
    changed_files: list[str],
    pr_body: str = "",
    labels: list[str] | None = None,
) -> tuple[bool, str]:
    """Evaluate the repo's exact kb-capture PR verdict offline."""
    mod = _load_capture_check(root)
    if mod is None:
        return True, "scripts/kb/capture_check.py not present; skipped"
    cfg = mod.load_config(root)
    ok, msg = mod.pr_verdict(changed_files, labels or [], pr_body, "", cfg)
    return bool(ok), str(msg)


def _run_step(name: str, cmd: list[str], root: Path, env: dict[str, str] | None = None) -> dict[str, Any]:
    run_env = os.environ.copy()
    if env:
        run_env.update(env)
    proc = subprocess.run(
        cmd,
        cwd=str(root),
        env=run_env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    tail = (proc.stdout + "\n" + proc.stderr).strip()
    if len(tail) > 1200:
        tail = tail[-1200:]
    return {
        "name": name,
        "cmd": " ".join(cmd),
        "returncode": proc.returncode,
        "ok": proc.returncode == 0,
        "output": tail,
    }


def _needs_kb_checks(changed_files: list[str], run_all: bool) -> bool:
    if run_all:
        return True
    prefixes = (
        "docs/knowledge/",
        "scripts/kb/",
        ".claude/skills/",
        ".agents/",
        ".github/hooks/",
        "docs/2ndbrain/",
        ".github/workflows/kb-",
    )
    exact = {"llms.txt", "docs/guardrails.md", "AGENTS.md", ".github/copilot-instructions.md"}
    return any(f in exact or f.startswith(prefixes) for f in changed_files)


def _needs_ops_checks(changed_files: list[str], run_all: bool) -> bool:
    if run_all:
        return True
    prefixes = (
        "scripts/ops/",
        ".claude/skills/",
        ".agents/",
        ".github/instructions/",
        ".github/agents/",
        ".github/prompts/",
        ".github/hooks/",
        ".github/workflows/",
    )
    exact = {
        ".github/copilot-instructions.md",
        ".github/workflows/copilot-setup-steps.yml",
        "disclaimer.json",
    }
    return any(f in exact or f.startswith(prefixes) for f in changed_files)


def _needs_site_checks(changed_files: list[str], run_all: bool) -> bool:
    if run_all:
        return True
    prefixes = ("site/", "docs/", "scripts/site/", "tests/", "workers/", "brand/")
    exact = {
        "repos.json",
        "roadmap.json",
        "credits.json",
        "platform-release.json",
        "disclaimer.json",
        "llms.txt",
        "package.json",
        "package-lock.json",
    }
    return any(f in exact or f.startswith(prefixes) for f in changed_files)


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default=".", help="Repository root directory.")
    ap.add_argument("--base", default="origin/main", help="Git base ref for changed-file detection.")
    ap.add_argument("--fix", action="store_true", help="Run required generators in topological order first.")
    ap.add_argument("--all", dest="run_all", action="store_true", help="Run all check suites regardless of diff.")
    ap.add_argument("--skip-tests", action="store_true", help="Skip unit/site test suites (fast PR-text lint).")
    ap.add_argument("--pr-title", default="", help="Draft PR title text to lint offline.")
    ap.add_argument("--pr-title-file", default="", help="UTF-8 file containing draft PR title.")
    ap.add_argument("--pr-body-file", default="", help="UTF-8 file containing draft PR body.")
    ap.add_argument("--json", dest="as_json", action="store_true", help="Emit JSON summary.")
    return ap


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    root = Path(args.root).resolve()
    py = sys.executable

    pr_title = args.pr_title
    pr_body = ""
    if args.pr_title_file:
        pr_title = Path(args.pr_title_file).read_text(encoding="utf-8")
    if args.pr_body_file:
        pr_body = Path(args.pr_body_file).read_text(encoding="utf-8")

    changed = detect_changed_files(root, base=args.base)
    results: list[dict[str, Any]] = []
    build_plan = plan_build_steps(changed, python_exe=py)

    if args.fix and build_plan:
        for name, cmd in build_plan:
            res = _run_step(f"fix:{name}", cmd, root)
            results.append(res)
            if not res["ok"]:
                break
        changed = detect_changed_files(root, base=args.base)

    # Always run hygiene (with PR text check when title/body provided).
    hygiene_cmd = [
        py,
        "scripts/ops/check_hygiene.py",
        "--root",
        str(root),
        "--check-workflows",
        "--notice-profile",
        "lab-only",
        "--notice-files",
        "README.md,docs/script-and-report-standards.md",
    ]
    hygiene_env: dict[str, str] = {}
    if args.pr_title_file:
        hygiene_cmd.extend(["--pr-title-file", str(Path(args.pr_title_file).resolve())])
    elif pr_title:
        hygiene_cmd.append("--check-pr-text")
        hygiene_env["HYGIENE_PR_TITLE"] = pr_title
    if args.pr_body_file:
        hygiene_cmd.extend(["--pr-body-file", str(Path(args.pr_body_file).resolve())])
    if (root / "scripts" / "ops" / "check_hygiene.py").is_file():
        results.append(_run_step("hygiene", hygiene_cmd, root, env=hygiene_env))

    if (pr_title or pr_body) and (root / "scripts" / "ops" / "scan_issue_leaks.py").is_file():
        results.append(
            _run_step(
                "pr-text-leaks",
                [py, "scripts/ops/scan_issue_leaks.py", "--mode", "pr-text"],
                root,
                env={"PR_TITLE": pr_title, "PR_BODY": pr_body},
            )
        )

    if (root / "scripts" / "privacy_check.py").is_file():
        results.append(
            _run_step(
                "privacy",
                [py, "scripts/privacy_check.py", "--ci", "--private", "false", "--template", "false"],
                root,
            )
        )

    if _needs_kb_checks(changed, args.run_all):
        if (root / "scripts" / "kb" / "build.py").is_file():
            results.append(_run_step("kb-build-check", [py, "scripts/kb/build.py", "--check"], root))
        if (root / "scripts" / "kb" / "validate.py").is_file():
            results.append(_run_step("kb-validate", [py, "scripts/kb/validate.py"], root))
        if not args.skip_tests and (root / "scripts" / "kb").is_dir():
            results.append(_run_step("kb-tests", [py, "-m", "unittest", "discover", "-s", "scripts/kb"], root))

    if _needs_ops_checks(changed, args.run_all) and not args.skip_tests and (root / "scripts" / "ops").is_dir():
        results.append(_run_step("ops-tests", [py, "-m", "unittest", "discover", "-s", "scripts/ops"], root))

    if _needs_site_checks(changed, args.run_all):
        if (root / "scripts" / "site" / "build-agent-readiness.mjs").is_file():
            results.append(
                _run_step(
                    "agent-readiness-check",
                    ["node", "scripts/site/build-agent-readiness.mjs", "--check"],
                    root,
                )
            )
        if (root / "scripts" / "site" / "build-security.mjs").is_file():
            results.append(
                _run_step(
                    "security-page-check",
                    ["node", "scripts/site/build-security.mjs", "--check"],
                    root,
                )
            )
        if (root / "scripts" / "site" / "build-llms.mjs").is_file():
            results.append(_run_step("llms-check", ["node", "scripts/site/build-llms.mjs", "--check"], root))
        if (root / "scripts" / "site" / "check-llms-route.mjs").is_file():
            results.append(_run_step("llms-route-check", ["node", "scripts/site/check-llms-route.mjs"], root))
        if not args.skip_tests:
            results.append(_run_step("site-tests", ["node", "--test", "tests/*.test.mjs"], root))
            if (root / "workers" / "app-router" / "test" / "router.test.mjs").is_file():
                results.append(
                    _run_step(
                        "router-tests",
                        ["node", "--test", "workers/app-router/test/router.test.mjs"],
                        root,
                    )
                )

    ps1_changed = any(f.endswith(".ps1") for f in changed)
    if (ps1_changed or args.run_all) and shutil.which("pwsh") and (root / "scripts" / "ops" / "Check-PsHelpParity.ps1").is_file():
        results.append(
            _run_step(
                "ps-help-parity",
                ["pwsh", "-NoProfile", "-File", "scripts/ops/Check-PsHelpParity.ps1", "-Root", str(root)],
                root,
            )
        )

    kb_ok, kb_msg = check_kb_capture_local(root, changed, pr_body=pr_body)
    results.append(
        {
            "name": "kb-capture",
            "cmd": "capture_check.pr_verdict",
            "returncode": 0 if kb_ok else 1,
            "ok": kb_ok,
            "output": kb_msg,
        }
    )

    review_gate = evaluate_review_gate(root, base=args.base)
    overall_ok = all(r["ok"] for r in results)
    payload = {
        "base": args.base,
        "changedFiles": changed,
        "plannedFixes": [name for name, _ in build_plan],
        "reviewGate": review_gate,
        "ok": overall_ok,
        "checks": results,
    }

    if args.as_json:
        print(json.dumps(payload, indent=2))
    else:
        print(f"Changed files ({len(changed)}): {', '.join(changed[:12])}" + (" ..." if len(changed) > 12 else ""))
        if not args.fix and build_plan:
            print(f"Suggested --fix steps: {', '.join(name for name, _ in build_plan)}")
        if review_gate.get("available"):
            if review_gate.get("request_copilot_review"):
                rec = "REQUEST (@copilot auto-mode)"
            elif review_gate.get("review_recommended"):
                rec = "OPT-IN RECOMMENDED (trust-boundary diff; request @copilot manually if desired)"
            else:
                rec = "SKIP"
            reasons = ", ".join(review_gate.get("reasons") or []) or "none"
            effort = review_gate.get("recommended_effort", "lite")
            print(f"[INFO] review-gate: {rec} | reasons={reasons} | recommended_effort={effort}")
        else:
            print(f"[INFO] review-gate: unavailable ({review_gate.get('detail', 'skipped')})")
        for r in results:
            status = "PASS" if r["ok"] else "FAIL"
            print(f"[{status}] {r['name']}")
            if not r["ok"] and r["output"]:
                for line in r["output"].splitlines()[-15:]:
                    print(f"       {line}")
        if overall_ok:
            print("RESULT PASS pr_preflight checks clean")
        else:
            failed = [r["name"] for r in results if not r["ok"]]
            print(f"RESULT FAIL {len(failed)} check(s) failed: {', '.join(failed)}")
    return 0 if overall_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
