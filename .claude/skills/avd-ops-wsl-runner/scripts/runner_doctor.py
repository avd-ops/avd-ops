#!/usr/bin/env python3
"""Read-only diagnostics and safe recovery planner for private-repo WSL2 GitHub Actions runners.

Stdlib-only helper (Guardrail 6). Enforces private-repo-only self-hosted runner policy and never
prints, stores, or embeds PATs or registration tokens.
Personal project, not for production, as is; not affiliated with the author's employer,
Liquidware, ServiceNow or Microsoft.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import urllib.error
import urllib.request
from typing import Any

REST_URL = "https://api.github.com"
REQUIRED_TOOLS = ("az", "pwsh", "gh", "python3", "jq", "git")
OPTIONAL_TOOLS = ("terraform", "aws", "gcloud")


def _clean_wsl_text(raw: str) -> str:
    """Strip UTF-16LE null bytes and collapse whitespace from wsl.exe output."""
    return raw.replace("\x00", "")


def detect_admin_protection_warning(output: str) -> bool:
    """Return True if wsl.exe output indicates Windows Admin Protection distro isolation."""
    cleaned = _clean_wsl_text(output).lower()
    return "admin protection" in cleaned and "different account" in cleaned


def parse_wsl_conf(text: str) -> dict[str, Any]:
    """Parse key settings from /etc/wsl.conf."""
    section = ""
    systemd: bool | None = None
    append_windows_path: bool | None = None
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        m_sec = re.match(r"^\[([^\]]+)\]$", line)
        if m_sec:
            section = m_sec.group(1).strip().lower()
            continue
        if "=" not in line:
            continue
        key, val = (part.strip().lower() for part in line.split("=", 1))
        if section == "boot" and key == "systemd":
            systemd = val == "true"
        elif section == "interop" and key == "appendwindowspath":
            append_windows_path = val == "true"
    return {
        "systemdEnabled": bool(systemd is True),
        "systemdRaw": systemd,
        "appendWindowsPath": append_windows_path,
    }


def evaluate_runners(
    repo_meta: dict[str, Any],
    runners: list[dict[str, Any]],
    avd_runner_var: str | None,
) -> dict[str, Any]:
    """Evaluate GitHub runner health and enforce the private-repo-only security boundary."""
    is_private = repo_meta.get("private")
    issues: list[str] = []
    public_repo_risk = is_private is False

    if public_repo_risk:
        issues.append(
            "SECURITY BLOCK: repository is public. Never register persistent self-hosted WSL runners on a public repo."
        )

    online = [r for r in runners if str(r.get("status", "")).lower() == "online"]
    offline = [r for r in runners if str(r.get("status", "")).lower() == "offline"]
    busy = [r for r in online if r.get("busy")]

    if is_private is True and not online:
        issues.append("No online self-hosted runner registered for this private repository.")

    matching_online = 0
    if avd_runner_var:
        want = avd_runner_var.strip().lower()
        for r in online:
            labels = {str(lb.get("name", "")).lower() for lb in r.get("labels") or []}
            if want in labels:
                matching_online += 1
        if is_private is True and matching_online == 0:
            issues.append(
                f"AVD_RUNNER='{avd_runner_var}' matches 0 online runners (jobs targeting it will stay queued)."
            )

    return {
        "repo": repo_meta.get("full_name", ""),
        "private": is_private,
        "publicRepoRisk": public_repo_risk,
        "avdRunnerVar": avd_runner_var,
        "totalRunners": len(runners),
        "onlineCount": len(online),
        "offlineCount": len(offline),
        "busyCount": len(busy),
        "matchingOnline": matching_online,
        "issues": issues,
    }


def build_recovery_commands(
    repo_full: str,
    distro: str,
    runner_dir: str,
    is_private: bool | None,
) -> list[str]:
    """Build safe, token-free diagnostic/recovery commands (refuses public repos)."""
    if is_private is False:
        return [
            "# REFUSED: self-hosted WSL runners are forbidden on public repositories.",
            "# Use GitHub-hosted ubuntu-latest or remove any accidental self-hosted runner registration.",
        ]
    return [
        f"# 1. Check WSL distro visibility and runner service status ({distro})",
        "wsl -l -v",
        f'wsl -d {distro} -- bash -lc "cd {runner_dir} && sudo ./svc.sh status && df -h {runner_dir}"',
        f"# 2. Tail recent runner logs ({distro})",
        f"wsl -d {distro} -- bash -lc \"journalctl -u 'actions.runner.*' -n 50 --no-pager\"",
        "# 3. Restart the runner service",
        f'wsl -d {distro} -- bash -lc "cd {runner_dir} && sudo ./svc.sh restart"',
        "# 4. Re-register with a fresh 1-hour token (only if offline >30d or wedged; never print token)",
        f'wsl -d {distro} -- bash -lc \'set -euo pipefail; cd {runner_dir}; TOK=$(gh api -X POST repos/{repo_full}/actions/runners/registration-token --jq .token); ./config.sh --url https://github.com/{repo_full} --token "$TOK" --labels self-hosted,linux,x64,wsl --unattended --replace; unset TOK; sudo ./svc.sh install; sudo ./svc.sh start\'',
    ]


def resolve_token() -> str:
    for var in ("GITHUB_TOKEN", "GH_TOKEN"):
        if os.environ.get(var):
            return os.environ[var]
    try:
        proc = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True, check=True, timeout=5)
        return proc.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def api_get(path: str, token: str) -> Any:
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "avd-ops-runner-doctor"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(f"{REST_URL}{path}", headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        raw = resp.read().decode("utf-8")
        return json.loads(raw) if raw else {}


def probe_local_wsl(distro: str, runner_dir: str) -> dict[str, Any]:
    """Run read-only local WSL2 diagnostics when wsl.exe is available."""
    if not shutil.which("wsl"):
        return {"available": False, "reason": "wsl executable not found on PATH"}
    proc = subprocess.run(["wsl", "-l", "-v"], capture_output=True, check=False, timeout=15)
    raw = (proc.stdout or b"").decode("utf-8", errors="ignore") + "\n" + (proc.stderr or b"").decode("utf-8", errors="ignore")
    cleaned = _clean_wsl_text(raw).strip()
    admin_warn = detect_admin_protection_warning(raw)
    distro_present = distro.lower() in cleaned.lower()

    info: dict[str, Any] = {
        "available": True,
        "adminProtectionWarning": admin_warn,
        "distroVisible": distro_present,
        "wslConf": None,
        "serviceActive": None,
        "diskFree": None,
        "tools": {},
    }
    if not distro_present:
        return info

    probe_script = (
        "echo '---WSLCONF---'; cat /etc/wsl.conf 2>/dev/null || true; "
        f"echo '---SVC---'; systemctl is-active 'actions.runner.*' 2>/dev/null || echo unknown; "
        f"echo '---DF---'; df -h {runner_dir} 2>/dev/null | tail -n 1 || true; "
        "echo '---TOOLS---'; "
        + " ".join(
            f"command -v {t} >/dev/null 2>&1 && echo '{t}=ok' || echo '{t}=missing';"
            for t in (*REQUIRED_TOOLS, *OPTIONAL_TOOLS)
        )
    )
    p2 = subprocess.run(["wsl", "-d", distro, "--", "bash", "-lc", probe_script], capture_output=True, text=True, check=False, timeout=20)
    out = p2.stdout or ""
    if "---WSLCONF---" in out and "---SVC---" in out:
        wsl_conf_txt = out.split("---WSLCONF---", 1)[1].split("---SVC---", 1)[0]
        info["wslConf"] = parse_wsl_conf(wsl_conf_txt)
    if "---SVC---" in out and "---DF---" in out:
        info["serviceActive"] = out.split("---SVC---", 1)[1].split("---DF---", 1)[0].strip()
    if "---DF---" in out and "---TOOLS---" in out:
        info["diskFree"] = out.split("---DF---", 1)[1].split("---TOOLS---", 1)[0].strip()
    if "---TOOLS---" in out:
        for tok in out.split("---TOOLS---", 1)[1].split():
            if "=" in tok:
                k, v = tok.split("=", 1)
                info["tools"][k] = v
    return info


def render_markdown(payload: dict[str, Any]) -> str:
    ev = payload["evaluation"]
    lines = [
        f"## WSL Runner Doctor — `{payload['repo']}`",
        "",
        f"- Visibility: `{'private' if ev['private'] is True else ('public' if ev['private'] is False else 'unknown (offline)')}`",
        f"- `AVD_RUNNER`: `{ev['avdRunnerVar'] or 'unset (ubuntu-latest)'}`",
        f"- Runners: `{ev['onlineCount']}` online / `{ev['offlineCount']}` offline / `{ev['busyCount']}` busy (matching `AVD_RUNNER`: `{ev['matchingOnline']}`)",
    ]

    wsl = payload.get("wsl")
    if wsl is not None:
        lines.extend(["", "### Local WSL2 Probe", ""])
        if not wsl.get("available"):
            lines.append(f"- WSL unavailable: {wsl.get('reason', 'unknown')}")
        else:
            lines.append(f"- Distro `{payload['distro']}` visible: **{'yes' if wsl['distroVisible'] else 'no'}**")
            if wsl.get("adminProtectionWarning"):
                lines.append(
                    "- **Warning:** Windows Admin Protection detected — verify you are running in the same user/token context that owns the distro."
                )
            if wsl.get("wslConf"):
                lines.append(f"- `/etc/wsl.conf` `systemd=true`: **{'yes' if wsl['wslConf']['systemdEnabled'] else 'no'}**")
            if wsl.get("serviceActive"):
                lines.append(f"- Runner systemd state: `{wsl['serviceActive']}`")
            if wsl.get("diskFree"):
                lines.append(f"- Disk: `{wsl['diskFree']}`")
            if wsl.get("tools"):
                missing = [k for k, v in wsl["tools"].items() if v != "ok"]
                lines.append(f"- Missing tools: `{', '.join(missing) if missing else 'none'}`")

    if ev["issues"]:
        lines.extend(["", "### Issues", ""])
        for item in ev["issues"]:
            lines.append(f"- {item}")

    lines.extend(["", "### Recovery / Diagnostic Commands", "", "```bash"])
    lines.extend(payload["recoveryCommands"])
    lines.append("```")
    return "\n".join(lines) + "\n"


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", required=True, help="Target repository (owner/name). Must be private.")
    ap.add_argument("--distro", default="Ubuntu", help="WSL2 distribution name.")
    ap.add_argument("--runner-dir", default="$HOME/actions-runner", help="Runner install directory inside WSL2.")
    ap.add_argument("--online", action="store_true", help="Query GitHub API for repo visibility, runners, and AVD_RUNNER.")
    ap.add_argument("--check-wsl", action="store_true", help="Run read-only local wsl.exe probes.")
    ap.add_argument("--format", choices=("markdown", "json"), default="markdown")
    ap.add_argument("--fail-on-issues", action="store_true", help="Exit 1 when issues are reported.")
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    repo_meta: dict[str, Any] = {"full_name": args.repo, "private": None}
    runners: list[dict[str, Any]] = []
    avd_runner_var: str | None = None

    if args.online:
        token = resolve_token()
        try:
            meta = api_get(f"/repos/{args.repo}", token)
            if isinstance(meta, dict):
                repo_meta = meta
        except urllib.error.HTTPError as exc:
            repo_meta["error"] = f"HTTP {exc.code}"
        try:
            r_doc = api_get(f"/repos/{args.repo}/actions/runners", token)
            if isinstance(r_doc, dict):
                runners = list(r_doc.get("runners") or [])
        except urllib.error.HTTPError:
            runners = []
        try:
            v_doc = api_get(f"/repos/{args.repo}/actions/variables/AVD_RUNNER", token)
            if isinstance(v_doc, dict):
                avd_runner_var = v_doc.get("value")
        except urllib.error.HTTPError:
            avd_runner_var = None

    evaluation = evaluate_runners(repo_meta, runners, avd_runner_var)
    wsl_info = probe_local_wsl(args.distro, args.runner_dir) if args.check_wsl else None
    commands = build_recovery_commands(args.repo, args.distro, args.runner_dir, evaluation["private"])

    payload = {
        "repo": args.repo,
        "distro": args.distro,
        "evaluation": evaluation,
        "wsl": wsl_info,
        "recoveryCommands": commands,
    }
    if args.format == "json":
        print(json.dumps(payload, indent=2))
    else:
        print(render_markdown(payload), end="")

    has_issues = bool(evaluation["issues"]) or bool(
        wsl_info and wsl_info.get("available") and (not wsl_info.get("distroVisible") or wsl_info.get("adminProtectionWarning"))
    )
    return 1 if (args.fail_on_issues and has_issues) else 0


if __name__ == "__main__":
    raise SystemExit(main())
