#!/usr/bin/env python3
"""L0 cross-repo pin and contract graph reporter (Python stdlib only).

Reads PINS.json, FOUNDATION-PINS.json, and asset *.lock.json files across locally
checked-out family repos to emit a family-graph/v1-compatible graph with mandatory
edge provenance, pin lag against local source HEAD commits, and co-change sets.

    python3 scripts/kb/pin_graph.py [--workspace DIR] [--json FILE] [--markdown]

Personal project, not for production, as is; not affiliated with the author's employer,
Liquidware, ServiceNow or Microsoft.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import subprocess
from pathlib import Path
from typing import Any

PIN_CANDIDATES = (
    "PINS.json",
    "assess/PINS.json",
    "contracts/PINS.json",
    "contracts/FOUNDATION-PINS.json",
    "checks/PINS.json",
)
REPO_URL_RE = re.compile(r"github\.com/([^/]+/[^/\.]+?)(?:\.git)?/?$")


def _repo_name_from_source(source: str | None) -> str | None:
    if not source:
        return None
    m = REPO_URL_RE.search(str(source))
    if m:
        return m.group(1).split("/")[-1]
    if "/" in source and not source.startswith("http"):
        return source.strip("/").split("/")[-1]
    return None


def _git_head(repo_dir: Path) -> str | None:
    if not (repo_dir / ".git").exists():
        return None
    try:
        out = subprocess.check_output(
            ["git", "-C", str(repo_dir), "rev-parse", "HEAD"],
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
        return out or None
    except (subprocess.SubprocessError, FileNotFoundError):
        return None


def _extract_pin_entries(data: dict[str, Any], rel_manifest: str) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    source = data.get("source") or data.get("repo") or data.get("upstream")
    commit = data.get("commit") or data.get("sha") or data.get("ref")
    release = data.get("release") or data.get("version") or ""
    if source and commit:
        entries.append({
            "sourceRepo": _repo_name_from_source(str(source)),
            "source": str(source),
            "commit": str(commit),
            "release": str(release),
            "manifest": rel_manifest,
        })
    elif isinstance(data.get("pins"), list):
        for idx, item in enumerate(data["pins"]):
            if not isinstance(item, dict):
                continue
            s = item.get("source") or item.get("repo")
            c = item.get("commit") or item.get("sha")
            if s and c:
                entries.append({
                    "sourceRepo": _repo_name_from_source(str(s)),
                    "source": str(s),
                    "commit": str(c),
                    "release": str(item.get("release") or item.get("version") or ""),
                    "manifest": f"{rel_manifest}#pins[{idx}]",
                })
    return entries


def build_pin_graph(workspace: Path, repo_names: list[str] | None = None) -> dict[str, Any]:
    """Scan local repositories under workspace and build an L0 pin/contract graph."""
    if repo_names is None:
        repo_names = sorted(
            p.name for p in workspace.iterdir()
            if p.is_dir() and not p.name.startswith(".") and (p / ".git").exists()
        )

    nodes_by_id: dict[str, dict[str, Any]] = {}
    edges: list[dict[str, Any]] = []
    seen_edges: set[tuple[str, str, str, str]] = set()
    heads: dict[str, str] = {}

    for name in repo_names:
        repo_dir = workspace / name
        if not repo_dir.is_dir():
            continue
        nid = f"repo:{name}"
        head = _git_head(repo_dir)
        if head:
            heads[name] = head
        nodes_by_id[nid] = {
            "id": nid,
            "kind": "repo",
            "label": name,
            "source": f"{name}@{head[:7]}" if head else name,
        }

    for name in repo_names:
        repo_dir = workspace / name
        if not repo_dir.is_dir():
            continue
        manifest_paths: list[Path] = []
        for rel in PIN_CANDIDATES:
            cand = repo_dir / rel
            if cand.is_file():
                manifest_paths.append(cand)
        lock_dir = repo_dir / "site" / "assets"
        if lock_dir.is_dir():
            manifest_paths.extend(sorted(lock_dir.glob("*.lock.json")))

        for mp in manifest_paths:
            rel_manifest = mp.relative_to(repo_dir).as_posix()
            try:
                data = json.loads(mp.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            if not isinstance(data, dict):
                continue
            for entry in _extract_pin_entries(data, rel_manifest):
                src_repo = entry["sourceRepo"]
                if not src_repo:
                    continue
                src_nid = f"repo:{src_repo}"
                if src_nid not in nodes_by_id:
                    nodes_by_id[src_nid] = {
                        "id": src_nid,
                        "kind": "repo",
                        "label": src_repo,
                        "source": entry["source"],
                    }
                edge_source = f"{name}:{entry['manifest']}"
                edge_key = (f"repo:{name}", "pins", src_nid, edge_source)
                if edge_key not in seen_edges:
                    seen_edges.add(edge_key)
                    edges.append({
                        "from": f"repo:{name}",
                        "to": src_nid,
                        "kind": "pins",
                        "source": edge_source,
                        "pinnedCommit": entry["commit"],
                        "release": entry["release"],
                    })

    pin_lag: list[dict[str, Any]] = []
    co_change: dict[str, set[str]] = {}
    for e in edges:
        consumer = e["from"].split(":", 1)[1]
        upstream = e["to"].split(":", 1)[1]
        co_change.setdefault(upstream, set()).add(consumer)
        up_head = heads.get(upstream)
        pinned = e["pinnedCommit"]
        if up_head and re.fullmatch(r"[0-9a-fA-F]{7,40}", pinned):
            in_sync = up_head.lower().startswith(pinned.lower()) or pinned.lower().startswith(up_head.lower())
            pin_lag.append({
                "consumer": consumer,
                "upstream": upstream,
                "manifest": e["source"],
                "pinnedCommit": pinned[:12],
                "upstreamHead": up_head[:12],
                "release": e["release"],
                "inSync": in_sync,
            })

    return {
        "schema": "family-graph/v1",
        "layer": "L0-pins",
        "generatedAt": dt.datetime.now(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "nodes": sorted(nodes_by_id.values(), key=lambda n: n["id"]),
        "edges": edges,
        "pinLag": sorted(pin_lag, key=lambda r: (r["inSync"], r["upstream"], r["consumer"], r["manifest"])),
        "coChangeSet": {k: sorted(v) for k, v in sorted(co_change.items())},
    }


def load_public_repo_names(avd_ops_root: Path) -> list[str] | None:
    """Return public repo names listed in repos.json when present."""
    repos_json = avd_ops_root / "repos.json"
    if not repos_json.is_file():
        return None
    doc = json.loads(repos_json.read_text(encoding="utf-8"))
    names = [str(r["name"]) for r in doc.get("repos") or [] if isinstance(r, dict) and r.get("name")]
    if "avd-ops" not in names:
        names.append("avd-ops")
    return sorted(set(names))


def render_markdown(report: dict[str, Any]) -> str:
    """Render concise Markdown summary of L0 pin graph and lag."""
    lines = [
        "## L0 Cross-Repo Pin Graph",
        "",
        f"Nodes: `{len(report['nodes'])}` | Pin edges: `{len(report['edges'])}`",
        "",
        "| Consumer | Upstream | Manifest | Pinned | Local HEAD | Release | Status |",
        "|---|---|---|---|---|---|---|",
    ]
    for row in report["pinLag"]:
        status = "in-sync" if row["inSync"] else "behind"
        rel = row["release"] or "-"
        lines.append(
            f"| `{row['consumer']}` | `{row['upstream']}` | `{row['manifest']}` | "
            f"`{row['pinnedCommit']}` | `{row['upstreamHead']}` | `{rel}` | {status} |"
        )
    if not report["pinLag"]:
        lines.append("| _none_ | - | - | - | - | - | - |")

    if report["coChangeSet"]:
        lines.extend(["", "### Co-change sets", ""])
        for upstream, consumers in report["coChangeSet"].items():
            lines.append(f"- `{upstream}` -> {', '.join(f'`{c}`' for c in consumers)}")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    avd_ops_root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description="Build L0 cross-repo pin/contract graph.")
    parser.add_argument("--workspace", type=Path, default=avd_ops_root.parent, help="Parent dir holding checked-out family repos.")
    parser.add_argument("--all-dirs", action="store_true", help="Scan all git dirs instead of filtering to repos.json.")
    parser.add_argument("--json", dest="json_out", type=Path, help="Write JSON report to this file.")
    parser.add_argument("--markdown", action="store_true", help="Print Markdown table summary.")
    args = parser.parse_args(argv)

    repo_names = None if args.all_dirs else load_public_repo_names(avd_ops_root)
    report = build_pin_graph(args.workspace, repo_names=repo_names)

    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    if args.markdown:
        print(render_markdown(report), end="")
    else:
        behind = sum(1 for r in report["pinLag"] if not r["inSync"])
        print(
            f"L0 pin graph: {len(report['nodes'])} nodes, {len(report['edges'])} edges, "
            f"{behind}/{len(report['pinLag'])} pinned manifest(s) behind local HEAD"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
