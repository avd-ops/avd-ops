#!/usr/bin/env python3
"""Offline pure-stdlib verifier for M02 (002-deterministic-design-interrogation-csp).

Independently checks every formal identity, lattice law, counterexample witness,
diagnosis invariant, cost-floor subadditivity bound, and governance boundary
stated in paper.md using Python standard library modules only (runs under -I).
"""

from __future__ import annotations

import datetime as dt
import itertools
import json
import math
import re
import sys
from collections.abc import Callable
from fractions import Fraction
from typing import Any

# ---------------------------------------------------------------------------
# 1. Strong Kleene (K3) vs. Bochvar (B3) three-valued logic
# ---------------------------------------------------------------------------

K3_VALUES = ("F", "U", "T")
EPISTEMIC_STATES = frozenset({"unknown", "undecided"})
_ISO_DATE_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}\Z")


def k3_not(a: str) -> str:
    return {"T": "F", "F": "T", "U": "U"}[a]


def k3_and(a: str, b: str) -> str:
    if a == "F" or b == "F":
        return "F"
    if a == "T" and b == "T":
        return "T"
    return "U"


def k3_or(a: str, b: str) -> str:
    if a == "T" or b == "T":
        return "T"
    if a == "F" and b == "F":
        return "F"
    return "U"


def k3_implies(a: str, b: str) -> str:
    return k3_or(k3_not(a), b)


def b3_and(a: str, b: str) -> str:
    if a == "U" or b == "U":
        return "U"
    return "T" if (a == "T" and b == "T") else "F"


def info_leq(a: str, b: str) -> bool:
    """Kleene information order: U <= F, U <= T, and reflexive."""
    return a == "U" or a == b


def eval_expr(expr: Any, env: dict[str, Any]) -> str:
    op = expr["op"]
    if op == "true":
        return "T"
    if op == "false":
        return "F"
    if op == "not":
        return k3_not(eval_expr(expr["arg"], env))
    if op == "and":
        acc = "T"
        for sub in expr["args"]:
            acc = k3_and(acc, eval_expr(sub, env))
        return acc
    if op == "or":
        acc = "F"
        for sub in expr["args"]:
            acc = k3_or(acc, eval_expr(sub, env))
        return acc
    if op == "implies":
        return k3_implies(eval_expr(expr["if"], env), eval_expr(expr["then"], env))
    var = expr["var"]
    val = env.get(var)
    if val is None or val in EPISTEMIC_STATES:
        return "U"
    if op == "eq":
        return "T" if val == expr["val"] else "F"
    if op == "ne":
        return "T" if val != expr["val"] else "F"
    if op == "in":
        return "T" if val in expr["vals"] else "F"
    raise ValueError(f"Unsupported op: {op}")


def verify_k3() -> str:
    for a in K3_VALUES:
        for a2 in K3_VALUES:
            if not info_leq(a, a2):
                continue
            assert info_leq(k3_not(a), k3_not(a2))
            for b in K3_VALUES:
                for b2 in K3_VALUES:
                    if not info_leq(b, b2):
                        continue
                    assert info_leq(k3_and(a, b), k3_and(a2, b2))
                    assert info_leq(k3_or(a, b), k3_or(a2, b2))
                    assert info_leq(k3_implies(a, b), k3_implies(a2, b2))

    for a in ("F", "T"):
        assert k3_not(a) in ("F", "T")
    for a, b in itertools.product(K3_VALUES, K3_VALUES):
        if k3_and(a, b) != "U":
            for a2, b2 in itertools.product(K3_VALUES, K3_VALUES):
                if info_leq(a, a2) and info_leq(b, b2):
                    assert k3_and(a2, b2) == k3_and(a, b)
        if k3_or(a, b) != "U":
            for a2, b2 in itertools.product(K3_VALUES, K3_VALUES):
                if info_leq(a, a2) and info_leq(b, b2):
                    assert k3_or(a2, b2) == k3_or(a, b)

    for a, b, c in itertools.product(K3_VALUES, repeat=3):
        assert k3_not(k3_not(a)) == a
        assert k3_not(k3_and(a, b)) == k3_or(k3_not(a), k3_not(b))
        assert k3_not(k3_or(a, b)) == k3_and(k3_not(a), k3_not(b))
        assert k3_and(a, k3_or(a, b)) == a
        assert k3_or(a, k3_and(a, b)) == a
        assert k3_and(a, k3_or(b, c)) == k3_or(k3_and(a, b), k3_and(a, c))
        assert k3_or(a, k3_and(b, c)) == k3_and(k3_or(a, b), k3_or(a, c))
    for a, b in itertools.product(("F", "T"), repeat=2):
        assert k3_and(a, b) == ("T" if (a == "T" and b == "T") else "F")
        assert k3_or(a, b) == ("T" if (a == "T" or b == "T") else "F")
        assert k3_implies(a, b) == ("F" if (a == "T" and b == "F") else "T")

    assert k3_or("U", k3_not("U")) == "U"
    assert k3_and("U", k3_not("U")) == "U"
    assert k3_implies("U", "U") == "U"

    assert k3_and("F", "U") == "F"
    assert b3_and("F", "U") == "U"
    assert k3_or("T", "U") == "T"
    assert k3_implies("F", "U") == "T"
    assert k3_implies("U", "T") == "T"

    guard = {"op": "and", "args": [{"op": "eq", "var": "a", "val": "yes"}, {"op": "eq", "var": "b", "val": "yes"}]}
    assert eval_expr(guard, {"a": "no", "b": "unknown"}) == "F"
    for b_val in ("yes", "no"):
        assert eval_expr(guard, {"a": "no", "b": b_val}) == "F"
    assert eval_expr(guard, {"a": "yes", "b": "unknown"}) == "U"
    assert eval_expr(guard, {"a": "yes", "b": "yes"}) == "T"
    assert eval_expr(guard, {"a": "yes", "b": "no"}) == "F"

    return "K3 monotonicity, determinacy, De Morgan/distributivity, and B3 separation OK"


