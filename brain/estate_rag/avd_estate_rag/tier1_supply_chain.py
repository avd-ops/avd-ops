"""Supply-chain pinning, artifact SHA-256 verification, and offline environment guards
for optional C36 Tier 1 semantic backends (spec 6.2 and 9.2).

Python 3.10+ standard library only.

Personal project, not for production, as is; not affiliated with the author's employer or Microsoft.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
from pathlib import Path
from typing import Any

from ._c36_validators import parse_json_strict
from .security import C36Error, read_file_bounded

_SHA256_RE = re.compile(r"^[a-f0-9]{64}$")
_EXACT_VERSION_RE = re.compile(r"^==[0-9]+\.[0-9]+(?:\.[0-9]+)?$")
_HASH_LINE_RE = re.compile(r"--hash=sha256:([a-f0-9]{64})")
_ALLOWED_BACKEND_KINDS = frozenset({"stdlib-concept-hash", "onnx-sqlite-vec"})
_SEQ_HEX_PLACEHOLDER = "0123456789abcdef" * 4


def is_placeholder_sha256(digest: str) -> bool:
    """Return True if a 64-hex digest is a repeating or sequential placeholder."""
    if not isinstance(digest, str) or not _SHA256_RE.match(digest):
        return True
    for k in (1, 2, 4, 8):
        if digest == digest[:k] * (64 // k):
            return True
    return digest == _SEQ_HEX_PLACEHOLDER
_EMBED_CONFIG_KEYS = (
    "modelId",
    "modelRevision",
    "artifactSha256",
    "dimensions",
    "tokenizerRevision",
    "distanceMetric",
    "chunkingVersion",
)
_OFFLINE_ENV_DEFAULTS = {
    "HF_HUB_OFFLINE": "1",
    "TRANSFORMERS_OFFLINE": "1",
    "FASTEMBED_OFFLINE": "1",
    "QMD_OFFLINE": "1",
    "NO_NETWORK": "1",
}


def compute_embedding_config_sha256(cfg: dict[str, Any]) -> str:
    """Compute deterministic SHA-256 over canonical tier1Config embedding identity fields."""
    if not isinstance(cfg, dict):
        raise C36Error("INCOMPATIBLE_SCHEMA_VERSION", "tier1Config must be an object")
    missing = [k for k in _EMBED_CONFIG_KEYS if k not in cfg]
    if missing:
        raise C36Error("INCOMPATIBLE_SCHEMA_VERSION", f"tier1Config missing {','.join(missing)}")
    canonical = {k: cfg[k] for k in _EMBED_CONFIG_KEYS}
    payload = json.dumps(canonical, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def offline_subprocess_env(base_env: dict[str, str] | None = None) -> dict[str, str]:
    """Return a copy of the environment with offline network guards forced on."""
    env = dict(os.environ if base_env is None else base_env)
    for key, val in _OFFLINE_ENV_DEFAULTS.items():
        env[key] = val
    return env


def verify_offline_artifact(artifact_path: Path, expected_sha256: str) -> str:
    """Single-read bounded SHA-256 verification for offline ONNX models or extension binaries."""
    if not isinstance(expected_sha256, str) or not _SHA256_RE.match(expected_sha256):
        raise C36Error("INCOMPATIBLE_SCHEMA_VERSION", "invalid expected artifactSha256")
    _, actual_sha = read_file_bounded(Path(artifact_path))
    if actual_sha != expected_sha256:
        raise C36Error("INCOMPATIBLE_SCHEMA_VERSION", "artifact SHA-256 mismatch")
    return actual_sha


def _verify_lockfile_hashes(lockfile_text: str, required_packages: list[dict[str, Any]] | None = None) -> list[str]:
    errors: list[str] = []
    if not isinstance(lockfile_text, str) or not lockfile_text.strip():
        return ["lockfile is empty"]
    logical_lines: list[str] = []
    buf = ""
    for raw in lockfile_text.splitlines():
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped.endswith("\\"):
            buf += stripped[:-1] + " "
        else:
            buf += stripped
            logical_lines.append(buf.strip())
            buf = ""
    if buf.strip():
        logical_lines.append(buf.strip())
    if not logical_lines:
        return ["lockfile contains no package requirements"]
    covered: dict[str, set[str]] = {}
    for line in logical_lines:
        if "==" not in line:
            errors.append(f"non-exact pin: {line[:64]}")
        hashes = _HASH_LINE_RE.findall(line)
        if not hashes:
            errors.append(f"missing sha256 hash: {line[:64]}")
        elif any(is_placeholder_sha256(h) for h in hashes):
            errors.append(f"placeholder sha256 hash: {line[:64]}")
        else:
            pkg_spec = line.split(" ", 1)[0].split(";", 1)[0].strip().lower()
            covered.setdefault(pkg_spec, set()).update(hashes)
    if required_packages:
        for pkg in required_packages:
            key = f"{pkg['name']}{pkg['version']}".lower()
            pkg_hashes = covered.get(key)
            if not pkg_hashes:
                errors.append(f"lockfile missing declared package: {pkg['name']}{pkg['version']}")
            elif str(pkg["sha256"]) not in pkg_hashes:
                errors.append(f"lockfile hash mismatch for {pkg['name']}{pkg['version']}")
    return errors


def verify_tier1_supply_chain(pins_path: Path, lockfile_text: str | None = None) -> dict[str, Any]:
    """Validate Tier 1 pins manifest (and optional uv lockfile text) against Phase 4 supply-chain gates."""
    raw, _ = read_file_bounded(Path(pins_path))
    try:
        manifest = parse_json_strict(raw.decode("utf-8"))
    except ValueError as exc:
        raise C36Error("INCOMPATIBLE_SCHEMA_VERSION", "malformed tier1 pins manifest") from exc

    if not isinstance(manifest, dict) or manifest.get("schema") != "avd-estate-rag-tier1-pins/v1":
        raise C36Error("INCOMPATIBLE_SCHEMA_VERSION", "invalid tier1 pins schema")
    if manifest.get("requireHashes") is not True:
        raise C36Error("INCOMPATIBLE_SCHEMA_VERSION", "requireHashes must be true")

    backend_kind = manifest.get("backendKind", "onnx-sqlite-vec")
    if not isinstance(backend_kind, str) or backend_kind not in _ALLOWED_BACKEND_KINDS:
        raise C36Error("INCOMPATIBLE_SCHEMA_VERSION", f"invalid backendKind: {backend_kind!r}")

    allowed_licenses = set(manifest.get("allowedLicenses") or [])
    if not allowed_licenses:
        raise C36Error("INCOMPATIBLE_SCHEMA_VERSION", "allowedLicenses must be non-empty")

    packages = manifest.get("packages")
    if not isinstance(packages, list):
        raise C36Error("INCOMPATIBLE_SCHEMA_VERSION", "packages must be a list")

    if backend_kind == "stdlib-concept-hash":
        if packages:
            raise C36Error("INCOMPATIBLE_SCHEMA_VERSION", "stdlib-concept-hash backend must declare packages: []")
    else:
        if not packages:
            raise C36Error("INCOMPATIBLE_SCHEMA_VERSION", "packages list must be non-empty for onnx-sqlite-vec")
        for pkg in packages:
            if not isinstance(pkg, dict):
                raise C36Error("INCOMPATIBLE_SCHEMA_VERSION", "package entry must be object")
            name = str(pkg.get("name", ""))
            ver = str(pkg.get("version", ""))
            sha = str(pkg.get("sha256", ""))
            lic = str(pkg.get("license", ""))
            if not name or not _EXACT_VERSION_RE.match(ver):
                raise C36Error("INCOMPATIBLE_SCHEMA_VERSION", f"non-exact version pin for {name}")
            if not _SHA256_RE.match(sha) or is_placeholder_sha256(sha):
                raise C36Error("INCOMPATIBLE_SCHEMA_VERSION", f"invalid or placeholder sha256 pin for {name}")
            if lic not in allowed_licenses:
                raise C36Error("INCOMPATIBLE_SCHEMA_VERSION", f"disallowed license for {name}")

    qmd_cfg = manifest.get("qmd")
    if isinstance(qmd_cfg, dict):
        if qmd_cfg.get("rerankDefault") is not False:
            raise C36Error("INCOMPATIBLE_SCHEMA_VERSION", "qmd rerankDefault must be false on CPU")
        if str(qmd_cfg.get("license", "")) not in allowed_licenses:
            raise C36Error("INCOMPATIBLE_SCHEMA_VERSION", "disallowed license for qmd")
        if not _EXACT_VERSION_RE.match(str(qmd_cfg.get("version", ""))):
            raise C36Error("INCOMPATIBLE_SCHEMA_VERSION", "non-exact version pin for qmd")

    models = manifest.get("models") or []
    if not isinstance(models, list) or not models:
        raise C36Error("INCOMPATIBLE_SCHEMA_VERSION", "models list must be non-empty")
    for model in models:
        if not isinstance(model, dict):
            raise C36Error("INCOMPATIBLE_SCHEMA_VERSION", "model entry must be object")
        art_sha = str(model.get("artifactSha256", ""))
        cfg_sha = str(model.get("embeddingConfigSha256", ""))
        if not _SHA256_RE.match(art_sha) or is_placeholder_sha256(art_sha):
            raise C36Error("INCOMPATIBLE_SCHEMA_VERSION", "invalid or placeholder model artifactSha256")
        if not _SHA256_RE.match(cfg_sha) or is_placeholder_sha256(cfg_sha):
            raise C36Error("INCOMPATIBLE_SCHEMA_VERSION", "invalid or placeholder embeddingConfigSha256")
        if cfg_sha != compute_embedding_config_sha256(model):
            raise C36Error("INCOMPATIBLE_SCHEMA_VERSION", "embeddingConfigSha256 does not match model config")
        if backend_kind == "stdlib-concept-hash":
            from .tier1_vec import compute_stdlib_embedder_sha256

            expected_art = compute_stdlib_embedder_sha256(int(model["dimensions"]))
            if art_sha != expected_art:
                raise C36Error("INCOMPATIBLE_SCHEMA_VERSION", "stdlib artifactSha256 does not match embedder config")

    if lockfile_text is not None:
        errs = _verify_lockfile_hashes(lockfile_text, required_packages=packages if packages else None)
        if errs:
            raise C36Error("INCOMPATIBLE_SCHEMA_VERSION", "; ".join(errs[:3]))

    return manifest
