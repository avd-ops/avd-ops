"""Check repository encoding, mojibake, report provenance, and notice hygiene.

Stdlib-only (Guardrail 6) and reusable across avd-ops repositories (ADR 0046):

  python3 scripts/ops/check_hygiene.py --root .
  python3 scripts/ops/check_hygiene.py --root . --report-files "examples/sample-*.html"
  python3 scripts/ops/check_hygiene.py --root . --notice-files "README.md,docs/script-and-report-standards.md"
"""

from __future__ import annotations

import argparse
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

NOTICE_PHRASES = (
    "Community research project. Use at your own risk. No warranty.",
    "Personal project, not for production",
)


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

    if report_patterns:
        count, findings = check_reports(root, report_patterns)
        all_findings.extend(findings)
        summary_parts.append(f"reports={count} files")

    if notice_patterns:
        count, findings = check_notices(root, notice_patterns)
        all_findings.extend(findings)
        summary_parts.append(f"notices={count} files")

    if all_findings:
        for item in all_findings:
            print(f"::error::{item}")
        print(f"RESULT FAIL {len(all_findings)} hygiene finding(s) ({', '.join(summary_parts)})")
        return 1

    print(f"RESULT PASS hygiene checks clean ({', '.join(summary_parts) or 'no checks selected'})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