# ---------------------------------------------------------------------------
# 2. Acyclic guard graph stratification (3-color DFS)
# ---------------------------------------------------------------------------


def verify_acyclic_guards(questions: list[dict[str, Any]]) -> None:
    def vars_in(expr: Any) -> set[str]:
        out: set[str] = set()
        if isinstance(expr, dict):
            if "var" in expr and isinstance(expr["var"], str):
                out.add(expr["var"])
            for v in expr.values():
                out.update(vars_in(v))
        elif isinstance(expr, list):
            for item in expr:
                out.update(vars_in(item))
        return out

    # Standard topological orientation: edge u -> v when v's guard references u.
    adj: dict[str, set[str]] = {}
    for q in questions:
        g_vars = vars_in(q.get("guard", {"op": "true"}))
        for b in q["binds"]:
            adj.setdefault(b, set())
            for u in g_vars:
                adj.setdefault(u, set()).add(b)

    color: dict[str, int] = {}

    def dfs(node: str) -> None:
        color[node] = 1
        for nxt in sorted(adj.get(node, ())):
            st = color.get(nxt, 0)
            if st == 1:
                raise ValueError(f"Cycle detected involving {node} -> {nxt}")
            if st == 0:
                dfs(nxt)
        color[node] = 2

    for node in sorted(adj):
        if color.get(node, 0) == 0:
            dfs(node)


def verify_guards() -> str:
    dag = [
        {"binds": ["a"], "guard": {"op": "true"}},
        {"binds": ["b"], "guard": {"op": "eq", "var": "a", "val": "x"}},
        {"binds": ["c"], "guard": {"op": "and", "args": [{"op": "eq", "var": "a", "val": "x"}, {"op": "eq", "var": "b", "val": "y"}]}},
    ]
    verify_acyclic_guards(dag)

    cyclic = [
        {"binds": ["a"], "guard": {"op": "eq", "var": "b", "val": "y"}},
        {"binds": ["b"], "guard": {"op": "eq", "var": "a", "val": "x"}},
    ]
    try:
        verify_acyclic_guards(cyclic)
    except ValueError:
        pass
    else:
        raise AssertionError("Expected cycle detection error on cyclic guard graph")

    self_loop = [{"binds": ["a"], "guard": {"op": "eq", "var": "a", "val": "x"}}]
    try:
        verify_acyclic_guards(self_loop)
    except ValueError:
        pass
    else:
        raise AssertionError("Expected cycle detection error on self-loop guard")

    return "Acyclic guard 3-color DFS (DAG pass, 2-cycle and self-loop reject) OK"


# ---------------------------------------------------------------------------
# 3. GAC fixed-point confluence & completeness/incomparability witnesses
# ---------------------------------------------------------------------------


def collect_vars(expr: Any) -> list[str]:
    found: set[str] = set()

    def walk(node: Any) -> None:
        if isinstance(node, dict):
            if "var" in node and isinstance(node["var"], str):
                found.add(node["var"])
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    walk(expr)
    return sorted(found)


def gac_prune(
    domains: dict[str, list[Any]],
    forbidden_rules: list[tuple[str, dict[str, Any]]],
    known: dict[str, Any],
    *,
    max_arity: int | None = 4,
    max_cartesian: int | None = 256,
) -> tuple[bool, dict[str, list[Any]], int]:
    cur: dict[str, list[Any]] = {}
    for var, vals in domains.items():
        if var in known and known[var] not in EPISTEMIC_STATES:
            cur[var] = [known[var]] if known[var] in vals else []
        else:
            cur[var] = list(vals)
    if any(not vs for vs in cur.values()):
        return False, cur, 0

    removals = 0
    changed = True
    while changed:
        changed = False
        for _, when in forbidden_rules:
            rv = collect_vars(when)
            if not rv:
                if eval_expr(when, {}) == "T":
                    return False, cur, removals
                continue
            if max_arity is not None and len(rv) > max_arity:
                continue
            prod_size = math.prod(len(cur[v]) for v in rv)
            if max_cartesian is not None and prod_size > max_cartesian:
                continue
            for v in rv:
                others = [u for u in rv if u != v]
                kept: list[Any] = []
                for cand in cur[v]:
                    supported = False
                    if not others:
                        supported = eval_expr(when, {v: cand}) != "T"
                    else:
                        for combo in itertools.product(*(cur[u] for u in others)):
                            env = dict(zip(others, combo))
                            env[v] = cand
                            if eval_expr(when, env) != "T":
                                supported = True
                                break
                    if supported:
                        kept.append(cand)
                if len(kept) < len(cur[v]):
                    removals += len(cur[v]) - len(kept)
                    cur[v] = kept
                    changed = True
                    if not kept:
                        return False, cur, removals
    return True, cur, removals


