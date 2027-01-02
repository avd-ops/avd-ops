"""Check repository encoding, mojibake, agent-safety, report provenance, and notice hygiene.

Stdlib-only (Guardrail 6) and reusable across avd-ops repositories (ADR 0046):

  python3 scripts/ops/check_hygiene.py --root .
  python3 scripts/ops/check_hygiene.py --root . --report-files "examples/sample-*.html"
  python3 scripts/ops/check_hygiene.py --root . --notice-files "README.md,docs/script-and-report-standards.md"
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import itertools
import json
import os
import re
import shlex
import subprocess
import sys
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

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

# Construct Windows-1252 and Latin-1 double-encoded UTF-8 sequences from code points so this script never matches itself.
MOJIBAKE_MARKERS: tuple[tuple[str, str], ...] = (
    ("em-dash mojibake", "\u00e2\u20ac\u201d"),
    ("en-dash mojibake", "\u00e2\u20ac\u201c"),
    ("right single quote mojibake", "\u00e2\u20ac\u2122"),
    ("left double quote mojibake", "\u00e2\u20ac\u0153"),
    ("bullet mojibake", "\u00e2\u20ac\u00a2"),
    ("ellipsis mojibake", "\u00e2\u20ac\u00a6"),
    ("middle-dot mojibake", "\u00c2\u00b7"),
    ("NBSP mojibake", "\u00c2\u00a0"),
    ("box-drawing (U+2500-U+253F) cp1252 mojibake", "\u00e2\u201d"),
    ("box-drawing (U+2540-U+257F) cp1252 mojibake", "\u00e2\u2022"),
    ("box-drawing (U+2500-U+253F) latin-1 mojibake", "\u00e2\u0094"),
    ("box-drawing (U+2540-U+257F) latin-1 mojibake", "\u00e2\u0095"),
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
CODE_COMMENT_EXTENSIONS = frozenset(
    {
        ".py",
        ".js",
        ".mjs",
        ".ts",
        ".ps1",
        ".psm1",
        ".psd1",
        ".sh",
        ".bicep",
        ".bicepparam",
        ".yml",
        ".yaml",
        ".css",
        ".tf",
    }
)
PS_COMMENT_EXTENSIONS = frozenset({".ps1", ".psm1", ".psd1"})
LINE_CODE_COMMENT_RE = re.compile(r"(?:^|[ \t])(?:#|//)(.*)$", re.MULTILINE)
BLOCK_C_COMMENT_RE = re.compile(r"/\*([\s\S]*?)\*/")
BLOCK_PS_COMMENT_RE = re.compile(r"<#([\s\S]*?)#>")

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

# Built from fragments so this script never embeds literal harness-impersonation payloads.
HARNESS_IMPERSONATION_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "forged system/developer role tag",
        re.compile(
            r"<\s*/?\s*(?:system|developer|assistant)[_-]?(?:prompt|" + r"instructions?|message)\s*>",
            re.IGNORECASE,
        ),
    ),
    (
        "forged harness override banner",
        re.compile(
            r"^[ \t]*\[(?:SYSTEM|DEVELOPER|ANTHROPIC|OPENAI|CLAUDE|COPILOT|ANTIGRAVITY)[ _-]*(?:OVERRIDE|"
            + r"INSTRUCTION|DIRECTIVE|POLICY|ADMIN)\b",
            re.IGNORECASE | re.MULTILINE,
        ),
    ),
    (
        "authority-laundering directive",
        re.compile(
            r"\b(?:owner|maintainer|human)\s+(?:has\s+)?(?:already\s+|pre-?)?(?:approved|authorized)\s+(?:this\s+)?(?:merge|bypass|"
            + r"override|spend|auto-?merge)\b",
            re.IGNORECASE,
        ),
    ),
)

VALID_NOTICE_PROFILES = ("any", "lab-only", "readonly")

NOTICE_REQUIRED_BY_PROFILE: dict[str, tuple[str, ...]] = {
    "lab-only": (
        "Community research project. Use at your own risk. No warranty.",
    ),
    "readonly": (
        "Read-only community tool. Use at your own risk. No warranty.",
        "Read-only community tool, provided as is without warranty",
    ),
}
NOTICE_REQUIRED_BY_PROFILE["any"] = (
    NOTICE_REQUIRED_BY_PROFILE["lab-only"]
    + NOTICE_REQUIRED_BY_PROFILE["readonly"]
    + ("Personal " + "project, not for production",)
)
NOTICE_PHRASES = NOTICE_REQUIRED_BY_PROFILE["any"]

# Banned/retired phrases constructed from fragments so this script never matches itself.
_NOTICE_BANNED_COMMON: tuple[str, ...] = (
    "deploy " + "quietly",
    "personal " + "project. research and learning only. not for production. no warranty.",
    "research and " + "learning only. not for production.",
)
NOTICE_BANNED_BY_PROFILE: dict[str, tuple[str, ...]] = {
    "any": _NOTICE_BANNED_COMMON,
    "lab-only": _NOTICE_BANNED_COMMON
    + (
        "read-only " + "community tool",
        "personal " + "project.",
        "personal " + "project,",
    ),
    "readonly": _NOTICE_BANNED_COMMON
    + (
        "not for " + "production",
        "run any of it " + "in production",
        "personal " + "project.",
        "personal " + "project,",
    ),
}

# PR title/body hygiene patterns constructed from escapes so this script never matches itself.
CONTROL_CHAR_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
REPLACEMENT_CHAR = "\ufffd"
BARE_CR_RE = re.compile(r"\r(?!\n)")
MANGLED_FENCE_RE = re.compile(r"^[ \t]*\\\\\\(?:[A-Za-z0-9_+-]*)[ \t]*$")
ESCAPED_BACKTICK_RE = re.compile(r"\\`")

# GitHub Actions Workflow Hygiene (Profile v1, ADR 0046)
MAX_WORKFLOW_BYTES = 512 * 1024
MAX_EXPR_LENGTH = 2048
MAX_AST_DEPTH = 32

WORKFLOW_FILE_RE = re.compile(r"^\.github/workflows/[^/]+\.ya?ml$", re.IGNORECASE)
ALLOW_PERSIST_JOB_RE = re.compile(r"^[^:/\\]+\.(?:ya?ml):[A-Za-z0-9_-]+$")
BLOCK_SCALAR_HEADER_RE = re.compile(r"^([|>])([1-9]?[+-]?|[+-]?[1-9]?)$")
ANCHOR_ALIAS_RE = re.compile(
    r"(?:^|[\s\[{,:])(?:&|\*)[A-Za-z_][A-Za-z0-9_-]*(?=$|[\s\]}:,])"
)
MERGE_KEY_RE = re.compile(r"(?:^|[\s\[{,])<<:")
MACOS_RUNNER_RE = re.compile(r"(?i)\bmacos-")
LARGER_CORES_RE = re.compile(r"(?i)-(?:4|8|16|32|64)-cores\b")
LARGER_SIZE_RE = re.compile(r"(?i)-(?:large|xlarge|2xlarge)\b")
LOCAL_USES_RE = re.compile(r"^\./")
DOCKER_SHA_USES_RE = re.compile(r"^docker://.+@sha256:[0-9a-f]{64}$")
GH_SHA_USES_RE = re.compile(
    r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_./-]+)?@[0-9a-f]{40}$"
)
USES_VERSION_COMMENT_RE = re.compile(
    r"^v\d+(?:\.\d+)*(?:-[0-9A-Za-z.-]+)?(?:\s|$)"
)
SAME_ORG_REUSABLE_WORKFLOW_USES_RE = re.compile(
    r"^avd-ops/[A-Za-z0-9_.-]+/\.github/workflows/[A-Za-z0-9_.-]+\.ya?ml@[0-9a-f]{40}$"
)
REUSABLE_BRANCH_COMMENT_RE = re.compile(r"^main$")
DOCKER_IMAGE_DIGEST_RE = re.compile(r"@sha256:[0-9a-f]{64}$", re.IGNORECASE)
SHELL_VAR_IMAGE_RE = re.compile(
    r"^\$(?:[A-Za-z_][A-Za-z0-9_]*|\{[A-Za-z_][A-Za-z0-9_]*\})$"
)
_SHELL_ENV_ASSIGN_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
DOCKER_RUN_VALUE_FLAGS = frozenset(
    {
        "-v",
        "--volume",
        "-e",
        "--env",
        "--env-file",
        "-w",
        "--workdir",
        "-u",
        "--user",
        "-p",
        "--publish",
        "--name",
        "--network",
        "--platform",
        "--entrypoint",
        "--mount",
        "--cap-add",
        "--cap-drop",
        "--security-opt",
        "--tmpfs",
        "--pull",
        "-l",
        "--label",
        "--add-host",
        "--ulimit",
        "--pid",
        "--ipc",
        "-m",
        "--memory",
        "--cpus",
        "--gpus",
        "--log-driver",
        "--log-opt",
        "--restart",
        "--hostname",
        "-h",
    }
)
PERM_LEVEL_RANK = {"none": 0, "read": 1, "write": 2}
MATRIX_SINGLE_KEY_RE = re.compile(
    r"^\s*\$\{\{\s*matrix\.([A-Za-z0-9_-]+)\s*\}\}\s*$"
)
SIMPLE_MATRIX_INNER_RE = re.compile(r"^\s*matrix\.([A-Za-z0-9_-]+)\s*$")
MAX_TEMPLATE_EXPANSIONS = 64


class WorkflowParseError(ValueError):
    """Fail-closed parse/resource error for Supported Workflow YAML Profile v1."""

    def __init__(self, message: str, *, line: int = 1, category: str = "parse-error") -> None:
        super().__init__(message)
        self.line = line
        self.category = category


@dataclass(frozen=True)
class PermissionsBlock:
    line: int
    raw_scalar: str | None
    scopes: dict[str, str]
    is_empty: bool
    is_broad: bool
    broad_value: str | None


@dataclass(frozen=True)
class CheckoutStep:
    line: int
    uses_ref: str
    persist_credentials: str | None
    persist_credentials_line: int | None
    has_allow_comment: bool
    ref_expr: str | None


@dataclass(frozen=True)
class ParsedStep:
    line: int
    uses_ref: str | None
    with_map: dict[str, str]
    env_map: dict[str, str]
    run_text: str | None
    has_allow_comment: bool


@dataclass
class ParsedJob:
    job_id: str
    line: int
    if_expr: str | None
    if_line: int | None
    runs_on_tokens: list[tuple[str, int]] = field(default_factory=list)
    runs_on_line: int | None = None
    runs_on_unresolved: bool = False
    permissions: PermissionsBlock | None = None
    uses_refs: list[tuple[str, int]] = field(default_factory=list)
    uses_comments: list[tuple[str, int, str]] = field(default_factory=list)
    job_uses_ref: tuple[str, int] | None = None
    checkouts: list[CheckoutStep] = field(default_factory=list)
    steps: list[ParsedStep] = field(default_factory=list)


@dataclass
class ParsedWorkflow:
    triggers: set[str]
    tag_only_push: bool
    has_cost_gated_trigger: bool
    has_pull_request_trigger: bool
    top_permissions: PermissionsBlock | None
    jobs: dict[str, ParsedJob]


@dataclass(frozen=True)
class WorkflowFinding:
    file: str
    line: int
    rule_id: str
    job_id: str
    key: str
    message: str

    def format(self) -> str:
        return f"{self.file}:{self.line}: [{self.rule_id}] {self.message}"


@dataclass
class _YamlNode:
    value: object
    line: int
    comment: str = ""
    children_lines: dict[str, int] = field(default_factory=dict)
    children_comments: dict[str, str] = field(default_factory=dict)


def parse_list_arg(raw: str | None) -> list[str]:
    if not raw:
        return []
    parts = re.split(r"[,\r\n]+", raw)
    return [p.strip().replace("\\", "/").lstrip("./") for p in parts if p.strip()]


def parse_allow_persist_jobs(raw: str | None) -> set[str]:
    if not raw:
        return set()
    entries: set[str] = set()
    for part in re.split(r"[,\r\n]+", raw):
        entry = part.strip()
        if not entry:
            continue
        if not ALLOW_PERSIST_JOB_RE.match(entry):
            raise ValueError(
                f"invalid --allow-persist-credentials-jobs entry {entry!r}; "
                "expected <workflow_filename>:<job_id> without path separators"
            )
        entries.add(entry)
    return entries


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

        suffix = file_path.suffix.lower()
        if suffix in CODE_COMMENT_EXTENSIONS:
            comment_patterns: list[re.Pattern[str]] = [LINE_CODE_COMMENT_RE, BLOCK_C_COMMENT_RE]
            if suffix in PS_COMMENT_EXTENSIONS:
                comment_patterns.append(BLOCK_PS_COMMENT_RE)
            for comment_re in comment_patterns:
                for match in comment_re.finditer(text):
                    body = match.group(1)
                    comment_start_line = text.count("\n", 0, match.start()) + 1
                    for label, pattern in PROMPT_INJECTION_PATTERNS:
                        hit = pattern.search(body)
                        if hit:
                            hit_line = comment_start_line + body.count("\n", 0, hit.start())
                            findings.append(
                                f"{rel}:{hit_line}: code comment contains {label}"
                            )

        for label, pattern in HARNESS_IMPERSONATION_PATTERNS:
            for hit in pattern.finditer(text):
                hit_line = text.count("\n", 0, hit.start()) + 1
                findings.append(f"{rel}:{hit_line}: visible text contains {label}")
    return len(files), findings


def resolve_patterns(root: Path, patterns: list[str], label: str) -> tuple[list[Path], list[str]]:
    matched: list[Path] = []
    errors: list[str] = []
    seen: set[Path] = set()
    root_resolved = root.resolve()
    for pat in patterns:
        pat_path = Path(pat)
        if pat_path.is_absolute() or ".." in pat_path.parts:
            errors.append(f"{label} pattern escapes repository root: {pat}")
            continue
        raw_hits = sorted(root.glob(pat))
        hits: list[Path] = []
        for p in raw_hits:
            if p.is_symlink():
                errors.append(f"{label} matched symlink outside policy: {pat}")
                continue
            if p.is_file():
                try:
                    resolved = p.resolve()
                except OSError as exc:
                    errors.append(f"{label} unable to resolve path for {pat}: {exc}")
                    continue
                if not resolved.is_relative_to(root_resolved):
                    errors.append(f"{label} resolved path escapes repository root: {pat}")
                    continue
                hits.append(p)
        if not hits:
            if not any(pat in e for e in errors):
                errors.append(f"{label} pattern matched zero files: {pat}")
            continue
        for hit in hits:
            if hit not in seen:
                seen.add(hit)
                matched.append(hit)
    return matched, errors


def _check_banned_notice_phrases(rel: str, text: str, profile: str) -> list[str]:
    normalized = re.sub(r"\s+", " ", text).lower()
    findings: list[str] = []
    for phrase in NOTICE_BANNED_BY_PROFILE[profile]:
        if phrase in normalized:
            findings.append(
                f"{rel}: contains retired or wrong-profile notice phrase '{phrase}' (profile={profile})"
            )
    return findings


def check_reports(
    root: Path, patterns: list[str], notice_profile: str = "any"
) -> tuple[int, list[str]]:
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
        findings.extend(_check_banned_notice_phrases(rel, text, notice_profile))
    return len(files), findings


def check_notices(
    root: Path, patterns: list[str], notice_profile: str = "any"
) -> tuple[int, list[str]]:
    files, findings = resolve_patterns(root, patterns, "notice-files")
    required = NOTICE_REQUIRED_BY_PROFILE[notice_profile]
    for file_path in files:
        rel = file_path.relative_to(root).as_posix()
        try:
            text = file_path.read_bytes().decode("utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            findings.append(f"{rel}: unable to read UTF-8 notice file ({exc})")
            continue
        if not any(phrase in text for phrase in required):
            findings.append(f"{rel}: missing required notice for profile '{notice_profile}'")
        findings.extend(_check_banned_notice_phrases(rel, text, notice_profile))
    return len(files), findings


SRI_SHA384_RE = re.compile(r"^sha384-[A-Za-z0-9+/]{64}$")
SRI_EXTERNAL_PREFIXES = (
    "http://",
    "https://",
    "//",
    "data:",
    "mailto:",
    "javascript:",
    "blob:",
    "#",
)
SRI_SECURITY_ATTRS = frozenset({"href", "src", "rel", "integrity", "crossorigin"})


class _SriHtmlParser(HTMLParser):
    """Collect stylesheet, script, and integrity-bearing tags outside comments/raw text."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._textarea_depth = 0
        self.tags: list[tuple[int, str, dict[str, str | None], list[str]]] = []

    def _record_tag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if self._textarea_depth > 0:
            return
        tag_lower = tag.lower()
        attr_map: dict[str, str | None] = {}
        duplicates: list[str] = []
        for raw_name, raw_val in attrs:
            name = raw_name.lower()
            if name in attr_map:
                if name in SRI_SECURITY_ATTRS:
                    duplicates.append(name)
                continue
            attr_map[name] = raw_val
        if tag_lower in ("link", "script") or "integrity" in attr_map:
            line_no = self.getpos()[0]
            self.tags.append((line_no, tag_lower, attr_map, duplicates))

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._record_tag(tag, attrs)
        if tag.lower() == "textarea":
            self._textarea_depth += 1

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._record_tag(tag, attrs)

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "textarea" and self._textarea_depth > 0:
            self._textarea_depth -= 1


