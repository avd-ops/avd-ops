#!/usr/bin/env python3
"""Validate math/catalog.yaml, run published verifiers, and generate math/CONTENTS.md.

Community research project, not for production, as is; not affiliated with the author's employer or Microsoft.

Usage:
    py -3 scripts/math/build_math.py                  # validate, run verifiers, write math/CONTENTS.md
    py -3 scripts/math/build_math.py --check          # fail non-zero if invalid or CONTENTS.md is stale
    py -3 scripts/math/build_math.py --skip-verifiers # fast layout/schema check without running verify.py
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import jsonschema
import yaml

ROOT = Path(__file__).resolve().parents[2]
MATH_DIR = ROOT / "math"
CATALOG_PATH = MATH_DIR / "catalog.yaml"
SCHEMA_PATH = MATH_DIR / "schema" / "catalog.schema.json"
CONTENTS_PATH = MATH_DIR / "CONTENTS.md"

RETIRING_BLOB_RE = re.compile(
    r"https://github\.com/avd-ops/avd-(?:current-state|assess|benchmark|swarm|landing-zone)/blob/[0-9a-f]{40}/",
    re.IGNORECASE,
)

TIER_LABELS = {
    "machine-checked-lean": "`machine-checked-lean`",
    "verified-numeric": "`verified-numeric`",
    "proof-sketch": "`proof-sketch`",
    "open-problem": "`open-problem`",
}


def load_catalog(catalog_path: Path = CATALOG_PATH) -> dict[str, Any]:
    data = yaml.safe_load(catalog_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise TypeError(f"{catalog_path}: expected YAML mapping")
    return data


def _resolve_within_root(root: Path, rel: str) -> Path | None:
    """Resolve a repo-relative path and return None if it escapes root (e.g., via '..' or symlink)."""
    if not rel or rel.startswith(("/", "\\")) or ":" in rel or "\\" in rel:
        return None
    parts = Path(rel).parts
    if any(p == ".." for p in parts):
        return None
    root_resolved = root.resolve()
    target = (root_resolved / rel).resolve()
    if not target.is_relative_to(root_resolved):
        return None
    return target


def _check_pure_stdlib(py_path: Path) -> list[str]:
    """AST-check that a verify.py imports only Python stdlib modules."""
    tree = ast.parse(py_path.read_text(encoding="utf-8"), filename=str(py_path))
    allowed = set(sys.stdlib_module_names) | {"__future__"}
    bad: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                top = alias.name.split(".")[0]
                if top not in allowed:
                    bad.append(top)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            top = node.module.split(".")[0]
            if top not in allowed:
                bad.append(top)
    return sorted(set(bad))


def _parse_blog_front_matter(text: str) -> dict[str, str]:
    match = re.match(r"^---\r?\n([\s\S]*?)\r?\n---\r?\n?", text)
    meta: dict[str, str] = {}
    if not match:
        return meta
    for line in match.group(1).splitlines():
        kv = re.match(r"^(\w[\w-]*):\s*(.+)$", line)
        if not kv:
            continue
        key, val = kv.group(1), kv.group(2).strip()
        if val.startswith('"') and val.endswith('"'):
            try:
                meta[key] = str(json.loads(val))
                continue
            except json.JSONDecodeError:
                val = val[1:-1]
        meta[key] = val
    return meta


def validate_catalog(
    data: dict[str, Any],
    root: Path = ROOT,
    schema_path: Path = SCHEMA_PATH,
) -> list[str]:
    """Validate catalog against Draft 2020-12 schema and cross-file constraints."""
    errors: list[str] = []
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    validator = jsonschema.Draft202012Validator(schema)
    for err in sorted(validator.iter_errors(data), key=lambda e: list(e.absolute_path)):
        loc = ".".join(str(p) for p in err.absolute_path) or "<root>"
        errors.append(f"schema[{loc}]: {err.message}")
    if errors:
        return errors

    seen_ids: set[str] = set()
    seen_slugs: set[str] = set()
    for entry in data["entries"]:
        eid = entry["id"]
        slug = entry["slug"]
        status = entry["status"]
        tier = entry["verificationTier"]
        if eid in seen_ids:
            errors.append(f"duplicate id: {eid}")
        seen_ids.add(eid)
        if slug in seen_slugs:
            errors.append(f"duplicate slug: {slug}")
        seen_slugs.add(slug)

        expected_dir = f"math/{slug}"
        if entry.get("dir") and entry["dir"] != expected_dir:
            errors.append(f"{eid}: dir={entry['dir']!r} must equal {expected_dir!r}")
        for field in ("paper", "verifier", "leanDir"):
            rel = entry.get(field)
            if rel and not rel.startswith(f"{expected_dir}/"):
                errors.append(f"{eid}: {field}={rel!r} must sit under {expected_dir}/")

        # Tier-to-artifact coupling (prevent overstated verification badges).
        if tier in ("verified-numeric", "machine-checked-lean"):
            if status != "published":
                errors.append(f"{eid}: tier {tier!r} requires status='published' (got {status!r})")
            ver_rel = entry.get("verifier")
            ver_path = _resolve_within_root(root, ver_rel) if ver_rel else None
            if not ver_path or not ver_path.is_file():
                errors.append(f"{eid}: tier {tier!r} requires existing verifier={ver_rel!r}")
            else:
                non_stdlib = _check_pure_stdlib(ver_path)
                if non_stdlib:
                    errors.append(f"{eid}: verifier {ver_rel} imports non-stdlib modules: {non_stdlib}")
        if tier == "machine-checked-lean":
            lean_rel = entry.get("leanDir")
            lean_path = _resolve_within_root(root, lean_rel) if lean_rel else None
            if not lean_path or not lean_path.is_dir():
                errors.append(f"{eid}: tier 'machine-checked-lean' requires existing leanDir={lean_rel!r}")
            else:
                lean_files = sorted(lean_path.rglob("*.lean"))
                if not lean_files:
                    errors.append(f"{eid}: tier 'machine-checked-lean' requires at least one .lean file in {lean_rel}")
                for lf in lean_files:
                    if re.search(r"\bsorry\b", lf.read_text(encoding="utf-8", errors="replace")):
                        errors.append(f"{eid}: Lean file {lf.relative_to(root)} contains 'sorry'")

        if status == "published":
            for field in ("dir", "paper", "verifier"):
                rel = entry.get(field)
                resolved = _resolve_within_root(root, rel) if rel else None
                if not resolved or not resolved.exists():
                    errors.append(f"{eid}: missing or out-of-root published path {field}={rel!r}")
            if entry.get("leanDir"):
                lean_resolved = _resolve_within_root(root, entry["leanDir"])
                if not lean_resolved or not lean_resolved.is_dir():
                    errors.append(f"{eid}: missing or out-of-root leanDir={entry['leanDir']!r}")
            if entry.get("blogPost"):
                blog_resolved = _resolve_within_root(root, entry["blogPost"])
                if not blog_resolved or not blog_resolved.is_file():
                    errors.append(f"{eid}: missing or out-of-root blogPost={entry['blogPost']!r}")
                else:
                    blog_text = blog_resolved.read_text(encoding="utf-8", errors="replace")
                    if RETIRING_BLOB_RE.search(blog_text):
                        errors.append(f"{eid}: retiring repo blob/<sha> URL found in {entry['blogPost']}")
                    fm = _parse_blog_front_matter(blog_text)
                    if fm.get("mathNote") != expected_dir:
                        errors.append(f"{eid}: blogPost mathNote={fm.get('mathNote')!r} != {expected_dir!r}")
                    if fm.get("mathStatus") != tier:
                        errors.append(f"{eid}: blogPost mathStatus={fm.get('mathStatus')!r} != {tier!r}")
            # Reject retiring-repo blob/<sha> archival URLs in published math artifacts.
            for field in ("paper", "verifier"):
                rel = entry.get(field)
                resolved = _resolve_within_root(root, rel) if rel else None
                if resolved and resolved.is_file():
                    text = resolved.read_text(encoding="utf-8", errors="replace")
                    if RETIRING_BLOB_RE.search(text):
                        errors.append(f"{eid}: retiring repo blob/<sha> URL found in {rel}")
            if entry.get("leanDir"):
                lean_resolved = _resolve_within_root(root, entry["leanDir"])
                if lean_resolved and lean_resolved.is_dir():
                    for lf in sorted(lean_resolved.rglob("*")):
                        if (
                            lf.is_file()
                            and lf.suffix in (".md", ".lean")
                            and RETIRING_BLOB_RE.search(lf.read_text(encoding="utf-8", errors="replace"))
                        ):
                            errors.append(f"{eid}: retiring repo blob/<sha> URL found in {lf.relative_to(root)}")

        for list_field in ("linkedSpecs", "linkedCode"):
            for rel in entry.get(list_field) or []:
                resolved = _resolve_within_root(root, rel)
                if not resolved or not resolved.exists():
                    errors.append(f"{eid}: missing or out-of-root {list_field} path {rel!r}")

    return errors


def run_verifiers(data: dict[str, Any], root: Path = ROOT, timeout_s: int = 60) -> list[str]:
    """Execute verify.py for every published entry with repo containment and timeout."""
    errors: list[str] = []
    for entry in data["entries"]:
        if entry["status"] != "published":
            continue
        eid = entry["id"]
        verifier_rel = entry.get("verifier")
        if not verifier_rel:
            continue
        verifier_path = _resolve_within_root(root, verifier_rel)
        if not verifier_path or not verifier_path.is_file():
            errors.append(f"{eid}: verifier {verifier_rel!r} missing or escapes repo root")
            continue
        try:
            proc = subprocess.run(
                [sys.executable, "-I", str(verifier_path)],
                cwd=str(root),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout_s,
                check=False,
            )
        except subprocess.TimeoutExpired:
            errors.append(f"{eid}: verifier {verifier_rel} timed out after {timeout_s}s")
            continue
        if proc.returncode != 0:
            detail = (proc.stderr or proc.stdout).strip().splitlines()
            last = detail[-1] if detail else f"exit {proc.returncode}"
            errors.append(f"{eid}: verifier {verifier_rel} failed: {last}")
    return errors


def _rel_from_math(repo_rel: str) -> str:
    if repo_rel.startswith("math/"):
        return repo_rel[len("math/") :]
    return f"../{repo_rel}"


def render_contents_md(data: dict[str, Any]) -> str:
    series = data["series"]
    entries = data["entries"]
    foundational = [e for e in entries if e["track"] == "foundational"]
    open_problems = [e for e in entries if e["track"] == "open-problem"]

    def format_links(entry: dict[str, Any]) -> str:
        parts: list[str] = []
        if entry.get("paper"):
            parts.append(f"[paper]({_rel_from_math(entry['paper'])})")
        if entry.get("verifier"):
            parts.append(f"[verify.py]({_rel_from_math(entry['verifier'])})")
        if entry.get("leanDir"):
            parts.append(f"[lean]({_rel_from_math(entry['leanDir'])}/README.md)")
        if entry.get("blogPost"):
            parts.append(f"[blog]({_rel_from_math(entry['blogPost'])})")
        return " · ".join(parts) if parts else "—"

    def render_table(rows: list[dict[str, Any]]) -> str:
        lines = [
            "| ID | Title | Status | Verification tier | Artifacts |",
            "|---|---|---|---|---|",
        ]
        for e in rows:
            tier = TIER_LABELS.get(e["verificationTier"], f"`{e['verificationTier']}`")
            lines.append(
                f"| `{e['id']}` | {e['title']} | `{e['status']}` | {tier} | {format_links(e)} |"
            )
        return "\n".join(lines)

    published_count = sum(1 for e in entries if e["status"] == "published")
    planned_count = sum(1 for e in entries if e["status"] == "planned")
    archived_count = sum(1 for e in entries if e["status"] == "archived")
    summary_parts = [f"{published_count} published", f"{planned_count} planned"]
    if archived_count:
        summary_parts.append(f"{archived_count} archived")
    summary_parts.append(f"{len(entries)} total entries")

    out = [
        "<!-- Generated by scripts/math/build_math.py from math/catalog.yaml. Do not edit by hand. -->",
        "",
        f"# `math/` Contents — {series['title']}",
        "",
        f"{series['description']} Companion blog series: [{series['title']}]({series['url']}).",
        "",
        f"**Catalog summary:** {' · '.join(summary_parts)}.",
        "",
        "## Foundational Notes",
        "",
        render_table(foundational) if foundational else "_None yet._",
        "",
        "## Open Problems & Research Notes",
        "",
        render_table(open_problems) if open_problems else "_None yet._",
        "",
        "## Regenerating and verifying",
        "",
        "```powershell",
        "py -3 scripts/math/build_math.py",
        "py -3 scripts/math/build_math.py --check",
        "```",
        "",
    ]
    return "\n".join(out)


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="Fail if invalid or math/CONTENTS.md is stale.")
    ap.add_argument(
        "--skip-verifiers",
        action="store_true",
        help="Skip running published verify.py scripts.",
    )
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    data = load_catalog(CATALOG_PATH)
    errors = validate_catalog(data, root=ROOT, schema_path=SCHEMA_PATH)
    if not args.skip_verifiers and not errors:
        errors.extend(run_verifiers(data, root=ROOT))

    if errors:
        for err in errors:
            print(f"ERROR: {err}", file=sys.stderr)
        return 1

    expected = render_contents_md(data)
    if args.check:
        if not CONTENTS_PATH.is_file():
            print("ERROR: math/CONTENTS.md does not exist; run scripts/math/build_math.py", file=sys.stderr)
            return 1
        actual = CONTENTS_PATH.read_text(encoding="utf-8")
        if actual != expected:
            print("ERROR: math/CONTENTS.md is out of date; run scripts/math/build_math.py", file=sys.stderr)
            return 1
        print(f"math/ is up to date ({len(data['entries'])} catalog entries)")
        return 0

    CONTENTS_PATH.write_text(expected, encoding="utf-8", newline="\n")
    print(f"wrote math/CONTENTS.md ({len(data['entries'])} catalog entries)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