def exact_sat(
    domains: dict[str, list[Any]],
    forbidden_rules: list[tuple[str, dict[str, Any]]],
    known: dict[str, Any],
    *,
    node_budget: int = 10000,
) -> tuple[str, dict[str, Any] | None]:
    ok, cur, _ = gac_prune(domains, forbidden_rules, known)
    if not ok:
        return "UNSAT", None
    assignment = {v: cur[v][0] for v in cur if len(cur[v]) == 1}
    for _, when in forbidden_rules:
        if eval_expr(when, assignment) == "T":
            return "UNSAT", None
    nodes = 0

    def bt(env: dict[str, Any]) -> tuple[str, dict[str, Any] | None]:
        nonlocal nodes
        nodes += 1
        if nodes > node_budget:
            return "UNKNOWN", None
        remaining = [v for v in cur if v not in env]
        if not remaining:
            for _, when in forbidden_rules:
                if eval_expr(when, env) == "T":
                    return "UNSAT", None
            return "SAT", dict(env)
        var = min(remaining, key=lambda v: (len(cur[v]), v))
        for val in cur[var]:
            env[var] = val
            conflict = False
            for _, when in forbidden_rules:
                if eval_expr(when, env) == "T":
                    conflict = True
                    break
            if not conflict:
                st, witness = bt(env)
                if st in ("SAT", "UNKNOWN"):
                    return st, witness
            del env[var]
        return "UNSAT", None

    return bt(assignment)


def verify_gac_and_hierarchy() -> str:
    # 1. Confluence across all 4! = 24 rule orderings + removal bound.
    doms = {"x": [0, 1, 2], "y": [0, 1, 2], "z": [0, 1, 2]}
    rules = [
        ("r1", {"op": "and", "args": [{"op": "eq", "var": "x", "val": 0}, {"op": "in", "var": "y", "vals": [0, 1, 2]}]}),
        ("r2", {"op": "and", "args": [{"op": "eq", "var": "x", "val": 1}, {"op": "eq", "var": "y", "val": 1}]}),
        ("r3", {"op": "and", "args": [{"op": "eq", "var": "x", "val": 1}, {"op": "eq", "var": "y", "val": 2}]}),
        ("r4", {"op": "and", "args": [{"op": "eq", "var": "y", "val": 0}, {"op": "in", "var": "z", "vals": [0, 1]}]}),
    ]
    base_ok, base_pruned, base_rem = gac_prune(doms, rules, {})
    assert base_ok and base_rem <= sum(len(v) for v in doms.values())
    for perm in itertools.permutations(rules):
        ok, pruned, rem = gac_prune(doms, list(perm), {})
        assert ok == base_ok and pruned == base_pruned
        assert rem <= sum(len(v) for v in doms.values())

    # 2. Witness A: unknown-mediated conflict (local K3 = U, GAC = UNSAT, Sat = UNSAT).
    wa_doms = {
        "externalB2B": [True, False],
        "joinType": ["entra-joined", "hybrid-entra-joined"],
        "profileAuth": ["entra-kerberos", "ad-ds-smb"],
    }
    wa_rules = [
        ("b2b-blocks-hybrid", {"op": "and", "args": [{"op": "eq", "var": "externalB2B", "val": True}, {"op": "eq", "var": "joinType", "val": "hybrid-entra-joined"}]}),
        ("smb-needs-hybrid", {"op": "and", "args": [{"op": "eq", "var": "profileAuth", "val": "ad-ds-smb"}, {"op": "ne", "var": "joinType", "val": "hybrid-entra-joined"}]}),
    ]
    wa_known = {"externalB2B": True, "joinType": "unknown", "profileAuth": "ad-ds-smb"}
    assert [eval_expr(w, wa_known) for _, w in wa_rules] == ["U", "U"]
    wa_gac_ok, _, _ = gac_prune(wa_doms, wa_rules, wa_known)
    assert not wa_gac_ok
    assert exact_sat(wa_doms, wa_rules, wa_known) == ("UNSAT", None)

    # 3. Witness B: C3 odd inequality cycle over {0, 1} (uncapped GAC unchanged, Sat = UNSAT).
    wb_doms = {"x1": [0, 1], "x2": [0, 1], "x3": [0, 1]}
    wb_rules = [
        ("e12", {"op": "or", "args": [
            {"op": "and", "args": [{"op": "eq", "var": "x1", "val": 0}, {"op": "eq", "var": "x2", "val": 0}]},
            {"op": "and", "args": [{"op": "eq", "var": "x1", "val": 1}, {"op": "eq", "var": "x2", "val": 1}]},
        ]}),
        ("e23", {"op": "or", "args": [
            {"op": "and", "args": [{"op": "eq", "var": "x2", "val": 0}, {"op": "eq", "var": "x3", "val": 0}]},
            {"op": "and", "args": [{"op": "eq", "var": "x2", "val": 1}, {"op": "eq", "var": "x3", "val": 1}]},
        ]}),
        ("e31", {"op": "or", "args": [
            {"op": "and", "args": [{"op": "eq", "var": "x3", "val": 0}, {"op": "eq", "var": "x1", "val": 0}]},
            {"op": "and", "args": [{"op": "eq", "var": "x3", "val": 1}, {"op": "eq", "var": "x1", "val": 1}]},
        ]}),
    ]
    wb_gac_ok, wb_pruned, wb_rem = gac_prune(wb_doms, wb_rules, {}, max_arity=None, max_cartesian=None)
    assert wb_gac_ok and wb_pruned == wb_doms and wb_rem == 0
    assert exact_sat(wb_doms, wb_rules, {}) == ("UNSAT", None)
    sat_count = sum(
        1
        for vals in itertools.product((0, 1), repeat=3)
        if all(eval_expr(w, dict(zip(("x1", "x2", "x3"), vals))) == "F" for _, w in wb_rules)
    )
    assert sat_count == 0

    # 4. Witness C: arity-5 singleton nogood (local K3 = T, capped GAC skips, uncapped GAC & Sat reject).
    # Together with Witness A, proves local K3 and arity-capped GAC are incomparable.
    wc_doms = {f"v{i}": [1] for i in range(5)}
    wc_rules = [("a5", {"op": "and", "args": [{"op": "eq", "var": f"v{i}", "val": 1} for i in range(5)]})]
    wc_known = {f"v{i}": 1 for i in range(5)}
    assert eval_expr(wc_rules[0][1], wc_known) == "T"
    wc_capped_ok, _, _ = gac_prune(wc_doms, wc_rules, wc_known, max_arity=4)
    assert wc_capped_ok  # Skipped because arity 5 > 4
    wc_uncapped_ok, _, _ = gac_prune(wc_doms, wc_rules, wc_known, max_arity=None, max_cartesian=None)
    assert not wc_uncapped_ok
    assert exact_sat(wc_doms, wc_rules, wc_known) == ("UNSAT", None)

    # 5. Cartesian-product cap (prod > 256): arity-3 rule skipped when prod=1000 > 256.
    wp_doms = {"a": list(range(10)), "b": list(range(10)), "c": list(range(10))}
    wp_rules = [("r-big", {"op": "and", "args": [{"op": "eq", "var": "a", "val": 0}, {"op": "eq", "var": "b", "val": 0}, {"op": "eq", "var": "c", "val": 0}]})]
    wp_capped_ok, wp_pruned, wp_rem = gac_prune(wp_doms, wp_rules, {}, max_arity=4, max_cartesian=256)
    assert wp_capped_ok and wp_rem == 0 and wp_pruned == wp_doms

    return "GAC confluence (24 perms), K3 < uncapped GAC < Sat, & K3 || capped-GAC incomparability OK"


