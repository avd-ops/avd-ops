#!/usr/bin/env python3
"""Zero-dependency leak scanner for public GitHub issues, comments, and PR text (ADR 0046).

Personal project, not for production, as is; not affiliated with the author's employer or Microsoft.

NEVER prints matched raw values (secrets, GUIDs, emails, domains, IPs, or paths) to stdout, stderr,
or API comments so CI logs and bot replies cannot re-expose leaked data.
"""

from __future__ import annotations

import argparse
import ipaddress
import json
import os
import re
import sys
import urllib.error
import urllib.request
from collections.abc import Sequence
from pathlib import Path
from typing import Any

COMMENT_MARKER = "<!-- avd-ops-leak-guard -->"
SCRUB_LABEL = "needs-redaction"
SCRUB_PLACEHOLDER = (
    "[Automatically scrubbed by avd-ops leak guard: potential credential/secret detected. "
    "Please rotate this credential immediately and ask a maintainer to permanently delete "
    "this issue/comment to clear GitHub edit history.]"
)

BOT_LOGINS = frozenset({"github-actions[bot]", "dependabot[bot]"})

# Well-known placeholder/built-in GUIDs that are safe in public technical text.
SAFE_GUIDS = frozenset(
    {
        "00000000-0000-0000-0000-000000000000",
        "11111111-1111-1111-1111-111111111111",
        "11111111-2222-3333-4444-555555555555",
        "22222222-2222-2222-2222-222222222222",
        "66666666-7777-8888-9999-000000000000",
        "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa",
        "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb",
        "cccccccc-cccc-cccc-cccc-cccccccccccc",
        "12345678-1234-1234-1234-123456789012",
        "00000003-0000-0000-c000-000000000000",  # Microsoft Graph
        "9cdead84-a844-4324-93f2-b2e6bb768d07",  # Azure Virtual Desktop
        "acdd72a7-3385-48ef-bd42-f606fba81ae7",  # Reader
        "b24988ac-6180-42a0-ab88-20f7382dd24c",  # Contributor
        "8e3af657-a8ff-443c-a75c-2fe8c4bcb635",  # Owner
        "18d7d88d-d35e-4fb5-a5c3-7773c20a72d9",  # User Access Administrator
        "1c0163c0-47e6-4577-8991-ea5c82e286e4",  # Desktop Virtualization User
    }
)

SAFE_TENANT_PREFIXES = frozenset(
    {
        "contoso",
        "example",
        "fabrikam",
        "northwind",
        "tailspin",
        "wingtiptoys",
        "placeholder",
        "tenant",
        "yourtenant",
        "mytenant",
        "org",
    }
)

SAFE_EMAIL_DOMAINS = frozenset(
    {
        "contoso.com",
        "example.com",
        "example.org",
        "example.net",
        "fabrikam.com",
        "users.noreply.github.com",
    }
)

SAFE_USER_DIRS = frozenset(
    {
        "user",
        "username",
        "runner",
        "ubuntu",
        "admin",
        "administrator",
        "contoso",
        "example",
        "yourname",
        "default",
        "public",
        "all users",
        "desktop",
        "me",
        "alice",
        "bob",
    }
)

SAFE_SECRET_VALUES = frozenset(
    {
        "changeme",
        "placeholder",
        "example",
        "dummy",
        "test",
        "redacted",
        "secret",
        "password",
        "none",
        "null",
        "true",
        "false",
        "your_secret_here",
        "your-secret-here",
        "your_password_here",
        "your-password-here",
        "xxx",
        "xxxx",
        "...",
    }
)

RFC5737_NETS = (
    ipaddress.ip_network("192.0.2.0/24"),
    ipaddress.ip_network("198.51.100.0/24"),
    ipaddress.ip_network("203.0.113.0/24"),
)
CGNAT_NET = ipaddress.ip_network("100.64.0.0/10")

