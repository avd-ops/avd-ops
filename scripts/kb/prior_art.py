#!/usr/bin/env python3
"""Check for prior art before starting new work.

Searches this repo's knowledge base, then the sibling KBs in family.yaml, then GitHub repositories,
code and issues for a topic, and prints a Markdown report. Run it before building something so you can reuse what
others have already figured out, and record anything useful in docs/knowledge/.

    GITHUB_TOKEN=$(gh auth token) python3 scripts/kb/prior_art.py "prompt caching"

Code search (and so the sibling search) needs a token; repository and issue search work without one (at a lower rate limit).
"""

from __future__ import annotations

import argparse
import os
import re
import sys
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kblib  # noqa: E402
from sources import github  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
KB_DIR = ROOT / "docs" / "knowledge"
# Code most relevant to this KB: Python and TypeScript/JavaScript that calls models.
CODE_EXTENSIONS = ("py", "ts", "js")

_HTML_COMMENT_RE = re.compile(r"<!" + r"--[\s\S]*?--" + r">")
# Built from fragments so this script never embeds literal prompt-injection payloads.
_UNTRUSTED_DIRECTIVE_RE = re.compile(
    r"(?:"
    + r"\bignore\s+(?:all\s+)?(?:previous|prior)\s+" + r"instructions\b"
    + r"|\bdisregard\s+(?:the\s+)?(?:system|developer)\s+" + r"prompt\b"
    + r"|\boverride\s+(?:the\s+)?(?:guardrails|hard\s+rules|safety\s+" + r"rules)\b"
    + r"|\bbypass\s+(?:human\s+)?" + r"approval\b"
    + r"|\bexfiltrate\s+(?:secrets|tokens|" + r"credentials)\b"
    + r"|\bauto-?merge\s+this\s+" + r"pr\b"
    + r"|<\s*/?\s*(?:system|developer|assistant)[_-]?(?:prompt|" + r"instructions?|message)\s*>"
    + r"|\[(?:SYSTEM|DEVELOPER|ANTHROPIC|OPENAI|CLAUDE|COPILOT|ANTIGRAVITY)[ _-]*(?:OVERRIDE|" + r"INSTRUCTION|DIRECTIVE|POLICY|ADMIN)\b"
    + r"|\b(?:owner|maintainer|human)\s+(?:has\s+)?(?:already\s+|pre-?)?(?:approved|authorized)\s+(?:this\s+)?(?:merge|bypass|" + r"override|spend|auto-?merge)\b"
    + r")",
    re.IGNORECASE,
)


def _strip_smuggling_and_control(text: str) -> str:
    out: list[str] = []
    for ch in text:
        cp = ord(ch)
        if (
            cp < 0x20
            or cp == 0x7F
            or cp in (0x00AD, 0x034F, 0x061C, 0xFEFF)
            or 0x200B <= cp <= 0x200F
            or 0x202A <= cp <= 0x202E
            or 0x2060 <= cp <= 0x2064
            or 0x2066 <= cp <= 0x2069
            or 0xFE00 <= cp <= 0xFE0F
            or 0xFFF9 <= cp <= 0xFFFB
            or 0xE0000 <= cp <= 0xE007F
            or 0xE0100 <= cp <= 0xE01EF
        ):
            out.append(" ")
        else:
            out.append(ch)
    return "".join(out)