# ---------------------------------------------------------------------------
# 4. QuickXPlain (MUS), FastDiag (MCS), hitting-set duality, & repairs
# ---------------------------------------------------------------------------


def _consistent_items(
    domains: dict[str, list[Any]],
    rules: list[tuple[str, dict[str, Any]]],
    b_bg: list[tuple[str, Any]],
    items: list[tuple[str, Any]],
    counter: list[int],
) -> bool:
    counter[0] += 1
    env: dict[str, Any] = {}
    for var, val in b_bg + items:
        if val in EPISTEMIC_STATES:
            continue
        if var in env and env[var] != val:
            return False
        env[var] = val
    st, _ = exact_sat(domains, rules, env)
    assert st in ("SAT", "UNSAT")
    return st == "SAT"


def quick_xplain(
    domains: dict[str, list[Any]],
    rules: list[tuple[str, dict[str, Any]]],
    b_bg: list[tuple[str, Any]],
    c_ordered: list[tuple[str, Any]],
) -> tuple[list[tuple[str, Any]], int]:
    counter = [0]
    if not _consistent_items(domains, rules, b_bg, [], counter):
        raise ValueError("Background B_bg alone is inconsistent")
    if not c_ordered or _consistent_items(domains, rules, b_bg, c_ordered, counter):
        return [], counter[0]

    def qx(b: list[tuple[str, Any]], c: list[tuple[str, Any]], bg_changed: bool) -> list[tuple[str, Any]]:
        if bg_changed and not _consistent_items(domains, rules, b_bg, b, counter):
            return []
        if len(c) == 1:
            return list(c)
        mid = len(c) // 2
        c1, c2 = c[:mid], c[mid:]
        d2 = qx(b + c1, c2, True)
        d1 = qx(b + d2, c1, bool(d2))
        return d1 + d2

    return qx([], c_ordered, False), counter[0]


def fast_diag(
    domains: dict[str, list[Any]],
    rules: list[tuple[str, dict[str, Any]]],
    b_bg: list[tuple[str, Any]],
    c_ordered: list[tuple[str, Any]],
) -> list[tuple[str, Any]]:
    counter = [0]
    if not _consistent_items(domains, rules, b_bg, [], counter):
        raise ValueError("Background B_bg alone is inconsistent")
    if not c_ordered or _consistent_items(domains, rules, b_bg, c_ordered, counter):
        return []

    def _without(full: list[tuple[str, Any]], remove: list[tuple[str, Any]]) -> list[tuple[str, Any]]:
        remove_indices: set[int] = set()
        remaining_remove = list(remove)
        for idx, item in enumerate(full):
            if item in remaining_remove:
                remove_indices.add(idx)
                remaining_remove.remove(item)
        return [item for idx, item in enumerate(full) if idx not in remove_indices]

    def fd(c_sub: list[tuple[str, Any]], ac_items: list[tuple[str, Any]], diag_removed: bool) -> list[tuple[str, Any]]:
        if diag_removed and _consistent_items(domains, rules, b_bg, ac_items, counter):
            return []
        if len(c_sub) == 1:
            return list(c_sub)
        mid = len(c_sub) // 2
        c1, c2 = c_sub[:mid], c_sub[mid:]
        d1 = fd(c2, _without(ac_items, c1), bool(c1))
        d2 = fd(c1, _without(ac_items, d1), bool(d1))
        return d1 + d2

    return fd(list(c_ordered), list(c_ordered), False)