# Secret regexes (high severity)
RE_PEM_KEY = re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----", re.IGNORECASE)
RE_JWT = re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{6,}")
RE_BEARER = re.compile(r"\bBearer\s+(?![<$])[A-Za-z0-9._~+/=-]{20,}", re.IGNORECASE)
RE_SAS_SIG = re.compile(r"[?&]sig=(?![<$])[^&\s\"'<>]{10,}", re.IGNORECASE)
RE_AZURE_KEY = re.compile(
    r"\b(?:AccountKey|SharedAccessKey|InstrumentationKey)\s*=\s*(?![<$])[\"']?([A-Za-z0-9+/=_-]{16,})",
    re.IGNORECASE,
)
RE_GH_TOKEN = re.compile(
    r"\b(?:ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{22,}|gho_[A-Za-z0-9]{20,}|ghs_[A-Za-z0-9]{20,}|ghu_[A-Za-z0-9]{20,})"
)
RE_ASSIGNED_SECRET = re.compile(
    r"\b(?:clientSecret|client_secret|password|passwd|apiKey|api_key)\s*[\"']?\s*[:=]\s*[\"']?([^\"'\s,;}\r\n]{6,})[\"']?",
    re.IGNORECASE,
)

# Identifier regexes (medium severity)
RE_ARM_SUB = re.compile(
    r"/subscriptions/([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})",
    re.IGNORECASE,
)
RE_GUID = re.compile(
    r"\b([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})\b",
    re.IGNORECASE,
)
RE_ONMICROSOFT = re.compile(
    r"\b((?:[A-Za-z0-9-]+\.)+)onmicrosoft\.(?:com|us)\b", re.IGNORECASE
)
RE_AZURE_ENDPOINT = re.compile(
    r"\b([A-Za-z0-9-]+)\.(?:(?:blob|file|queue|table)\.(?:core\.)?(?:windows\.net|usgovcloudapi\.net|microsoft\.scloud|eaglex\.ic\.gov)|vault\.(?:azure\.net|usgovcloudapi\.net|microsoft\.scloud|eaglex\.ic\.gov))\b",
    re.IGNORECASE,
)
RE_EMAIL = re.compile(
    r"\b[A-Za-z0-9._%+#-]+@((?:[A-Za-z0-9-]+\.)+[A-Za-z]{2,})\b"
)
RE_IPV4 = re.compile(
    r"(?<![A-Za-z0-9._-])(\d{1,3}(?:\.\d{1,3}){3})(?![A-Za-z0-9._-])"
)
RE_WIN_USER_PATH = re.compile(r"[A-Za-z]:\\Users\\([^\\/\r\n\"'<>:*?|]+)", re.IGNORECASE)
RE_POSIX_USER_PATH = re.compile(r"(?<![A-Za-z0-9_])/(?:Users|home)/([^/\s\"'<>]+)")


def _is_safe_secret_val(val: str) -> bool:
    v = val.strip().strip("\"'").lower()
    if not v or v.startswith(("<", "$", "${", "%", "*")):
        return True
    if v in SAFE_SECRET_VALUES:
        return True
    return bool(re.fullmatch(r"[*xX.-]+", v))


def _is_public_ipv4(ip_str: str) -> bool:
    try:
        ip = ipaddress.IPv4Address(ip_str)
    except ValueError:
        return False
    if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_multicast or ip.is_reserved or ip.is_unspecified:
        return False
    if ip_str == "255.255.255.255":
        return False
    if ip in CGNAT_NET:
        return False
    return not any(ip in net for net in RFC5737_NETS)


def _is_safe_host_prefix(prefix: str) -> bool:
    p = prefix.lower().strip(".")
    parts = [x for x in p.split(".") if x]
    if not parts:
        return True
    return all(
        part in SAFE_TENANT_PREFIXES
        or part.startswith(("contoso", "example", "fabrikam", "<"))
        for part in parts
    )


