#!/usr/bin/env python3
"""Synchronize vendored standards files and PINS.json manifests across consumer repos.

Standard library only (Guardrail 6). Supports all three PINS.json shapes in the ecosystem:
  - Shape 1 (avd-inspect): top-level source, commit, optional release/manifest, files: {name: sha256}
  - Shape 2 (benchmark/):  top-level source, release, commit, pinnedAt, hashes: {relPath: sha256}
  - Shape 3 (deploy/ / remediate/): sources.{avd-toolkit|avd-assess}.{url|repository, commit, files: list|dict}

When fetching from GitHub Releases (default), verifies Sigstore provenance via
`gh attestation verify` against avd-ops/avd-toolkit (release-standards.yml) on both
the zip archive and datapackage.json before reading any file from the release. Use
--bundle-dir for offline testing against an already-extracted bundle.

Personal project, not for production, as is; not affiliated with the author's employer or Microsoft.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ASSESS_REPO = "avd-ops/avd-toolkit"
ASSESS_URL = f"https://github.com/{ASSESS_REPO}"
STANDARDS_SIGNER_WORKFLOW = f"{ASSESS_REPO}/.github/workflows/release-standards.yml"
SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__", ".terraform", "site"}
SEMVER_RE = re.compile(r"^(?:standards/)?v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def parse_semver(tag: str) -> tuple[int, int, int] | None:
    m = SEMVER_RE.match(tag.strip())
    if not m:
        return None
    return (int(m.group(1)), int(m.group(2)), int(m.group(3)))


def classify_bump(old_tag: str | None, new_tag: str) -> str:
    if not old_tag:
        return "minor"
    old_v = parse_semver(old_tag)
    new_v = parse_semver(new_tag)
    if old_v is None or new_v is None:
        return "minor"
    if new_v == old_v:
        return "none"
    if new_v[0] > old_v[0]:
        return "major"
    if new_v[1] > old_v[1]:
        return "minor"
    if new_v[2] > old_v[2]:
        return "patch"
    return "none"


def is_assess_source(value: str | None) -> bool:
    if not value:
        return False
    norm = value.strip().rstrip("/").lower()
    return (
        norm.endswith("avd-ops/avd-toolkit")
        or norm.endswith("avd-ops/avd-toolkit/standards")
        or norm.endswith("avd-ops/avd-assess")
    )


def _get_sources_entry(data: dict) -> dict | None:
    sources = data.get("sources")
    if not isinstance(sources, dict):
        return None
    for key in ("avd-toolkit", "avd-assess"):
        entry = sources.get(key)
        if isinstance(entry, dict) and (
            is_assess_source(entry.get("url"))
            or is_assess_source(entry.get("repository"))
        ):
            return entry
    return None


def discover_pins_files(root: Path) -> list[Path]:
    found: list[Path] = []
    for path in sorted(root.rglob("PINS.json")):
        if any(part in SKIP_DIRS for part in path.relative_to(root).parts):
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if is_assess_source(data.get("source")):
            found.append(path)
            continue
        if _get_sources_entry(data) is not None:
            found.append(path)
    return found


def build_bundle_index(bundle_dir: Path, datapackage: dict) -> tuple[dict[str, Path], dict[str, list[Path]]]:
    by_rel: dict[str, Path] = {}
    by_base: dict[str, list[Path]] = {}
    resources = datapackage.get("resources") or []
    for res in resources:
        rel = str(res.get("path") or "").replace("\\", "/")
        if not rel or rel.startswith("/") or ".." in Path(rel).parts:
            continue
        full = bundle_dir / rel
        if not full.is_file():
            continue
        by_rel[rel] = full
        base = Path(rel).name
        by_base.setdefault(base, []).append(full)
    return by_rel, by_base


def resolve_bundle_file(
    key: str,
    by_rel: dict[str, Path],
    by_base: dict[str, list[Path]],
) -> Path:
    norm = key.replace("\\", "/").lstrip("./")
    if norm in by_rel:
        return by_rel[norm]
    if f"contracts/{norm}" in by_rel:
        return by_rel[f"contracts/{norm}"]
    base = Path(norm).name
    matches = by_base.get(base, [])
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        rels = ", ".join(sorted(str(m) for m in matches))
        raise ValueError(f"Ambiguous bundle file for {key!r}: {len(matches)} matches ({rels})")
    raise FileNotFoundError(f"Pinned file {key!r} not found in avd-assess bundle")


def resolve_local_target(pins_path: Path, key: str, root: Path) -> Path:
    pins_dir = pins_path.parent
    # Shape 2 keys like "contracts/benchmark-result.schema.json" are relative to repo root
    # when the file already exists there; otherwise relative to PINS.json directory.
    if (pins_dir / key).exists():
        return pins_dir / key
    if (root / key).exists():
        return root / key
    # Also check bare basename in pins_dir (e.g. "contracts/schemas/foo.json" -> "contracts/foo.json")
    base_candidate = pins_dir / Path(key).name
    if base_candidate.exists():
        return base_candidate
    if "/" in key and (root / key).parent.is_dir():
        return root / key
    return pins_dir / key


def _copy_if_changed(src: Path, dst: Path, *, check: bool, dry_run: bool) -> tuple[str, bool]:
    new_bytes = src.read_bytes()
    new_hash = sha256_bytes(new_bytes)
    if dst.is_file():
        old_hash = sha256_bytes(dst.read_bytes())
        if old_hash == new_hash:
            return new_hash, False
    if not check and not dry_run:
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(new_bytes)
    return new_hash, True


def sync_single_pins_file(
    pins_path: Path,
    root: Path,
    bundle_dir: Path,
    datapackage: dict,
    dp_bytes: bytes,
    target_release: str,
    target_commit: str,
    *,
    today: str,
    check: bool,
    dry_run: bool,
) -> dict:
    by_rel, by_base = build_bundle_index(bundle_dir, datapackage)
    dp_hash = sha256_bytes(dp_bytes)
    raw_text = pins_path.read_text(encoding="utf-8")
    data = json.loads(raw_text)
    indent = 4 if "\n    \"" in raw_text else 2
    changed = False
    updated_files: list[str] = []
    prev_release: str | None = None

    # Shape 1 & Shape 2: top-level source == avd-ops/avd-assess
    if is_assess_source(data.get("source")):
        prev_release = data.get("release")
        if data.get("commit") != target_commit:
            data["commit"] = target_commit
            changed = True
        if "release" in data and data.get("release") != target_release:
            data["release"] = target_release
            changed = True
        if "manifest" in data:
            dp_target = pins_path.parent / "datapackage.json"
            if data.get("manifest") != dp_hash:
                data["manifest"] = dp_hash
                changed = True
            if dp_target.is_file() and sha256_bytes(dp_target.read_bytes()) != dp_hash:
                changed = True
                updated_files.append(dp_target.relative_to(root).as_posix())
                if not check and not dry_run:
                    dp_target.write_bytes(dp_bytes)

        if "hashes" in data and isinstance(data["hashes"], dict):
            # Shape 2 (avd-benchmark)
            if "pinnedAt" in data and changed:
                data["pinnedAt"] = today
            new_hashes: dict[str, str] = {}
            for key in data["hashes"]:
                src = resolve_bundle_file(key, by_rel, by_base)
                dst = resolve_local_target(pins_path, key, root)
                new_hash, fchanged = _copy_if_changed(src, dst, check=check, dry_run=dry_run)
                new_hashes[key] = new_hash
                if fchanged or new_hash != data["hashes"][key]:
                    changed = True
                    updated_files.append(dst.relative_to(root).as_posix())
            data["hashes"] = new_hashes
        elif "files" in data and isinstance(data["files"], dict):
            # Shape 1 (avd-current-state)
            new_files: dict[str, str] = {}
            for key in data["files"]:
                src = resolve_bundle_file(key, by_rel, by_base)
                dst = resolve_local_target(pins_path, key, root)
                new_hash, fchanged = _copy_if_changed(src, dst, check=check, dry_run=dry_run)
                new_files[key] = new_hash
                if fchanged or new_hash != data["files"][key]:
                    changed = True
                    updated_files.append(dst.relative_to(root).as_posix())
            data["files"] = new_files
        else:
            raise ValueError(f"Unsupported PINS.json shape in {pins_path}")

    # Shape 3: sources.avd-toolkit / sources.avd-assess
    elif _get_sources_entry(data) is not None:
        entry = _get_sources_entry(data)
        assert entry is not None
        prev_release = entry.get("release")
        if entry.get("commit") != target_commit:
            entry["commit"] = target_commit
            changed = True
        if "release" in entry and entry.get("release") != target_release:
            entry["release"] = target_release
            changed = True
        files_node = entry.get("files")
        if isinstance(files_node, dict):
            new_files_dict: dict[str, str] = {}
            for key in files_node:
                src = resolve_bundle_file(key, by_rel, by_base)
                dst = resolve_local_target(pins_path, key, root)
                new_hash, fchanged = _copy_if_changed(src, dst, check=check, dry_run=dry_run)
                new_files_dict[key] = new_hash
                if fchanged or new_hash != files_node[key]:
                    changed = True
                    updated_files.append(dst.relative_to(root).as_posix())
            entry["files"] = new_files_dict
        elif isinstance(files_node, list):
            top_files = data.get("files")
            for key in files_node:
                src = resolve_bundle_file(key, by_rel, by_base)
                dst = resolve_local_target(pins_path, key, root)
                new_hash, fchanged = _copy_if_changed(src, dst, check=check, dry_run=dry_run)
                hash_changed = False
                if isinstance(top_files, dict) and key in top_files and top_files[key] != new_hash:
                    top_files[key] = new_hash
                    hash_changed = True
                if fchanged or hash_changed:
                    changed = True
                    updated_files.append(dst.relative_to(root).as_posix())
        else:
            raise ValueError(f"Unsupported sources.avd-assess.files in {pins_path}")
    else:
        raise ValueError(f"Unrecognized avd-assess entry in {pins_path}")

    if changed and not check and not dry_run:
        pins_path.write_text(json.dumps(data, indent=indent) + "\n", encoding="utf-8", newline="\n")

    return {
        "pinsFile": pins_path.relative_to(root).as_posix(),
        "previousRelease": prev_release,
        "targetRelease": target_release,
        "changed": changed,
        "updatedFiles": sorted(set(updated_files)),
    }


def fetch_attested_release(target_release: str | None, work_dir: Path) -> tuple[Path, dict, bytes, str, str]:
    if not target_release or target_release.lower() == "latest":
        res = subprocess.run(
            ["gh", "release", "list", "-R", ASSESS_REPO, "--exclude-drafts", "--limit", "50", "--json", "tagName"],
            capture_output=True,
            text=True,
            check=True,
        )
        tags = [
            r["tagName"]
            for r in json.loads(res.stdout)
            if r["tagName"].startswith("standards/v") and parse_semver(r["tagName"]) is not None
        ]
        if not tags:
            raise RuntimeError(f"No published standards/v* releases found in {ASSESS_REPO}")
        tags.sort(key=lambda t: parse_semver(t) or (0, 0, 0))
        target_release = tags[-1]

    if parse_semver(target_release) is None:
        raise ValueError(f"Invalid release tag: {target_release!r}")

    ver = target_release.removeprefix("standards/").lstrip("v")
    zip_name = f"avd-toolkit-standards-{ver}.zip"
    subprocess.run(
        ["gh", "release", "download", target_release, "-R", ASSESS_REPO, "-p", zip_name, "-p", "datapackage.json", "-D", str(work_dir)],
        check=True,
    )
    zip_path = work_dir / zip_name
    dp_path = work_dir / "datapackage.json"
    # Fail-closed Sigstore attestation verification before extracting or reading any file
    verify_args = [
        "-R", ASSESS_REPO,
        "--signer-workflow", STANDARDS_SIGNER_WORKFLOW,
        "--source-ref", f"refs/tags/{target_release}",
        "--deny-self-hosted-runners",
    ]
    subprocess.run(["gh", "attestation", "verify", str(zip_path), *verify_args], check=True)
    subprocess.run(["gh", "attestation", "verify", str(dp_path), *verify_args], check=True)

    extract_dir = work_dir / "bundle"
    extract_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, "r") as zf:
        zf.extractall(extract_dir)
    dp_bytes = dp_path.read_bytes()
    datapackage = json.loads(dp_bytes.decode("utf-8"))
    commit = str(((datapackage.get("avdAssess") or datapackage.get("avdToolkit")) or {}).get("commit") or "").strip()
    if not re.match(r"^[0-9a-f]{40}$", commit):
        raise ValueError(f"datapackage.json missing valid 40-char commit: {commit!r}")
    return extract_dir, datapackage, dp_bytes, target_release, commit


def load_local_bundle(bundle_dir: Path, release_override: str | None) -> tuple[Path, dict, bytes, str, str]:
    dp_path = bundle_dir / "datapackage.json"
    if not dp_path.is_file():
        raise FileNotFoundError(f"Missing datapackage.json in {bundle_dir}")
    dp_bytes = dp_path.read_bytes()
    datapackage = json.loads(dp_bytes.decode("utf-8"))
    version = str(datapackage.get("version") or "").strip()
    target_release = release_override or (f"v{version}" if not version.startswith("v") else version)
    commit = str(((datapackage.get("avdAssess") or datapackage.get("avdToolkit")) or {}).get("commit") or "").strip()
    if not re.match(r"^[0-9a-f]{40}$", commit):
        raise ValueError(f"datapackage.json missing valid 40-char commit: {commit!r}")
    return bundle_dir, datapackage, dp_bytes, target_release, commit


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Synchronize vendored avd-assess pins with attestation verification.")
    p.add_argument("--root", type=Path, default=Path("."), help="Consumer repository root")
    p.add_argument("--release", default="latest", help="Target avd-assess release tag (e.g. v4.6.0) or 'latest'")
    p.add_argument("--bundle-dir", type=Path, default=None, help="Offline extracted avd-assess bundle directory")
    p.add_argument("--check", action="store_true", help="Exit 1 if any pin or vendored file would change")
    p.add_argument("--dry-run", action="store_true", help="Print planned updates without writing files")
    p.add_argument("--json", type=Path, default=None, help="Write JSON summary to file")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    root = args.root.resolve()
    pins_files = discover_pins_files(root)
    if not pins_files:
        summary = {"changed": False, "bump": "none", "targetRelease": None, "targetCommit": None, "pins": []}
        if args.json:
            args.json.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8", newline="\n")
        print("RESULT PASS no avd-assess PINS.json files found")
        return 0

    temp_dir: Path | None = None
    try:
        if args.bundle_dir is not None:
            rel_arg = None if args.release == "latest" else args.release
            bundle_dir, datapackage, dp_bytes, target_release, target_commit = load_local_bundle(
                args.bundle_dir.resolve(), rel_arg
            )
        else:
            temp_dir = Path(tempfile.mkdtemp(prefix="avd-assess-pin-sync-"))
            bundle_dir, datapackage, dp_bytes, target_release, target_commit = fetch_attested_release(
                args.release, temp_dir
            )

        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")  # noqa: UP017
        results = [
            sync_single_pins_file(
                pf,
                root,
                bundle_dir,
                datapackage,
                dp_bytes,
                target_release,
                target_commit,
                today=today,
                check=args.check,
                dry_run=args.dry_run,
            )
            for pf in pins_files
        ]
    finally:
        if temp_dir and temp_dir.exists():
            shutil.rmtree(temp_dir, ignore_errors=True)

    any_changed = any(r["changed"] for r in results)
    bump_order = {"none": 0, "patch": 1, "minor": 2, "major": 3}
    overall_bump = "none"
    for r in results:
        if r["changed"]:
            b = classify_bump(r["previousRelease"], target_release)
            if bump_order[b] > bump_order[overall_bump]:
                overall_bump = b

    summary = {
        "changed": any_changed,
        "bump": overall_bump,
        "targetRelease": target_release,
        "targetCommit": target_commit,
        "pins": results,
    }
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8", newline="\n")

    if args.check and any_changed:
        print(f"RESULT FAIL avd-assess pins out of date (target {target_release}, bump {overall_bump})")
        return 1
    print(f"RESULT PASS avd-assess pins {'would update' if args.dry_run and any_changed else ('updated' if any_changed else 'current')} ({target_release}, bump={overall_bump})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