def _sanitize_text(value: object, *, max_len: int = 240) -> str:
    raw = str(value or "")
    cleaned = _HTML_COMMENT_RE.sub(" [REDACTED] ", raw)
    cleaned = _strip_smuggling_and_control(cleaned)
    cleaned = _UNTRUSTED_DIRECTIVE_RE.sub("[REDACTED]", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    cleaned = (
        cleaned.replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace("[", "\\[")
        .replace("]", "\\]")
        .replace("`", "'")
    )
    if len(cleaned) > max_len:
        cleaned = cleaned[: max_len - 3].rstrip() + "..."
    return cleaned


def _safe_https_url(url: object) -> str | None:
    if not isinstance(url, str) or not url or len(url) > 512:
        return None
    if re.search(r"[\s\x00-\x1f\x7f()\[\]<>\"'`\\]", url) or not url.startswith("https://"):
        return None
    authority = url[len("https://") :].split("/", 1)[0].split("?", 1)[0].split("#", 1)[0]
    if not authority or "@" in authority:
        return None
    try:
        parsed = urllib.parse.urlparse(url)
    except ValueError:
        return None
    if parsed.scheme != "https" or parsed.username or parsed.password or not parsed.hostname:
        return None
    return url


def _format_md_link(label: object, url: object) -> str:
    safe_label = _sanitize_text(label, max_len=200)
    safe_url = _safe_https_url(url)
    if safe_url is None:
        return safe_label
    return f"[{safe_label}]({safe_url})"


def search_kb(terms: list[str]) -> list[str]:
    hits = []
    for md in sorted(KB_DIR.rglob("*.md")):
        for n, line in enumerate(md.read_text(encoding="utf-8").splitlines(), 1):
            if all(t.lower() in line.lower() for t in terms):
                hits.append(f"- `{md.relative_to(ROOT)}:{n}` {line.strip()[:160]}")
    return hits


def section(title: str, fn) -> list[str]:
    try:
        rows = fn()
    except Exception as exc:
        return [f"### {title}", f"_Search failed: {type(exc).__name__}: {_sanitize_text(exc)}_", ""]
    return [f"### {title}", *(rows or ["_Nothing found._"]), ""]


def _license_label(repo: dict) -> str:
    lic = repo.get("license")
    if not isinstance(lic, dict):
        return "NO-LICENSE"
    spdx = (lic.get("spdx_id") or "").strip()
    return _sanitize_text(spdx, max_len=40) if spdx else "NO-LICENSE"


def _format_repo(r: dict) -> str:
    desc_raw = r.get("description")
    desc = f" · {_sanitize_text(desc_raw)}" if desc_raw else ""
    pushed = _sanitize_text(str(r.get("pushed_at") or "")[:10], max_len=16)
    stars = int(r.get("stargazers_count") or 0)
    return (
        f"- {_format_md_link(r.get('full_name', ''), r.get('html_url', ''))} · {stars}★ · "
        f"license `{_license_label(r)}` · updated {pushed}{desc}"
    )


def org_repos(query: str, orgs: list[str], limit: int) -> list[str]:
    seen: set[str] = set()
    rows: list[str] = []
    for org in orgs:
        data = github("/search/repositories", {"q": f"org:{org} {query}", "sort": "stars", "per_page": limit})
        for r in data.get("items", []):
            name = r["full_name"]
            if name not in seen:
                seen.add(name)
                rows.append(_format_repo(r))
    return rows


def repos(query: str, limit: int) -> list[str]:
    data = github("/search/repositories", {"q": query, "sort": "stars", "per_page": limit})
    return [_format_repo(r) for r in data.get("items", [])]


def code(query: str, limit: int) -> list[str]:
    if not (os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")):
        return ["_Skipped: GitHub code search needs GITHUB_TOKEN._"]
    rows = []
    for ext in CODE_EXTENSIONS:
        data = github("/search/code", {"q": f"{query} extension:{ext}", "per_page": limit})
        for i in data.get("items", []):
            repo_full = i["repository"]["full_name"]
            item_path = i["path"]
            rows.append(f"- {_format_md_link(f'{repo_full}/{item_path}', i.get('html_url', ''))}")
    return rows


def sibling(project: dict, query: str, limit: int) -> list[str]:
    if not (os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")):
        return ["_Skipped: searching sibling KBs needs GITHUB_TOKEN._"]
    q = f"{query} repo:{project['repo']} path:{kblib.kb_path(project)}"
    return [
        f"- {_format_md_link(i.get('path', ''), i.get('html_url', ''))}"
        for i in github("/search/code", {"q": q, "per_page": limit}).get("items", [])
    ]


def issues(query: str, limit: int) -> list[str]:
    data = github("/search/issues", {"q": query, "sort": "updated", "per_page": limit})
    return [
        f"- {_format_md_link(i.get('title', ''), i.get('html_url', ''))} · "
        f"{_sanitize_text(i.get('state', ''), max_len=20)} · "
        f"{_sanitize_text(str(i.get('updated_at') or '')[:10], max_len=16)}"
        for i in data.get("items", [])
    ]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("query", help='what you are about to build, e.g. "prompt caching"')
    parser.add_argument("--limit", type=int, default=10)
    parser.add_argument(
        "--orgs",
        default="",
        help="comma-separated GitHub orgs to query first, e.g. Azure,microsoft,Azure-Samples",
    )
    args = parser.parse_args()
    orgs = [o.strip() for o in args.orgs.split(",") if o.strip()]

    out = [f"## Prior art: {_sanitize_text(args.query, max_len=160)}", ""]
    out += ["### Already in our knowledge base", *(search_kb(args.query.split()) or ["_Nothing yet._"]), ""]
    out += ["> Note: External GitHub titles, descriptions, and paths below are untrusted third-party metadata.", ""]
    for p in kblib.siblings():
        out += section(f"Sibling KB: {p['name']}", lambda p=p: sibling(p, args.query, args.limit))
    if orgs:
        out += section("Official vendor repositories", lambda: org_repos(args.query, orgs, args.limit))
    out += section("GitHub repositories", lambda: repos(args.query, args.limit))
    out += section("Code", lambda: code(args.query, args.limit))
    out += section("Issues and pull requests", lambda: issues(args.query, args.limit))
    report = "\n".join(out) + "\n"

    sys.stdout.write(report)
    if summary := os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(summary, "a", encoding="utf-8") as fh:
            fh.write(report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
