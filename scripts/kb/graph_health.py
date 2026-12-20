#!/usr/bin/env python3
"""L0 knowledge-base link-graph health, routing index validator, and golden eval runner.

Portable across any 2ndbrain-compatible repository (Decision 0049, Decision 0046).
Uses only the Python standard library and PyYAML (via kblib).

    python3 scripts/kb/graph_health.py [--json FILE] [--strict-superseded] [--check-routing]

Personal project, not for production, as is; not affiliated with the author's employer,
Liquidware, ServiceNow or Microsoft.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import deque
from pathlib import Path
from typing import Any

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kblib

LINK_RE = re.compile(r"(?<!!)\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
SUPERSEDED_STATUS_RE = re.compile(r"^(?:superseded|deprecated)\b", re.IGNORECASE)
TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9_-]*")


def _norm_rel(path: Path, base: Path) -> str:
    return path.resolve().relative_to(base.resolve()).as_posix()


def build_kb_graph(kb_dir: Path = kblib.KB_DIR) -> dict[str, Any]:
    """Build directed link graph over Markdown files inside kb_dir."""
    md_files = sorted(
        p for p in kb_dir.rglob("*.md")
        if p.relative_to(kb_dir).as_posix() != "decisions/template.md"
    )
    node_map: dict[str, dict[str, Any]] = {}
    edges: list[dict[str, str]] = []
    seen_edges: set[tuple[str, str]] = set()

    for p in md_files:
        nid = _norm_rel(p, kb_dir)
        text = p.read_text(encoding="utf-8")
        fm, body = kblib.split_front_matter(text)
        fm = fm or {}
        topic = str(fm.get("topic") or nid.split("/", 1)[0])
        if nid.startswith("decisions/"):
            topic = "decisions"
        status = str(fm.get("status") or "")
        is_root = nid == "README.md" or (nid.endswith("/README.md") and nid.count("/") == 1)
        node_map[nid] = {
            "id": nid,
            "title": str(fm.get("title") or kblib.h1(body) or nid),
            "topic": topic,
            "status": status,
            "isRoot": is_root,
        }

    for p in md_files:
        src = _norm_rel(p, kb_dir)
        text = p.read_text(encoding="utf-8")
        _, body = kblib.split_front_matter(text)
        searchable = kblib.strip_code(body)
        for m in LINK_RE.finditer(searchable):
            target = m.group(1)
            if re.match(r"^[a-z]+:", target) or target.startswith("#"):
                continue
            file_part = target.split("#", 1)[0]
            if not file_part:
                continue
            dest = (p.parent / file_part).resolve()
            if not dest.is_file() or dest.suffix.lower() != ".md":
                continue
            try:
                dst = _norm_rel(dest, kb_dir)
            except ValueError:
                continue
            if dst == src or dst not in node_map:
                continue
            if (src, dst) not in seen_edges:
                seen_edges.add((src, dst))
                edges.append({"source": src, "target": dst})

    return {"nodes": list(node_map.values()), "edges": edges}


def analyze_graph(graph: dict[str, Any], top_hubs: int = 5) -> dict[str, Any]:
    """Compute orphans, unreachable pages, dead ends, hubs, and superseded links."""
    nodes = graph["nodes"]
    by_id = {n["id"]: n for n in nodes}
    edges = [
        e for e in graph["edges"]
        if e["source"] in by_id and e["target"] in by_id and e["source"] != e["target"]
    ]

    inbound: dict[str, int] = {nid: 0 for nid in by_id}
    outbound: dict[str, list[str]] = {nid: [] for nid in by_id}
    for e in edges:
        inbound[e["target"]] += 1
        outbound[e["source"]].append(e["target"])

    roots = sorted(nid for nid, n in by_id.items() if n.get("isRoot"))
    if not roots and "README.md" in by_id:
        roots = ["README.md"]
    reached: set[str] = set(roots)
    q: deque[str] = deque(roots)
    while q:
        cur = q.popleft()
        for nxt in outbound[cur]:
            if nxt not in reached:
                reached.add(nxt)
                q.append(nxt)

    orphans = sorted(nid for nid, n in by_id.items() if not n.get("isRoot") and inbound[nid] == 0)
    unreachable = sorted(nid for nid in by_id if nid not in reached)
    dead_ends = sorted(nid for nid in by_id if len(outbound[nid]) == 0)
    hubs = sorted(
        (
            {"id": nid, "title": by_id[nid]["title"], "linkedFrom": inbound[nid]}
            for nid in by_id
            if inbound[nid] > 0
        ),
        key=lambda item: (-item["linkedFrom"], item["id"]),
    )[:top_hubs]

    superseded_links = sorted(
        (
            {"source": e["source"], "target": e["target"], "targetStatus": by_id[e["target"]]["status"]}
            for e in edges
            if SUPERSEDED_STATUS_RE.match(str(by_id[e["target"]].get("status") or ""))
            and by_id[e["source"]].get("topic") != "decisions"
        ),
        key=lambda item: (item["source"], item["target"]),
    )

    return {
        "nodeCount": len(nodes),
        "edgeCount": len(edges),
        "orphans": orphans,
        "unreachable": unreachable,
        "deadEnds": dead_ends,
        "hubs": hubs,
        "supersededLinks": superseded_links,
    }


def _route_files(route: dict[str, Any]) -> list[str]:
    files: list[str] = []
    for key in ("position_files", "taxonomy_files", "recipes", "gateway_checks"):
        for item in route.get(key) or []:
            if isinstance(item, str) and item not in files:
                files.append(item)
    return files


def match_route(query: str, routing: dict[str, Any]) -> dict[str, Any] | None:
    """Deterministically score routes against query keywords and intent tokens."""
    q_lower = query.lower()
    q_tokens = set(TOKEN_RE.findall(q_lower))
    best_route: dict[str, Any] | None = None
    best_score = 0

    for route in routing.get("routes") or []:
        score = 0
        for kw in route.get("keywords") or []:
            kw_l = str(kw).lower().strip()
            if not kw_l:
                continue
            if " " in kw_l or "-" in kw_l:
                if kw_l in q_lower:
                    score += 3
            elif kw_l in q_tokens:
                score += 2
        intent_tokens = set(TOKEN_RE.findall(str(route.get("intent") or "").lower()))
        score += len(q_tokens & intent_tokens)
        if score > best_score:
            best_score = score
            best_route = route
    return best_route


def check_routing_and_evals(repo_root: Path = kblib.ROOT) -> dict[str, Any]:
    """Validate docs/brain/routing.yaml, recipes/*.md, and evals/routing-golden.json."""
    routing_path = repo_root / "docs" / "brain" / "routing.yaml"
    eval_path = repo_root / "docs" / "brain" / "evals" / "routing-golden.json"
    errors: list[str] = []
    eval_results: list[dict[str, Any]] = []

    if not routing_path.is_file():
        return {"present": False, "errors": [], "evalResults": [], "routeCount": 0}

    routing = yaml.safe_load(routing_path.read_text(encoding="utf-8")) or {}
    if routing.get("schema") != "avd-brain-routing/v1":
        errors.append(f"{routing_path.name}: schema must be 'avd-brain-routing/v1'")

    seen_ids: set[str] = set()
    routes = routing.get("routes") or []
    for route in routes:
        rid = str(route.get("id") or "").strip()
        if not rid:
            errors.append("routing.yaml: route missing 'id'")
            continue
        if rid in seen_ids:
            errors.append(f"routing.yaml: duplicate route id '{rid}'")
        seen_ids.add(rid)
        for rel_file in _route_files(route):
            if not (repo_root / rel_file).is_file():
                errors.append(f"routing.yaml ({rid}): missing referenced file '{rel_file}'")

    recipes_dir = repo_root / "docs" / "brain" / "recipes"
    if recipes_dir.is_dir():
        for rp in sorted(recipes_dir.glob("*.md")):
            if rp.name == "README.md":
                continue
            fm, _ = kblib.split_front_matter(rp.read_text(encoding="utf-8"))
            if not fm:
                errors.append(f"{rp.relative_to(repo_root).as_posix()}: missing YAML front matter")
                continue
            for req in ("id", "intent", "position_files", "gateway_checks", "exit_criteria"):
                if not fm.get(req):
                    errors.append(f"{rp.relative_to(repo_root).as_posix()}: missing '{req}'")
            for ref in [*(fm.get("position_files") or []), *(fm.get("gateway_checks") or [])]:
                if isinstance(ref, str) and not (repo_root / ref).is_file():
                    errors.append(f"{rp.relative_to(repo_root).as_posix()}: missing file '{ref}'")

    if eval_path.is_file():
        eval_doc = json.loads(eval_path.read_text(encoding="utf-8"))
        for case in eval_doc.get("cases") or []:
            query = str(case.get("query") or "")
            expected = str(case.get("expected_route_id") or "")
            must_have = list(case.get("must_include_files") or [])
            matched = match_route(query, routing)
            matched_id = str(matched.get("id")) if matched else None
            matched_files = _route_files(matched) if matched else []
            missing_files = [f for f in must_have if f not in matched_files]
            passed = matched_id == expected and not missing_files
            eval_results.append({
                "query": query,
                "expected": expected,
                "matched": matched_id,
                "missingFiles": missing_files,
                "passed": passed,
            })
            if not passed:
                errors.append(
                    f"routing eval failed for '{query}': expected '{expected}', got '{matched_id}', "
                    f"missing={missing_files}"
                )

    return {
        "present": True,
        "routeCount": len(routes),
        "errors": errors,
        "evalResults": eval_results,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Analyze KB link-graph health and routing evals.")
    parser.add_argument("--kb-dir", type=Path, default=kblib.KB_DIR, help="Path to docs/knowledge.")
    parser.add_argument("--repo-root", type=Path, default=kblib.ROOT, help="Repository root for routing checks.")
    parser.add_argument("--json", dest="json_out", type=Path, help="Write JSON report to this file.")
    parser.add_argument("--strict-superseded", action="store_true", help="Exit 1 if non-decision pages link to superseded decisions.")
    parser.add_argument("--check-routing", action="store_true", help="Validate docs/brain/routing.yaml, recipes, and golden evals.")
    args = parser.parse_args(argv)

    graph = build_kb_graph(args.kb_dir)
    health = analyze_graph(graph)
    routing_report = check_routing_and_evals(args.repo_root) if args.check_routing else None

    payload: dict[str, Any] = {"graphHealth": health}
    if routing_report is not None:
        payload["routing"] = routing_report

    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    print(
        f"KB graph: {health['nodeCount']} nodes, {health['edgeCount']} edges | "
        f"orphans={len(health['orphans'])}, unreachable={len(health['unreachable'])}, "
        f"deadEnds={len(health['deadEnds'])}, supersededLinks={len(health['supersededLinks'])}"
    )
    if health["hubs"]:
        hub_text = ", ".join(f"{h['id']} ({h['linkedFrom']})" for h in health["hubs"])
        print(f"Top hubs: {hub_text}")
    if health["supersededLinks"]:
        for link in health["supersededLinks"]:
            print(f"WARN superseded link: {link['source']} -> {link['target']} ({link['targetStatus']})")

    rc = 0
    if args.strict_superseded and health["supersededLinks"]:
        rc = 1
    if routing_report is not None:
        passed = sum(1 for r in routing_report["evalResults"] if r["passed"])
        total = len(routing_report["evalResults"])
        print(f"Routing: {routing_report['routeCount']} routes, evals {passed}/{total} passed")
        for err in routing_report["errors"]:
            print(f"ERROR {err}", file=sys.stderr)
        if routing_report["errors"]:
            rc = 1
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
