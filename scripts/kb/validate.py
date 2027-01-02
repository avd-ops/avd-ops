#!/usr/bin/env python3
"""Validate the knowledge base: front matter, decision records, YAML data, links and leak patterns.

    python3 scripts/kb/validate.py

Checks:
  - every topic page has front matter matching schema/page.schema.json, and its title matches the H1
  - every decision record has MADR front matter (schema/decision.schema.json) and the MADR sections
  - known-errors.yaml, upstream.yaml and field-reports.yaml match their schemas, ids are unique,
    and KB paths they reference exist
  - experts.yaml statuses match their scores, and tracked experts match sources.toml
  - family.yaml has one self entry, and sources.toml watches each linked sibling's decisions and KB
  - directives.yaml (if present) matches its schema, with at most five active directives
  - relative links and #anchors in KB pages and llms.txt resolve
  - no email addresses, public IPv4 addresses, non-allowlisted GUIDs, local user paths,
    or repos.json banned terms across docs/knowledge/, docs/*.md, docs/blog/*.md, and llms.txt
    (the no-leak rule; gitleaks covers secrets)
  - duplicate 4-digit ADR numeric prefixes rejected under docs/knowledge/decisions/
  - docs/ecosystem-threat-model.md prose review date matches its KB overview YAML last_reviewed

Prints GitHub Actions ::error annotations and exits 1 on any error.
"""

from __future__ import annotations

import ipaddress
import json
import re
import sys
import tomllib
from datetime import date
from pathlib import Path

from jsonschema import Draft202012Validator

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kblib  # noqa: E402
from kblib import KB_DIR, ROOT, SCHEMA_DIR, rel  # noqa: E402