def load_banned_terms(repos_file: Path | None = None) -> tuple[str, ...]:
    """Load non-empty banned terms from repos.json (returns () if auto-detected file is missing)."""
    explicit = repos_file is not None
    path = repos_file if repos_file is not None else Path(__file__).resolve().parents[2] / "repos.json"
    if not path.is_file():
        if explicit:
            raise FileNotFoundError(f"repos file not found: {path}")
        return ()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        if explicit:
            raise
        return ()
    banned = data.get("banned") if isinstance(data, dict) else None
    if not isinstance(banned, list):
        return ()
    return tuple(str(term).strip() for term in banned if isinstance(term, str) and str(term).strip())


def scan_text(text: str, *, banned_terms: Sequence[str] | None = None) -> dict[str, Any]:
    """Scan untrusted text and return category-only counts (never raw matched values)."""
    src = text or ""
    found: dict[str, dict[str, Any]] = {}

    def record(cat_id: str, severity: str, label: str, count: int) -> None:
        if count <= 0:
            return
        found[cat_id] = {"id": cat_id, "severity": severity, "label": label, "count": count}

    # --- High-severity secrets --- (count only; never store matched strings in variables)
    record("pem_private_key", "secret", "PEM private key block", sum(1 for _ in RE_PEM_KEY.finditer(src)))
    record("jwt_token", "secret", "JWT token", sum(1 for _ in RE_JWT.finditer(src)))
    record("bearer_token", "secret", "Bearer authorization token", sum(1 for _ in RE_BEARER.finditer(src)))
    record("azure_sas_sig", "secret", "Azure SAS signature", sum(1 for _ in RE_SAS_SIG.finditer(src)))
    record(
        "azure_storage_or_key",
        "secret",
        "Azure account/shared-access/instrumentation key",
        sum(1 for m in RE_AZURE_KEY.finditer(src) if not _is_safe_secret_val(m.group(1))),
    )
    record("github_token", "secret", "GitHub personal/app token", sum(1 for _ in RE_GH_TOKEN.finditer(src)))
    record(
        "assigned_secret",
        "secret",
        "Assigned password/clientSecret/apiKey",
        sum(1 for m in RE_ASSIGNED_SECRET.finditer(src) if not _is_safe_secret_val(m.group(1))),
    )

    # --- Medium-severity identifiers ---
    arm_subs = [g.lower() for g in RE_ARM_SUB.findall(src) if g.lower() not in SAFE_GUIDS]
    record("arm_subscription_id", "identifier", "ARM subscription ID path", len(arm_subs))

    arm_sub_set = set(arm_subs)
    guids = [
        g.lower()
        for g in RE_GUID.findall(src)
        if g.lower() not in SAFE_GUIDS and g.lower() not in arm_sub_set
    ]
    record("guid", "identifier", "GUID / object / tenant ID", len(guids))

    tenants = [t for t in RE_ONMICROSOFT.findall(src) if not _is_safe_host_prefix(t)]
    record("onmicrosoft_domain", "identifier", "Tenant *.onmicrosoft domain", len(tenants))

    endpoints = [h for h in RE_AZURE_ENDPOINT.findall(src) if not _is_safe_host_prefix(h)]
    record("azure_endpoint", "identifier", "Storage or Key Vault hostname", len(endpoints))

    emails = [
        d.lower()
        for d in RE_EMAIL.findall(src)
        if d.lower() not in SAFE_EMAIL_DOMAINS
        and not d.lower().endswith(".onmicrosoft.com")
        and not d.lower().endswith(".onmicrosoft.us")
    ]
    record("email_address", "identifier", "Email address / UPN", len(emails))

    public_ips = [ip for ip in RE_IPV4.findall(src) if _is_public_ipv4(ip)]
    record("public_ipv4", "identifier", "Public IPv4 address", len(public_ips))

    win_users = [
        u for u in RE_WIN_USER_PATH.findall(src) if u.strip().lower() not in SAFE_USER_DIRS and not u.startswith("<")
    ]
    posix_users = [
        u for u in RE_POSIX_USER_PATH.findall(src) if u.strip().lower() not in SAFE_USER_DIRS and not u.startswith("<")
    ]
    record("local_user_path", "identifier", "Workstation user directory path", len(win_users) + len(posix_users))

    terms = load_banned_terms() if banned_terms is None else tuple(t.strip() for t in banned_terms if t and t.strip())
    if terms:
        banned_re = re.compile(
            r"(?<![\w-])(?:" + "|".join(re.escape(t) for t in terms) + r")(?![\w-])",
            re.IGNORECASE,
        )
        record(
            "banned_name",
            "identifier",
            "Disallowed employer/project term",
            sum(1 for _ in banned_re.finditer(src)),
        )

    categories = list(found.values())
    has_secrets = any(c["severity"] == "secret" for c in categories)
    return {
        "has_leaks": len(categories) > 0,
        "has_secrets": has_secrets,
        "categories": categories,
    }


