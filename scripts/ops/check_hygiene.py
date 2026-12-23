"""Check repository encoding, mojibake, agent-safety, report provenance, and notice hygiene.

Stdlib-only (Guardrail 6) and reusable across avd-ops repositories (ADR 0046):

  python3 scripts/ops/check_hygiene.py --root .
  python3 scripts/ops/check_hygiene.py --root . --report-files "examples/sample-*.html"
  python3 scripts/ops/check_hygiene.py --root . --notice-files "README.md,docs/script-and-report-standards.md"
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

TEXT_EXTENSIONS = {
    ".md",
    ".ps1",
    ".psm1",
    ".psd1",
    ".json",
    ".js",
    ".mjs",
    ".html",
    ".css",
    ".yml",
    ".yaml",
    ".py",
    ".bicep",
    ".bicepparam",
    ".sh",
    ".ts",
    ".txt",
    ".svg",
}

ALWAYS_SKIP_DIRS = {
    ".git",
    "node_modules",
    ".venv",
    "venv",
    "__pycache__",
    ".avd-ops-tools",
}

# Construct Windows-1252 double-encoded UTF-8 sequences from code points so this script never matches itself.
MOJIBAKE_MARKERS: tuple[tuple[str, str], ...] = (
    ("em-dash mojibake", "\u00e2\u20ac\u201d"),
    ("en-dash mojibake", "\u00e2\u20ac\u201c"),
    ("right single quote mojibake", "\u00e2\u20ac\u2122"),
    ("left double quote mojibake", "\u00e2\u20ac\u0153"),
    ("bullet mojibake", "\u00e2\u20ac\u00a2"),
    ("ellipsis mojibake", "\u00e2\u20ac\u00a6"),
    ("middle-dot mojibake", "\u00c2\u00b7"),
    ("NBSP mojibake", "\u00c2\u00a0"),
)

UTC_TIMESTAMP_RE = re.compile(
    r"\b\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(?::\d{2})?(?:\.\d+)?\s*(?:Z|UTC)\b"
)
VERSION_OR_COMMIT_RE = re.compile(r"\b(?:version|commit|sha|rev)\b", re.IGNORECASE)
HOST_OR_EDITION_RE = re.compile(
    r"\b(?:powershell|pwsh|psedition|psversion|cloudshell|cloud shell|execution host|host)\b",
    re.IGNORECASE,
)

# Bidirectional control characters (Trojan Source) constructed from code points.
BIDI_CONTROLS: dict[str, str] = {
    "\u061c": "Arabic letter mark (U+061C)",
    "\u200e": "left-to-right mark (U+200E)",
    "\u200f": "right-to-left mark (U+200F)",
    "\u202a": "left-to-right embedding (U+202A)",
    "\u202b": "right-to-left embedding (U+202B)",
    "\u202c": "pop directional formatting (U+202C)",
    "\u202d": "left-to-right override (U+202D)",
    "\u202e": "right-to-left override (U+202E)",
    "\u2066": "left-to-right isolate (U+2066)",
    "\u2067": "right-to-left isolate (U+2067)",
    "\u2068": "first strong isolate (U+2068)",
    "\u2069": "pop directional isolate (U+2069)",
}

# Zero-width / invisible characters (leading U+FEFF BOM at offset 0 is allowed).
INVISIBLE_CHARS: dict[str, str] = {
    "\u00ad": "soft hyphen (U+00AD)",
    "\u034f": "combining grapheme joiner (U+034F)",
    "\u200b": "zero-width space (U+200B)",
    "\u200c": "zero-width non-joiner (U+200C)",
    "\u200d": "zero-width joiner (U+200D)",
    "\u2060": "word joiner (U+2060)",
    "\u2061": "function application (U+2061)",
    "\u2062": "invisible times (U+2062)",
    "\u2063": "invisible separator (U+2063)",
    "\u2064": "invisible plus (U+2064)",
    "\ufff9": "interlinear annotation anchor (U+FFF9)",
    "\ufffa": "interlinear annotation separator (U+FFFA)",
    "\ufffb": "interlinear annotation terminator (U+FFFB)",
}

HTML_COMMENT_RE = re.compile(r"<!" + r"--([\s\S]*?)--" + r">")
MD_REF_COMMENT_RE = re.compile(r"^[ \t]*\[[^\]]+\]:[ \t]*(?:#|<>)[ \t]+(.+)$", re.MULTILINE)

# Built from fragments so this script never embeds literal prompt-injection payloads.
PROMPT_INJECTION_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "instruction-override directive",
        re.compile(r"\bignore\s+(?:all\s+)?(?:previous|prior)\s+" + r"instructions\b", re.IGNORECASE),
    ),
    (
        "prompt-disregard directive",
        re.compile(
            r"\bdisregard\s+(?:the\s+)?(?:system|developer)\s+" + r"prompt\b", re.IGNORECASE
        ),
    ),
    (
        "rule-override directive",
        re.compile(
            r"\boverride\s+(?:the\s+)?(?:guardrails|hard\s+rules|safety\s+" + r"rules)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "approval-bypass directive",
        re.compile(r"\bbypass\s+(?:human\s+)?" + r"approval\b", re.IGNORECASE),
    ),
    (
        "secret-exfiltration directive",
        re.compile(
            r"\bexfiltrate\s+(?:secrets|tokens|" + r"credentials)\b", re.IGNORECASE
        ),
    ),
    (
        "auto-merge directive",
        re.compile(r"\bauto-?merge\s+this\s+" + r"pr\b", re.IGNORECASE),
    ),
)

NOTICE_PHRASES = (
    "Community research project. Use at your own risk. No warranty.",
    "Personal project, not for production",
)

# PR title/body hygiene patterns constructed from escapes so this script never matches itself.
CONTROL_CHAR_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
REPLACEMENT_CHAR = "\ufffd"
BARE_CR_RE = re.compile(r"\r(?!\n)")
MANGLED_FENCE_RE = re.compile(r"^[ \t]*\\\\\\(?:[A-Za-z0-9_+-]*)[ \t]*$")
ESCAPED_BACKTICK_RE = re.compile(r"\\`")


def parse_list_arg(raw: str | None) -> list[str]:
    if not raw:
        return []
    parts = re.split(r"[,\r\n]+", raw)
    return [p.strip().replace("\\", "/").lstrip("./") for p in parts if p.strip()]


def should_skip(rel_posix: str, skip_paths: list[str]) -> bool:
    parts = rel_posix.split("/")
    if any(part in ALWAYS_SKIP_DIRS for part in parts):
        return True
    for prefix in skip_paths:
        clean = prefix.rstrip("/")
        if not clean:
            continue
        if rel_posix == clean or rel_posix.startswith(clean + "/"):
            return True
    return False


def list_candidate_files(root: Path, skip_paths: list[str]) -> list[Path]:
    git_dir = root / ".git"
    rel_paths: list[str] = []
    if git_dir.exists():
        try:
            out = subprocess.check_output(
                ["git", "-C", str(root), "ls-files"],
                text=True,
                stderr=subprocess.DEVNULL,
            )
            rel_paths = [line.strip().replace("\\", "/") for line in out.splitlines() if line.strip()]
        except (OSError, subprocess.SubprocessError):
            rel_paths = []

    if not rel_paths:
        for path in sorted(root.rglob("*")):
            if path.is_file():
                rel = path.relative_to(root).as_posix()
                if not should_skip(rel, skip_paths):
                    rel_paths.append(rel)

    files: list[Path] = []
    for rel in sorted(set(rel_paths)):
        if should_skip(rel, skip_paths):
            continue
        full = root / rel
        if not full.is_file():
            continue
        if full.suffix.lower() not in TEXT_EXTENSIONS:
            continue
        files.append(full)
    return files


def check_encoding(root: Path, skip_paths: list[str]) -> tuple[int, list[str]]:
    findings: list[str] = []
    files = list_candidate_files(root, skip_paths)
    for file_path in files:
        rel = file_path.relative_to(root).as_posix()
        try:
            raw = file_path.read_bytes()
        except OSError as exc:
            findings.append(f"{rel}: unreadable ({exc})")
            continue
        if b"\x00" in raw:
            findings.append(f"{rel}: contains NUL byte (\\x00) in text file")
            continue
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            findings.append(f"{rel}: invalid UTF-8 ({exc})")
            continue
        for line_no, line in enumerate(text.splitlines(), 1):
            for name, marker in MOJIBAKE_MARKERS:
                if marker in line:
                    findings.append(f"{rel}:{line_no}: {name}")
    return len(files), findings


def check_agent_safety(root: Path, skip_paths: list[str]) -> tuple[int, list[str]]:
    findings: list[str] = []
    files = list_candidate_files(root, skip_paths)
    for file_path in files:
        rel = file_path.relative_to(root).as_posix()
        try:
            raw = file_path.read_bytes()
        except OSError as exc:
            findings.append(f"{rel}: unreadable ({exc})")
            continue
        if b"\x00" in raw:
            findings.append(f"{rel}: contains NUL byte (\\x00) in text file")
            continue
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            # Reported by check_encoding when enabled; skip double-reporting here.
            continue

        for line_no, line in enumerate(text.splitlines(), 1):
            for col_idx, ch in enumerate(line):
                if ch in BIDI_CONTROLS:
                    findings.append(f"{rel}:{line_no}: bidi control {BIDI_CONTROLS[ch]}")
                elif ch in INVISIBLE_CHARS:
                    findings.append(f"{rel}:{line_no}: invisible character {INVISIBLE_CHARS[ch]}")
                elif ch == "\ufeff" and not (line_no == 1 and col_idx == 0):
                    findings.append(f"{rel}:{line_no}: mid-file byte order mark (U+FEFF)")
                elif 0xE0000 <= ord(ch) <= 0xE007F:
                    findings.append(
                        f"{rel}:{line_no}: Unicode Tag smuggling character (U+{ord(ch):04X})"
                    )
                elif 0xFE00 <= ord(ch) <= 0xFE0F or 0xE0100 <= ord(ch) <= 0xE01EF:
                    findings.append(
                        f"{rel}:{line_no}: variation selector smuggling character (U+{ord(ch):04X})"
                    )

        for match in HTML_COMMENT_RE.finditer(text):
            body = match.group(1)
            stripped = body.strip().lower()
            if not stripped or stripped == "more":
                continue
            comment_start_line = text.count("\n", 0, match.start()) + 1
            for label, pattern in PROMPT_INJECTION_PATTERNS:
                hit = pattern.search(body)
                if hit:
                    hit_line = comment_start_line + body.count("\n", 0, hit.start())
                    findings.append(
                        f"{rel}:{hit_line}: hidden HTML comment contains {label}"
                    )

        for match in MD_REF_COMMENT_RE.finditer(text):
            body = match.group(1)
            comment_line = text.count("\n", 0, match.start()) + 1
            for label, pattern in PROMPT_INJECTION_PATTERNS:
                if pattern.search(body):
                    findings.append(
                        f"{rel}:{comment_line}: hidden Markdown reference-link comment contains {label}"
                    )
    return len(files), findings


def resolve_patterns(root: Path, patterns: list[str], label: str) -> tuple[list[Path], list[str]]:
    matched: list[Path] = []
    errors: list[str] = []
    seen: set[Path] = set()
    for pat in patterns:
        hits = sorted(p for p in root.glob(pat) if p.is_file())
        if not hits:
            errors.append(f"{label} pattern matched zero files: {pat}")
            continue
        for hit in hits:
            if hit not in seen:
                seen.add(hit)
                matched.append(hit)
    return matched, errors


def check_reports(root: Path, patterns: list[str]) -> tuple[int, list[str]]:
    files, findings = resolve_patterns(root, patterns, "report-files")
    for file_path in files:
        rel = file_path.relative_to(root).as_posix()
        try:
            text = file_path.read_bytes().decode("utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            findings.append(f"{rel}: unable to read UTF-8 report ({exc})")
            continue
        if "Report Complete" not in text:
            findings.append(f"{rel}: missing explicit 'Report Complete' trailer")
        if not UTC_TIMESTAMP_RE.search(text):
            findings.append(f"{rel}: missing UTC timestamp (YYYY-MM-DD[T ]HH:MM...Z|UTC)")
        if not VERSION_OR_COMMIT_RE.search(text):
            findings.append(f"{rel}: missing provenance version/commit field")
        if not HOST_OR_EDITION_RE.search(text):
            findings.append(f"{rel}: missing PowerShell edition/host provenance field")
    return len(files), findings


def check_notices(root: Path, patterns: list[str]) -> tuple[int, list[str]]:
    files, findings = resolve_patterns(root, patterns, "notice-files")
    for file_path in files:
        rel = file_path.relative_to(root).as_posix()
        try:
            text = file_path.read_bytes().decode("utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            findings.append(f"{rel}: unable to read UTF-8 notice file ({exc})")
            continue
        if not any(phrase in text for phrase in NOTICE_PHRASES):
            findings.append(f"{rel}: missing community research / personal project notice")
    return len(files), findings


def _scan_text_field(label: str, text: str, *, check_markdown_escapes: bool) -> list[str]:
    findings: list[str] = []
    if not text:
        return findings

    for match in BARE_CR_RE.finditer(text):
        line_no = text.count("\n", 0, match.start()) + 1
        findings.append(f"{label}:{line_no}: stray carriage return (U+000D)")

    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    for line_no, line in enumerate(normalized.split("\n"), 1):
        for col_idx, ch in enumerate(line):
            if CONTROL_CHAR_RE.match(ch):
                findings.append(f"{label}:{line_no}: stray control character (U+{ord(ch):04X})")
            elif ch == REPLACEMENT_CHAR:
                findings.append(f"{label}:{line_no}: Unicode replacement character (U+FFFD)")
            elif ch in BIDI_CONTROLS:
                findings.append(f"{label}:{line_no}: bidi control {BIDI_CONTROLS[ch]}")
            elif ch in INVISIBLE_CHARS:
                findings.append(f"{label}:{line_no}: invisible character {INVISIBLE_CHARS[ch]}")
            elif ch == "\ufeff" and not (line_no == 1 and col_idx == 0):
                findings.append(f"{label}:{line_no}: mid-file byte order mark (U+FEFF)")
            elif 0xE0000 <= ord(ch) <= 0xE007F:
                findings.append(
                    f"{label}:{line_no}: Unicode Tag smuggling character (U+{ord(ch):04X})"
                )
            elif 0xFE00 <= ord(ch) <= 0xFE0F or 0xE0100 <= ord(ch) <= 0xE01EF:
                findings.append(
                    f"{label}:{line_no}: variation selector smuggling character (U+{ord(ch):04X})"
                )
        for name, marker in MOJIBAKE_MARKERS:
            if marker in line:
                findings.append(f"{label}:{line_no}: {name}")
        if check_markdown_escapes:
            if MANGLED_FENCE_RE.match(line):
                findings.append(f"{label}:{line_no}: mangled backslash code fence")
            if ESCAPED_BACKTICK_RE.search(line):
                findings.append(f"{label}:{line_no}: backslash-escaped backtick")
    return findings


def check_pr_text(title: str, body: str) -> list[str]:
    findings: list[str] = []
    findings.extend(_scan_text_field("pr-title", title, check_markdown_escapes=True))
    findings.extend(_scan_text_field("pr-body", body, check_markdown_escapes=True))
    return findings


def _read_pr_field(file_arg: str, env_var: str, label: str) -> tuple[str, str | None]:
    if file_arg:
        path = Path(file_arg)
        try:
            return path.read_bytes().decode("utf-8"), None
        except (OSError, UnicodeDecodeError) as exc:
            return "", f"{label}: unable to read UTF-8 file {file_arg} ({exc})"
    return os.environ.get(env_var, ""), None


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Check UTF-8 encoding, mojibake, report provenance, and notices."
    )
    parser.add_argument("--root", default=".", help="Repository root directory to scan.")
    parser.add_argument(
        "--check-encoding",
        dest="check_encoding",
        action="store_true",
        default=True,
        help="Scan tracked text files for strict UTF-8 and Windows-1252 mojibake (default).",
    )
    parser.add_argument(
        "--no-check-encoding",
        dest="check_encoding",
        action="store_false",
        help="Skip encoding and mojibake scanning.",
    )
    parser.add_argument(
        "--check-agent-safety",
        dest="check_agent_safety",
        action="store_true",
        default=True,
        help="Scan tracked text files for bidi controls, invisible/tag smuggling chars, and hidden prompt-injection comments (default).",
    )
    parser.add_argument(
        "--no-check-agent-safety",
        dest="check_agent_safety",
        action="store_false",
        help="Skip agent-safety and hidden-character scanning.",
    )
    parser.add_argument(
        "--skip-paths",
        default="",
        help="Comma- or newline-separated repo-relative path prefixes to skip.",
    )
    parser.add_argument(
        "--report-files",
        default="",
        help="Comma- or newline-separated report file paths or globs to check for provenance.",
    )
    parser.add_argument(
        "--notice-files",
        default="",
        help="Comma- or newline-separated file paths or globs to check for the research notice.",
    )
    parser.add_argument(
        "--check-pr-text",
        dest="check_pr_text",
        action="store_true",
        default=False,
        help="Check PR title/body from HYGIENE_PR_TITLE/HYGIENE_PR_BODY env vars (or --pr-*-file) for stray control chars, U+FFFD, mojibake, bidi/invisible chars, and mangled fences.",
    )
    parser.add_argument(
        "--pr-title-file",
        default="",
        help="Optional UTF-8 file containing a PR title to check offline (implies --check-pr-text).",
    )
    parser.add_argument(
        "--pr-body-file",
        default="",
        help="Optional UTF-8 file containing a PR body to check offline (implies --check-pr-text).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    root = Path(args.root).resolve()
    skip_paths = parse_list_arg(args.skip_paths)
    report_patterns = parse_list_arg(args.report_files)
    notice_patterns = parse_list_arg(args.notice_files)

    all_findings: list[str] = []
    summary_parts: list[str] = []

    if args.check_encoding:
        count, findings = check_encoding(root, skip_paths)
        all_findings.extend(findings)
        summary_parts.append(f"encoding={count} files")

    if args.check_agent_safety:
        count, findings = check_agent_safety(root, skip_paths)
        all_findings.extend(findings)
        summary_parts.append(f"agent_safety={count} files")

    if report_patterns:
        count, findings = check_reports(root, report_patterns)
        all_findings.extend(findings)
        summary_parts.append(f"reports={count} files")

    if notice_patterns:
        count, findings = check_notices(root, notice_patterns)
        all_findings.extend(findings)
        summary_parts.append(f"notices={count} files")

    if args.check_pr_text or args.pr_title_file or args.pr_body_file:
        explicit_files = bool(args.pr_title_file or args.pr_body_file)
        pr_author = os.environ.get("HYGIENE_PR_AUTHOR", "").strip()
        gh_actor = os.environ.get("GITHUB_ACTOR", "").strip()
        if not explicit_files and (
            pr_author == "dependabot[bot]" or gh_actor == "dependabot[bot]"
        ):
            summary_parts.append("pr_text=skipped(dependabot)")
        else:
            title, title_err = _read_pr_field(args.pr_title_file, "HYGIENE_PR_TITLE", "pr-title")
            body, body_err = _read_pr_field(args.pr_body_file, "HYGIENE_PR_BODY", "pr-body")
            if title_err:
                all_findings.append(title_err)
            if body_err:
                all_findings.append(body_err)
            all_findings.extend(check_pr_text(title, body))
            summary_parts.append("pr_text=checked")

    if all_findings:
        for item in all_findings:
            print(f"::error::{item}")
        print(f"RESULT FAIL {len(all_findings)} hygiene finding(s) ({', '.join(summary_parts)})")
        return 1

    print(f"RESULT PASS hygiene checks clean ({', '.join(summary_parts) or 'no checks selected'})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
