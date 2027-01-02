"""Generate and verify a deterministic SPDX 2.3 SBOM from repo manifests and workflows.

Stdlib-only (Guardrail 6) and reusable across avd-ops repositories:

  python3 scripts/ops/sbom.py               # write sbom.spdx.json
  python3 scripts/ops/sbom.py --check       # exit 1 if sbom.spdx.json is missing or out of sync

Discovers dependencies from:
  - .github/workflows/*.yml|*.yaml (40-char SHA-pinned GitHub Actions)
  - package-lock.json (or package.json fallback)
  - *requirements*.txt (PyPI packages)
  - .terraform.lock.hcl (Terraform providers)
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[2]
SKIP_DIRS = {
    ".avd-ops-tools",
    ".git",
    "node_modules",
    ".venv",
    "venv",
    "__pycache__",
    ".terraform",
    "site",
}

USES_RE = re.compile(
    r"""^\s*(?:-\s*)?uses:\s*["']?([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)(?:/[^@\s"']+)?@([0-9a-fA-F]{40})["']?(?:\s*#\s*([^\r\n]+))?""",
    re.MULTILINE,
)
REQ_LINE_RE = re.compile(
    r"^\s*([A-Za-z0-9_.-]+)(?:\[[^\]]+\])?\s*(==|~=|>=|<=)\s*([A-Za-z0-9_.*+-]+)"
)
TF_PROVIDER_RE = re.compile(
    r'provider\s+"([^"]+)"\s*\{[^}]*?version\s*=\s*"([^"]+)"',
    re.DOTALL,
)
GITHUB_REMOTE_RE = re.compile(
    r"github\.com[:/]([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+?)(?:\.git)?/?$"
)


def sanitize_spdx_id(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9.-]+", "-", value).strip("-")