def verify_diagnosis_and_repairs() -> str:
    doms = {v: [0, 1] for v in ("a", "b", "c", "d", "e", "f", "g", "h")}
    rules = [
        ("forbid-ac", {"op": "and", "args": [{"op": "eq", "var": "a", "val": 1}, {"op": "eq", "var": "c", "val": 1}]}),
        ("forbid-ce", {"op": "and", "args": [{"op": "eq", "var": "c", "val": 1}, {"op": "eq", "var": "e", "val": 1}]}),
    ]
    b_bg: list[tuple[str, Any]] = []
    c_prior = [("a", 1), ("b", 0)]
    c_confirmed = [("c", 1), ("d", 0), ("e", 1), ("f", 0), ("g", 0), ("h", 0)]
    c_ordered = c_prior + c_confirmed

    # Guard checks: inconsistent B_bg raises even when C is empty.
    bad_bg_rule = [("bad", {"op": "eq", "var": "a", "val": 1})]
    for fn in (quick_xplain, fast_diag):
        try:
            fn(doms, bad_bg_rule, [("a", 1)], [])
        except ValueError:
            pass
        else:
            raise AssertionError(f"{fn.__name__} must reject inconsistent B_bg when C is empty")

    mus, calls = quick_xplain(doms, rules, b_bg, c_ordered)
    k = len(mus)
    m = len(c_ordered)
    assert k >= 1
    assert not _consistent_items(doms, rules, b_bg, mus, [0])
    for i in range(k):
        assert _consistent_items(doms, rules, b_bg, mus[:i] + mus[i + 1 :], [0])
    # Includes both initial B_bg check and top-level B_bg U C check (+2).
    bound = 2 * k * math.ceil(math.log2(m / k)) + 2 * k + 2
    assert calls <= bound, f"QX calls {calls} exceeded bound {bound} for m={m}, k={k}"

    mcs = fast_diag(doms, rules, b_bg, c_ordered)
    remaining = c_ordered[:]
    for item in mcs:
        remaining.remove(item)
    assert _consistent_items(doms, rules, b_bg, remaining, [0])
    for item in mcs:
        assert not _consistent_items(doms, rules, b_bg, remaining + [item], [0])
    assert set(mcs) & set(mus)
    assert set(mcs) & {("a", 1), ("c", 1)}
    assert set(mcs) & {("c", 1), ("e", 1)}

    rules_p = [("forbid-ac", {"op": "and", "args": [{"op": "eq", "var": "a", "val": 1}, {"op": "eq", "var": "c", "val": 1}]})]
    mcs_p = fast_diag(doms, rules_p, b_bg, c_ordered)
    assert mcs_p == [("a", 1)] and set(mcs_p).issubset(set(c_prior))

    max_ratio = 0.0
    for r_vars in (("a", "b"), ("a", "c", "d"), ("c", "e", "g", "h")):
        r_test = [("r", {"op": "and", "args": [{"op": "eq", "var": v, "val": 1} for v in r_vars]})]
        c_test = [(v, 1) for v in ("a", "b", "c", "d", "e", "f", "g", "h")]
        mu, n_calls = quick_xplain(doms, r_test, [], c_test)
        kk = len(mu)
        mm = len(c_test)
        lim = 2 * kk * math.ceil(math.log2(mm / kk)) + 2 * kk + 2
        assert n_calls <= lim, f"QX exceeded bound: {n_calls} > {lim} (m={mm}, k={kk})"
        assert not _consistent_items(doms, r_test, [], mu, [0])
        for i in range(kk):
            assert _consistent_items(doms, r_test, [], mu[:i] + mu[i + 1 :], [0])
        max_ratio = max(max_ratio, n_calls / lim)

    # Retraction vs. replacement: independent single-var repair counterexample + no-unknown invariant.
    rep_doms = {"x": [0, 1, 2], "y": [0, 1, 2]}
    forbidden_pairs = [
        (f"f{xv}{yv}", {"op": "and", "args": [{"op": "eq", "var": "x", "val": xv}, {"op": "eq", "var": "y", "val": yv}]})
        for xv, yv in itertools.product((0, 1, 2), repeat=2)
        if (xv, yv) not in ((1, 2), (2, 1))
    ]
    single_x = [v for v in rep_doms["x"] if v not in EPISTEMIC_STATES and v != 0 and exact_sat(rep_doms, forbidden_pairs, {"x": v})[0] == "SAT"]
    single_y = [v for v in rep_doms["y"] if v not in EPISTEMIC_STATES and v != 0 and exact_sat(rep_doms, forbidden_pairs, {"y": v})[0] == "SAT"]
    assert single_x == [1, 2] and single_y == [1, 2]
    assert exact_sat(rep_doms, forbidden_pairs, {"x": 1, "y": 1}) == ("UNSAT", None)
    assert exact_sat(rep_doms, forbidden_pairs, {"x": 2, "y": 2}) == ("UNSAT", None)
    joint_valid = [
        (xv, yv)
        for xv in single_x
        for yv in single_y
        if exact_sat(rep_doms, forbidden_pairs, {"x": xv, "y": yv})[0] == "SAT"
    ]
    assert joint_valid == [(1, 2), (2, 1)]
    assert not (set(single_x) & EPISTEMIC_STATES) and not (set(single_y) & EPISTEMIC_STATES)

    return f"QuickXPlain/FastDiag MUS/MCS/priority/duality (max call ratio {max_ratio:.2f}) & joint-repair witness OK"


