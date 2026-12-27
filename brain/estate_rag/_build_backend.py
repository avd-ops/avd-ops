"""Minimal zero-dependency PEP 517 / PEP 660 stdlib build backend for avd-estate-rag.

Avoids unpinned network build-backend fetches so wheel, sdist, and editable
installs work 100% offline using Python 3.10+ standard library modules only.

Personal project, not for production, as is; not affiliated with the author's employer or Microsoft.
"""

from __future__ import annotations

import base64
import hashlib
import io
import re
import tarfile
import zipfile
from pathlib import Path
from typing import Any

try:
    import tomllib  # Python 3.11+
except ModuleNotFoundError:  # pragma: no cover - Python 3.10 fallback
    tomllib = None  # type: ignore[assignment]

ROOT = Path(__file__).resolve().parent
FIXED_ZIP_TIME = (2026, 1, 1, 0, 0, 0)
FIXED_TAR_MTIME = 1767225600


def _fallback_parse_project(text: str) -> dict[str, Any]:
    """Minimal stdlib parser for pyproject.toml when running on Python 3.10."""
    data: dict[str, Any] = {"project": {}, "build-system": {}}
    section = ""
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1].strip()
            continue
        if "=" not in line:
            continue
        key, val = [part.strip() for part in line.split("=", 1)]
        if val.startswith('"') and val.endswith('"'):
            parsed: Any = val[1:-1]
        elif val == "[]":
            parsed = []
        elif val.startswith("{") and val.endswith("}"):
            inner = val[1:-1].strip()
            if "=" in inner:
                ik, iv = [p.strip() for p in inner.split("=", 1)]
                parsed = {ik: iv.strip('"')}
            else:
                parsed = {}
        else:
            parsed = val
        if section == "project":
            data["project"][key] = parsed
        elif section == "project.scripts":
            data["project"].setdefault("scripts", {})[key] = parsed
        elif section == "build-system":
            data["build-system"][key] = parsed
    return data


def _load_pyproject() -> dict[str, Any]:
    pyproject_path = ROOT / "pyproject.toml"
    raw = pyproject_path.read_text(encoding="utf-8")
    if tomllib is not None:
        return tomllib.loads(raw)
    return _fallback_parse_project(raw)


def _dist_meta() -> tuple[str, str, str, dict[str, str], str]:
    doc = _load_pyproject()
    proj = doc["project"]
    name = str(proj["name"])
    norm_name = re.sub(r"[-_.]+", "_", name)
    version = str(proj["version"])
    requires_python = str(proj.get("requires-python", ">=3.10"))
    scripts = {str(k): str(v) for k, v in (proj.get("scripts") or {}).items()}
    description = str(proj.get("description", ""))
    return name, norm_name, version, scripts, f"{requires_python}\n{description}"


def _metadata_files() -> dict[str, bytes]:
    doc = _load_pyproject()
    proj = doc["project"]
    name = str(proj["name"])
    version = str(proj["version"])
    summary = str(proj.get("description", ""))
    requires_python = str(proj.get("requires-python", ">=3.10"))
    readme_rel = proj.get("readme")
    readme_text = ""
    if isinstance(readme_rel, str) and (ROOT / readme_rel).is_file():
        readme_text = (ROOT / readme_rel).read_text(encoding="utf-8")

    lic = proj.get("license")
    if isinstance(lic, dict):
        license_val = str(lic.get("text") or "MIT")
    else:
        license_val = str(lic or "MIT")

    metadata_lines = [
        "Metadata-Version: 2.1",
        f"Name: {name}",
        f"Version: {version}",
        f"Summary: {summary}",
        f"License: {license_val}",
        f"Requires-Python: {requires_python}",
    ]
    if readme_text:
        metadata_lines.append("Description-Content-Type: text/markdown")
    metadata_bytes = ("\n".join(metadata_lines) + "\n\n" + readme_text).encode("utf-8")

    wheel_bytes = (
        b"Wheel-Version: 1.0\n"
        b"Generator: avd-estate-rag-build-backend (0.1.0)\n"
        b"Root-Is-Purelib: true\n"
        b"Tag: py3-none-any\n"
    )

    scripts = proj.get("scripts") or {}
    ep_lines = ["[console_scripts]"]
    for cmd, target in sorted(scripts.items()):
        ep_lines.append(f"{cmd} = {target}")
    entry_points_bytes = ("\n".join(ep_lines) + "\n").encode("utf-8")

    return {
        "METADATA": metadata_bytes,
        "WHEEL": wheel_bytes,
        "entry_points.txt": entry_points_bytes,
    }


def _record_line(arcname: str, data: bytes) -> str:
    digest = hashlib.sha256(data).digest()
    b64 = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
    return f"{arcname},sha256={b64},{len(data)}"


def _add_zip_bytes(zf: zipfile.ZipFile, arcname: str, data: bytes) -> None:
    info = zipfile.ZipInfo(arcname, date_time=FIXED_ZIP_TIME)
    info.compress_type = zipfile.ZIP_DEFLATED
    info.external_attr = 0o644 << 16
    zf.writestr(info, data)