def normalize_pypi_name(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def detect_repo_slug(root: Path) -> str:
    try:
        res = subprocess.run(
            ["git", "-C", str(root), "remote", "get-url", "origin"],
            capture_output=True,
            text=True,
            check=True,
            timeout=5,
        )
        m = GITHUB_REMOTE_RE.search(res.stdout.strip())
        if m:
            return m.group(1)
    except (OSError, subprocess.SubprocessError):
        pass
    return f"avd-ops/{root.name}"


def detect_repo_license(root: Path) -> str:
    lic = root / "LICENSE"
    if not lic.exists():
        return "NOASSERTION"
    head = lic.read_text(encoding="utf-8", errors="replace")[:400]
    if "MIT License" in head:
        return "MIT"
    if "Apache License" in head and "Version 2.0" in head:
        return "Apache-2.0"
    return "NOASSERTION"


def iter_repo_files(root: Path, filename_pred) -> list[Path]:
    found: list[Path] = []
    for path in sorted(root.rglob("*")):
        if any(part in SKIP_DIRS for part in path.relative_to(root).parts):
            continue
        if path.is_file() and filename_pred(path):
            found.append(path)
    return found


def collect_github_actions(root: Path) -> list[dict]:
    wf_dir = root / ".github" / "workflows"
    if not wf_dir.is_dir():
        return []
    seen: dict[tuple[str, str], str] = {}
    for wf in sorted(list(wf_dir.glob("*.yml")) + list(wf_dir.glob("*.yaml"))):
        text = wf.read_text(encoding="utf-8", errors="replace")
        for action_repo, sha, comment in USES_RE.findall(text):
            key = (action_repo, sha.lower())
            ver_tag = comment.strip().split()[0].rstrip(";,") if comment else ""
            if key not in seen or (ver_tag and not seen[key]):
                seen[key] = ver_tag
    packages = []
    for (action_repo, sha), ver_tag in sorted(seen.items()):
        short_sha = sha[:12]
        ver_info = f"{ver_tag} ({short_sha})" if ver_tag else short_sha
        spdx_id = sanitize_spdx_id(
            f"SPDXRef-Package-{action_repo}-{ver_tag or short_sha}--{short_sha}"
        )
        packages.append(
            {
                "SPDXID": spdx_id,
                "name": action_repo,
                "versionInfo": ver_info,
                "downloadLocation": f"https://github.com/{action_repo}",
                "filesAnalyzed": False,
                "licenseConcluded": "NOASSERTION",
                "licenseDeclared": "NOASSERTION",
                "copyrightText": "NOASSERTION",
                "externalRefs": [
                    {
                        "referenceCategory": "PACKAGE-MANAGER",
                        "referenceType": "purl",
                        "referenceLocator": f"pkg:github/{action_repo}@{sha}",
                    }
                ],
                "_rel": "BUILD_DEPENDENCY_OF",
            }
        )
    return packages


def collect_npm_packages(root: Path) -> list[dict]:
    lock_path = root / "package-lock.json"
    pkg_path = root / "package.json"
    items: list[tuple[str, str, str, str]] = []

    if lock_path.is_file():
        data = json.loads(lock_path.read_text(encoding="utf-8"))
        for key, info in sorted((data.get("packages") or {}).items()):
            if not key or "node_modules/" not in key:
                continue
            name = key.split("node_modules/")[-1]
            version = str(info.get("version") or "").strip()
            if not name or not version:
                continue
            lic = str(info.get("license") or "NOASSERTION")
            rel = "BUILD_DEPENDENCY_OF" if info.get("dev") else "DEPENDS_ON"
            items.append((name, version, lic, rel))
    elif pkg_path.is_file():
        data = json.loads(pkg_path.read_text(encoding="utf-8"))
        for section, rel in (
            ("dependencies", "DEPENDS_ON"),
            ("devDependencies", "BUILD_DEPENDENCY_OF"),
        ):
            for name, spec in sorted((data.get(section) or {}).items()):
                version = re.sub(r"^[~^=<>v\s]+", "", str(spec).strip())
                if name and version:
                    items.append((name, version, "NOASSERTION", rel))

    seen: set[tuple[str, str]] = set()
    packages = []
    for name, version, lic, rel in items:
        if (name, version) in seen:
            continue
        seen.add((name, version))
        encoded = (
            f"%40{quote(name[1:], safe='/')}"
            if name.startswith("@")
            else quote(name, safe="")
        )
        packages.append(
            {
                "SPDXID": sanitize_spdx_id(f"SPDXRef-Package-npm-{name}-{version}"),
                "name": name,
                "versionInfo": version,
                "downloadLocation": "NOASSERTION",
                "filesAnalyzed": False,
                "licenseConcluded": lic,
                "licenseDeclared": lic,
                "copyrightText": "NOASSERTION",
                "externalRefs": [
                    {
                        "referenceCategory": "PACKAGE-MANAGER",
                        "referenceType": "purl",
                        "referenceLocator": f"pkg:npm/{encoded}@{version}",
                    }
                ],
                "_rel": rel,
            }
        )
    return packages


def collect_python_packages(root: Path) -> list[dict]:
    req_files = iter_repo_files(
        root,
        lambda p: p.name == "requirements.txt" or p.name.startswith("requirements-"),
    )
    seen: dict[tuple[str, str], str] = {}
    for req_file in req_files:
        rel_path = req_file.relative_to(root).as_posix().lower()
        rel_type = (
            "BUILD_DEPENDENCY_OF"
            if ("dev" in rel_path or "test" in rel_path)
            else "DEPENDS_ON"
        )
        for raw_line in req_file.read_text(
            encoding="utf-8", errors="replace"
        ).splitlines():
            line = raw_line.split("#", 1)[0].split(";", 1)[0].strip()
            if not line or line.startswith("-"):
                continue
            m = REQ_LINE_RE.match(line)
            if not m:
                continue
            pkg_name, _, version = m.groups()
            key = (pkg_name, version)
            if key not in seen or (
                seen[key] == "BUILD_DEPENDENCY_OF" and rel_type == "DEPENDS_ON"
            ):
                seen[key] = rel_type

    packages = []
    for (pkg_name, version), rel_type in sorted(
        seen.items(), key=lambda x: (x[0][0].lower(), x[0][1])
    ):
        norm = normalize_pypi_name(pkg_name)
        packages.append(
            {
                "SPDXID": sanitize_spdx_id(
                    f"SPDXRef-Package-pypi-{pkg_name}-{version}"
                ),
                "name": pkg_name,
                "versionInfo": version,
                "downloadLocation": "NOASSERTION",
                "filesAnalyzed": False,
                "licenseConcluded": "NOASSERTION",
                "licenseDeclared": "NOASSERTION",
                "copyrightText": "NOASSERTION",
                "externalRefs": [
                    {
                        "referenceCategory": "PACKAGE-MANAGER",
                        "referenceType": "purl",
                        "referenceLocator": f"pkg:pypi/{norm}@{version}",
                    }
                ],
                "_rel": rel_type,
            }
        )
    return packages


def collect_terraform_providers(root: Path) -> list[dict]:
    lock_files = iter_repo_files(root, lambda p: p.name == ".terraform.lock.hcl")
    seen: set[tuple[str, str]] = set()
    for lock_file in lock_files:
        text = lock_file.read_text(encoding="utf-8", errors="replace")
        for provider, version in TF_PROVIDER_RE.findall(text):
            seen.add((provider, version))

    packages = []
    for provider, version in sorted(seen):
        short_name = provider.removeprefix("registry.terraform.io/")
        packages.append(
            {
                "SPDXID": sanitize_spdx_id(
                    f"SPDXRef-Package-terraform-{short_name}-{version}"
                ),
                "name": provider,
                "versionInfo": version,
                "downloadLocation": "NOASSERTION",
                "filesAnalyzed": False,
                "licenseConcluded": "NOASSERTION",
                "licenseDeclared": "NOASSERTION",
                "copyrightText": "NOASSERTION",
                "externalRefs": [
                    {
                        "referenceCategory": "PACKAGE-MANAGER",
                        "referenceType": "purl",
                        "referenceLocator": f"pkg:terraform/{short_name}@{version}",
                    }
                ],
                "_rel": "DEPENDS_ON",
            }
        )
    return packages


def build_sbom(
    root: Path,
    repo_slug: str | None = None,
    created: str | None = None,
) -> dict:
    slug = repo_slug or detect_repo_slug(root)
    repo_name = slug.split("/")[-1]
    root_spdx_id = sanitize_spdx_id(f"SPDXRef-Package-{repo_name}")
    repo_license = detect_repo_license(root)

    root_pkg = {
        "SPDXID": root_spdx_id,
        "name": slug,
        "versionInfo": "HEAD",
        "downloadLocation": f"https://github.com/{slug}",
        "filesAnalyzed": False,
        "licenseConcluded": repo_license,
        "licenseDeclared": repo_license,
        "copyrightText": "NOASSERTION",
        "externalRefs": [
            {
                "referenceCategory": "PACKAGE-MANAGER",
                "referenceType": "purl",
                "referenceLocator": f"pkg:github/{slug}",
            }
        ],
    }

    deps = (
        collect_github_actions(root)
        + collect_python_packages(root)
        + collect_npm_packages(root)
        + collect_terraform_providers(root)
    )

    relationships = [
        {
            "spdxElementId": "SPDXRef-DOCUMENT",
            "relationshipType": "DESCRIBES",
            "relatedSpdxElement": root_spdx_id,
        }
    ]
    clean_deps = []
    for dep in deps:
        rel_type = dep.pop("_rel")
        clean_deps.append(dep)
        relationships.append(
            {
                "spdxElementId": dep["SPDXID"],
                "relationshipType": rel_type,
                "relatedSpdxElement": root_spdx_id,
            }
        )

    return {
        "spdxVersion": "SPDX-2.3",
        "dataLicense": "CC0-1.0",
        "SPDXID": "SPDXRef-DOCUMENT",
        "name": slug,
        "documentNamespace": f"https://github.com/{slug}/sbom/spdx-2.3",
        "creationInfo": {
            "created": created
            or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),  # noqa: UP017
            "creators": [
                "Organization: avd-ops",
                "Tool: avd-ops-sbom-generator-1.1.0",
            ],
            "comment": "Software Bill of Materials (SPDX 2.3) for pinned GitHub Actions, runtime packages, and CI toolchain dependencies.",
        },
        "packages": [root_pkg, *clean_deps],
        "relationships": relationships,
    }