# ---------------------------------------------------------------------------
# 5. Bounded termination & bifurcation depth/leaf bounds
# ---------------------------------------------------------------------------


def verify_termination_bounds() -> str:
    leaf_cap = 8
    for total_u in (1, 2, 5, 10, 32):
        for n_breaks in (0, 1, 2, 4, 8):
            max_depth_bound = min(n_breaks, total_u - 1)
            max_leaves_bound = min(total_u, 2**n_breaks, leaf_cap)
            assert 0 <= max_depth_bound <= n_breaks
            assert 1 <= max_leaves_bound <= total_u

            cohorts = [total_u]
            depth = 0
            for _ in range(n_breaks):
                next_cohorts: list[int] = []
                did_split = False
                for idx, c in enumerate(cohorts):
                    remaining_after = len(cohorts) - idx - 1
                    if c >= 2 and len(next_cohorts) + 2 + remaining_after <= leaf_cap:
                        next_cohorts.extend([c // 2, c - c // 2])
                        did_split = True
                    else:
                        next_cohorts.append(c)
                if not did_split:
                    break
                cohorts = next_cohorts
                depth += 1
            assert sum(cohorts) == total_u
            assert depth <= max_depth_bound
            assert len(cohorts) <= max_leaves_bound

    domain_sizes = [2, 3, 4, 2, 3]
    total_pairs = sum(domain_sizes)
    retired: set[tuple[int, int]] = set()
    steps = 0
    for vi, sz in enumerate(domain_sizes):
        for val in range(sz):
            before = len(retired)
            retired.add((vi, val))
            assert len(retired) == before + 1
            steps += 1
    assert steps == total_pairs

    return "Bifurcation depth/leaf bounds (enumerate-indexed) & monotonic retirement measure OK"


# ---------------------------------------------------------------------------
# 6. Joint cross-cohort overflow & exact fixed-floor cost subadditivity
# ---------------------------------------------------------------------------


def hosts_needed(u: int, headroom: Fraction, density: Fraction, h_min: int) -> int:
    ratio = Fraction(u) * (1 + headroom) / density
    ceil_val = (ratio.numerator + ratio.denominator - 1) // ratio.denominator
    return max(h_min, ceil_val)


def storage_needed(u: int, p_eff: Fraction, s_min: Fraction) -> Fraction:
    return max(s_min, Fraction(u) * p_eff)


def verify_joint_and_cost_subadditivity() -> str:
    cap = 400
    cohort_hosts = [250, 250]
    assert all(h <= cap for h in cohort_hosts)
    assert sum(cohort_hosts) == 500 > cap
    for k in (2, 3, 5):
        assert k * cap > cap

    # H6.4 parameters (exact rationals; centralus-2026-12-22 snapshot, ahbHourly).
    headroom = Fraction(1, 10)
    density = Fraction(32)
    h_min = 2  # integer >= 1
    p_raw = Fraction(30)
    pack_ceiling = Fraction(4, 5)
    p_eff = p_raw / pack_ceiling  # 37.5 GiB = 75/2 GiB
    assert p_eff == Fraction(75, 2)
    s_min = Fraction(100)
    host_rate_hr = Fraction(466, 1000)  # $0.466/hr ahbHourly (D8ads_v5)
    hours_mo = Fraction(220)
    c_host_mo = host_rate_hr * hours_mo  # $102.52 exact
    assert c_host_mo == Fraction(2563, 25)
    c_gib_mo = Fraction(181, 1000)  # $0.181/GiB-mo (Premium Files v1)

    thresh_ratio = s_min / p_eff
    u_zero_stor = (thresh_ratio.numerator + thresh_ratio.denominator - 1) // thresh_ratio.denominator
    assert u_zero_stor == 3

    for total_n in (2, 5, 10, 20, 50, 100, 200, 500):
        h_all = hosts_needed(total_n, headroom, density, h_min)
        s_all = storage_needed(total_n, p_eff, s_min)
        for a in range(1, total_n):
            b = total_n - a
            dh = hosts_needed(a, headroom, density, h_min) + hosts_needed(b, headroom, density, h_min) - h_all
            ds = storage_needed(a, p_eff, s_min) + storage_needed(b, p_eff, s_min) - s_all
            assert 0 <= dh <= h_min
            assert Fraction(0) <= ds <= s_min
            if min(a, b) >= u_zero_stor:
                assert ds == Fraction(0)
            if Fraction(min(a, b)) * (1 + headroom) / density > Fraction(h_min - 1):
                assert dh in (0, 1)

    h_200 = hosts_needed(200, headroom, density, h_min)
    s_200 = storage_needed(200, p_eff, s_min)
    assert h_200 == 7 and s_200 == Fraction(7500)
    expected_4b = {
        2: (9, Fraction(5126, 25), Fraction(181, 40)),
        5: (9, Fraction(5126, 25), Fraction(0)),
        10: (9, Fraction(5126, 25), Fraction(0)),
        15: (9, Fraction(5126, 25), Fraction(0)),
        25: (9, Fraction(5126, 25), Fraction(0)),
        40: (8, Fraction(2563, 25), Fraction(0)),
        64: (8, Fraction(2563, 25), Fraction(0)),
    }
    for u_sub, (exp_hosts, exp_dcomp, exp_dstor) in expected_4b.items():
        h_split = hosts_needed(u_sub, headroom, density, h_min) + hosts_needed(200 - u_sub, headroom, density, h_min)
        s_split = storage_needed(u_sub, p_eff, s_min) + storage_needed(200 - u_sub, p_eff, s_min)
        assert h_split == exp_hosts
        assert (h_split - h_200) * c_host_mo == exp_dcomp
        assert (s_split - s_200) * c_gib_mo == exp_dstor

    # Binary64 25 * 0.181 == 4.5249999999999995 -> rounds to $4.52 (exact rational 181/40 == $4.525).
    assert round(25 * 0.181, 2) == 4.52
    assert Fraction(181, 40) == Fraction("4.525")

    return "Joint overflow (250+250>400) & exact fixed-floor subadditivity (H6.4 Sweep 4B) OK"


# ---------------------------------------------------------------------------
# 7. Governance contracts: wave-00, waivers, suppression, RFC 8785 JCS
# ---------------------------------------------------------------------------


def wave00_size(n: int) -> int:
    assert n >= 1
    ceil_3pct = (3 * n + 99) // 100
    return min(n, min(250, max(5, ceil_3pct)))


def waiver_active(
    *,
    approved_on: str | None,
    approver_role: str | None,
    expiry_days: int | None,
    evidence_hash: str | None,
    evaluation_date: str,
) -> bool:
    valid_roles = {"security-architect", "cloud-platform-lead", "compliance-officer", "risk-owner"}
    valid_expiries = {30, 90, 180, 365}
    if not approved_on or not evaluation_date:
        return False
    if not _ISO_DATE_RE.match(approved_on) or not _ISO_DATE_RE.match(evaluation_date):
        return False
    if approver_role not in valid_roles or expiry_days not in valid_expiries:
        return False
    if not evidence_hash or not evidence_hash.startswith("sha256:") or len(evidence_hash) != 71:
        return False
    if any(ch not in "0123456789abcdef" for ch in evidence_hash[7:]):
        return False
    try:
        start = dt.date.fromisoformat(approved_on)
        ev = dt.date.fromisoformat(evaluation_date)
        end = start + dt.timedelta(days=expiry_days)
    except (ValueError, OverflowError):
        return False
    return start <= ev <= end


def apply_complementary_suppression(cohorts: list[tuple[str, int]], threshold: int = 10) -> tuple[list[tuple[str, int]], bool]:
    """Suppress cohorts < threshold; if exactly 1 cohort is suppressed, also drop the smallest visible cohort
    (or blank all if <= 1 visible) so no single suppressed cell is recoverable by subtraction from exact N."""
    visible = [(cid, cnt) for cid, cnt in cohorts if cnt >= threshold]
    suppressed_count = len(cohorts) - len(visible)
    if suppressed_count == 0:
        return visible, False
    if suppressed_count == 1:
        if len(visible) <= 1:
            return [], True
        smallest = min(visible, key=lambda pair: (pair[1], pair[0]))
        return [pair for pair in visible if pair != smallest], True
    return visible, True


def utf16_sort_key(s: str) -> bytes:
    return s.encode("utf-16-be")


def _jcs_number(obj: float) -> str:
    """RFC 8785 / ES6 Number.toString() subset with avd-ops safe-integer bound (|n| <= 2^53 - 1)."""
    if isinstance(obj, bool):
        raise TypeError("bool is not a JSON number")
    if isinstance(obj, int):
        if abs(obj) > (1 << 53) - 1:
            raise ValueError("Integer outside IEEE-754 safe range")
        return "0" if obj == 0 else str(obj)
    if not math.isfinite(obj):
        raise ValueError("Non-finite float rejected")
    if obj == 0.0:
        return "0"
    if obj.is_integer():
        if abs(obj) > (1 << 53) - 1:
            raise ValueError("Integral float outside IEEE-754 safe range")
        return str(int(obj))
    s = repr(obj)
    if "e" in s or "E" in s:
        mantissa, exp_str = s.lower().split("e")
        exp = int(exp_str)
        if "." in mantissa:
            mantissa = mantissa.rstrip("0").rstrip(".")
        if -6 <= exp < 21:
            sign = "-" if mantissa.startswith("-") else ""
            unsigned = mantissa.lstrip("-")
            digits = unsigned.replace(".", "")
            dot_idx = unsigned.find(".")
            if dot_idx < 0:
                dot_idx = len(unsigned)
            new_dot = dot_idx + exp
            if new_dot <= 0:
                return f"{sign}0.{'0' * (-new_dot)}{digits}"
            if new_dot >= len(digits):
                return f"{sign}{digits}{'0' * (new_dot - len(digits))}"
            return f"{sign}{digits[:new_dot]}.{digits[new_dot:]}"
        return f"{mantissa}e{'+' if exp >= 0 else ''}{exp}"
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return s


def jcs_dumps(obj: Any) -> str:
    """RFC 8785 JCS subset + avd-ops safe-integer guard (|n| <= 2^53 - 1, no lone surrogates)."""
    if obj is None or isinstance(obj, bool):
        return json.dumps(obj)
    if isinstance(obj, (int, float)):
        return _jcs_number(obj)
    if isinstance(obj, str):
        for ch in obj:
            if 0xD800 <= ord(ch) <= 0xDFFF:
                raise ValueError("Lone UTF-16 surrogate rejected")
        return json.dumps(obj, ensure_ascii=False)
    if isinstance(obj, list):
        return "[" + ",".join(jcs_dumps(x) for x in obj) + "]"
    if isinstance(obj, dict):
        items = sorted(obj.items(), key=lambda kv: utf16_sort_key(kv[0]))
        return "{" + ",".join(f"{jcs_dumps(k)}:{jcs_dumps(v)}" for k, v in items) + "}"
    raise TypeError(f"Unsupported JCS type: {type(obj).__name__}")


def verify_governance_contracts() -> str:
    # A. wave-00 exact breakpoints: 1..5 -> N, 6..166 -> 5, 167..8300 -> (3N+99)//100, >= 8301 -> 250.
    prev = 0
    for n in range(1, 10001):
        w = wave00_size(n)
        assert prev <= w <= n
        assert w <= 250
        assert math.ceil(0.03 * n) == (3 * n + 99) // 100
        if n <= 5:
            assert w == n
        elif n <= 166:
            assert w == 5
        elif n <= 8300:
            assert w == (3 * n + 99) // 100
            assert 5 <= w <= 249
        else:
            assert w == 250
        prev = w
    assert (wave00_size(5), wave00_size(6), wave00_size(166), wave00_size(167)) == (5, 5, 5, 6)
    assert (wave00_size(8300), wave00_size(8301), wave00_size(8333), wave00_size(8334)) == (249, 250, 250, 250)

    # B. Fail-closed waiver interval (strict YYYY-MM-DD + OverflowError protection).
    good_hash = "sha256:" + ("a" * 64)
    assert waiver_active(approved_on="2026-12-01", approver_role="security-architect", expiry_days=30, evidence_hash=good_hash, evaluation_date="2026-12-01")
    assert waiver_active(approved_on="2026-12-01", approver_role="security-architect", expiry_days=30, evidence_hash=good_hash, evaluation_date="2026-12-31")
    assert not waiver_active(approved_on="2026-12-01", approver_role="security-architect", expiry_days=30, evidence_hash=good_hash, evaluation_date="2026-11-30")
    assert not waiver_active(approved_on="2026-12-01", approver_role="security-architect", expiry_days=30, evidence_hash=good_hash, evaluation_date="2027-01-01")
    assert not waiver_active(approved_on="2026-12-01", approver_role="security-architect", expiry_days=45, evidence_hash=good_hash, evaluation_date="2026-12-10")
    assert not waiver_active(approved_on="2026-12-01", approver_role="security-architect", expiry_days=30, evidence_hash="sha256:bad", evaluation_date="2026-12-10")
    assert not waiver_active(approved_on="20261201", approver_role="security-architect", expiry_days=30, evidence_hash=good_hash, evaluation_date="2026-12-10")
    assert not waiver_active(approved_on="2026-W49-2", approver_role="security-architect", expiry_days=30, evidence_hash=good_hash, evaluation_date="2026-12-10")
    assert not waiver_active(approved_on="9999-12-31", approver_role="security-architect", expiry_days=30, evidence_hash=good_hash, evaluation_date="9999-12-31")

    # C. Complementary <10 cohort suppression guarantees >= 2 withheld whenever any cohort is suppressed.
    vis, flag = apply_complementary_suppression([("base", 195), ("exc", 5)])
    assert vis == [] and flag is True
    vis2, flag2 = apply_complementary_suppression([("base", 120), ("ops", 75), ("exc", 5)])
    assert vis2 == [("base", 120)] and flag2 is True  # drops smallest visible ("ops", 75) too
    vis3, flag3 = apply_complementary_suppression([("base", 190), ("exc1", 5), ("exc2", 5)])
    assert vis3 == [("base", 190)] and flag3 is True  # 2 small cells already withheld
    vis4, flag4 = apply_complementary_suppression([("base", 200)])
    assert vis4 == [("base", 200)] and flag4 is False

    # D. RFC 8785 JCS UTF-8 canonicalization (UTF-16BE key sort), no Unicode normalization, & safe-int/float checks.
    k_bmp_pua = "\uE000"       # UTF-16BE: E0 00 ; code point: 0xE000 (57344)
    k_non_bmp = "\U00010000"   # UTF-16BE: D8 00 DC 00 ; code point: 0x10000 (65536)
    assert ord(k_bmp_pua) < ord(k_non_bmp)
    assert utf16_sort_key(k_non_bmp) < utf16_sort_key(k_bmp_pua)
    assert jcs_dumps({k_bmp_pua: 1, k_non_bmp: 2}) == f'{{"{k_non_bmp}":2,"{k_bmp_pua}":1}}'
    assert jcs_dumps("\u00e9") != jcs_dumps("e\u0301")  # NFC != NFD (no Unicode normalization)
    assert jcs_dumps(-0.0) == "0"
    assert jcs_dumps(1.0) == "1"
    assert jcs_dumps(1e-6) == "0.000001"
    assert jcs_dumps(1e-7) == "1e-7"
    assert jcs_dumps(1.25e-5) == "0.0000125"
    for bad_val in (1 << 53, float("nan"), float("inf"), float("-inf"), "\ud800"):
        try:
            jcs_dumps(bad_val)
        except ValueError:
            pass
        else:
            raise AssertionError(f"Expected JCS rejection for {bad_val!r}")

    return "Governance contracts (wave-00 1..10000, waivers, <10 suppression, RFC 8785 JCS) OK"


def main() -> int:
    checks: list[Callable[[], str]] = [
        verify_k3,
        verify_guards,
        verify_gac_and_hierarchy,
        verify_diagnosis_and_repairs,
        verify_termination_bounds,
        verify_joint_and_cost_subadditivity,
        verify_governance_contracts,
    ]
    for fn in checks:
        print(f"[PASS] {fn()}")
    print(f"All {len(checks)}/{len(checks)} M02 verification suites passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