def get_requires_for_build_wheel(config_settings: dict[str, Any] | None = None) -> list[str]:
    return []


def get_requires_for_build_sdist(config_settings: dict[str, Any] | None = None) -> list[str]:
    return []


def get_requires_for_build_editable(config_settings: dict[str, Any] | None = None) -> list[str]:
    return []


def prepare_metadata_for_build_wheel(
    metadata_directory: str,
    config_settings: dict[str, Any] | None = None,
) -> str:
    _, norm_name, version, _, _ = _dist_meta()
    dist_info_name = f"{norm_name}-{version}.dist-info"
    dist_info_dir = Path(metadata_directory) / dist_info_name
    dist_info_dir.mkdir(parents=True, exist_ok=True)
    for fname, content in _metadata_files().items():
        (dist_info_dir / fname).write_bytes(content)
    return dist_info_name


def prepare_metadata_for_build_editable(
    metadata_directory: str,
    config_settings: dict[str, Any] | None = None,
) -> str:
    return prepare_metadata_for_build_wheel(metadata_directory, config_settings)


def _iter_package_files() -> list[tuple[str, Path]]:
    pkg_dir = ROOT / "avd_estate_rag"
    files: list[tuple[str, Path]] = []
    for path in sorted(pkg_dir.rglob("*.py")):
        if "__pycache__" in path.parts:
            continue
        rel = path.relative_to(ROOT).as_posix()
        files.append((rel, path))
    return files


def build_wheel(
    wheel_directory: str,
    config_settings: dict[str, Any] | None = None,
    metadata_directory: str | None = None,
) -> str:
    _, norm_name, version, _, _ = _dist_meta()
    wheel_name = f"{norm_name}-{version}-py3-none-any.whl"
    dist_info = f"{norm_name}-{version}.dist-info"
    out_path = Path(wheel_directory) / wheel_name
    out_path.parent.mkdir(parents=True, exist_ok=True)

    records: list[str] = []
    with zipfile.ZipFile(out_path, "w") as zf:
        for arcname, src in _iter_package_files():
            data = src.read_bytes()
            _add_zip_bytes(zf, arcname, data)
            records.append(_record_line(arcname, data))

        for fname, data in _metadata_files().items():
            arcname = f"{dist_info}/{fname}"
            _add_zip_bytes(zf, arcname, data)
            records.append(_record_line(arcname, data))

        records.append(f"{dist_info}/RECORD,,")
        _add_zip_bytes(zf, f"{dist_info}/RECORD", ("\n".join(records) + "\n").encode("utf-8"))

    return wheel_name


def build_editable(
    wheel_directory: str,
    config_settings: dict[str, Any] | None = None,
    metadata_directory: str | None = None,
) -> str:
    _, norm_name, version, _, _ = _dist_meta()
    wheel_name = f"{norm_name}-{version}-py3-none-any.whl"
    dist_info = f"{norm_name}-{version}.dist-info"
    out_path = Path(wheel_directory) / wheel_name
    out_path.parent.mkdir(parents=True, exist_ok=True)

    records: list[str] = []
    with zipfile.ZipFile(out_path, "w") as zf:
        pth_name = f"{norm_name}.pth"
        pth_bytes = (str(ROOT) + "\n").encode("utf-8")
        _add_zip_bytes(zf, pth_name, pth_bytes)
        records.append(_record_line(pth_name, pth_bytes))

        for fname, data in _metadata_files().items():
            arcname = f"{dist_info}/{fname}"
            _add_zip_bytes(zf, arcname, data)
            records.append(_record_line(arcname, data))

        records.append(f"{dist_info}/RECORD,,")
        _add_zip_bytes(zf, f"{dist_info}/RECORD", ("\n".join(records) + "\n").encode("utf-8"))

    return wheel_name


def build_sdist(
    sdist_directory: str,
    config_settings: dict[str, Any] | None = None,
) -> str:
    _, norm_name, version, _, _ = _dist_meta()
    base = f"{norm_name}-{version}"
    sdist_name = f"{base}.tar.gz"
    out_path = Path(sdist_directory) / sdist_name
    out_path.parent.mkdir(parents=True, exist_ok=True)

    meta = _metadata_files()
    include_files: list[tuple[str, bytes]] = [
        ("PKG-INFO", meta["METADATA"]),
        ("pyproject.toml", (ROOT / "pyproject.toml").read_bytes()),
        ("_build_backend.py", (ROOT / "_build_backend.py").read_bytes()),
        ("README.md", (ROOT / "README.md").read_bytes()),
    ]
    for rel, src in _iter_package_files():
        include_files.append((rel, src.read_bytes()))

    with tarfile.open(out_path, "w:gz") as tf:
        for rel, data in sorted(include_files, key=lambda item: item[0]):
            ti = tarfile.TarInfo(name=f"{base}/{rel}")
            ti.size = len(data)
            ti.mode = 0o644
            ti.mtime = FIXED_TAR_MTIME
            tf.addfile(ti, io.BytesIO(data))

    return sdist_name