def _canonical_body(doc: dict) -> dict:
    return {
        "spdxVersion": doc.get("spdxVersion"),
        "dataLicense": doc.get("dataLicense"),
        "SPDXID": doc.get("SPDXID"),
        "name": doc.get("name"),
        "documentNamespace": doc.get("documentNamespace"),
        "packages": doc.get("packages"),
        "relationships": doc.get("relationships"),
    }


def _is_github_action_package(pkg: dict) -> bool:
    for ref in pkg.get("externalRefs") or []:
        if ref.get("referenceType") == "purl":
            locator = str(ref.get("referenceLocator") or "")
            if locator.startswith("pkg:github/") and "@" in locator:
                return True
    return False


def _runtime_body(doc: dict) -> dict:
    packages = doc.get("packages") or []
    action_ids = {
        pkg.get("SPDXID") for pkg in packages if _is_github_action_package(pkg)
    }
    filtered_packages = [
        pkg for pkg in packages if pkg.get("SPDXID") not in action_ids
    ]
    filtered_relationships = [
        rel
        for rel in (doc.get("relationships") or [])
        if rel.get("spdxElementId") not in action_ids
        and rel.get("relatedSpdxElement") not in action_ids
    ]
    return {
        "spdxVersion": doc.get("spdxVersion"),
        "dataLicense": doc.get("dataLicense"),
        "SPDXID": doc.get("SPDXID"),
        "name": doc.get("name"),
        "documentNamespace": doc.get("documentNamespace"),
        "packages": filtered_packages,
        "relationships": filtered_relationships,
    }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Generate or verify SPDX 2.3 SBOM.")
    p.add_argument("--root", type=Path, default=ROOT, help="Repository root directory")
    p.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Output SPDX JSON path (default: <root>/sbom.spdx.json)",
    )
    p.add_argument("--repo", default=None, help="Override GitHub owner/repo slug")
    p.add_argument("--created", default=None, help="Override ISO-8601 UTC timestamp")
    p.add_argument(
        "--check",
        action="store_true",
        help="Fail if sbom.spdx.json is missing or runtime manifests are out of sync",
    )
    p.add_argument(
        "--strict-actions",
        action="store_true",
        help="Also fail --check on GitHub Actions-only drift (default warns only)",
    )
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    root = args.root.resolve()
    out_path = (args.output or (root / "sbom.spdx.json")).resolve()

    existing = None
    if out_path.is_file():
        try:
            existing = json.loads(out_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            if args.check:
                print(
                    f"::error file={out_path.name}::Invalid JSON in {out_path}: {exc}",
                    file=sys.stderr,
                )
                return 1

    preserved_created = args.created
    if preserved_created is None and existing:
        existing_created = (existing.get("creationInfo") or {}).get("created")
        candidate = build_sbom(root, repo_slug=args.repo, created=existing_created)
        if _canonical_body(candidate) == _canonical_body(existing):
            preserved_created = existing_created

    expected = build_sbom(root, repo_slug=args.repo, created=preserved_created)

    if args.check:
        if existing is None:
            print(
                f"::error::{out_path} is missing. Run: python3 scripts/ops/sbom.py",
                file=sys.stderr,
            )
            return 1
        if _runtime_body(expected) != _runtime_body(existing):
            print(
                f"::error file={out_path.name}::{out_path.name} is out of date with runtime/IaC manifests. "
                "Run: python3 scripts/ops/sbom.py",
                file=sys.stderr,
            )
            return 1
        if _canonical_body(expected) != _canonical_body(existing):
            if args.strict_actions:
                print(
                    f"::error file={out_path.name}::{out_path.name} is out of date with workflows/manifests. "
                    "Run: python3 scripts/ops/sbom.py",
                    file=sys.stderr,
                )
                return 1
            print(
                f"::warning file={out_path.name}::{out_path.name} has GitHub Actions-only drift "
                "(runtime manifests are in sync). Refresh on monthly maintenance with: python3 scripts/ops/sbom.py",
                file=sys.stderr,
            )
            print(
                f"RESULT PASS {out_path.name} runtime manifests in sync (GitHub Actions drift warned)"
            )
            return 0
        print(
            f"RESULT PASS {out_path.name} is in sync ({len(expected['packages'])} packages)"
        )
        return 0

    out_path.write_text(
        json.dumps(expected, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    print(f"Wrote {out_path} ({len(expected['packages'])} packages)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