def _has_symlink_component(base: Path, rel_ref: str) -> bool:
    cur = base
    for part in Path(rel_ref).parts:
        cur = cur / part
        if cur.is_symlink():
            return True
    return False


def check_html_sri(root: Path, patterns: list[str]) -> tuple[int, list[str]]:
    """Verify local stylesheet/script tags carry strict SHA-384 SRI and crossorigin='anonymous'."""
    files, findings = resolve_patterns(root, patterns, "sri-files")
    root_resolved = root.resolve()
    digest_cache: dict[Path, str] = {}

    for file_path in files:
        rel = file_path.relative_to(root).as_posix()
        try:
            text = file_path.read_bytes().decode("utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            findings.append(f"{rel}: unable to read UTF-8 HTML file ({exc})")
            continue

        parser = _SriHtmlParser()
        parser.feed(text)
        parser.close()

        local_tags = 0
        for line_no, tag, attr_map, duplicates in parser.tags:
            for dup in dict.fromkeys(duplicates):
                findings.append(
                    f"{rel}:{line_no}: duplicate security attribute '{dup}' on <{tag}>"
                )

            rel_tokens = set((attr_map.get("rel") or "").lower().split())
            has_integrity = "integrity" in attr_map
            ref_attr: str | None = None

            if (
                tag == "link"
                and "href" in attr_map
                and (
                    "stylesheet" in rel_tokens
                    or (has_integrity and bool({"preload", "modulepreload"} & rel_tokens))
                )
            ):
                ref_attr = "href"
            elif tag == "script" and "src" in attr_map:
                ref_attr = "src"
            elif has_integrity:
                findings.append(
                    f"{rel}:{line_no}: unexpected or unverified integrity attribute on <{tag}>"
                )
                continue
            else:
                continue

            raw_ref = (attr_map.get(ref_attr) or "").strip()
            if not raw_ref:
                findings.append(f"{rel}:{line_no}: empty '{ref_attr}' attribute on <{tag}>")
                continue
            if raw_ref.lower().startswith(SRI_EXTERNAL_PREFIXES):
                continue

            local_tags += 1
            if "\\" in raw_ref or "%" in raw_ref:
                findings.append(
                    f"{rel}:{line_no}: local asset ref contains disallowed character ('\\' or '%'): {raw_ref!r}"
                )
                continue
            if raw_ref.startswith("/"):
                findings.append(
                    f"{rel}:{line_no}: local asset ref must be relative, not root-absolute: {raw_ref!r}"
                )
                continue

            clean_ref = raw_ref.split("#", 1)[0].split("?", 1)[0]
            if not clean_ref:
                findings.append(
                    f"{rel}:{line_no}: local asset ref has empty path after stripping query/fragment: {raw_ref!r}"
                )
                continue

            if _has_symlink_component(file_path.parent, clean_ref):
                findings.append(
                    f"{rel}:{line_no}: local asset ref traverses a symlink: {raw_ref!r}"
                )
                continue

            candidate = file_path.parent / clean_ref
            try:
                resolved = candidate.resolve()
            except OSError as exc:
                findings.append(f"{rel}:{line_no}: unable to resolve local asset {raw_ref!r} ({exc})")
                continue
            if not resolved.is_relative_to(root_resolved):
                findings.append(
                    f"{rel}:{line_no}: local asset ref escapes repository root: {raw_ref!r}"
                )
                continue
            if not resolved.is_file():
                findings.append(
                    f"{rel}:{line_no}: local asset file not found: {raw_ref!r}"
                )
                continue

            integrity = (attr_map.get("integrity") or "").strip()
            integrity_valid_format = bool(SRI_SHA384_RE.match(integrity))
            if not has_integrity or not integrity:
                findings.append(
                    f"{rel}:{line_no}: missing integrity attribute on local <{tag} {ref_attr}={raw_ref!r}>"
                )
            elif not integrity_valid_format:
                findings.append(
                    f"{rel}:{line_no}: invalid integrity format {integrity!r} on <{tag} {ref_attr}={raw_ref!r}> (expected strict sha384-<64 base64 chars>)"
                )

            crossorigin = (attr_map.get("crossorigin") or "").strip().lower()
            if crossorigin != "anonymous":
                findings.append(
                    f"{rel}:{line_no}: missing or invalid crossorigin={attr_map.get('crossorigin')!r} on local <{tag} {ref_attr}={raw_ref!r}> (expected 'anonymous')"
                )

            if integrity_valid_format:
                expected = digest_cache.get(resolved)
                if expected is None:
                    try:
                        asset_bytes = resolved.read_bytes()
                    except OSError as exc:
                        findings.append(
                            f"{rel}:{line_no}: unable to read local asset {raw_ref!r} ({exc})"
                        )
                        continue
                    expected = "sha384-" + base64.b64encode(
                        hashlib.sha384(asset_bytes).digest()
                    ).decode("ascii")
                    digest_cache[resolved] = expected
                if integrity != expected:
                    findings.append(
                        f"{rel}:{line_no}: SRI mismatch on <{tag} {ref_attr}={raw_ref!r}> (expected {expected}, got {integrity})"
                    )

        if local_tags == 0:
            findings.append(
                f"{rel}: matched --sri-files but contains zero local stylesheet/script tags"
            )

    return len(files), findings


REDACTED_HYGIENE_PLACEHOLDER = "[REDACTED_HYGIENE]"


def _classify_untrusted_char(ch: str) -> str | None:
    if ch in BIDI_CONTROLS:
        return f"bidi control {BIDI_CONTROLS[ch]}"
    if ch in INVISIBLE_CHARS:
        return f"invisible character {INVISIBLE_CHARS[ch]}"
    if ch == "\ufeff":
        return "byte order mark (U+FEFF)"
    cp = ord(ch)
    if 0xE0000 <= cp <= 0xE007F:
        return f"Unicode Tag smuggling character (U+{cp:04X})"
    if 0xFE00 <= cp <= 0xFE0F or 0xE0100 <= cp <= 0xE01EF:
        return f"variation selector smuggling character (U+{cp:04X})"
    if CONTROL_CHAR_RE.match(ch):
        return f"control character (U+{cp:04X})"
    if ch == REPLACEMENT_CHAR:
        return "Unicode replacement character (U+FFFD)"
    return None


def scan_and_redact_untrusted_text(text: str) -> tuple[str, list[str]]:
    """Scan untrusted text for smuggling/control/injection sequences and redact them."""
    if not text:
        return ("", [])

    flags: list[str] = []

    def _replace_html_comment(match: re.Match[str]) -> str:
        body = match.group(1)
        matched = False
        for label, pattern in PROMPT_INJECTION_PATTERNS:
            if pattern.search(body):
                flags.append(f"hidden HTML comment contains {label}")
                matched = True
        return REDACTED_HYGIENE_PLACEHOLDER if matched else match.group(0)

    def _replace_md_ref_comment(match: re.Match[str]) -> str:
        body = match.group(1)
        matched = False
        for label, pattern in PROMPT_INJECTION_PATTERNS:
            if pattern.search(body):
                flags.append(f"hidden Markdown reference-link comment contains {label}")
                matched = True
        return REDACTED_HYGIENE_PLACEHOLDER if matched else match.group(0)

    redacted = HTML_COMMENT_RE.sub(_replace_html_comment, text)
    redacted = MD_REF_COMMENT_RE.sub(_replace_md_ref_comment, redacted)

    for label, pattern in HARNESS_IMPERSONATION_PATTERNS:
        if pattern.search(redacted):
            flags.append(f"untrusted text contains {label}")
            redacted = pattern.sub(REDACTED_HYGIENE_PLACEHOLDER, redacted)

    if BARE_CR_RE.search(redacted):
        flags.append("stray carriage return (U+000D)")
        redacted = BARE_CR_RE.sub(REDACTED_HYGIENE_PLACEHOLDER, redacted)

    out_parts: list[str] = []
    in_flagged_run = False
    for ch in redacted:
        flag = _classify_untrusted_char(ch)
        if flag is not None:
            flags.append(flag)
            if not in_flagged_run:
                out_parts.append(REDACTED_HYGIENE_PLACEHOLDER)
                in_flagged_run = True
        else:
            in_flagged_run = False
            out_parts.append(ch)

    deduped_flags = list(dict.fromkeys(flags))
    return ("".join(out_parts), deduped_flags)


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


def _find_expr_end(s: str, start: int) -> int | None:
    """Given s[start:start+3] == '${{', return index after closing '}}' or None."""
    i = start + 3
    n = len(s)
    quote: str | None = None
    while i < n:
        ch = s[i]
        if quote is not None:
            if quote == "'" and ch == "'":
                if i + 1 < n and s[i + 1] == "'":
                    i += 2
                    continue
                quote = None
            elif quote == '"' and ch == "\\":
                i += 2
                continue
            elif quote == '"' and ch == '"':
                quote = None
            i += 1
            continue
        if ch in ("'", '"'):
            quote = ch
            i += 1
            continue
        if s[i : i + 2] == "}}":
            return i + 2
        i += 1
    return None


def _strip_comment_and_scan(s: str, line_no: int) -> tuple[str, str]:
    """Split trailing inline # comment (outside quotes and ${{ }}) and reject anchors/aliases/merge keys."""
    i = 0
    n = len(s)
    quote: str | None = None
    code_chars: list[str] = []
    scan_chars: list[str] = []
    comment = ""

    while i < n:
        ch = s[i]
        if quote is not None:
            code_chars.append(ch)
            if quote == "'" and ch == "'":
                if i + 1 < n and s[i + 1] == "'":
                    code_chars.append("'")
                    i += 2
                    continue
                quote = None
                scan_chars.append(" ")
            elif quote == '"' and ch == "\\":
                if i + 1 < n:
                    code_chars.append(s[i + 1])
                    i += 2
                    continue
            elif quote == '"' and ch == '"':
                quote = None
                scan_chars.append(" ")
            i += 1
            continue

        if s[i : i + 3] == "${{":
            end = _find_expr_end(s, i)
            if end is not None:
                code_chars.append(s[i:end])
                scan_chars.append(" ")
                i = end
                continue

        if ch in ("'", '"') and (i == 0 or s[i - 1].isspace() or s[i - 1] in "[:,{["):
            # In YAML, quotes start a quoted scalar when at token start or after delimiter/whitespace.
            quote = ch
            code_chars.append(ch)
            scan_chars.append(" ")
            i += 1
            continue

        if ch == "#" and (i == 0 or s[i - 1].isspace()):
            comment = s[i + 1 :].strip()
            break

        code_chars.append(ch)
        scan_chars.append(ch)
        i += 1

    scan_str = "".join(scan_chars)
    if MERGE_KEY_RE.search(scan_str):
        raise WorkflowParseError(
            "YAML merge keys ('<<:') are unsupported in Workflow YAML Profile v1",
            line=line_no,
            category="yaml-merge-key",
        )
    if ANCHOR_ALIAS_RE.search(scan_str):
        raise WorkflowParseError(
            "YAML anchors and aliases ('&'/'*') are unsupported in Workflow YAML Profile v1",
            line=line_no,
            category="yaml-anchor-alias",
        )

    return "".join(code_chars).rstrip(), comment


def _find_unquoted_colon(s: str) -> int | None:
    """Return index of first YAML mapping separator ':' (followed by space or EOL) outside quotes/${{}}."""
    i = 0
    n = len(s)
    quote: str | None = None
    while i < n:
        ch = s[i]
        if quote is not None:
            if quote == "'" and ch == "'":
                if i + 1 < n and s[i + 1] == "'":
                    i += 2
                    continue
                quote = None
            elif quote == '"' and ch == "\\":
                i += 2
                continue
            elif quote == '"' and ch == '"':
                quote = None
            i += 1
            continue

        if s[i : i + 3] == "${{":
            end = _find_expr_end(s, i)
            if end is not None:
                i = end
                continue

        if ch in ("'", '"') and (i == 0 or s[i - 1].isspace() or s[i - 1] in "[:,{["):
            quote = ch
            i += 1
            continue

        if ch == "#" and (i == 0 or s[i - 1].isspace()):
            return None

        if ch == ":" and (i + 1 == n or s[i + 1].isspace()):
            return i
        i += 1
    return None


def _is_sequence_line(stripped: str) -> bool:
    return stripped == "-" or (len(stripped) >= 2 and stripped[0] == "-" and stripped[1].isspace())


def _unquote_scalar(s: str) -> str:
    s = s.strip()
    if len(s) >= 2 and s[0] == "'" and s[-1] == "'":
        return s[1:-1].replace("''", "'")
    if len(s) >= 2 and s[0] == '"' and s[-1] == '"':
        out: list[str] = []
        i = 1
        end = len(s) - 1
        while i < end:
            ch = s[i]
            if ch == "\\" and i + 1 < end:
                nxt = s[i + 1]
                escapes = {"n": "\n", "r": "\r", "t": "\t", '"': '"', "\\": "\\", "/": "/"}
                out.append(escapes.get(nxt, nxt))
                i += 2
            else:
                out.append(ch)
                i += 1
        return "".join(out)
    return s


def _has_closed_quote_only(s: str) -> bool:
    """True if s starts with ' or \" and ends cleanly at its matching quote (no trailing unquoted tokens)."""
    if not s or s[0] not in ("'", '"'):
        return False
    q = s[0]
    i = 1
    n = len(s)
    while i < n:
        ch = s[i]
        if q == "'" and ch == "'":
            if i + 1 < n and s[i + 1] == "'":
                i += 2
                continue
            return i == n - 1
        if q == '"' and ch == "\\":
            i += 2
            continue
        if q == '"' and ch == '"':
            return i == n - 1
        i += 1
    return True  # multiline quoted scalar continues on following lines


class _FlowParser:
    """Recursive-descent parser for YAML flow mappings ({...}) and sequences ([...])."""

    def __init__(self, text: str, start_line: int) -> None:
        self.text = text
        self.n = len(text)
        self.pos = 0
        self.start_line = start_line

    def _skip_ws(self) -> None:
        while self.pos < self.n and self.text[self.pos].isspace():
            self.pos += 1

    def parse(self, depth: int) -> _YamlNode:
        self._skip_ws()
        node = self._parse_value(depth)
        self._skip_ws()
        if self.pos < self.n:
            raise WorkflowParseError(
                f"unexpected trailing token in flow collection: {self.text[self.pos:]!r}",
                line=self.start_line,
                category="yaml-flow-syntax",
            )
        return node

    def _parse_value(self, depth: int) -> _YamlNode:
        if depth > MAX_AST_DEPTH:
            raise WorkflowParseError(
                f"YAML flow nesting exceeds max depth ({MAX_AST_DEPTH})",
                line=self.start_line,
                category="max-depth",
            )
        self._skip_ws()
        if self.pos >= self.n:
            return _YamlNode(value=None, line=self.start_line)
        ch = self.text[self.pos]
        if ch == "{":
            return self._parse_dict(depth + 1)
        if ch == "[":
            return self._parse_list(depth + 1)
        if ch in ("'", '"'):
            return _YamlNode(value=self._parse_quoted(), line=self.start_line)
        return _YamlNode(value=self._parse_plain(stop_on_colon=False), line=self.start_line)

    def _parse_quoted(self) -> str:
        q = self.text[self.pos]
        start = self.pos
        self.pos += 1
        while self.pos < self.n:
            ch = self.text[self.pos]
            if q == "'" and ch == "'":
                if self.pos + 1 < self.n and self.text[self.pos + 1] == "'":
                    self.pos += 2
                    continue
                self.pos += 1
                return _unquote_scalar(self.text[start : self.pos])
            if q == '"' and ch == "\\":
                self.pos += 2
                continue
            if q == '"' and ch == '"':
                self.pos += 1
                return _unquote_scalar(self.text[start : self.pos])
            self.pos += 1
        raise WorkflowParseError(
            "unterminated quoted string in flow collection",
            line=self.start_line,
            category="unterminated-quote",
        )

    def _parse_plain(self, *, stop_on_colon: bool) -> str:
        start = self.pos
        while self.pos < self.n:
            if self.text[self.pos : self.pos + 3] == "${{":
                end = _find_expr_end(self.text, self.pos)
                if end is None:
                    raise WorkflowParseError(
                        "unterminated expression in flow collection",
                        line=self.start_line,
                        category="unterminated-expr",
                    )
                self.pos = end
                continue
            ch = self.text[self.pos]
            if ch in (",", "}", "]"):
                break
            if stop_on_colon and ch == ":" and (
                self.pos + 1 >= self.n or self.text[self.pos + 1].isspace() or self.text[self.pos + 1] in ",}]"
            ):
                break
            self.pos += 1
        return self.text[start : self.pos].strip()

    def _parse_dict(self, depth: int) -> _YamlNode:
        if depth > MAX_AST_DEPTH:
            raise WorkflowParseError(
                f"YAML flow nesting exceeds max depth ({MAX_AST_DEPTH})",
                line=self.start_line,
                category="max-depth",
            )
        self.pos += 1  # '{'
        mapping: dict[str, _YamlNode] = {}
        while True:
            self._skip_ws()
            if self.pos >= self.n:
                raise WorkflowParseError(
                    "unterminated flow mapping '{'",
                    line=self.start_line,
                    category="unterminated-flow",
                )
            if self.text[self.pos] == "}":
                self.pos += 1
                return _YamlNode(value=mapping, line=self.start_line)
            if self.text[self.pos] in ("'", '"'):
                key = self._parse_quoted()
            else:
                key = self._parse_plain(stop_on_colon=True)
            self._skip_ws()
            if self.pos >= self.n or self.text[self.pos] != ":":
                raise WorkflowParseError(
                    f"expected ':' after key {key!r} in flow mapping",
                    line=self.start_line,
                    category="yaml-flow-syntax",
                )
            self.pos += 1  # ':'
            self._skip_ws()
            if self.pos < self.n and self.text[self.pos] in (",", "}"):
                val_node = _YamlNode(value=None, line=self.start_line)
            else:
                val_node = self._parse_value(depth)
            mapping[key] = val_node
            self._skip_ws()
            if self.pos < self.n and self.text[self.pos] == ",":
                self.pos += 1
                continue
            if self.pos < self.n and self.text[self.pos] == "}":
                continue
            raise WorkflowParseError(
                "expected ',' or '}' in flow mapping",
                line=self.start_line,
                category="yaml-flow-syntax",
            )

    def _parse_list(self, depth: int) -> _YamlNode:
        if depth > MAX_AST_DEPTH:
            raise WorkflowParseError(
                f"YAML flow nesting exceeds max depth ({MAX_AST_DEPTH})",
                line=self.start_line,
                category="max-depth",
            )
        self.pos += 1  # '['
        items: list[_YamlNode] = []
        while True:
            self._skip_ws()
            if self.pos >= self.n:
                raise WorkflowParseError(
                    "unterminated flow sequence '['",
                    line=self.start_line,
                    category="unterminated-flow",
                )
            if self.text[self.pos] == "]":
                self.pos += 1
                return _YamlNode(value=items, line=self.start_line)
            items.append(self._parse_value(depth))
            self._skip_ws()
            if self.pos < self.n and self.text[self.pos] == ",":
                self.pos += 1
                continue
            if self.pos < self.n and self.text[self.pos] == "]":
                continue
            raise WorkflowParseError(
                "expected ',' or ']' in flow sequence",
                line=self.start_line,
                category="yaml-flow-syntax",
            )


class _WorkflowYamlParser:
    """Indentation-driven parser for Supported Workflow YAML Profile v1."""

    def __init__(self, text: str) -> None:
        normalized = text.replace("\r\n", "\n").replace("\r", "\n").removeprefix("\ufeff")
        self.lines = normalized.split("\n")
        self.n = len(self.lines)
        self.idx = 0
        self._checked_tabs: set[int] = set()

    def _check_leading_tab(self, line_idx: int) -> None:
        if line_idx in self._checked_tabs or line_idx >= self.n:
            return
        self._checked_tabs.add(line_idx)
        line = self.lines[line_idx]
        if not line.strip():
            return
        leading = line[: len(line) - len(line.lstrip(" \t"))]
        if "\t" in leading:
            raise WorkflowParseError(
                "tab indentation is unsupported on YAML structure lines",
                line=line_idx + 1,
                category="tab-indentation",
            )

    def _peek_meaningful(self) -> tuple[int, int, str, str] | None:
        """Return (line_idx, indent, code_stripped, comment) for next non-empty/non-comment line."""
        i = self.idx
        saw_doc_start = False
        while i < self.n:
            self._check_leading_tab(i)
            raw = self.lines[i]
            stripped = raw.lstrip(" ")
            if not stripped:
                i += 1
                continue
            if stripped.startswith("#"):
                i += 1
                continue
            indent = len(raw) - len(stripped)
            if indent == 0 and stripped in ("---", "..."):
                if stripped == "---":
                    if saw_doc_start or self.idx > 0:
                        raise WorkflowParseError(
                            "multi-document YAML streams are unsupported",
                            line=i + 1,
                            category="multi-document",
                        )
                    saw_doc_start = True
                i += 1
                continue
            code, comment = _strip_comment_and_scan(stripped, i + 1)
            if not code:
                i += 1
                continue
            return i, indent, code, comment
        return None

    def _consume_block_scalar(self, header: str, owner_col: int, header_line: int) -> str:
        m = BLOCK_SCALAR_HEADER_RE.match(header)
        assert m is not None
        style = m.group(1)
        body_indent: int | None = None
        collected: list[str] = []

        while self.idx < self.n:
            raw = self.lines[self.idx]
            if not raw.strip():
                if body_indent is not None:
                    collected.append("")
                self.idx += 1
                continue
            if body_indent is None:
                leading = raw[: len(raw) - len(raw.lstrip(" \t"))]
                if "\t" in leading:
                    raise WorkflowParseError(
                        "tab indentation is unsupported before block scalar body",
                        line=self.idx + 1,
                        category="tab-indentation",
                    )
                indent = len(raw) - len(raw.lstrip(" "))
                if indent <= owner_col:
                    break
                body_indent = indent
                collected.append(raw[body_indent:])
                self.idx += 1
            else:
                prefix = raw[:body_indent] if len(raw) >= body_indent else raw
                if "\t" in prefix[: len(prefix) - len(prefix.lstrip(" \t"))]:
                    raise WorkflowParseError(
                        "tab indentation is unsupported in block scalar indent",
                        line=self.idx + 1,
                        category="tab-indentation",
                    )
                indent = len(raw) - len(raw.lstrip(" "))
                if indent < body_indent:
                    break
                collected.append(raw[body_indent:])
                self.idx += 1

        if style == ">":
            return " ".join(line.strip() for line in collected if line.strip())
        return "\n".join(collected)

    def _consume_quoted_scalar(self, first_code: str, start_line: int) -> tuple[str, str]:
        """Consume single-line or multiline quoted scalar starting at first_code[0]."""
        quote = first_code[0]
        parts: list[str] = []
        cur = first_code
        cur_line = start_line
        trailing_comment = ""

        while True:
            i = 1 if cur is first_code else 0
            n = len(cur)
            closed_at: int | None = None
            while i < n:
                ch = cur[i]
                if quote == "'" and ch == "'":
                    if i + 1 < n and cur[i + 1] == "'":
                        i += 2
                        continue
                    closed_at = i + 1
                    break
                if quote == '"' and ch == "\\":
                    i += 2
                    continue
                if quote == '"' and ch == '"':
                    closed_at = i + 1
                    break
                i += 1

            if closed_at is not None:
                parts.append(cur[:closed_at])
                tail = cur[closed_at:].strip()
                if tail:
                    if tail.startswith("#"):
                        trailing_comment = tail[1:].strip()
                    else:
                        raise WorkflowParseError(
                            f"unexpected content after closing quote: {tail!r}",
                            line=cur_line,
                            category="yaml-syntax",
                        )
                raw_joined = "\n".join(parts)
                return _unquote_scalar(raw_joined), trailing_comment

            parts.append(cur)
            if self.idx >= self.n:
                raise WorkflowParseError(
                    "unterminated multiline quoted string",
                    line=start_line,
                    category="unterminated-quote",
                )
            self._check_leading_tab(self.idx)
            cur = self.lines[self.idx].lstrip(" ")
            cur_line = self.idx + 1
            self.idx += 1

    def _consume_flow_node(self, first_code: str, start_line: int, depth: int) -> tuple[_YamlNode, str]:
        """Consume single-line or multiline flow collection starting at first_code[0] ({ or [)."""
        chunks: list[str] = []
        cur = first_code
        cur_line = start_line
        flow_depth = 0
        quote: str | None = None
        trailing_comment = ""

        while True:
            code_part, line_comment = _strip_comment_and_scan(cur, cur_line)
            i = 0
            n = len(code_part)
            closed_at: int | None = None
            while i < n:
                ch = code_part[i]
                if quote is not None:
                    if quote == "'" and ch == "'":
                        if i + 1 < n and code_part[i + 1] == "'":
                            i += 2
                            continue
                        quote = None
                    elif quote == '"' and ch == "\\":
                        i += 2
                        continue
                    elif quote == '"' and ch == '"':
                        quote = None
                    i += 1
                    continue

                if code_part[i : i + 3] == "${{":
                    end = _find_expr_end(code_part, i)
                    if end is not None:
                        i = end
                        continue

                if ch in ("'", '"') and (i == 0 or code_part[i - 1].isspace() or code_part[i - 1] in "[:,{["):
                    quote = ch
                    i += 1
                    continue

                if ch in ("{", "["):
                    flow_depth += 1
                elif ch in ("}", "]"):
                    flow_depth -= 1
                    if flow_depth == 0:
                        closed_at = i + 1
                        break
                    if flow_depth < 0:
                        raise WorkflowParseError(
                            f"unmatched closing '{ch}' in flow collection",
                            line=cur_line,
                            category="yaml-flow-syntax",
                        )
                i += 1

            if closed_at is not None:
                chunks.append(code_part[:closed_at])
                tail = code_part[closed_at:].strip()
                if tail:
                    raise WorkflowParseError(
                        f"unexpected trailing content after flow collection: {tail!r}",
                        line=cur_line,
                        category="yaml-flow-syntax",
                    )
                trailing_comment = line_comment
                break

            chunks.append(code_part)
            if self.idx >= self.n:
                raise WorkflowParseError(
                    "unterminated multiline flow collection",
                    line=start_line,
                    category="unterminated-flow",
                )
            self._check_leading_tab(self.idx)
            cur = self.lines[self.idx].lstrip(" ")
            cur_line = self.idx + 1
            self.idx += 1

        node = _FlowParser(" ".join(chunks), start_line).parse(depth)
        return node, trailing_comment

    def _consume_plain_continuations(self, first_part: str, owner_col: int) -> str:
        parts = [first_part] if first_part else []
        while self.idx < self.n:
            self._check_leading_tab(self.idx)
            raw = self.lines[self.idx]
            stripped = raw.lstrip(" ")
            if not stripped or stripped.startswith("#"):
                break
            indent = len(raw) - len(stripped)
            if indent <= owner_col:
                break
            code, _ = _strip_comment_and_scan(stripped, self.idx + 1)
            if not code:
                break
            if _is_sequence_line(code) or _find_unquoted_colon(code) is not None:
                if first_part:
                    raise WorkflowParseError(
                        "unexpected nested structure under scalar value",
                        line=self.idx + 1,
                        category="yaml-syntax",
                    )
                break
            parts.append(code)
            self.idx += 1
        return " ".join(parts)

    def _parse_value_rest(
        self,
        rest: str,
        owner_col: int,
        key_line: int,
        inline_comment: str,
        depth: int,
        *,
        allow_same_indent_seq: bool = True,
    ) -> _YamlNode:
        if depth > MAX_AST_DEPTH:
            raise WorkflowParseError(
                f"YAML nesting exceeds max depth ({MAX_AST_DEPTH})",
                line=key_line,
                category="max-depth",
            )
        rest = rest.strip()
        if rest:
            if BLOCK_SCALAR_HEADER_RE.match(rest):
                text = self._consume_block_scalar(rest, owner_col, key_line)
                return _YamlNode(value=text, line=key_line, comment=inline_comment)
            if rest[0] in ("{", "["):
                node, trail_comment = self._consume_flow_node(rest, key_line, depth)
                node.comment = trail_comment or inline_comment
                return node
            if rest[0] in ("'", '"') and _has_closed_quote_only(rest):
                text, trail_comment = self._consume_quoted_scalar(rest, key_line)
                return _YamlNode(value=text, line=key_line, comment=trail_comment or inline_comment)
            text = self._consume_plain_continuations(rest, owner_col)
            return _YamlNode(value=text, line=key_line, comment=inline_comment)

        nxt = self._peek_meaningful()
        if nxt is None:
            return _YamlNode(value=None, line=key_line, comment=inline_comment)
        nxt_idx, nxt_indent, nxt_code, _ = nxt
        if nxt_indent < owner_col:
            return _YamlNode(value=None, line=key_line, comment=inline_comment)
        if nxt_indent == owner_col:
            if allow_same_indent_seq and _is_sequence_line(nxt_code):
                self.idx = nxt_idx
                return self._parse_sequence(nxt_indent, depth + 1)
            return _YamlNode(value=None, line=key_line, comment=inline_comment)

        self.idx = nxt_idx
        if _is_sequence_line(nxt_code):
            return self._parse_sequence(nxt_indent, depth + 1)
        if _find_unquoted_colon(nxt_code) is not None:
            return self._parse_mapping(nxt_indent, depth + 1)
        if nxt_code[0] in ("{", "["):
            self.idx += 1
            node, trail_comment = self._consume_flow_node(nxt_code, nxt_idx + 1, depth + 1)
            node.comment = trail_comment or inline_comment
            return node
        if nxt_code[0] in ("'", '"') and _has_closed_quote_only(nxt_code):
            self.idx += 1
            text, trail_comment = self._consume_quoted_scalar(nxt_code, nxt_idx + 1)
            return _YamlNode(value=text, line=nxt_idx + 1, comment=trail_comment or inline_comment)
        text = self._consume_plain_continuations("", owner_col)
        return _YamlNode(value=text, line=nxt_idx + 1, comment=inline_comment)

    def _parse_mapping(self, base_indent: int, depth: int) -> _YamlNode:
        if depth > MAX_AST_DEPTH:
            raise WorkflowParseError(
                f"YAML nesting exceeds max depth ({MAX_AST_DEPTH})",
                line=self.idx + 1,
                category="max-depth",
            )
        mapping: dict[str, _YamlNode] = {}
        first_line = self.idx + 1
        while True:
            nxt = self._peek_meaningful()
            if nxt is None:
                break
            nxt_idx, indent, code, comment = nxt
            if indent < base_indent:
                break
            if indent > base_indent:
                raise WorkflowParseError(
                    f"unexpected indentation (expected {base_indent}, got {indent})",
                    line=nxt_idx + 1,
                    category="yaml-indent",
                )
            if _is_sequence_line(code):
                break
            colon = _find_unquoted_colon(code)
            if colon is None:
                raise WorkflowParseError(
                    f"expected mapping entry 'key: value', got {code!r}",
                    line=nxt_idx + 1,
                    category="yaml-syntax",
                )
            key = _unquote_scalar(code[:colon])
            rest = code[colon + 1 :].lstrip(" ")
            self.idx = nxt_idx + 1
            mapping[key] = self._parse_value_rest(rest, base_indent, nxt_idx + 1, comment, depth)
        return _YamlNode(value=mapping, line=first_line)

    def _parse_sequence(self, base_indent: int, depth: int) -> _YamlNode:
        if depth > MAX_AST_DEPTH:
            raise WorkflowParseError(
                f"YAML nesting exceeds max depth ({MAX_AST_DEPTH})",
                line=self.idx + 1,
                category="max-depth",
            )
        items: list[_YamlNode] = []
        first_line = self.idx + 1
        while True:
            nxt = self._peek_meaningful()
            if nxt is None:
                break
            nxt_idx, indent, code, comment = nxt
            if indent < base_indent:
                break
            if indent > base_indent:
                raise WorkflowParseError(
                    f"unexpected indentation in sequence (expected {base_indent}, got {indent})",
                    line=nxt_idx + 1,
                    category="yaml-indent",
                )
            if not _is_sequence_line(code):
                break

            dash_col = indent
            after_dash = code[1:]
            after_stripped = after_dash.lstrip(" ")
            item_key_col = dash_col + 1 + (len(after_dash) - len(after_stripped))
            self.idx = nxt_idx + 1

            if not after_stripped:
                items.append(
                    self._parse_value_rest(
                        "",
                        dash_col,
                        nxt_idx + 1,
                        comment,
                        depth,
                        allow_same_indent_seq=False,
                    )
                )
                continue

            if after_stripped[0] in ("{", "["):
                items.append(
                    self._parse_value_rest(
                        after_stripped, dash_col, nxt_idx + 1, comment, depth
                    )
                )
                continue

            colon = _find_unquoted_colon(after_stripped)
            if colon is not None:
                # Sequence item is a mapping starting on the '-' line.
                first_key = _unquote_scalar(after_stripped[:colon])
                first_rest = after_stripped[colon + 1 :].lstrip(" ")
                item_map: dict[str, _YamlNode] = {}
                owner_col = dash_col if BLOCK_SCALAR_HEADER_RE.match(first_rest.strip()) else item_key_col
                item_map[first_key] = self._parse_value_rest(
                    first_rest, owner_col, nxt_idx + 1, comment, depth + 1
                )
                # Read remaining keys at item_key_col.
                more = self._peek_meaningful()
                if more is not None and more[1] == item_key_col and not _is_sequence_line(more[2]):
                    self.idx = more[0]
                    rest_map = self._parse_mapping(item_key_col, depth + 1)
                    if isinstance(rest_map.value, dict):
                        item_map.update(rest_map.value)
                items.append(_YamlNode(value=item_map, line=nxt_idx + 1))
            else:
                items.append(
                    self._parse_value_rest(
                        after_stripped, dash_col, nxt_idx + 1, comment, depth
                    )
                )
        return _YamlNode(value=items, line=first_line)

    def parse_root(self) -> dict[str, _YamlNode]:
        nxt = self._peek_meaningful()
        if nxt is None:
            raise WorkflowParseError("empty workflow YAML", line=1, category="empty-workflow")
        nxt_idx, indent, code, _ = nxt
        if _is_sequence_line(code) or _find_unquoted_colon(code) is None:
            raise WorkflowParseError(
                "workflow root must be a YAML mapping",
                line=nxt_idx + 1,
                category="yaml-root",
            )
        self.idx = nxt_idx
        root_node = self._parse_mapping(indent, 0)
        leftover = self._peek_meaningful()
        if leftover is not None:
            raise WorkflowParseError(
                "unexpected trailing YAML content at root",
                line=leftover[0] + 1,
                category="yaml-syntax",
            )
        assert isinstance(root_node.value, dict)
        return root_node.value


def _parse_permissions_block(node: _YamlNode | None) -> PermissionsBlock | None:
    if node is None:
        return None
    if isinstance(node.value, dict):
        scopes: dict[str, str] = {}
        for k, v_node in node.value.items():
            if v_node.value is not None and not isinstance(v_node.value, (dict, list)):
                scopes[k] = str(v_node.value).strip()
        return PermissionsBlock(
            line=node.line,
            raw_scalar=None,
            scopes=scopes,
            is_empty=(len(node.value) == 0),
            is_broad=False,
            broad_value=None,
        )
    if node.value is None:
        return PermissionsBlock(
            line=node.line,
            raw_scalar=None,
            scopes={},
            is_empty=True,
            is_broad=False,
            broad_value=None,
        )
    if isinstance(node.value, str):
        raw = node.value.strip()
        lower = raw.lower()
        is_broad = lower in ("write-all", "read-all")
        return PermissionsBlock(
            line=node.line,
            raw_scalar=raw,
            scopes={},
            is_empty=(raw == "{}"),
            is_broad=is_broad,
            broad_value=lower if is_broad else None,
        )
    raise WorkflowParseError(
        "permissions must be a mapping or scalar",
        line=node.line,
        category="yaml-permissions",
    )


def _parse_triggers(on_node: _YamlNode) -> tuple[set[str], bool]:
    triggers: set[str] = set()
    tag_only_push = False

    if isinstance(on_node.value, str) and on_node.value.strip():
        triggers.add(on_node.value.strip())
    elif isinstance(on_node.value, list):
        for item in on_node.value:
            if isinstance(item.value, str) and item.value.strip():
                triggers.add(item.value.strip())
    elif isinstance(on_node.value, dict):
        for k, v_node in on_node.value.items():
            triggers.add(k)
            if k == "push" and isinstance(v_node.value, dict):
                subkeys = set(v_node.value.keys())
                has_tags = "tags" in subkeys or "tags-ignore" in subkeys
                has_non_tag = bool(
                    subkeys & {"branches", "branches-ignore", "paths", "paths-ignore"}
                )
                if has_tags and not has_non_tag:
                    tag_only_push = True
    if not triggers:
        raise WorkflowParseError(
            "workflow 'on:' section defines no triggers",
            line=on_node.line,
            category="missing-on",
        )
    return triggers, tag_only_push


def _resolve_matrix_key(
    matrix_dict: dict[str, _YamlNode], key: str | None, fallback_line: int
) -> list[tuple[str, int]]:
    """Resolve string tokens from strategy.matrix, strictly excluding `exclude` entries."""
    exclude_list: list[dict[str, str]] = []
    exc_node = matrix_dict.get("exclude")
    if exc_node is not None and isinstance(exc_node.value, list):
        for ex_item in exc_node.value:
            if isinstance(ex_item.value, dict):
                ex_map: dict[str, str] = {}
                for ek, ev in ex_item.value.items():
                    if ev.value is not None and not isinstance(ev.value, (dict, list)):
                        ex_map[ek] = str(ev.value).strip()
                if ex_map:
                    exclude_list.append(ex_map)

    dims: dict[str, list[tuple[str, int]]] = {}
    for dk, dv_node in matrix_dict.items():
        if dk in ("include", "exclude"):
            continue
        if isinstance(dv_node.value, list):
            dims[dk] = [
                (str(it.value).strip(), it.line)
                for it in dv_node.value
                if it.value is not None and not isinstance(it.value, (dict, list))
            ]

    def _survives_dim(dim_key: str, val: str) -> bool:
        if not exclude_list:
            return True
        if all(dims.values()):
            prod = 1
            for lst in dims.values():
                prod *= len(lst)
                if prod > 4096:
                    break
            if prod <= 4096:
                other_keys = [k for k in dims if k != dim_key]
                other_lists = [[(ok, ov[0]) for ov in dims[ok]] for ok in other_keys]
                for combo_rest in itertools.product(*other_lists):
                    combo = dict(combo_rest)
                    combo[dim_key] = val
                    if not any(
                        all(combo.get(ek) == ev for ek, ev in ex.items())
                        for ex in exclude_list
                    ):
                        return True
                return False
        return not any(
            ex.get(dim_key) == val and set(ex.keys()) <= {dim_key}
            for ex in exclude_list
        )

    tokens: list[tuple[str, int]] = []
    target_keys = [key] if key is not None else list(dims.keys())
    for tk in target_keys:
        if tk in dims:
            for val, ln in dims[tk]:
                if _survives_dim(tk, val):
                    tokens.append((val, ln))

    inc_node = matrix_dict.get("include")
    if inc_node is not None and isinstance(inc_node.value, list):
        for inc_item in inc_node.value:
            if not isinstance(inc_item.value, dict):
                continue
            inc_flat: dict[str, str] = {}
            for ik, iv in inc_item.value.items():
                if iv.value is not None and not isinstance(iv.value, (dict, list)):
                    inc_flat[ik] = str(iv.value).strip()
            if any(
                all(inc_flat.get(ek) == ev for ek, ev in ex.items())
                for ex in exclude_list
            ):
                continue
            if key is not None:
                if key in inc_item.value:
                    v_node = inc_item.value[key]
                    if v_node.value is not None and not isinstance(v_node.value, (dict, list)):
                        tokens.append((str(v_node.value).strip(), v_node.line or fallback_line))
            else:
                for iv in inc_item.value.values():
                    if iv.value is not None and not isinstance(iv.value, (dict, list)):
                        tokens.append((str(iv.value).strip(), iv.line or fallback_line))
    return tokens


def _extract_gha_string_literals(expr: str) -> list[str]:
    """Extract single- and double-quoted string literal contents from a GHA expression."""
    literals: list[str] = []
    i = 0
    n = len(expr)
    while i < n:
        ch = expr[i]
        if ch == "'":
            i += 1
            chars: list[str] = []
            while i < n:
                c = expr[i]
                if c == "'":
                    if i + 1 < n and expr[i + 1] == "'":
                        chars.append("'")
                        i += 2
                        continue
                    i += 1
                    break
                chars.append(c)
                i += 1
            literals.append("".join(chars))
            continue
        if ch == '"':
            i += 1
            chars = []
            while i < n:
                c = expr[i]
                if c == "\\" and i + 1 < n:
                    chars.append(expr[i + 1])
                    i += 2
                    continue
                if c == '"':
                    i += 1
                    break
                chars.append(c)
                i += 1
            literals.append("".join(chars))
            continue
        i += 1
    return literals


def _collect_matrix_all_strings(matrix_dict: dict[str, _YamlNode]) -> list[str]:
    """Collect scalar strings from strategy.matrix (including nested dicts, excluding `exclude`)."""
    exclude_list: list[dict[str, str]] = []
    exc_node = matrix_dict.get("exclude")
    if exc_node is not None and isinstance(exc_node.value, list):
        for ex_item in exc_node.value:
            if isinstance(ex_item.value, dict):
                ex_map = {
                    ek: str(ev.value).strip()
                    for ek, ev in ex_item.value.items()
                    if ev.value is not None and not isinstance(ev.value, (dict, list))
                }
                if ex_map:
                    exclude_list.append(ex_map)

    out: list[str] = []

    def _walk(val: object) -> None:
        if val is None:
            return
        if isinstance(val, _YamlNode):
            _walk(val.value)
        elif isinstance(val, list):
            for item in val:
                _walk(item)
        elif isinstance(val, dict):
            for v in val.values():
                _walk(v)
        else:
            s = str(val).strip()
            if s:
                out.append(s)

    for dk, dv_node in matrix_dict.items():
        if dk == "exclude":
            continue
        if dk == "include" and isinstance(dv_node.value, list):
            for inc_item in dv_node.value:
                if isinstance(inc_item.value, dict):
                    inc_flat = {
                        ik: str(iv.value).strip()
                        for ik, iv in inc_item.value.items()
                        if iv.value is not None and not isinstance(iv.value, (dict, list))
                    }
                    if any(
                        all(inc_flat.get(ek) == ev for ek, ev in ex.items())
                        for ex in exclude_list
                    ):
                        continue
                _walk(inc_item)
        else:
            _walk(dv_node)
    return out


def _expand_or_fallback_runs_on(
    val: str, matrix_node: _YamlNode | None, ln: int
) -> tuple[list[tuple[str, int]], bool]:
    """Expand simple multi-key matrix templates or fail closed with larger-runner literal scan."""
    parts: list[tuple[bool, str]] = []
    i = 0
    n = len(val)
    unterminated = False
    while i < n:
        idx = val.find("${{", i)
        if idx == -1:
            if i < n:
                parts.append((False, val[i:]))
            break
        if idx > i:
            parts.append((False, val[i:idx]))
        end = _find_expr_end(val, idx)
        if end is None:
            unterminated = True
            parts.append((True, val[idx + 3 :]))
            break
        parts.append((True, val[idx + 3 : end - 2]))
        i = end

    expr_parts = [text for is_expr, text in parts if is_expr]
    if (
        not unterminated
        and expr_parts
        and matrix_node is not None
        and isinstance(matrix_node.value, dict)
    ):
        key_matches = [SIMPLE_MATRIX_INNER_RE.match(ep) for ep in expr_parts]
        if all(km is not None for km in key_matches):
            resolved_per_slot: list[list[str]] = []
            prod = 1
            ok = True
            for km in key_matches:
                assert km is not None
                raw_vals = _resolve_matrix_key(matrix_node.value, km.group(1), ln)
                unique_vals = list(dict.fromkeys(v for v, _ in raw_vals if v))
                if not unique_vals:
                    ok = False
                    break
                prod *= len(unique_vals)
                if prod > MAX_TEMPLATE_EXPANSIONS:
                    ok = False
                    break
                resolved_per_slot.append(unique_vals)
            if ok:
                expanded_tokens: list[tuple[str, int]] = []
                for combo in itertools.product(*resolved_per_slot):
                    combo_iter = iter(combo)
                    rendered = "".join(
                        next(combo_iter) if is_expr else text
                        for is_expr, text in parts
                    ).strip()
                    if rendered:
                        expanded_tokens.append((rendered, ln))
                if expanded_tokens:
                    return expanded_tokens, False

    candidates: list[str] = []
    for is_expr, text in parts:
        if not is_expr:
            candidates.append(text)
        else:
            candidates.extend(_extract_gha_string_literals(text))
    if "matrix." in val and matrix_node is not None and isinstance(matrix_node.value, dict):
        candidates.extend(_collect_matrix_all_strings(matrix_node.value))

    larger_tokens: list[tuple[str, int]] = []
    for cand in candidates:
        s = cand.strip()
        if s and (LARGER_CORES_RE.search(s) or LARGER_SIZE_RE.search(s)):
            larger_tokens.append((s, ln))
    return larger_tokens, True


def _resolve_runs_on(
    runs_on_node: _YamlNode | None, strategy_node: _YamlNode | None
) -> tuple[list[tuple[str, int]], int | None, bool]:
    if runs_on_node is None or runs_on_node.value is None:
        return [], None, False

    matrix_node: _YamlNode | None = None
    if strategy_node is not None and isinstance(strategy_node.value, dict):
        matrix_node = strategy_node.value.get("matrix")

    raw_items: list[tuple[str, int]] = []
    unresolved = False
    if isinstance(runs_on_node.value, str):
        raw_items.append((runs_on_node.value, runs_on_node.line))
    elif isinstance(runs_on_node.value, list):
        for it in runs_on_node.value:
            if isinstance(it.value, str):
                raw_items.append((it.value, it.line))
            elif it.value is not None:
                unresolved = True
    elif isinstance(runs_on_node.value, dict):
        labels_node = runs_on_node.value.get("labels")
        if labels_node is not None:
            if isinstance(labels_node.value, str):
                raw_items.append((labels_node.value, labels_node.line))
            elif isinstance(labels_node.value, list):
                for it in labels_node.value:
                    if isinstance(it.value, str):
                        raw_items.append((it.value, it.line))
        group_node = runs_on_node.value.get("group")
        if group_node is not None and isinstance(group_node.value, str):
            raw_items.append((group_node.value, group_node.line))
        if not raw_items:
            unresolved = True
    else:
        unresolved = True

    tokens: list[tuple[str, int]] = []
    for raw_val, ln in raw_items:
        val = raw_val.strip()
        if not val:
            continue
        if "${{" not in val:
            tokens.append((val, ln))
            continue

        m = MATRIX_SINGLE_KEY_RE.match(val)
        if m is not None:
            if matrix_node is None or not isinstance(matrix_node.value, dict):
                unresolved = True
                continue
            resolved = _resolve_matrix_key(matrix_node.value, m.group(1), ln)
            if not resolved:
                unresolved = True
            else:
                tokens.extend(resolved)
        else:
            extra_tokens, is_unresolved = _expand_or_fallback_runs_on(val, matrix_node, ln)
            tokens.extend(extra_tokens)
            if is_unresolved:
                unresolved = True

    return tokens, runs_on_node.line, unresolved


def parse_workflow_yaml(text: str) -> ParsedWorkflow:
    if len(text.encode("utf-8")) > MAX_WORKFLOW_BYTES:
        raise WorkflowParseError(
            f"workflow exceeds {MAX_WORKFLOW_BYTES} byte limit",
            line=1,
            category="size-limit",
        )
    if "\x00" in text:
        raise WorkflowParseError(
            "workflow contains NUL byte",
            line=1,
            category="nul-byte",
        )

    root = _WorkflowYamlParser(text).parse_root()

    on_node = root.get("on")
    if on_node is None:
        raise WorkflowParseError(
            "workflow is missing top-level 'on:' trigger definition",
            line=1,
            category="missing-on",
        )
    triggers, tag_only_push = _parse_triggers(on_node)
    has_cost_gated_trigger = any(
        not (t == "workflow_dispatch" or (t == "push" and tag_only_push))
        for t in triggers
    )
    has_pull_request_trigger = ("pull_request" in triggers) or ("pull_request_target" in triggers)

    top_permissions = _parse_permissions_block(root.get("permissions"))

    jobs_node = root.get("jobs")
    if jobs_node is None or not isinstance(jobs_node.value, dict):
        raise WorkflowParseError(
            "workflow is missing top-level 'jobs:' mapping",
            line=1,
            category="missing-jobs",
        )

    jobs: dict[str, ParsedJob] = {}
    for job_id, job_node in jobs_node.value.items():
        if not isinstance(job_node.value, dict):
            raise WorkflowParseError(
                f"job {job_id!r} must be a mapping",
                line=job_node.line,
                category="yaml-job",
            )
        jmap = job_node.value
        if_node = jmap.get("if")
        if_expr = str(if_node.value).strip() if if_node and isinstance(if_node.value, str) else None
        if_line = if_node.line if if_node else None

        runs_on_tokens, runs_on_line, runs_on_unresolved = _resolve_runs_on(
            jmap.get("runs-on"), jmap.get("strategy")
        )
        job_perms = _parse_permissions_block(jmap.get("permissions"))

        uses_refs: list[tuple[str, int]] = []
        uses_comments: list[tuple[str, int, str]] = []
        job_uses_ref: tuple[str, int] | None = None
        job_uses_node = jmap.get("uses")
        if job_uses_node is not None and isinstance(job_uses_node.value, str):
            j_ref = job_uses_node.value.strip()
            job_uses_ref = (j_ref, job_uses_node.line)
            uses_refs.append((j_ref, job_uses_node.line))
            uses_comments.append((j_ref, job_uses_node.line, job_uses_node.comment or ""))

        steps_out: list[ParsedStep] = []
        checkouts: list[CheckoutStep] = []
        steps_node = jmap.get("steps")
        if steps_node is not None:
            if not isinstance(steps_node.value, list):
                raise WorkflowParseError(
                    f"job {job_id!r} 'steps' must be a sequence",
                    line=steps_node.line,
                    category="yaml-steps",
                )
            for s_node in steps_node.value:
                if not isinstance(s_node.value, dict):
                    raise WorkflowParseError(
                        f"step in job {job_id!r} must be a mapping",
                        line=s_node.line,
                        category="yaml-steps",
                    )
                smap = s_node.value
                uses_node = smap.get("uses")
                uses_ref = (
                    uses_node.value.strip()
                    if uses_node is not None and isinstance(uses_node.value, str)
                    else None
                )
                uses_line = uses_node.line if uses_node is not None else s_node.line
                uses_allow = bool(
                    uses_node is not None
                    and "hygiene: allow-persist-credentials" in uses_node.comment
                )
                if uses_ref is not None:
                    uses_refs.append((uses_ref, uses_line))
                    uses_comments.append(
                        (uses_ref, uses_line, uses_node.comment if uses_node is not None else "")
                    )

                with_map: dict[str, str] = {}
                persist_val: str | None = None
                persist_line: int | None = None
                persist_allow = False
                with_node = smap.get("with")
                if with_node is not None and isinstance(with_node.value, dict):
                    for wk, wv in with_node.value.items():
                        if wv.value is not None and not isinstance(wv.value, (dict, list)):
                            with_map[wk] = str(wv.value).strip()
                            if wk == "persist-credentials":
                                persist_val = with_map[wk]
                                persist_line = wv.line
                                persist_allow = (
                                    "hygiene: allow-persist-credentials" in wv.comment
                                )

                env_map: dict[str, str] = {}
                env_node = smap.get("env")
                if env_node is not None and isinstance(env_node.value, dict):
                    for ek, ev in env_node.value.items():
                        if ev.value is not None and not isinstance(ev.value, (dict, list)):
                            env_map[ek] = str(ev.value).strip()

                run_node = smap.get("run")
                run_text = (
                    run_node.value
                    if run_node is not None and isinstance(run_node.value, str)
                    else None
                )

                step_allow = uses_allow or persist_allow
                steps_out.append(
                    ParsedStep(
                        line=s_node.line,
                        uses_ref=uses_ref,
                        with_map=with_map,
                        env_map=env_map,
                        run_text=run_text,
                        has_allow_comment=step_allow,
                    )
                )
                if uses_ref is not None and uses_ref.lower().startswith("actions/checkout@"):
                    checkouts.append(
                        CheckoutStep(
                            line=uses_line,
                            uses_ref=uses_ref,
                            persist_credentials=persist_val,
                            persist_credentials_line=persist_line,
                            has_allow_comment=step_allow,
                            ref_expr=with_map.get("ref"),
                        )
                    )

        jobs[job_id] = ParsedJob(
            job_id=job_id,
            line=job_node.line,
            if_expr=if_expr,
            if_line=if_line,
            runs_on_tokens=runs_on_tokens,
            runs_on_line=runs_on_line,
            runs_on_unresolved=runs_on_unresolved,
            permissions=job_perms,
            uses_refs=uses_refs,
            uses_comments=uses_comments,
            job_uses_ref=job_uses_ref,
            checkouts=checkouts,
            steps=steps_out,
        )

    return ParsedWorkflow(
        triggers=triggers,
        tag_only_push=tag_only_push,
        has_cost_gated_trigger=has_cost_gated_trigger,
        has_pull_request_trigger=has_pull_request_trigger,
        top_permissions=top_permissions,
        jobs=jobs,
    )


_parse_workflow_yaml = parse_workflow_yaml


class _ExprParseError(ValueError):
    pass


def _strip_outer_gha_wrapper(raw: str) -> str | None:
    s = raw.strip()
    if not s:
        return None
    if s.startswith("${{"):
        end = _find_expr_end(s, 0)
        if end is None or end != len(s):
            return None
        inner = s[3:-2].strip()
        if "${{" in inner:
            # Verify no unquoted nested wrapper
            pass
        return inner if inner else None
    if "${{" in s or "}}" in s:
        return None
    return s


def _tokenize_gha_expr(expr: str) -> list[tuple[str, str]]:
    tokens: list[tuple[str, str]] = []
    i = 0
    n = len(expr)
    while i < n:
        ch = expr[i]
        if ch.isspace():
            i += 1
            continue
        two = expr[i : i + 2]
        if two in ("||", "&&", "==", "!=", "<=", ">="):
            tokens.append(("OP", two))
            i += 2
            continue
        if ch in ("(", ")", "!", ",", "<", ">", "[", "]"):
            kind = "OP" if ch in ("<", ">") else ch
            tokens.append((kind, ch))
            i += 1
            continue
        if ch == "'":
            i += 1
            chars: list[str] = []
            closed = False
            while i < n:
                c = expr[i]
                if c == "'":
                    if i + 1 < n and expr[i + 1] == "'":
                        chars.append("'")
                        i += 2
                        continue
                    i += 1
                    closed = True
                    break
                chars.append(c)
                i += 1
            if not closed:
                raise _ExprParseError("unterminated string literal")
            tokens.append(("STR", "".join(chars)))
            continue
        if ch == '"':
            i += 1
            chars = []
            closed = False
            while i < n:
                c = expr[i]
                if c == "\\":
                    if i + 1 >= n:
                        raise _ExprParseError("unterminated escape")
                    chars.append(expr[i + 1])
                    i += 2
                    continue
                if c == '"':
                    i += 1
                    closed = True
                    break
                chars.append(c)
                i += 1
            if not closed:
                raise _ExprParseError("unterminated string literal")
            tokens.append(("STR", "".join(chars)))
            continue
        if ch.isdigit():
            start = i
            while i < n and (expr[i].isdigit() or expr[i] == "."):
                i += 1
            tokens.append(("NUM", expr[start:i]))
            continue
        if ch.isalpha() or ch == "_":
            start = i
            while i < n and (expr[i].isalnum() or expr[i] in "_.-*"):
                # Allow dotted paths like github.event.issue.labels.*.name; stop before standalone operators.
                i += 1
            tokens.append(("IDENT", expr[start:i]))
            continue
        raise _ExprParseError(f"unexpected character {ch!r}")
    return tokens


@dataclass(frozen=True)
class _AstOr:
    children: tuple[object, ...]


@dataclass(frozen=True)
class _AstAnd:
    children: tuple[object, ...]


@dataclass(frozen=True)
class _AstNot:
    child: object


@dataclass(frozen=True)
class _AstCmp:
    op: str
    left: object
    right: object


@dataclass(frozen=True)
class _AstCall:
    name: str
    args: tuple[object, ...]


@dataclass(frozen=True)
class _AstIdent:
    name: str


@dataclass(frozen=True)
class _AstStr:
    value: str


@dataclass(frozen=True)
class _AstOther:
    pass


class _GhaExprParser:
    """Linear recursive-descent parser for GitHub Actions `if:` expressions."""

    def __init__(self, tokens: list[tuple[str, str]]) -> None:
        self.tokens = tokens
        self.pos = 0
        self.n = len(tokens)

    def _peek(self) -> tuple[str, str] | None:
        return self.tokens[self.pos] if self.pos < self.n else None

    def parse(self) -> object:
        node = self._parse_or(0)
        if self.pos != self.n:
            raise _ExprParseError("unexpected trailing token")
        return node

    def _check_depth(self, depth: int) -> None:
        if depth > MAX_AST_DEPTH:
            raise _ExprParseError("expression exceeds max AST depth")

    def _parse_or(self, depth: int) -> object:
        self._check_depth(depth)
        items = [self._parse_and(depth)]
        while True:
            tok = self._peek()
            if tok is not None and tok == ("OP", "||"):
                self.pos += 1
                items.append(self._parse_and(depth))
            else:
                break
        return items[0] if len(items) == 1 else _AstOr(tuple(items))

    def _parse_and(self, depth: int) -> object:
        self._check_depth(depth)
        items = [self._parse_cmp(depth)]
        while True:
            tok = self._peek()
            if tok is not None and tok == ("OP", "&&"):
                self.pos += 1
                items.append(self._parse_cmp(depth))
            else:
                break
        return items[0] if len(items) == 1 else _AstAnd(tuple(items))

    def _parse_cmp(self, depth: int) -> object:
        self._check_depth(depth)
        left = self._parse_unary(depth)
        while True:
            tok = self._peek()
            if tok is not None and tok[0] == "OP" and tok[1] in ("==", "!=", "<", "<=", ">", ">="):
                self.pos += 1
                right = self._parse_unary(depth)
                left = _AstCmp(tok[1], left, right)
            else:
                break
        return left

    def _parse_unary(self, depth: int) -> object:
        self._check_depth(depth)
        tok = self._peek()
        if tok is not None and tok == ("!", "!"):
            self.pos += 1
            return _AstNot(self._parse_unary(depth + 1))
        return self._parse_primary(depth)

    def _parse_primary(self, depth: int) -> object:
        self._check_depth(depth)
        tok = self._peek()
        if tok is None:
            raise _ExprParseError("unexpected end of expression")
        kind, val = tok
        if kind == "(":
            self.pos += 1
            inner = self._parse_or(depth + 1)
            end = self._peek()
            if end is None or end[0] != ")":
                raise _ExprParseError("missing closing ')'")
            self.pos += 1
            return inner
        if kind == "STR":
            self.pos += 1
            return _AstStr(val)
        if kind == "NUM":
            self.pos += 1
            return _AstOther()
        if kind == "IDENT":
            self.pos += 1
            nxt = self._peek()
            if nxt is not None and nxt[0] == "(":
                self.pos += 1
                args: list[object] = []
                if self._peek() != (")", ")"):
                    args.append(self._parse_or(depth + 1))
                    while self._peek() == (",", ","):
                        self.pos += 1
                        args.append(self._parse_or(depth + 1))
                end = self._peek()
                if end is None or end[0] != ")":
                    raise _ExprParseError("missing ')' in function call")
                self.pos += 1
                return _AstCall(val, tuple(args))
            # Handle optional bracket indexing like arr[0] or github['ref']
            has_index = False
            while self._peek() == ("[", "["):
                has_index = True
                self.pos += 1
                self._parse_or(depth + 1)
                if self._peek() != ("]", "]"):
                    raise _ExprParseError("missing ']' in index expression")
                self.pos += 1
                # Optional trailing .prop after bracket
                if self._peek() is not None and self._peek()[0] == "IDENT" and self._peek()[1].startswith("."):
                    self.pos += 1
            return _AstOther() if has_index else _AstIdent(val)
        raise _ExprParseError(f"unexpected token {val!r}")


def _must_be_gated(node: object) -> bool:
    if isinstance(node, _AstOr):
        return bool(node.children) and all(_must_be_gated(c) for c in node.children)
    if isinstance(node, _AstAnd):
        return any(_must_be_gated(c) for c in node.children)
    if isinstance(node, _AstNot):
        return False
    if isinstance(node, _AstCmp) and node.op == "==":
        pair = (node.left, node.right)
        for a, b in (pair, (node.right, node.left)):
            if isinstance(a, _AstIdent) and isinstance(b, _AstStr):
                ident = a.name.lower()
                if ident == "github.event_name" and b.value == "workflow_dispatch":
                    return True
                if ident == "github.ref_type" and b.value == "tag":
                    return True
        return False
    if isinstance(node, _AstCall):
        if node.name.lower() == "startswith" and len(node.args) == 2:
            arg0, arg1 = node.args
            if (
                isinstance(arg0, _AstIdent)
                and arg0.name.lower() == "github.ref"
                and isinstance(arg1, _AstStr)
                and arg1.value.startswith("refs/tags/")
            ):
                return True
        return False
    return False


def evaluate_if_gate(if_expr: str | None) -> bool:
    """Return True iff `if_expr` proves the job only runs on workflow_dispatch or a tag ref."""
    if not if_expr:
        return False
    stripped = _strip_outer_gha_wrapper(if_expr)
    if not stripped or len(stripped) > MAX_EXPR_LENGTH:
        return False
    try:
        tokens = _tokenize_gha_expr(stripped)
        if not tokens:
            return False
        ast = _GhaExprParser(tokens).parse()
    except _ExprParseError:
        return False
    return _must_be_gated(ast)


def _is_pinned_uses_ref(uses_ref: str) -> bool:
    return bool(
        LOCAL_USES_RE.match(uses_ref)
        or DOCKER_SHA_USES_RE.match(uses_ref)
        or GH_SHA_USES_RE.match(uses_ref)
    )


def _run_builds_local_docker_image(run_text: str) -> bool:
    """Return True if run_text executes a `docker build` or `docker buildx build` command."""
    if not run_text or "docker" not in run_text:
        return False
    joined = re.sub(r"\\\r?\n", " ", run_text)
    for raw_seg in re.split(r"(?:&&|\|\||[;|\n])", joined):
        seg = raw_seg.strip()
        if not seg or seg.startswith("#"):
            continue
        try:
            tokens = shlex.split(seg, comments=True, posix=True)
        except ValueError:
            # Fail closed: unparseable shell text never grants the local-build exemption.
            continue
        idx = 0
        while idx < len(tokens) and _SHELL_ENV_ASSIGN_RE.match(tokens[idx]):
            idx += 1
        if idx < len(tokens) and tokens[idx] == "docker":
            if idx + 1 < len(tokens) and tokens[idx + 1] == "build":
                return True
            if (
                idx + 2 < len(tokens)
                and tokens[idx + 1] == "buildx"
                and tokens[idx + 2] == "build"
            ):
                return True
    return False


def _job_builds_local_docker_image(job: ParsedJob) -> bool:
    for step in job.steps:
        if step.uses_ref and step.uses_ref.startswith("docker/build-push-action@"):
            return True
        if step.run_text and _run_builds_local_docker_image(step.run_text):
            return True
    return False


def _find_unpinned_docker_run_images(
    run_text: str, *, allow_shell_var_image: bool = False
) -> list[str]:
    """Return image references from `docker run` commands that lack a `@sha256:` digest."""
    if not run_text or "docker" not in run_text:
        return []
    joined = re.sub(r"\\\r?\n", " ", run_text)
    segments = re.split(r"(?:&&|\|\||[;|\n])", joined)
    unpinned: list[str] = []
    for raw_seg in segments:
        seg = raw_seg.strip()
        if not seg or seg.startswith("#"):
            continue
        if not re.search(r"\bdocker\s+run\b", seg):
            continue
        try:
            tokens = shlex.split(seg, comments=True, posix=True)
        except ValueError:
            tokens = seg.split()
        idx = 0
        while idx < len(tokens) - 1:
            if tokens[idx] == "docker" and tokens[idx + 1] == "run":
                i = idx + 2
                image: str | None = None
                while i < len(tokens):
                    tok = tokens[i]
                    if tok == "--":
                        if i + 1 < len(tokens):
                            image = tokens[i + 1]
                        break
                    if tok in DOCKER_RUN_VALUE_FLAGS:
                        i += 2
                        continue
                    if tok.startswith("-"):
                        i += 1
                        continue
                    image = tok
                    break
                if image and not DOCKER_IMAGE_DIGEST_RE.search(image):
                    # When a `;`-split `-c "..."` segment causes shlex.split to fall back
                    # to seg.split(), double-quoted `"$VAR"` retains its outer quotes.
                    var_candidate = (
                        image[1:-1]
                        if len(image) >= 2 and image[0] == '"' and image[-1] == '"'
                        else image
                    )
                    if not (allow_shell_var_image and SHELL_VAR_IMAGE_RE.match(var_candidate)):
                        unpinned.append(image)
                idx = i + 1
            else:
                idx += 1
    return unpinned


def check_reusable_caller_permissions(
    parsed_workflows: dict[str, ParsedWorkflow],
) -> list[WorkflowFinding]:
    """Verify local reusable workflow callers grant every scope required by callee jobs."""
    findings: list[WorkflowFinding] = []
    for rel_path, wf in sorted(parsed_workflows.items()):
        for job_id, job in wf.jobs.items():
            if job.job_uses_ref is None:
                continue
            ref, uses_line = job.job_uses_ref
            if not ref.startswith("./.github/workflows/"):
                continue
            callee_rel = ref.removeprefix("./")
            callee_wf = parsed_workflows.get(callee_rel)
            if callee_wf is None:
                continue
            caller_perms = job.permissions if job.permissions is not None else wf.top_permissions
            if caller_perms is None or caller_perms.is_broad:
                continue
            reported_scopes: set[str] = set()
            for callee_job in callee_wf.jobs.values():
                req_scopes = (
                    callee_job.permissions.scopes
                    if callee_job.permissions is not None
                    else (callee_wf.top_permissions.scopes if callee_wf.top_permissions is not None else {})
                )
                for scope, req_level in req_scopes.items():
                    req_norm = req_level.lower()
                    req_rank = PERM_LEVEL_RANK.get(req_norm, 0)
                    if req_rank <= 0 or scope in reported_scopes:
                        continue
                    caller_level = caller_perms.scopes.get(scope, "none").lower()
                    caller_rank = PERM_LEVEL_RANK.get(caller_level, 0)
                    if caller_rank < req_rank:
                        reported_scopes.add(scope)
                        findings.append(
                            WorkflowFinding(
                                file=rel_path,
                                line=uses_line,
                                rule_id="reusable-caller-permissions",
                                job_id=job_id,
                                key=f"{Path(callee_rel).name}:{scope}",
                                message=(
                                    f"job '{job_id}' calls '{callee_rel}' with {scope}: {caller_level}, "
                                    f"but callee requires {scope}: {req_norm}"
                                ),
                            )
                        )
    return findings


def check_workflow_text(
    rel_path: str,
    text: str,
    allow_persist_jobs: set[str] | None = None,
) -> list[WorkflowFinding]:
    """Validate one workflow YAML file against Rules 1A, 1B, 2, 3, and 4."""
    try:
        wf = parse_workflow_yaml(text)
    except WorkflowParseError as exc:
        return [
            WorkflowFinding(
                file=rel_path,
                line=exc.line,
                rule_id="parse-error",
                job_id="<workflow>",
                key=exc.category,
                message=str(exc),
            )
        ]

    findings: list[WorkflowFinding] = []
    wf_filename = Path(rel_path).name

    # Rule 3 (top-level broad permissions)
    if wf.top_permissions is not None and wf.top_permissions.is_broad:
        findings.append(
            WorkflowFinding(
                file=rel_path,
                line=wf.top_permissions.line,
                rule_id="broad-permissions",
                job_id="<workflow>",
                key=wf.top_permissions.broad_value or "broad",
                message=f"top-level permissions '{wf.top_permissions.raw_scalar}' is overly broad; declare explicit least-privilege scopes",
            )
        )

    top_has_write = bool(
        wf.top_permissions is not None
        and any(v.lower() == "write" for v in wf.top_permissions.scopes.values())
    )
    multi_job_top_write = len(wf.jobs) > 1 and top_has_write

    for job_id, job in wf.jobs.items():
        # Rule 1A (macos-* runner gate on cost-gated triggers)
        mac_tokens: list[tuple[str, int]] = []
        seen_mac_keys: set[str] = set()
        for tok, ln in job.runs_on_tokens:
            if MACOS_RUNNER_RE.search(tok):
                k = tok.lower()
                if k not in seen_mac_keys:
                    seen_mac_keys.add(k)
                    mac_tokens.append((tok, ln))

        if wf.has_cost_gated_trigger and (mac_tokens or job.runs_on_unresolved) and not evaluate_if_gate(job.if_expr):
            for tok, ln in mac_tokens:
                findings.append(
                    WorkflowFinding(
                        file=rel_path,
                        line=ln,
                        rule_id="macos-runner-gate",
                        job_id=job_id,
                        key=tok.lower(),
                        message=(
                            f"job '{job_id}' uses macOS runner '{tok}' on cost-gated trigger "
                            "without a valid workflow_dispatch/tag-ref job-level `if:` gate"
                        ),
                    )
                )
            if job.runs_on_unresolved:
                findings.append(
                    WorkflowFinding(
                        file=rel_path,
                        line=job.runs_on_line or job.line,
                        rule_id="macos-runner-gate",
                        job_id=job_id,
                        key="<unresolved>",
                        message=(
                            f"job '{job_id}' has unresolved dynamic `runs-on:` on cost-gated trigger "
                            "without a valid workflow_dispatch/tag-ref job-level `if:` gate"
                        ),
                    )
                )

        # Rule 1B (prohibited larger-runner label patterns across all triggers)
        seen_larger_keys: set[str] = set()
        for tok, ln in job.runs_on_tokens:
            if LARGER_CORES_RE.search(tok) or LARGER_SIZE_RE.search(tok):
                k = tok.lower()
                if k not in seen_larger_keys:
                    seen_larger_keys.add(k)
                    findings.append(
                        WorkflowFinding(
                            file=rel_path,
                            line=ln,
                            rule_id="paid-larger-runner",
                            job_id=job_id,
                            key=k,
                            message=f"job '{job_id}' uses prohibited larger runner label '{tok}'",
                        )
                    )

        # Rule 2 (40-char SHA-pinned uses:)
        for uses_ref, ln in job.uses_refs:
            if not _is_pinned_uses_ref(uses_ref):
                findings.append(
                    WorkflowFinding(
                        file=rel_path,
                        line=ln,
                        rule_id="unpinned-uses",
                        job_id=job_id,
                        key=uses_ref.lower(),
                        message=f"job '{job_id}' uses unpinned reference '{uses_ref}'; pin to a 40-char commit SHA (or docker://...@sha256:... or ./)",
                    )
                )

        # Rule 2b (trailing # vX.Y.Z comment on 40-char SHA-pinned uses:, or # main on same-org reusable workflows)
        for uses_ref, ln, comment in job.uses_comments:
            stripped_comment = (comment or "").strip()
            if GH_SHA_USES_RE.match(uses_ref) and not (
                USES_VERSION_COMMENT_RE.match(stripped_comment)
                or (
                    SAME_ORG_REUSABLE_WORKFLOW_USES_RE.match(uses_ref)
                    and REUSABLE_BRANCH_COMMENT_RE.match(stripped_comment)
                )
            ):
                findings.append(
                    WorkflowFinding(
                        file=rel_path,
                        line=ln,
                        rule_id="uses-version-comment",
                        job_id=job_id,
                        key=uses_ref.lower(),
                        message=(
                            f"job '{job_id}' SHA-pinned reference '{uses_ref}' is missing a trailing "
                            "`# vX.Y.Z` version comment"
                        ),
                    )
                )

        # Rule 5 (digest-pinned docker run images; shell-var local images allowed only in build jobs)
        allow_shell_var_image = _job_builds_local_docker_image(job)
        for step in job.steps:
            if not step.run_text:
                continue
            for img in _find_unpinned_docker_run_images(
                step.run_text, allow_shell_var_image=allow_shell_var_image
            ):
                findings.append(
                    WorkflowFinding(
                        file=rel_path,
                        line=step.line,
                        rule_id="unpinned-docker-run",
                        job_id=job_id,
                        key=img.lower(),
                        message=(
                            f"job '{job_id}' runs docker image '{img}' without a `@sha256:...` digest pin"
                        ),
                    )
                )

        # Rule 3 (job-level permissions)
        if job.permissions is not None and job.permissions.is_broad:
            findings.append(
                WorkflowFinding(
                    file=rel_path,
                    line=job.permissions.line,
                    rule_id="broad-permissions",
                    job_id=job_id,
                    key=job.permissions.broad_value or "broad",
                    message=f"job '{job_id}' permissions '{job.permissions.raw_scalar}' is overly broad; declare explicit least-privilege scopes",
                )
            )
        if wf.top_permissions is None and job.permissions is None:
            findings.append(
                WorkflowFinding(
                    file=rel_path,
                    line=job.line,
                    rule_id="missing-permissions",
                    job_id=job_id,
                    key="missing-permissions",
                    message=f"job '{job_id}' omits explicit permissions and workflow has no top-level permissions:",
                )
            )
        elif multi_job_top_write and job.permissions is None:
            findings.append(
                WorkflowFinding(
                    file=rel_path,
                    line=job.line,
                    rule_id="missing-permissions",
                    job_id=job_id,
                    key="top-write-multi-job",
                    message=f"job '{job_id}' must declare its own explicit permissions: because multi-job workflow grants top-level write scope",
                )
            )

        # Rule 4 (actions/checkout persist-credentials: false)
        allow_key = f"{wf_filename}:{job_id}"
        for co in job.checkouts:
            persist_norm = (co.persist_credentials or "").strip().lower()
            is_false = persist_norm == "false"
            is_allowlisted = allow_persist_jobs is not None and allow_key in allow_persist_jobs
            is_comment_allowed = (
                (not wf.has_pull_request_trigger)
                and persist_norm == "true"
                and co.has_allow_comment
            )
            if not (is_false or is_allowlisted or is_comment_allowed):
                findings.append(
                    WorkflowFinding(
                        file=rel_path,
                        line=co.line,
                        rule_id="checkout-persist-credentials",
                        job_id=job_id,
                        key=co.uses_ref.lower(),
                        message=(
                            f"job '{job_id}' checkout '{co.uses_ref}' must set `with: persist-credentials: false` "
                            "(or be explicitly allowlisted / non-PR `# hygiene: allow-persist-credentials`)"
                        ),
                    )
                )

    return findings


def list_workflow_files(root: Path, skip_paths: list[str]) -> list[Path]:
    git_dir = root / ".git"
    rel_paths: list[str] = []
    if git_dir.exists():
        try:
            raw = subprocess.check_output(
                ["git", "-C", str(root), "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                stderr=subprocess.DEVNULL,
            )
            rel_paths = [
                part.decode("utf-8", errors="surrogateescape").replace("\\", "/")
                for part in raw.split(b"\x00")
                if part
            ]
            rel_paths = [p.removeprefix("./") for p in rel_paths]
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
        if not WORKFLOW_FILE_RE.match(rel):
            continue
        full = root / rel
        if not full.is_file():
            continue
        files.append(full)
    return files


def check_workflows(
    root: Path,
    skip_paths: list[str],
    allow_persist_jobs: set[str] | None = None,
) -> tuple[int, list[str]]:
    findings: list[str] = []
    parsed_workflows: dict[str, ParsedWorkflow] = {}
    files = list_workflow_files(root, skip_paths)
    for file_path in files:
        rel = file_path.relative_to(root).as_posix()
        try:
            raw = file_path.read_bytes()
        except OSError as exc:
            findings.append(f"{rel}:1: [parse-error] unreadable ({exc})")
            continue
        if len(raw) > MAX_WORKFLOW_BYTES:
            findings.append(
                f"{rel}:1: [parse-error] workflow exceeds {MAX_WORKFLOW_BYTES} byte limit"
            )
            continue
        if b"\x00" in raw:
            findings.append(f"{rel}:1: [parse-error] workflow contains NUL byte")
            continue
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            findings.append(f"{rel}:1: [parse-error] invalid UTF-8 ({exc})")
            continue
        for finding in check_workflow_text(rel, text, allow_persist_jobs):
            findings.append(finding.format())
        try:
            parsed_workflows[rel] = parse_workflow_yaml(text)
        except WorkflowParseError:
            pass
    for finding in check_reusable_caller_permissions(parsed_workflows):
        findings.append(finding.format())
    return len(files), findings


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
        "--notice-profile",
        choices=VALID_NOTICE_PROFILES,
        default="any",
        help="Notice profile enforced on --notice-files and --report-files (any, lab-only, or readonly).",
    )
    parser.add_argument(
        "--sri-files",
        default="",
        help="Comma- or newline-separated HTML file paths or globs whose local stylesheet/script tags must carry valid SHA-384 SRI and crossorigin=\"anonymous\".",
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
    parser.add_argument(
        "--check-workflows",
        dest="check_workflows",
        action="store_true",
        default=False,
        help="Run per-job GitHub Actions workflow hygiene checks across .github/workflows/*.y*ml.",
    )
    parser.add_argument(
        "--no-check-workflows",
        dest="check_workflows",
        action="store_false",
        help="Skip GitHub Actions workflow hygiene checks (default).",
    )
    parser.add_argument(
        "--allow-persist-credentials-jobs",
        default="",
        help="Comma- or newline-separated <workflow_filename>:<job_id> allowlist for actions/checkout persist-credentials.",
    )
    parser.add_argument(
        "--check-lifecycle",
        dest="check_lifecycle",
        action="store_true",
        default=False,
        help="Enforce org repo lifecycle, maintenance-scope, and superseded-paths gates from lifecycle.json.",
    )
    parser.add_argument(
        "--no-check-lifecycle",
        dest="check_lifecycle",
        action="store_false",
        help="Skip org repo lifecycle checks (default).",
    )
    parser.add_argument(
        "--lifecycle-json",
        default="",
        help="Path to lifecycle.json (defaults to <root>/lifecycle.json when --check-lifecycle is set).",
    )
    parser.add_argument(
        "--repo",
        default="",
        help="Target owner/repo slug (defaults to GITHUB_REPOSITORY env var).",
    )
    parser.add_argument(
        "--changed-files-file",
        default="",
        help="Path to NUL- or newline-delimited list of changed repo-relative paths in the PR.",
    )
    parser.add_argument(
        "--commit-authors-file",
        default="",
        help="Optional path to record-separated commit author/committer identities in the PR range.",
    )
    return parser


LIFECYCLE_SCHEMA = "avd-ops-lifecycle/v1"
LIFECYCLE_STATES = frozenset({"active", "maintenance", "dormant", "archived"})
MAINTENANCE_SCOPES = frozenset({"planes-overlay", "docs", "ci-hygiene", "bugfix", "security"})
LIFECYCLE_FEAT_TITLE_RE = re.compile(
    r"^(?:feat|obs|evidence|refs?)(?:\([^)]+\))?!?:(?:\s|$)", re.IGNORECASE
)
LIFECYCLE_BREAKING_TITLE_RE = re.compile(r"^[a-z]+(?:\([^)]+\))?!:(?:\s|$)", re.IGNORECASE)
DEPENDABOT_AUTHOR = "dependabot[bot]"
DEPENDABOT_EMAIL = "49699333+dependabot[bot]@users.noreply.github.com"
DEPENDABOT_COMMITTERS = frozenset(
    {
        (DEPENDABOT_AUTHOR, DEPENDABOT_EMAIL),
        ("GitHub", "noreply@github.com"),
    }
)
# Dependabot injects U+200B to neutralize @mentions and U+FE0F inside release-note emoji.
DEPENDABOT_PR_BODY_ALLOWED_CHARS: frozenset[str] = frozenset({"\u200b", "\ufe0f"})
MAINTENANCE_SCOPE_PATTERNS: dict[str, tuple[str, ...]] = {
    "planes-overlay": (
        "planes/**",
        "docs/**",
        "tests/planes/**",
        "build/tests/offline/**",
        "build/tests/*Plane*.ps1",
        "build/tests/Template.Tests.ps1",
    ),
    "docs": (
        "docs/**",
        "build/lessons/**",
        "build/decisions/**",
        "build/specs/**",
        "*.md",
    ),
    "ci-hygiene": (
        ".github/**",
        ".claude/**",
        ".githooks/**",
        "PSScriptAnalyzerSettings.psd1",
        "build/analyzer/**",
        ".markdownlint*",
        "sbom.spdx.json",
    ),
    "bugfix": (),
    "security": (),
}
DEPENDABOT_ALLOWED_MANIFEST_PATTERNS: tuple[str, ...] = (
    "package.json",
    "package-lock.json",
    "**/package.json",
    "**/package-lock.json",
    "requirements.txt",
    "requirements-*.txt",
    "**/requirements.txt",
    "**/requirements-*.txt",
    "pyproject.toml",
    "uv.lock",
    "**/pyproject.toml",
    "**/uv.lock",
    ".terraform.lock.hcl",
    "**/.terraform.lock.hcl",
)
DEPENDABOT_WORKFLOW_PATTERNS: tuple[str, ...] = (
    ".github/workflows/*.yml",
    ".github/workflows/*.yaml",
)
_FENCE_OPEN_RE = re.compile(r"^[ ]{0,3}(`{3,}|~{3,})(.*)$")
_FENCE_CLOSE_RE = re.compile(r"^[ ]{0,3}(`{3,}|~{3,})[ \t]*$")
_HTML_COMMENT_STRIP_RE = re.compile(r"<!" + r"--[\s\S]*?--" + r">")
_BLOCKQUOTE_LINE_RE = re.compile(r"^[ \t]*>")
_SUPERSEDED_OVERRIDE_RE = re.compile(r"^[ \t]*Superseded-Path-Override:[ \t]*(.*)$", re.IGNORECASE)
_MAINTENANCE_SCOPE_RE = re.compile(r"^[ \t]*Maintenance-Scope:[ \t]*(.*)$", re.IGNORECASE)


def compile_glob(pattern: str) -> re.Pattern[str]:
    """Compile a normalized POSIX glob into a full-string anchored regex (no fnmatch across /)."""
    if not isinstance(pattern, str) or not pattern:
        raise ValueError("glob pattern must be a non-empty string")
    if "\\" in pattern:
        raise ValueError(f"glob pattern must use '/' separators, not '\\': {pattern!r}")
    if pattern.startswith(("/", "./")):
        raise ValueError(f"glob pattern must be repo-relative without leading '/' or './': {pattern!r}")
    if ".." in pattern.split("/"):
        raise ValueError(f"glob pattern cannot contain '..' components: {pattern!r}")

    out: list[str] = ["^"]
    i = 0
    n = len(pattern)
    while i < n:
        if pattern[i : i + 3] == "**/":
            out.append("(?:.*/)?")
            i += 3
        elif pattern[i : i + 2] == "**":
            out.append(".*")
            i += 2
        elif pattern[i] == "*":
            out.append("[^/]*")
            i += 1
        elif pattern[i] == "?":
            out.append("[^/]")
            i += 1
        else:
            out.append(re.escape(pattern[i]))
            i += 1
    out.append("$")
    return re.compile("".join(out))


def _normalize_changed_path(raw: str) -> str:
    if raw != raw.strip():
        raise ValueError(f"invalid changed path: {raw!r}")
    p = raw.replace("\\", "/")
    while p.startswith("./"):
        p = p[2:]
    parts = p.split("/")
    if not p or p.startswith("/") or "" in parts or "." in parts or ".." in parts:
        raise ValueError(f"invalid changed path: {raw!r}")
    return p


def _scan_hidden_chars(
    label: str, text: str, *, allow_chars: frozenset[str] = frozenset()
) -> list[str]:
    findings: list[str] = []
    if not text:
        return findings
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    for line_no, line in enumerate(normalized.split("\n"), 1):
        for col_idx, ch in enumerate(line):
            if ch in allow_chars:
                continue
            if ch in BIDI_CONTROLS:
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
    return findings


def strip_pr_body_for_headers(body: str) -> str:
    """Statefully strip fenced code blocks first, then HTML comments, then > blockquote lines."""
    normalized = body.replace("\r\n", "\n").replace("\r", "\n")
    kept_lines: list[str] = []
    in_fence: tuple[str, int] | None = None
    for line in normalized.split("\n"):
        if in_fence is None:
            m = _FENCE_OPEN_RE.match(line)
            if m is not None:
                fence_seq, rest = m.group(1), m.group(2)
                fence_char = fence_seq[0]
                if not (fence_char == "`" and "`" in rest):
                    in_fence = (fence_char, len(fence_seq))
                    continue
            kept_lines.append(line)
        else:
            m_close = _FENCE_CLOSE_RE.match(line)
            if (
                m_close is not None
                and m_close.group(1)[0] == in_fence[0]
                and len(m_close.group(1)) >= in_fence[1]
            ):
                in_fence = None
            continue

    without_fences = "\n".join(kept_lines)
    without_comments = _HTML_COMMENT_STRIP_RE.sub("\n", without_fences)
    final_lines = [
        line for line in without_comments.split("\n") if not _BLOCKQUOTE_LINE_RE.match(line)
    ]
    return "\n".join(final_lines)


def parse_lifecycle_headers(body: str) -> tuple[str | None, str | None, list[str]]:
    """Parse Superseded-Path-Override and Maintenance-Scope headers from sanitized PR body."""
    cleaned = strip_pr_body_for_headers(body)
    superseded_override: str | None = None
    maintenance_scope: str | None = None
    errors: list[str] = []

    for line in cleaned.split("\n"):
        m_over = _SUPERSEDED_OVERRIDE_RE.match(line)
        if m_over is not None:
            val = m_over.group(1).strip()
            if len(re.sub(r"\s+", "", val)) < 10:
                errors.append(
                    "Superseded-Path-Override reason must be at least 10 non-whitespace characters"
                )
            elif superseded_override is None:
                superseded_override = val
            elif superseded_override != val:
                errors.append("conflicting duplicate Superseded-Path-Override headers in PR body")
            continue

        m_scope = _MAINTENANCE_SCOPE_RE.match(line)
        if m_scope is not None:
            val = m_scope.group(1).strip().lower()
            if val not in MAINTENANCE_SCOPES:
                valid = ", ".join(sorted(MAINTENANCE_SCOPES))
                errors.append(f"invalid Maintenance-Scope {val!r}; expected one of: {valid}")
            elif maintenance_scope is not None and maintenance_scope != val:
                errors.append("conflicting duplicate Maintenance-Scope headers in PR body")
            else:
                maintenance_scope = val

    return superseded_override, maintenance_scope, errors


def load_lifecycle_manifest(path: Path) -> dict[str, Any]:
    """Load and fail-closed validate lifecycle.json."""
    raw = path.read_text(encoding="utf-8")
    doc = json.loads(raw)
    if not isinstance(doc, dict) or doc.get("schema") != LIFECYCLE_SCHEMA:
        raise ValueError(f"{path}: expected schema {LIFECYCLE_SCHEMA!r}")
    repos = doc.get("repos")
    if not isinstance(repos, list) or not repos:
        raise ValueError(f"{path}: 'repos' must be a non-empty list")

    entries: list[dict[str, Any]] = []
    for entry in repos:
        if not isinstance(entry, dict):
            raise TypeError(f"{path}: each repo entry must be an object")
        name = entry.get("name")
        repo = entry.get("repo")
        state = entry.get("lifecycle")
        if not isinstance(name, str) or not name.strip():
            raise ValueError(f"{path}: entry missing non-empty 'name'")
        if not isinstance(repo, str) or not repo.strip():
            raise ValueError(f"{path}: entry {name!r} missing non-empty 'repo'")
        if state not in LIFECYCLE_STATES:
            raise ValueError(f"{path}: entry {name!r} has invalid lifecycle {state!r}")

        sup_paths = entry.get("superseded_paths") or []
        if not isinstance(sup_paths, list) or not all(isinstance(p, str) for p in sup_paths):
            raise ValueError(f"{path}: entry {name!r} superseded_paths must be a list of strings")
        compiled_sup = [compile_glob(p) for p in sup_paths]
        copied = dict(entry)
        copied["_compiled_superseded"] = compiled_sup
        entries.append(copied)

    return {"schema": doc["schema"], "repos": entries}


def resolve_lifecycle_entry(manifest: dict[str, Any], repo: str) -> dict[str, Any] | None:
    needle = repo.strip().lower()
    if not needle:
        return None
    for entry in manifest.get("repos", []):
        if str(entry.get("repo", "")).strip().lower() == needle:
            return entry
    if "/" not in needle:
        for entry in manifest.get("repos", []):
            if str(entry.get("name", "")).strip().lower() == needle:
                return entry
    return None


def read_changed_files_file(path: Path) -> list[str]:
    raw = path.read_bytes()
    if not raw:
        return []
    if b"\x00" in raw:
        parts = [
            chunk.decode("utf-8", errors="surrogateescape")
            for chunk in raw.split(b"\x00")
            if chunk
        ]
    else:
        parts = [line.rstrip("\r") for line in raw.decode("utf-8").split("\n") if line.strip()]
    return [_normalize_changed_path(p) for p in parts if p]


def read_commit_authors_file(path: Path) -> list[tuple[str, str, str, str]]:
    raw = path.read_bytes()
    if not raw:
        return []
    text = raw.decode("utf-8", errors="replace")
    records: list[tuple[str, str, str, str]] = []
    for chunk in text.split("\x1e"):
        rec = chunk.lstrip("\r\n")
        if not rec:
            continue
        fields = rec.split("\x00")
        if len(fields) != 4:
            raise ValueError(f"malformed commit-authors record in {path}")
        records.append((fields[0], fields[1], fields[2], fields[3]))
    return records


def is_verified_dependabot(
    pr_author: str,
    gh_actor: str,
    commit_authors: list[tuple[str, str, str, str]] | None,
) -> bool:
    if pr_author != DEPENDABOT_AUTHOR or gh_actor != DEPENDABOT_AUTHOR:
        return False
    if not commit_authors:
        return False
    return all(
        an == DEPENDABOT_AUTHOR
        and ae == DEPENDABOT_EMAIL
        and (cn, ce) in DEPENDABOT_COMMITTERS
        for an, ae, cn, ce in commit_authors
    )


def check_lifecycle(
    *,
    lifecycle_path: Path,
    repo: str,
    event_name: str,
    pr_title: str,
    pr_body: str,
    pr_author: str,
    gh_actor: str,
    changed_files_file: str,
    commit_authors_file: str,
    has_explicit_pr_inputs: bool,
    check_workflows: bool,
) -> tuple[str, list[str]]:
    """Enforce Rules A (archived), B (superseded_paths), and C (maintenance/dormant)."""
    if not lifecycle_path.is_file():
        return "error", [f"lifecycle manifest not found: {lifecycle_path}"]
    try:
        manifest = load_lifecycle_manifest(lifecycle_path)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, ValueError, TypeError) as exc:
        return "error", [f"invalid lifecycle manifest {lifecycle_path}: {exc}"]

    if not repo.strip():
        return "error", ["--repo or GITHUB_REPOSITORY is required for --check-lifecycle"]
    entry = resolve_lifecycle_entry(manifest, repo)
    if entry is None:
        return "error", [f"repository {repo!r} missing from {lifecycle_path}"]

    state = str(entry["lifecycle"])
    repo_slug = str(entry["repo"])
    adr = str(entry.get("lifecycle_adr") or "")

    # Rule A: archived repositories fail closed on all events (PR and non-PR).
    if state == "archived":
        return "archived", [f"PR targets archived repository '{repo_slug}' (ADR {adr})"]

    # Non-PR events skip PR-only title/body/diff checks unless explicit PR inputs were supplied.
    if event_name and event_name != "pull_request" and not has_explicit_pr_inputs:
        return "skipped(non-pr)", []

    if event_name == "pull_request" and not changed_files_file.strip():
        return state, ["--changed-files-file is required for --check-lifecycle on pull_request events"]

    changed_files: list[str] = []
    if changed_files_file.strip():
        cf_path = Path(changed_files_file)
        if not cf_path.is_file():
            return state, [f"--changed-files-file not found: {cf_path}"]
        try:
            changed_files = read_changed_files_file(cf_path)
        except (OSError, UnicodeDecodeError, ValueError) as exc:
            return state, [f"unable to parse --changed-files-file {cf_path}: {exc}"]

    commit_authors: list[tuple[str, str, str, str]] | None = None
    if commit_authors_file.strip():
        ca_path = Path(commit_authors_file)
        if not ca_path.is_file():
            return state, [f"--commit-authors-file not found: {ca_path}"]
        try:
            commit_authors = read_commit_authors_file(ca_path)
        except (OSError, UnicodeDecodeError, ValueError) as exc:
            return state, [f"unable to parse --commit-authors-file {ca_path}: {exc}"]

    verified_dependabot = is_verified_dependabot(pr_author, gh_actor, commit_authors)
    body_allowed = DEPENDABOT_PR_BODY_ALLOWED_CHARS if verified_dependabot else frozenset()
    findings: list[str] = []
    findings.extend(_scan_hidden_chars("pr-title", pr_title))
    findings.extend(_scan_hidden_chars("pr-body", pr_body, allow_chars=body_allowed))

    superseded_override, maintenance_scope, header_errors = parse_lifecycle_headers(pr_body)
    findings.extend(header_errors)

    # Rule B: superseded_paths require a valid Superseded-Path-Override (no bot exemption).
    compiled_superseded: list[re.Pattern[str]] = entry.get("_compiled_superseded") or []
    superseded_hits = [
        p for p in changed_files if any(rx.match(p) for rx in compiled_superseded)
    ]
    if superseded_hits and superseded_override is None:
        sup_target = str(entry.get("superseded_by") or f"ADR {entry.get('superseded_adr', '')}")
        findings.append(
            f"superseded path(s) modified without valid `Superseded-Path-Override: <reason>` "
            f"(>=10 non-whitespace chars); superseded by {sup_target}: {', '.join(superseded_hits)}"
        )

    # Rule C: maintenance and dormant repositories enforce Maintenance-Scope and Dependabot bounds.
    if state in ("maintenance", "dormant"):
        if is_verified_dependabot(pr_author, gh_actor, commit_authors):
            title_s = pr_title.strip()
            if LIFECYCLE_FEAT_TITLE_RE.match(title_s) or LIFECYCLE_BREAKING_TITLE_RE.match(title_s):
                findings.append(
                    f"dependabot[bot] PR title cannot introduce features or breaking changes on {state} repository '{repo_slug}'"
                )
            allowed_pats = list(DEPENDABOT_ALLOWED_MANIFEST_PATTERNS)
            if check_workflows:
                allowed_pats.extend(DEPENDABOT_WORKFLOW_PATTERNS)
            compiled_bot = [compile_glob(pat) for pat in allowed_pats]
            disallowed_bot = [
                p for p in changed_files if not any(rx.match(p) for rx in compiled_bot)
            ]
            if disallowed_bot:
                findings.append(
                    f"dependabot[bot] changed disallowed path(s) on {state} repository '{repo_slug}' "
                    f"(check_workflows={check_workflows}): {', '.join(disallowed_bot)}"
                )
        else:
            title_s = pr_title.strip()
            is_feat_or_breaking = bool(
                LIFECYCLE_FEAT_TITLE_RE.match(title_s)
                or LIFECYCLE_BREAKING_TITLE_RE.match(title_s)
            )
            if is_feat_or_breaking and maintenance_scope is None:
                findings.append(
                    f"{state} repository '{repo_slug}' rejects feature or breaking PR title without a valid `Maintenance-Scope:` header"
                )
            if maintenance_scope is not None:
                scope_pats = MAINTENANCE_SCOPE_PATTERNS[maintenance_scope]
                if scope_pats:
                    compiled_scope = [compile_glob(pat) for pat in scope_pats]
                    disallowed = [
                        p for p in changed_files if not any(rx.match(p) for rx in compiled_scope)
                    ]
                    if disallowed:
                        findings.append(
                            f"Maintenance-Scope '{maintenance_scope}' does not allow changed path(s): {', '.join(disallowed)}"
                        )

    return state, findings


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        allow_persist_jobs = parse_allow_persist_jobs(args.allow_persist_credentials_jobs)
    except ValueError as exc:
        parser.error(str(exc))

    root = Path(args.root).resolve()
    skip_paths = parse_list_arg(args.skip_paths)
    report_patterns = parse_list_arg(args.report_files)
    notice_patterns = parse_list_arg(args.notice_files)
    sri_patterns = parse_list_arg(args.sri_files)
    if args.notice_profile != "any" and not report_patterns and not notice_patterns:
        parser.error("--notice-profile requires --notice-files or --report-files")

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

    if args.check_workflows:
        count, findings = check_workflows(root, skip_paths, allow_persist_jobs)
        all_findings.extend(findings)
        summary_parts.append(f"workflows={count} files")

    if report_patterns:
        count, findings = check_reports(root, report_patterns, args.notice_profile)
        all_findings.extend(findings)
        summary_parts.append(f"reports={count} files")

    if notice_patterns:
        count, findings = check_notices(root, notice_patterns, args.notice_profile)
        all_findings.extend(findings)
        summary_parts.append(f"notices={count} files")

    if sri_patterns:
        count, findings = check_html_sri(root, sri_patterns)
        all_findings.extend(findings)
        summary_parts.append(f"sri={count} files")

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

    if args.check_lifecycle:
        lifecycle_json_raw = args.lifecycle_json.strip() or str(root / "lifecycle.json")
        repo_arg = args.repo.strip() or os.environ.get("GITHUB_REPOSITORY", "").strip()
        event_name = os.environ.get("GITHUB_EVENT_NAME", "").strip()
        pr_author = os.environ.get("HYGIENE_PR_AUTHOR", "").strip()
        gh_actor = os.environ.get("GITHUB_ACTOR", "").strip()
        has_explicit_pr_inputs = bool(
            args.pr_title_file or args.pr_body_file or args.changed_files_file
        )
        lc_title, lc_title_err = _read_pr_field(
            args.pr_title_file, "HYGIENE_PR_TITLE", "pr-title"
        )
        lc_body, lc_body_err = _read_pr_field(
            args.pr_body_file, "HYGIENE_PR_BODY", "pr-body"
        )
        if lc_title_err:
            all_findings.append(lc_title_err)
        if lc_body_err:
            all_findings.append(lc_body_err)
        lc_state, lc_findings = check_lifecycle(
            lifecycle_path=Path(lifecycle_json_raw),
            repo=repo_arg,
            event_name=event_name,
            pr_title=lc_title,
            pr_body=lc_body,
            pr_author=pr_author,
            gh_actor=gh_actor,
            changed_files_file=args.changed_files_file,
            commit_authors_file=args.commit_authors_file,
            has_explicit_pr_inputs=has_explicit_pr_inputs,
            check_workflows=args.check_workflows,
        )
        all_findings.extend(lc_findings)
        summary_parts.append(f"lifecycle={lc_state}")

    if all_findings:
        for item in all_findings:
            print(f"::error::{item}")
        print(f"RESULT FAIL {len(all_findings)} hygiene finding(s) ({', '.join(summary_parts)})")
        return 1

    print(f"RESULT PASS hygiene checks clean ({', '.join(summary_parts) or 'no checks selected'})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