def _gh_request(method: str, url: str, token: str, payload: dict[str, Any] | None = None) -> Any:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(
        url,
        data=data,
        method=method,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "avd-ops-leak-guard",
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            raw = resp.read().decode("utf-8")
            return json.loads(raw) if raw else None
    except urllib.error.HTTPError as err:
        body = err.read().decode("utf-8", errors="replace")[:300]
        raise RuntimeError(f"GitHub API {method} {url} failed ({err.code}): {body}") from err


def _format_warning_body(result: dict[str, Any], scrubbed: bool) -> str:
    lines = [
        COMMENT_MARKER,
        "### Public-data redaction warning",
        "",
        (
            "Automated scan flagged potential sensitive values in this public issue or comment. "
            "**No matched values are repeated below.**"
        ),
        "",
    ]
    for cat in result["categories"]:
        tier = "HIGH (secret)" if cat["severity"] == "secret" else "identifier"
        lines.append(f"- **{cat['label']}** ({tier}): {cat['count']} match(es)")
    lines.append("")
    if scrubbed:
        lines.append(
            "Because a potential credential or secret was detected, the body was automatically replaced "
            "with a safe placeholder. **Rotate that credential immediately.**"
        )
        lines.append("")
    lines.extend(
        [
            (
                "Important: editing an issue or comment on GitHub does **not** clear its edit history. "
                "If real tenant, subscription, customer, or credential data was posted, please delete the "
                "content (or ask a repository maintainer to delete it permanently) and reopen a redacted copy."
            ),
            "",
            (
                "You can redact output offline before reporting by using the **Report a problem** sheet in "
                "`avd-ops.app/deploy/`, `/assess/`, or `/linecheck/`."
            ),
        ]
    )
    return "\n".join(lines) + "\n"


def _run_github_issue(result: dict[str, Any], auto_scrub_secrets: bool) -> int:
    author = os.environ.get("AUTHOR_LOGIN", "")
    if author in BOT_LOGINS:
        print("Skipping bot author.")
        return 0
    if not result["has_leaks"]:
        print("No potential leaks detected.")
        return 0

    token = os.environ.get("GITHUB_TOKEN", "")
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    event_name = os.environ.get("EVENT_NAME", "")
    issue_num = os.environ.get("ISSUE_NUMBER", "")
    comment_id = os.environ.get("COMMENT_ID", "")
    comment_node_id = os.environ.get("COMMENT_NODE_ID", "")

    if not token or not repo or not issue_num:
        print("::error::Missing required GitHub environment variables for github-issue mode.")
        return 1

    base = f"https://api.github.com/repos/{repo}"
    scrubbed = False

    # 1. Scrub high-severity secrets immediately.
    if result["has_secrets"] and auto_scrub_secrets:
        if event_name == "issue_comment" and comment_id:
            _gh_request("PATCH", f"{base}/issues/comments/{comment_id}", token, {"body": SCRUB_PLACEHOLDER})
            scrubbed = True
            if comment_node_id:
                try:
                    _gh_request(
                        "POST",
                        "https://api.github.com/graphql",
                        token,
                        {
                            "query": (
                                "mutation($id: ID!) { minimizeComment(input: {subjectId: $id, "
                                "classifier: OFF_TOPIC}) { minimizedComment { isMinimized } } }"
                            ),
                            "variables": {"id": comment_node_id},
                        },
                    )
                except RuntimeError as err:
                    print(f"::warning::Could not minimize comment: {err}")
        else:
            _gh_request("PATCH", f"{base}/issues/{issue_num}", token, {"body": SCRUB_PLACEHOLDER})
            scrubbed = True

    # 2. Ensure and apply needs-redaction label.
    try:
        _gh_request(
            "POST",
            f"{base}/labels",
            token,
            {
                "name": SCRUB_LABEL,
                "color": "b42323",
                "description": "Potential unredacted IDs or secrets detected; delete and reopen cleanly.",
            },
        )
    except RuntimeError:
        pass  # Label already exists.
    _gh_request("POST", f"{base}/issues/{issue_num}/labels", token, {"labels": [SCRUB_LABEL]})

    # 3. Post or update one idempotent warning comment without repeating matched values.
    comments = _gh_request("GET", f"{base}/issues/{issue_num}/comments?per_page=100", token) or []
    existing_id = None
    for c in comments:
        if isinstance(c, dict) and COMMENT_MARKER in str(c.get("body", "")):
            existing_id = c.get("id")
            break
    warning_body = _format_warning_body(result, scrubbed)
    if existing_id:
        _gh_request("PATCH", f"{base}/issues/comments/{existing_id}", token, {"body": warning_body})
    else:
        _gh_request("POST", f"{base}/issues/{issue_num}/comments", token, {"body": warning_body})

    summary = ", ".join(f"{c['id']}:{c['count']}" for c in result["categories"])
    print(f"::warning::Flagged potential leak categories ({summary}); scrubbed={scrubbed}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Scan public text for unredacted secrets or identifiers.")
    parser.add_argument("--mode", choices=("json", "pr-text", "github-issue"), default="json")
    parser.add_argument("--file", help="Optional UTF-8 file to scan instead of LEAK_SCAN_TEXT env var.")
    parser.add_argument("--repos-file", help="Optional repos.json path for banned-term scanning.")
    parser.add_argument("--auto-scrub-secrets", action="store_true", default=False)
    args = parser.parse_args(argv)

    if args.file:
        with open(args.file, encoding="utf-8", errors="replace") as fh:
            body = fh.read()
        title = ""
    elif args.mode == "pr-text":
        title = os.environ.get("PR_TITLE", "")
        body = os.environ.get("PR_BODY", "")
    else:
        title = os.environ.get("LEAK_SCAN_TITLE", "")
        body = os.environ.get("LEAK_SCAN_TEXT", "")

    banned_terms = load_banned_terms(Path(args.repos_file)) if args.repos_file else None
    result = scan_text(f"{title}\n{body}" if title else body, banned_terms=banned_terms)

    if args.mode == "json":
        safe_payload = {
            "has_leaks": bool(result["has_leaks"]),
            "has_secrets": bool(result["has_secrets"]),
            "categories": [
                {
                    "id": str(c["id"]),
                    "severity": str(c["severity"]),
                    "label": str(c["label"]),
                    "count": int(c["count"]),
                }
                for c in result["categories"]
            ],
        }
        print(json.dumps(safe_payload, indent=2))
        return 1 if safe_payload["has_leaks"] else 0

    if args.mode == "pr-text":
        if os.environ.get("PR_AUTHOR", "") in BOT_LOGINS:
            print("Skipping bot PR author.")
            return 0
        if result["has_leaks"]:
            summary = ", ".join(f"{c['label']} ({c['count']})" for c in result["categories"])
            print(f"::error::Potential unredacted data in PR title/body: {summary}. No matched values are printed.")
            return 1
        print("PR title/body leak scan clean.")
        return 0

    return _run_github_issue(result, args.auto_scrub_secrets)


if __name__ == "__main__":
    sys.exit(main())