MADR_SECTIONS = ["## Context and Problem Statement", "## Considered Options", "## Decision Outcome"]
LINK = re.compile(r"(?<!!)\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
EMAIL = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
IPV4 = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
GUID = re.compile(
    r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b"
)
LOCAL_USER_PATH = re.compile(r"(?:C:\\Users\\|/Users/|/home/)([A-Za-z0-9._-]+)")
THREAT_MODEL_PROSE_DATE = re.compile(r"\*\*Last reviewed \(prose\):\*\*\s*`?(\d{4}-\d{2}-\d{2})`?")
# Documented placeholder addresses are allowed.
ALLOWED_EMAIL_DOMAINS = ("example.com", "contoso.com", "users.noreply.github.com")
ALLOWED_EMAIL_EXACT = frozenset({"hello@avd-ops.dev"})
# Documented public Microsoft 1st-party app/SP IDs and synthetic placeholders.
ALLOWED_GUIDS = frozenset(
    {
        "9cdead84-a844-4324-93f2-b2e6bb768d07",  # AVD 1st-party app
        "270efc09-cd0d-444b-a71f-39af4910ec45",  # Windows Cloud Login 1st-party app
        "0af06dc6-e4b5-4f28-818e-e78e62d137a5",  # Windows 365 1st-party app
        "03b07b79-c5bc-4b5e-9bfa-13acf4a99998",  # Microsoft Tenant Config Management SP
        "00000000-0000-0000-0000-000000000000",
        "00000000-0000-0000-0000-000000000001",
    }
)
ALLOWED_INFRA_IPV4 = frozenset(
    {
        "168.63.129.16",    # Azure WireServer
        "169.254.169.254",  # Azure IMDS
        "127.0.0.1",
        "0.0.0.0",
        "51.5.0.0",         # AVD TURN range prefix (51.5.0.0/16)
    }
)
ALLOWED_LOCAL_USERS = frozenset(
    {
        "user",
        "runner",
        "vscode",
        "codespace",
        "admin",
        "contoso",
        "yourname",
        "username",
        "example",
        "antigravity",
    }
)

errors: list[str] = []


def error(path: Path, msg: str, line: int | None = None) -> None:
    loc = f"file={path.relative_to(ROOT).as_posix()}" + (f",line={line}" if line else "")
    errors.append(f"::error {loc}::{msg}")


def schema(name: str) -> Draft202012Validator:
    return Draft202012Validator(json.loads((SCHEMA_DIR / name).read_text(encoding="utf-8")))


def check_schema(validator: Draft202012Validator, data, path: Path, what: str) -> None:
    for e in sorted(validator.iter_errors(data), key=lambda e: list(e.path)):
        where = "/".join(str(p) for p in e.path) or "(root)"
        error(path, f"{what} {where}: {e.message}")


def check_pages() -> None:
    v = schema("page.schema.json")
    for p in kblib.topic_pages():
        fm, body = kblib.split_front_matter(p.read_text(encoding="utf-8"))
        if fm is None:
            error(p, "missing YAML front matter (see docs/knowledge/schema/page.schema.json)", 1)
            continue
        check_schema(v, fm, p, "front matter")
        if fm.get("title") and kblib.h1(body) != fm["title"]:
            error(p, f"front matter title {fm['title']!r} doesn't match the H1 {kblib.h1(body)!r}")


def check_decisions() -> None:
    v = schema("decision.schema.json")
    seen_nums: dict[str, list[str]] = {}
    for p in kblib.decision_records():
        num = p.name[:4]
        if num.isdigit():
            seen_nums.setdefault(num, []).append(p.name)
        fm, body = kblib.split_front_matter(p.read_text(encoding="utf-8"))
        if fm is None:
            error(p, "missing MADR front matter (status, date)", 1)
            continue
        check_schema(v, fm, p, "front matter")
        title = kblib.h1(body) or ""
        if not title.startswith(p.name[:4] + ". "):
            error(p, f"H1 should start with '{p.name[:4]}. '")
        for s in MADR_SECTIONS:
            if s not in body:
                error(p, f"missing MADR section '{s}'")
    for num, names in sorted(seen_nums.items()):
        if len(names) > 1:
            for name in names:
                error(
                    KB_DIR / "decisions" / name,
                    f"duplicate ADR number {num}: {', '.join(sorted(names))}",
                    1,
                )


def kb_path_exists(target: str) -> bool:
    if target.startswith("https://"):
        return True
    return (KB_DIR / target.split("#")[0]).is_file()


def check_data() -> None:
    files = [
        (kblib.KNOWN_ERRORS, "known-errors.schema.json"),
        (kblib.UPSTREAM, "upstream.schema.json"),
        (kblib.FIELD_REPORTS, "field-reports.schema.json"),
        (kblib.EXPERTS, "experts.schema.json"),
        (kblib.FAMILY, "family.schema.json"),
        (kblib.DIRECTIVES, "directive.schema.json"),
    ]
    for path, schema_name in files:
        # Optional: not every KB tracks upstream asks, and only the hub keeps directives.
        if path in (kblib.UPSTREAM, kblib.DIRECTIVES) and not path.exists():
            continue
        data = kblib.load_yaml(path)
        check_schema(schema(schema_name), data, path, "data")
        if not isinstance(data, dict):
            continue
        ids = [e.get("id") for lst in data.values() if isinstance(lst, list) for e in lst if isinstance(e, dict)]
        dupes = {i for i in ids if i and ids.count(i) > 1}
        for d in sorted(dupes):
            error(path, f"duplicate id {d!r}")
    for e in (kblib.load_yaml(kblib.KNOWN_ERRORS) or {}).get("errors", []):
        if not kb_path_exists(str(e.get("source", ""))):
            error(kblib.KNOWN_ERRORS, f"{e.get('id')}: source {e.get('source')!r} doesn't exist")
    for r in (kblib.load_yaml(kblib.FIELD_REPORTS) or {}).get("reports", []):
        if not kb_path_exists(str(r.get("page", ""))):
            error(kblib.FIELD_REPORTS, f"issue {r.get('issue')}: page {r.get('page')!r} doesn't exist")


def check_directives(today: date | None = None) -> None:
    """At most five active directives (decision 0008); dates must parse."""
    if not kblib.DIRECTIVES.exists():
        return
    today = today or date.today()
    active = 0
    for d in (kblib.load_yaml(kblib.DIRECTIVES) or {}).get("directives", []) or []:
        try:
            if d.get("until") is None or date.fromisoformat(str(d["until"])) >= today:
                active += 1
        except ValueError:
            error(kblib.DIRECTIVES, f"{d.get('id')}: until must be YYYY-MM-DD")
    if active > kblib.MAX_DIRECTIVES:
        error(kblib.DIRECTIVES, f"{active} directives are active; at most {kblib.MAX_DIRECTIVES} may be")


def check_experts() -> None:
    """Statuses follow the scoring rules, and tracked experts are the ones sources.toml watches."""
    path = kblib.EXPERTS
    experts = (kblib.load_yaml(path) or {}).get("experts", [])
    sources = tomllib.loads(kblib.SOURCES.read_text(encoding="utf-8")).get("source", [])
    watched = {s["expert"] for s in sources if "expert" in s}
    by_id = {e["id"]: e for e in experts if "id" in e}
    for e in experts:
        if e.get("status") == "nominated":
            continue
        missing = [k for k in ("gates", "scores", "reviewed") if k not in e]
        if missing:
            error(path, f"{e.get('id')}: scored entries need {', '.join(missing)}")
            continue
        tier = kblib.expert_tier(e)
        if e["status"] != tier:
            error(path, f"{e['id']}: status is {e['status']} but its gates and scores give {tier} "
                        f"(total {kblib.expert_total(e)}; see experts.md)")
        if e["status"] == "tracked" and e["id"] not in watched:
            error(path, f"{e['id']}: tracked, but no source in sources.toml has expert = \"{e['id']}\"")
    for s in sources:
        exp = s.get("expert")
        if exp and (exp not in by_id or by_id[exp]["status"] != "tracked"):
            error(kblib.SOURCES, f"source {s['name']!r}: expert {exp!r} isn't a tracked expert in experts.yaml")


def check_family() -> None:
    """One self entry, and each linked sibling is watched by the two commit sources (curation.md)."""
    data = kblib.family()
    if sum(1 for p in data.get("projects", []) if p.get("self")) != 1:
        error(kblib.FAMILY, "exactly one project must have self: true")
    sources = tomllib.loads(kblib.SOURCES.read_text(encoding="utf-8")).get("source", [])
    watched = {(s.get("repo"), s.get("path")) for s in sources if s.get("kind") == "github_commits"}
    for p in kblib.siblings(data):
        for path in (f"{kblib.kb_path(p)}/decisions", kblib.kb_path(p)):
            if (p["repo"], path) not in watched:
                error(kblib.SOURCES, f"sibling {p['name']}: add a github_commits source for "
                                     f"{p['repo']} with path = \"{path}\" (see curation.md)")


def check_links(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    _, body = kblib.split_front_matter(text)
    searchable = kblib.strip_code(body)
    for m in LINK.finditer(searchable):
        target = m.group(1)
        if re.match(r"^[a-z]+:", target):
            continue
        file_part, _, anchor = target.partition("#")
        dest = (path.parent / file_part).resolve() if file_part else path
        line = text[: text.find(m.group(0))].count("\n") + 1 if m.group(0) in text else None
        if not dest.exists():
            error(path, f"broken link {target!r}", line)
            continue
        if anchor and dest.suffix == ".md":
            _, dest_body = kblib.split_front_matter(dest.read_text(encoding="utf-8"))
            if anchor not in kblib.anchors(dest_body):
                error(path, f"link {target!r}: no heading with anchor #{anchor}", line)


def _load_banned_terms(root: Path | None = None) -> list[str]:
    repos_path = (root or ROOT) / "repos.json"
    if not repos_path.is_file():
        return []
    try:
        data = json.loads(repos_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    terms = data.get("banned", [])
    return [str(t).strip() for t in terms if isinstance(t, str) and t.strip()]


def _is_placeholder_guid(val: str) -> bool:
    compact = val.replace("-", "").lower()
    return len(set(compact)) == 1


def check_threat_model_date_parity(root: Path | None = None) -> None:
    base = root or ROOT
    prose_path = base / "docs" / "ecosystem-threat-model.md"
    kb_path = base / "docs" / "knowledge" / "concepts" / "ecosystem-threat-model.md"
    if not prose_path.is_file() or not kb_path.is_file():
        return
    m = THREAT_MODEL_PROSE_DATE.search(prose_path.read_text(encoding="utf-8"))
    if not m:
        error(prose_path, "missing '**Last reviewed (prose):** YYYY-MM-DD' header", 1)
        return
    prose_date = m.group(1)
    fm, _ = kblib.split_front_matter(kb_path.read_text(encoding="utf-8"))
    kb_date = str((fm or {}).get("last_reviewed", ""))
    if prose_date != kb_date:
        error(
            prose_path,
            f"threat-model prose review date {prose_date!r} does not match KB YAML last_reviewed {kb_date!r}",
            1,
        )


def check_leaks(path: Path, banned_terms: list[str] | None = None) -> None:
    if banned_terms is None:
        banned_terms = _load_banned_terms()
    banned_patterns = [
        (term, re.compile(rf"\b{re.escape(term)}\b", re.IGNORECASE))
        for term in banned_terms
    ]
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        for m in EMAIL.finditer(line):
            addr = m.group(0).lower()
            if addr not in ALLOWED_EMAIL_EXACT and not addr.endswith(ALLOWED_EMAIL_DOMAINS):
                error(path, "email address; use a placeholder such as user@contoso.com", n)
        for m in IPV4.finditer(line):
            raw_ip = m.group(0)
            if raw_ip in ALLOWED_INFRA_IPV4:
                continue
            try:
                ip = ipaddress.ip_address(raw_ip)
            except ValueError:
                continue
            doc_ranges = ("192.0.2.0/24", "198.51.100.0/24", "203.0.113.0/24")
            if ip.is_global and not any(ip in ipaddress.ip_network(r) for r in doc_ranges):
                error(path, f"public IP {ip}; use a 10.x or RFC 5737 documentation address", n)
        for m in GUID.finditer(line):
            g = m.group(0).lower()
            if g not in ALLOWED_GUIDS and not _is_placeholder_guid(g):
                error(path, "GUID/UUID literal; use a placeholder such as <tenant-id>", n)
        for m in LOCAL_USER_PATH.finditer(line):
            user = m.group(1).lower()
            if user not in ALLOWED_LOCAL_USERS and not user.startswith("<"):
                error(path, "local user directory path; use a neutral placeholder", n)
        for term, pat in banned_patterns:
            if pat.search(line):
                error(path, "disallowed private repo/banned term from repos.json", n)


def main() -> int:
    check_pages()
    check_decisions()
    check_data()
    check_experts()
    check_family()
    check_directives()
    check_threat_model_date_parity()
    md_files = sorted(KB_DIR.rglob("*.md")) + [kblib.LLMS_TXT]
    for p in md_files:
        check_links(p)
    banned_terms = _load_banned_terms()
    docs_root = ROOT / "docs"
    extra_docs = sorted(docs_root.glob("*.md")) + sorted((docs_root / "blog").glob("*.md"))
    leak_targets = md_files + sorted(KB_DIR.rglob("*.yaml")) + extra_docs
    for p in leak_targets:
        check_leaks(p, banned_terms=banned_terms)
    print("\n".join(errors))
    print(f"{len(errors)} error(s) in the knowledge base" if errors else "knowledge base is valid")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
