"""Pure-stdlib T6 Deterministic AVD Design Interrogation Engine (Guardrail 6).

Personal project, not for production, as is, not affiliated with the author's
employer or Microsoft.

Implements:
  - Strong Kleene (K_3) evaluator for unknown/undecided epistemic states
  - Fixed-point Generalized Arc Consistency (GAC) domain pruning
  - Tri-state existential satisfiability oracle (SAT | UNSAT | UNKNOWN)
  - Four H6.1 question-ordering modes (active-info-gain, active-mrv,
    static-guarded, flat-exhaustive)
  - Junker QuickXPlain (MUS) + priority-ordered Felfernig FastDiag (MCS)
    over C_prior + C_confirmed (observed-c11 immutable in B_bg)
  - Verified concrete replacement repairs (never coercing to unknown/undecided)
  - Persona bifurcation operator (sigma), joint estate aggregate check, and
    H6.4 fixed-floor cost guard (Compute Delta + Storage Delta)
  - T4 avd-design-philosophy/v1 profile loader, mapper, and coherence gate
  - RFC 8785 JCS canonicalization, SHA-256 fingerprinting, and redaction linter
"""

from __future__ import annotations

import argparse
import hashlib
import ipaddress
import json
import math
import re
import sys
from collections.abc import Mapping, Sequence
from datetime import UTC, date, datetime, timedelta
from itertools import product
from pathlib import Path
from typing import Any

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from scripts.interrogation.yaml_subset import load_file as load_yaml_file
from scripts.sizing_cost_engine.pricing import (
    extract_interrogation_rate_snapshot,
    verify_and_load_catalog,
)

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_CONSTRAINTS_PATH = Path(__file__).resolve().parent / "constraints.yaml"
DEFAULT_PRICING_CATALOG_PATH = REPO_ROOT / "data" / "pricing" / "retail-catalog.snapshot.json"
DEFAULT_PRICING_LOCK_PATH = REPO_ROOT / "data" / "pricing" / "retail-catalog.lock.json"
EPISTEMIC_STATES = frozenset({"unknown", "undecided"})
VALID_SAMPLE_BANDS = frozenset({"10-25", "26-100", "100+"})
MAX_SAFE_INT = (1 << 53) - 1
_SHA256_PREFIXED_RE = re.compile(r"^sha256:[0-9a-f]{64}\Z")
_ISO_DATE_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}\Z")
_STRICT_V1_ESTATE_RE = re.compile(r"^est-[0-9a-f]{8}\Z")
_STRICT_V1_SCOPE_RE = re.compile(r"^(est|sub|hp)-[0-9a-f]{8}\Z")
_V2_ESTATE_RE = re.compile(r"^est-[0-9a-z]{4,12}\Z")
_V2_SCOPE_RE = re.compile(r"^(est|sub|hp)-[0-9a-z]{4,12}\Z")
_VALID_C19_SCOPE_FIELDS = (
    "isolationClass",
    "availabilityClass",
    "legacyAuthRequired",
    "infraPosture",
    "licenseTier",
    "licenseSku",
    "thirdPartySubstitutes",
    "useCases",
    "sampleBand",
)
_VALID_C19_TOP_FIELDS = _VALID_C19_SCOPE_FIELDS + (
    "complianceProfile",
    "hostPlacement",
    "profileSolution",
    "profileStorageType",
    "platformGovernance",
    "resourceGroupStrategy",
    "auditRetentionDays",
)
_VALID_C19_IDENTITY_LANES = frozenset({"entra-only", "hybrid-ad", "entra-ds", "undecided"})
_VALID_C19_EXISTING_HUBS = frozenset({"none", "azure-hub", "vwan", "other"})
_VALID_C19_HOST_AGENTS = frozenset(
    {
        "defender-antivirus",
        "defender-endpoint",
        "third-party-antivirus",
        "third-party-edr",
        "sse-ztna-client",
        "vpn-client",
        "web-proxy",
        "dlp-agent",
    }
)

_GUID_RE = re.compile(
    r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b"
)
_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_IPV4_RE = re.compile(
    r"(?<![0-9.])(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)(?![0-9.])"
)
_IPV6_RE = re.compile(r"(?<![A-Za-z0-9:])(?:[0-9a-fA-F]{1,4}:){2,7}[0-9a-fA-F]{0,4}(?![A-Za-z0-9:])")
_NETBIOS_RE = re.compile(r"\b[A-Za-z0-9_-]{2,15}\\[A-Za-z0-9._-]{1,64}\b")
_ARM_ID_RE = re.compile(r"/subscriptions/[^/\s]+/resourceGroups/[^/\s]+", re.IGNORECASE)
_INTERNAL_FQDN_RE = re.compile(
    r"\b[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.(?:local|internal|corp|lan|home\.arpa)\b",
    re.IGNORECASE,
)
_IP_TOKEN_SPLIT_RE = re.compile(r'[\s"\'<>\(\)\{\},;/]+')
_FORBIDDEN_EXPORT_KEYS = frozenset({"exactUserCount", "evidenceSaltHex", "approverRole", "approvedOn"})
_VALID_WAIVER_APPROVER_ROLES = frozenset(
    {"security-architect", "cloud-platform-lead", "compliance-officer", "risk-owner"}
)
_VALID_WAIVER_EXPIRY_DAYS = frozenset({30, 90, 180, 365})
_VALID_WAIVER_REASON_CODES = frozenset(
    {"regulatory-boundary", "third-party-equivalent", "product-unsupported", "accepted-risk", "transitional"}
)
_WAIVER_CHECK_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{2,60}\Z")
_SAMPLE_BAND_ORDER = {"10-25": 0, "26-100": 1, "100+": 2}
_COHORT_METRIC_KEYS = (
    "storageAccountDataIops",
    "storageAccountMetadataIops",
    "storageAccountThroughputMiBps",
    "metadataCachingEnabled",
    "hosts",
    "poolCount",
    "sessions",
    "stampId",
    "storageAccountId",
)

_T4_STANCE_VALUES: dict[str, set[str]] = {
    "infraPosture": {"consumption-first", "perimeter-enterprise", "sovereign-isolated"},
    "hostLifecycle": {"ephemeral-cattle", "managed-rebuild", "persistent-pet"},
    "trustBoundary": {"identity-and-endpoint", "network-perimeter", "hybrid-layered"},
    "identityModel": {"cloud-native-entra", "hybrid-synced", "legacy-ad-ds"},
    "toolingStrategy": {"floor-minimal", "platform-native-maximize", "best-of-breed-overlay"},
    "resiliencyStance": {"rebuild-on-demand", "warm-standby", "active-active"},
}


class RedactionError(ValueError):
    """Raised when an exported artifact violates redaction or small-cell rules."""


class ConstraintSchemaError(ValueError):
    """Raised when constraints.yaml or a T4 philosophy profile fails validation."""


class SatBudgetExceededError(RuntimeError):
    """Raised when the existential Sat() oracle hits its node budget (UNKNOWN)."""


# ---------------------------------------------------------------------------
# Strong Kleene (K_3) three-valued logic
# ---------------------------------------------------------------------------

def _k3_not(val: str) -> str:
    if val == "T":
        return "F"
    if val == "F":
        return "T"
    return "U"


def _k3_and(values: list[str]) -> str:
    if "F" in values:
        return "F"
    if all(v == "T" for v in values):
        return "T"
    return "U"


def _k3_or(values: list[str]) -> str:
    if "T" in values:
        return "T"
    if all(v == "F" for v in values):
        return "F"
    return "U"


def _is_missing_or_epistemic(val: Any) -> bool:
    return val is None or (isinstance(val, str) and val in EPISTEMIC_STATES)


def eval_k3(ast: dict[str, Any] | None, assignment: dict[str, Any]) -> str:
    """Evaluate a constraint or guard AST under Strong Kleene (K_3) semantics."""
    if not ast:
        return "T"
    op = ast.get("op")
    if op == "true":
        return "T"
    if op == "false":
        return "F"
    if op == "not":
        return _k3_not(eval_k3(ast["arg"], assignment))
    if op == "and":
        return _k3_and([eval_k3(a, assignment) for a in ast.get("args", [])])
    if op == "or":
        return _k3_or([eval_k3(a, assignment) for a in ast.get("args", [])])
    if op == "implies":
        return _k3_or([_k3_not(eval_k3(ast["if"], assignment)), eval_k3(ast["then"], assignment)])

    var = ast.get("var")
    if var is None or var not in assignment:
        return "U"
    cur = assignment[var]
    if _is_missing_or_epistemic(cur):
        return "U"

    if op == "eq":
        return "T" if cur == ast["val"] else "F"
    if op == "ne":
        return "T" if cur != ast["val"] else "F"
    if op == "in":
        return "T" if cur in ast.get("vals", []) else "F"
    if op in ("gt", "gte", "lt", "lte"):
        if not isinstance(cur, (int, float)) or isinstance(cur, bool):
            return "U"
        target = ast["val"]
        if op == "gt":
            return "T" if cur > target else "F"
        if op == "gte":
            return "T" if cur >= target else "F"
        if op == "lt":
            return "T" if cur < target else "F"
        return "T" if cur <= target else "F"
    raise ValueError(f"Unsupported AST operator: {op!r}")


def ast_variables(ast: dict[str, Any] | None) -> list[str]:
    """Return sorted unique variable names referenced by an AST."""
    found: set[str] = set()

    def walk(node: dict[str, Any] | None) -> None:
        if not isinstance(node, dict):
            return
        if "var" in node and isinstance(node["var"], str):
            found.add(node["var"])
        if "arg" in node:
            walk(node["arg"])
        for a in node.get("args", []):
            walk(a)
        if "if" in node:
            walk(node["if"])
        if "then" in node:
            walk(node["then"])

    walk(ast)
    return sorted(found)


# ---------------------------------------------------------------------------
# Constraints loading & meta-validation
# ---------------------------------------------------------------------------

def verify_acyclic_guards(questions: list[dict[str, Any]]) -> list[str]:
    """Verify the directed `guard -> bind` graph over questions is acyclic."""
    var_to_deps: dict[str, set[str]] = {}
    all_vars: set[str] = set()
    for q in questions:
        binds = q.get("binds", [])
        guard_vars = ast_variables(q.get("guard"))
        for b in binds:
            all_vars.add(b)
            deps = var_to_deps.setdefault(b, set())
            for g in guard_vars:
                all_vars.add(g)
                deps.add(g)

    state: dict[str, int] = {}  # 0=unvisited, 1=visiting, 2=done
    order: list[str] = []

    def dfs(node: str) -> None:
        st = state.get(node, 0)
        if st == 1:
            raise ConstraintSchemaError(f"Cycle detected in question guard -> bind graph involving {node!r}.")
        if st == 2:
            return
        state[node] = 1
        for dep in sorted(var_to_deps.get(node, ())):
            dfs(dep)
        state[node] = 2
        order.append(node)

    for v in sorted(all_vars):
        dfs(v)
    return order


def load_constraints(path: str | Path | None = None) -> dict[str, Any]:
    """Load and validate an avd-ops-t6-constraints/v1 YAML rule base."""
    target = Path(path) if path is not None else DEFAULT_CONSTRAINTS_PATH
    data = load_yaml_file(target)
    if not isinstance(data, dict) or data.get("schema") != "avd-ops-t6-constraints/v1":
        raise ConstraintSchemaError(
            f"Invalid constraints schema in {target}: expected 'avd-ops-t6-constraints/v1'."
        )
    domains = data.get("domains")
    rules = data.get("rules")
    questions = data.get("questions")
    if not isinstance(domains, dict) or not isinstance(rules, list) or not isinstance(questions, list):
        raise ConstraintSchemaError("constraints.yaml must define domains, rules, and questions.")

    for r in rules:
        r_id = r.get("id", "<unknown>")
        if "arity" in r:
            declared_arity = r["arity"]
            actual_arity = len(ast_variables(r.get("when")))
            if (
                isinstance(declared_arity, bool)
                or not isinstance(declared_arity, int)
                or declared_arity != actual_arity
            ):
                raise ConstraintSchemaError(
                    f"Rule {r_id!r} declares arity {declared_arity!r} but AST references {actual_arity} variables."
                )
        r_class = r.get("class")
        if r_class in ("infeasible", "ineligible"):
            if r.get("waivable") is not False:
                raise ConstraintSchemaError(f"Rule {r_id!r} ({r_class}) must have waivable: false.")
            if r.get("defaultOutcome") != "blocked":
                raise ConstraintSchemaError(f"Rule {r_id!r} ({r_class}) must have defaultOutcome: blocked.")
            if not r.get("claims"):
                raise ConstraintSchemaError(f"Rule {r_id!r} ({r_class}) must have non-empty claims.")
            if r.get("standing") == "prior":
                raise ConstraintSchemaError(f"Rule {r_id!r} ({r_class}) cannot carry standing: prior.")

    for agg in data.get("aggregateRules", []):
        if agg.get("standing") == "prior" and agg.get("class") in ("infeasible", "ineligible"):
            raise ConstraintSchemaError(
                f"Aggregate rule {agg.get('id')!r} with standing: prior cannot be {agg.get('class')!r}."
            )

    verify_acyclic_guards(questions)
    return data


def _hard_rules(constraints: dict[str, Any]) -> list[dict[str, Any]]:
    return sorted(
        [r for r in constraints["rules"] if r.get("class") in ("infeasible", "ineligible")],
        key=lambda r: str(r["id"]),
    )


def _soft_rules(constraints: dict[str, Any]) -> list[dict[str, Any]]:
    return sorted(
        [r for r in constraints["rules"] if r.get("class") == "tension"],
        key=lambda r: str(r["id"]),
    )


# ---------------------------------------------------------------------------
# GAC pruning & existential Sat() oracle
# ---------------------------------------------------------------------------

def _init_domains(
    domains: dict[str, list[Any]],
    known_assignments: dict[str, Any] | None = None,
    retired: set[tuple[str, Any]] | None = None,
) -> tuple[dict[str, list[Any]], bool]:
    retired_set = retired or set()
    known = known_assignments or {}
    cur: dict[str, list[Any]] = {}
    for var, dom in domains.items():
        allowed = [val for val in dom if (var, val) not in retired_set]
        if var in known and not _is_missing_or_epistemic(known[var]):
            target = known[var]
            if target not in allowed:
                cur[var] = []
                return cur, False
            cur[var] = [target]
        else:
            if not allowed:
                cur[var] = []
                return cur, False
            cur[var] = allowed
    return cur, True


def prune_domains_gac(
    domains: dict[str, list[Any]],
    hard_rules: list[dict[str, Any]],
    known_assignments: dict[str, Any] | None = None,
    retired: set[tuple[str, Any]] | None = None,
    max_cartesian: int = 256,
) -> tuple[dict[str, list[Any]], bool]:
    """Fixed-point Generalized Arc Consistency over bounded-arity hard rules."""
    cur, ok = _init_domains(domains, known_assignments, retired)
    if not ok:
        return cur, False

    sorted_rules = sorted(hard_rules, key=lambda r: str(r["id"]))
    rule_vars_cache: list[tuple[dict[str, Any], list[str]]] = [
        (r, ast_variables(r["when"])) for r in sorted_rules
    ]

    changed = True
    while changed:
        changed = False
        for rule, r_vars in rule_vars_cache:
            if not r_vars or len(r_vars) > 4:
                continue
            cart = 1
            for v in r_vars:
                cart *= len(cur.get(v, []))
            if cart == 0:
                return cur, False
            if cart > max_cartesian:
                continue

            when_ast = rule["when"]
            for idx, v in enumerate(r_vars):
                other_vars = r_vars[:idx] + r_vars[idx + 1 :]
                other_doms = [cur[ov] for ov in other_vars]
                kept: list[Any] = []
                for cand in cur[v]:
                    supported = False
                    if not other_vars:
                        if eval_k3(when_ast, {v: cand}) != "T":
                            supported = True
                    else:
                        for combo in product(*other_doms):
                            env = dict(zip(other_vars, combo))
                            env[v] = cand
                            if eval_k3(when_ast, env) != "T":
                                supported = True
                                break
                    if supported:
                        kept.append(cand)
                if not kept:
                    cur[v] = []
                    return cur, False
                if len(kept) < len(cur[v]):
                    cur[v] = kept
                    changed = True
    return cur, True


def exists_completion(
    hard_rules: list[dict[str, Any]],
    domains: dict[str, list[Any]],
    known_assignments: dict[str, Any] | None = None,
    retired: set[tuple[str, Any]] | None = None,
    node_budget: int = 10000,
) -> tuple[str, dict[str, Any] | None]:
    """Tri-state existential Sat() oracle over D_std: returns (SAT|UNSAT|UNKNOWN, witness)."""
    pruned, ok = prune_domains_gac(domains, hard_rules, known_assignments, retired)
    if not ok:
        return "UNSAT", None

    sorted_rules = sorted(hard_rules, key=lambda r: str(r["id"]))
    rule_entries = [(r["when"], set(ast_variables(r["when"]))) for r in sorted_rules]

    # Map variable -> rules mentioning it for fast incremental checking
    var_to_rules: dict[str, list[dict[str, Any]]] = {v: [] for v in domains}
    for when_ast, r_vars in rule_entries:
        for rv in r_vars:
            var_to_rules.setdefault(rv, []).append(when_ast)

    assignment: dict[str, Any] = {v: dom[0] for v, dom in pruned.items() if len(dom) == 1}
    # Check rules on initial singletons (covers any arity > 4 or large Cartesian rules skipped by GAC)
    for when_ast, _ in rule_entries:
        if eval_k3(when_ast, assignment) == "T":
            return "UNSAT", None

    unassigned = [v for v, dom in pruned.items() if len(dom) > 1]
    nodes = 0
    budget_hit = False

    def backtrack(assign: dict[str, Any], remaining: list[str]) -> dict[str, Any] | None:
        nonlocal nodes, budget_hit
        nodes += 1
        if nodes > node_budget:
            budget_hit = True
            return None
        if not remaining:
            for when_ast, _ in rule_entries:
                if eval_k3(when_ast, assign) == "T":
                    return None
            return dict(assign)

        # MRV variable selection with deterministic name tie-break
        next_var = min(remaining, key=lambda v: (len(pruned[v]), v))
        next_rem = [v for v in remaining if v != next_var]

        for val in pruned[next_var]:
            assign[next_var] = val
            conflict = False
            for when_ast in var_to_rules.get(next_var, ()):
                if eval_k3(when_ast, assign) == "T":
                    conflict = True
                    break
            if not conflict:
                sol = backtrack(assign, next_rem)
                if sol is not None:
                    return sol
                if budget_hit:
                    assign.pop(next_var, None)
                    return None
        assign.pop(next_var, None)
        return None

    witness = backtrack(assignment, unassigned)
    if budget_hit:
        return "UNKNOWN", None
    if witness is not None:
        return "SAT", witness
    return "UNSAT", None


# ---------------------------------------------------------------------------
# Question selection (4 H6.1 ordering modes)
# ---------------------------------------------------------------------------

def select_next_question(
    questions: list[dict[str, Any]],
    domains: dict[str, list[Any]],
    hard_rules: list[dict[str, Any]],
    answers: dict[str, Any],
    ordering: str = "active-info-gain",
    retired: set[tuple[str, Any]] | None = None,
) -> dict[str, Any] | None:
    """Select the next eligible question under the requested H6.1 ordering mode."""
    valid_modes = {"active-info-gain", "active-mrv", "static-guarded", "flat-exhaustive"}
    if ordering not in valid_modes:
        raise ValueError(f"Unsupported ordering mode {ordering!r}; expected one of {sorted(valid_modes)}.")

    if ordering == "flat-exhaustive":
        for q in questions:
            if any(v not in answers for v in q.get("binds", [])):
                return q
        return None

    if ordering == "static-guarded":
        for q in questions:
            if all(v in answers for v in q.get("binds", [])):
                continue
            if eval_k3(q.get("guard"), answers) == "F":
                continue
            return q
        return None

    # Active modes: run GAC over concrete answers + retired values
    pruned, ok = prune_domains_gac(domains, hard_rules, answers, retired)
    if not ok:
        return None

    effective_state: dict[str, Any] = dict(answers)
    for var, dom in pruned.items():
        if var not in effective_state and len(dom) == 1:
            effective_state[var] = dom[0]

    candidates: list[tuple[tuple[int, int, str], dict[str, Any]]] = []
    for q in questions:
        binds = q.get("binds", [])
        # Skip if already answered (including unknown/undecided)
        if all(v in answers for v in binds):
            continue
        # Skip if GAC already deduced every bound variable to a singleton
        if all(len(pruned.get(v, [])) == 1 for v in binds):
            continue
        # K_3 guard evaluation: skip ONLY when guard == "F" (keep "T" and "U")
        if eval_k3(q.get("guard"), effective_state) == "F":
            continue

        active_degree = 0
        bind_set = set(binds)
        for rule in hard_rules:
            r_vars = set(ast_variables(rule["when"]))
            if r_vars & bind_set and eval_k3(rule["when"], effective_state) != "F":
                active_degree += 1

        max_dom = max(len(pruned.get(v, [])) for v in binds) if binds else 0
        dom_key = -max_dom if ordering == "active-info-gain" else max_dom
        candidates.append(((-active_degree, dom_key, str(q["id"])), q))

    if not candidates:
        return None
    candidates.sort(key=lambda item: item[0])
    return candidates[0][1]


# ---------------------------------------------------------------------------
# QuickXPlain (MUS), Priority FastDiag (MCS), & Replacement Repairs
# ---------------------------------------------------------------------------

def _assertions_to_dict(
    b_bg: dict[str, Any], items: list[tuple[str, Any]]
) -> tuple[dict[str, Any], bool]:
    merged: dict[str, Any] = {}
    for k, v in b_bg.items():
        if not _is_missing_or_epistemic(v):
            merged[k] = v
    for k, v in items:
        if _is_missing_or_epistemic(v):
            continue
        if k in merged and merged[k] != v:
            return merged, False
        merged[k] = v
    return merged, True


def _is_consistent_subset(
    hard_rules: list[dict[str, Any]],
    domains: dict[str, list[Any]],
    b_bg: dict[str, Any],
    items: list[tuple[str, Any]],
    retired: set[tuple[str, Any]] | None = None,
    node_budget: int = 10000,
) -> bool:
    merged, no_dup_conflict = _assertions_to_dict(b_bg, items)
    if not no_dup_conflict:
        return False
    status, _ = exists_completion(
        hard_rules, domains, merged, retired, node_budget=node_budget
    )
    if status == "UNKNOWN":
        raise SatBudgetExceededError(
            "Existential Sat() oracle hit node budget (UNKNOWN) during diagnosis."
        )
    return status == "SAT"


def quick_xplain(
    hard_rules: list[dict[str, Any]],
    domains: dict[str, list[Any]],
    b_bg: dict[str, Any],
    c_ordered: list[tuple[str, Any]],
    retired: set[tuple[str, Any]] | None = None,
    node_budget: int = 10000,
) -> list[tuple[str, Any]]:
    """Junker (2004) QuickXPlain returning a Minimal Unsatisfiable Subset (MUS)."""
    if not c_ordered or _is_consistent_subset(
        hard_rules, domains, b_bg, c_ordered, retired, node_budget=node_budget
    ):
        return []
    if not _is_consistent_subset(
        hard_rules, domains, b_bg, [], retired, node_budget=node_budget
    ):
        return []

    def _qx(bg_items: list[tuple[str, Any]], c_sub: list[tuple[str, Any]], bg_changed: bool) -> list[tuple[str, Any]]:
        if bg_changed and not _is_consistent_subset(
            hard_rules, domains, b_bg, bg_items, retired, node_budget=node_budget
        ):
            return []
        if len(c_sub) == 1:
            return list(c_sub)
        mid = len(c_sub) // 2
        c1, c2 = c_sub[:mid], c_sub[mid:]
        d2 = _qx(bg_items + c1, c2, True)
        d1 = _qx(bg_items + d2, c1, bool(d2))
        return d1 + d2

    return _qx([], list(c_ordered), False)


def fast_diag(
    hard_rules: list[dict[str, Any]],
    domains: dict[str, list[Any]],
    b_bg: dict[str, Any],
    c_ordered: list[tuple[str, Any]],
    retired: set[tuple[str, Any]] | None = None,
    node_budget: int = 10000,
) -> list[tuple[str, Any]]:
    """Priority-ordered Felfernig et al. (2012) FastDiag returning preferred MCS.

    `c_ordered` MUST be ordered least-preferred first, most-preferred last
    (`C_prior + C_confirmed`), with `observed-c11` isolated in `b_bg`.
    """
    if not _is_consistent_subset(
        hard_rules, domains, b_bg, [], retired, node_budget=node_budget
    ):
        raise ValueError("Immutable background constraints (b_bg) are already unsatisfiable.")
    if not c_ordered or _is_consistent_subset(
        hard_rules, domains, b_bg, c_ordered, retired, node_budget=node_budget
    ):
        return []

    def _without(full: list[tuple[str, Any]], remove: list[tuple[str, Any]]) -> list[tuple[str, Any]]:
        remove_indices: set[int] = set()
        # Match by position-aware multiset in case tuples duplicate
        remaining_remove = list(remove)
        for idx, item in enumerate(full):
            if item in remaining_remove:
                remove_indices.add(idx)
                remaining_remove.remove(item)
        return [item for idx, item in enumerate(full) if idx not in remove_indices]

    def _fd(c_sub: list[tuple[str, Any]], ac_items: list[tuple[str, Any]], diag_removed: bool) -> list[tuple[str, Any]]:
        if diag_removed and _is_consistent_subset(
            hard_rules, domains, b_bg, ac_items, retired, node_budget=node_budget
        ):
            return []
        if len(c_sub) == 1:
            return list(c_sub)
        mid = len(c_sub) // 2
        c1, c2 = c_sub[:mid], c_sub[mid:]
        # Relax c1 (least-preferred prefix) first by testing c2 with c1 removed from AC
        d1 = _fd(c2, _without(ac_items, c1), bool(c1))
        d2 = _fd(c1, _without(ac_items, d1), bool(d1))
        return d1 + d2

    return _fd(list(c_ordered), list(c_ordered), False)


def propose_replacement_repairs(
    hard_rules: list[dict[str, Any]],
    domains: dict[str, list[Any]],
    b_bg: dict[str, Any],
    c_ordered: list[tuple[str, Any]],
    mcs: list[tuple[str, Any]],
    retired: set[tuple[str, Any]] | None = None,
    max_joint_tuples: int = 256,
    node_budget: int = 10000,
) -> list[dict[str, Any]]:
    """Search D_std excluding retired pairs for verified consistent replacement values.

    For multi-variable MCS (`len(mcs) >= 2`), verifies joint replacement tuples
    up to `max_joint_tuples` (Spec §3.3) rather than testing each variable alone.
    Raises `SatBudgetExceededError` if `exists_completion` returns `UNKNOWN`.
    Invariant: NEVER coerces any variable to `unknown` or `undecided`.
    """
    if not mcs:
        return []
    retired_next: set[tuple[str, Any]] = set(retired or set()) | set(mcs)
    # Build remaining consistent base from c_ordered \ mcs
    remaining = list(c_ordered)
    for item in mcs:
        if item in remaining:
            remaining.remove(item)
    base_dict, ok = _assertions_to_dict(b_bg, remaining)
    if not ok:
        return []

    if len(mcs) == 1:
        var, bad_val = mcs[0]
        verified: list[Any] = []
        for cand in domains.get(var, []):
            if cand in EPISTEMIC_STATES:
                continue
            if cand == bad_val or (var, cand) in retired_next:
                continue
            trial = dict(base_dict)
            trial[var] = cand
            status, _ = exists_completion(
                hard_rules, domains, trial, retired_next, node_budget=node_budget
            )
            if status == "UNKNOWN":
                raise SatBudgetExceededError(
                    "Existential Sat() oracle hit node budget (UNKNOWN) during repair search."
                )
            if status == "SAT":
                verified.append(cand)
        return [
            {
                "var": var,
                "rejectedValue": bad_val,
                "verifiedReplacements": verified,
            }
        ]

    vars_list = [var for var, _bad_val in mcs]
    cand_lists: list[list[Any]] = []
    for var, bad_val in mcs:
        cands = [
            cand
            for cand in domains.get(var, [])
            if cand not in EPISTEMIC_STATES and cand != bad_val and (var, cand) not in retired_next
        ]
        cand_lists.append(cands)

    total_tuples = math.prod(len(c) for c in cand_lists) if cand_lists else 0
    joint_tuples: list[dict[str, Any]] = []
    per_var_valid: dict[str, set[Any]] = {var: set() for var in vars_list}
    if total_tuples > 0 and max_joint_tuples > 0:
        for idx, tup in enumerate(product(*cand_lists)):
            if idx >= max_joint_tuples:
                break
            trial = dict(base_dict)
            for var, cand in zip(vars_list, tup):
                trial[var] = cand
            status, _ = exists_completion(
                hard_rules, domains, trial, retired_next, node_budget=node_budget
            )
            if status == "UNKNOWN":
                raise SatBudgetExceededError(
                    "Existential Sat() oracle hit node budget (UNKNOWN) during joint repair search."
                )
            if status == "SAT":
                joint_tuples.append(dict(zip(vars_list, tup)))
                for var, cand in zip(vars_list, tup):
                    per_var_valid[var].add(cand)

    bounded = total_tuples > max_joint_tuples
    repairs: list[dict[str, Any]] = []
    for var, bad_val in mcs:
        ordered_valid = [cand for cand in domains.get(var, []) if cand in per_var_valid[var]]
        repairs.append(
            {
                "var": var,
                "rejectedValue": bad_val,
                "verifiedReplacements": ordered_valid,
                "jointVerifiedTuples": joint_tuples,
                "jointSearchBounded": bounded,
            }
        )
    return repairs


# ---------------------------------------------------------------------------
# Sigma Persona Bifurcation, Joint Estate Check, & H6.4 Cost Guard
# ---------------------------------------------------------------------------

def apply_sigma_bifurcation(
    cohort: dict[str, Any],
    u_sub_count: int,
    predicate_id: str,
    hard_break: bool = True,
    retired: set[tuple[str, Any]] | None = None,
    variable_scopes: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Apply the bounded Persona Bifurcation Operator (sigma) on a proper subset U_sub."""
    total_users = int(cohort["users"])
    if not (1 <= u_sub_count < total_users):
        raise ValueError(
            f"u_sub_count ({u_sub_count}) must satisfy 1 <= u_sub_count < cohort.users ({total_users})."
        )

    applied_preds = list(cohort.get("appliedPredicates", []))
    if predicate_id in applied_preds:
        raise ValueError(
            f"Duplicate predicateId {predicate_id!r} already applied on cohort lineage {cohort['id']!r}."
        )
    next_preds = applied_preds + [predicate_id]

    retired_set = set(retired or set())
    scopes = variable_scopes or {}
    exc_retired = {
        (var, val) for (var, val) in retired_set if scopes.get(var, "hp") in ("est", "sub")
    }

    if u_sub_count < 10 and not hard_break:
        folded_cohort = dict(cohort)
        folded_cohort["appliedPredicates"] = next_preds
        return {
            "split": False,
            "folded": True,
            "predicateId": predicate_id,
            "cohorts": [folded_cohort],
        }

    base_users = total_users - u_sub_count
    base_id = f"{cohort['id']}-base"
    exc_id = f"{cohort['id']}-exc"

    base_assignments = dict(cohort.get("assignments", {}))
    exc_assignments = {
        k: v for k, v in base_assignments.items() if scopes.get(k, "hp") in ("est", "sub")
    }
    if u_sub_count < 10:
        # Hard break < 10 users isolates into a Personal exception pool
        exc_assignments["poolType"] = "personal"
    elif predicate_id == "app-multisession-incompat":
        exc_assignments["appMultiSessionCompat"] = "incompatible"
        exc_assignments["poolType"] = "personal"

    cohort_base = {
        "id": base_id,
        "parentCohortId": cohort["id"],
        "stampId": cohort.get("stampId", "stamp-1"),
        "storageAccountId": cohort.get("storageAccountId", "sa-1"),
        "users": base_users,
        "assignments": base_assignments,
        "retired": sorted(retired_set),
        "appliedPredicates": next_preds,
    }
    cohort_exc = {
        "id": exc_id,
        "parentCohortId": cohort["id"],
        "stampId": cohort.get("stampId", "stamp-1"),
        "storageAccountId": cohort.get("storageAccountId", "sa-1"),
        "users": u_sub_count,
        "exceptionReason": predicate_id,
        "smallCellIsolated": u_sub_count < 10,
        "assignments": exc_assignments,
        "retired": sorted(exc_retired),
        "appliedPredicates": next_preds,
    }
    # Preserve parent storage-account capability flag on both children, and additive
    # storage-account totals on cohort_base only (avoiding double-counting in joint sums).
    if "metadataCachingEnabled" in cohort:
        cohort_base["metadataCachingEnabled"] = cohort["metadataCachingEnabled"]
        cohort_exc["metadataCachingEnabled"] = cohort["metadataCachingEnabled"]
    for storage_metric in (
        "storageAccountDataIops",
        "storageAccountMetadataIops",
        "storageAccountThroughputMiBps",
    ):
        if storage_metric in cohort:
            cohort_base[storage_metric] = cohort[storage_metric]
    return {
        "split": True,
        "folded": False,
        "predicateId": predicate_id,
        "cohorts": [cohort_base, cohort_exc],
    }


def _cohort_metric_value(cohort: dict[str, Any], metric: str) -> float:
    if metric in cohort:
        return float(cohort[metric])
    if metric == "hostCountPerPool":
        hosts = float(cohort.get("hosts", 0))
        pools = max(1, int(cohort.get("poolCount", 1)))
        return float(cohort.get("hostsPerPool", hosts / pools))
    if metric == "sessionsPerPool":
        sessions = float(cohort.get("sessions", cohort.get("users", 0)))
        pools = max(1, int(cohort.get("poolCount", 1)))
        return float(cohort.get("sessionsPerPool", sessions / pools))
    if metric == "hostsPerStamp":
        return float(cohort.get("hosts", 0))
    if metric == "usersPerStamp":
        return float(cohort.get("users", 0))
    return float(cohort.get(metric, 0))


def evaluate_aggregate_rule(
    rule: dict[str, Any],
    cohort_or_cohorts: dict[str, Any] | list[dict[str, Any]],
) -> dict[str, Any]:
    """Evaluate a global-aggregate rule on a single cohort or summed list of cohorts."""
    cohorts = cohort_or_cohorts if isinstance(cohort_or_cohorts, list) else [cohort_or_cohorts]
    metric = rule["metric"]
    limit = float(rule["limit"])
    op = rule.get("op", "lte")

    when_media = rule.get("whenMediaTier")
    if when_media is not None:
        relevant = [c for c in cohorts if c.get("mediaTier", c.get("assignments", {}).get("mediaTier")) == when_media]
    else:
        relevant = cohorts

    when_caching = rule.get("whenMetadataCaching")
    if when_caching is not None:
        target_cache = bool(when_caching)
        relevant = [
            c
            for c in relevant
            if bool(c.get("metadataCachingEnabled", c.get("assignments", {}).get("metadataCachingEnabled", False)))
            == target_cache
        ]

    if not relevant:
        return {"ruleId": rule["id"], "metric": metric, "value": 0.0, "limit": limit, "passed": True}

    if metric in ("hostCountPerPool", "sessionsPerPool"):
        val = max(_cohort_metric_value(c, metric) for c in relevant)
    else:
        val = sum(_cohort_metric_value(c, metric) for c in relevant)

    passed = val <= limit if op == "lte" else val < limit
    return {
        "ruleId": rule["id"],
        "metric": metric,
        "value": val,
        "limit": limit,
        "passed": passed,
        "class": rule.get("class"),
        "standing": rule.get("standing"),
    }


def run_joint_estate_check(
    cohorts: list[dict[str, Any]],
    aggregate_rules: list[dict[str, Any]],
) -> dict[str, Any]:
    """Evaluate individual cohort compliance AND joint stamp/storage-account coupling."""
    cohort_results: list[dict[str, Any]] = []
    individually_pass = True
    for c in cohorts:
        c_violations: list[dict[str, Any]] = []
        for rule in aggregate_rules:
            res = evaluate_aggregate_rule(rule, c)
            if not res["passed"]:
                c_violations.append(res)
                individually_pass = False
        cohort_results.append(
            {
                "cohortId": c.get("id"),
                "passed": len(c_violations) == 0,
                "violations": c_violations,
            }
        )

    joint_violations: list[dict[str, Any]] = []
    # Group stamp rules by stampId and storage rules by storageAccountId
    stamps: dict[str, list[dict[str, Any]]] = {}
    storage_accts: dict[str, list[dict[str, Any]]] = {}
    for c in cohorts:
        stamps.setdefault(str(c.get("stampId", "stamp-1")), []).append(c)
        storage_accts.setdefault(str(c.get("storageAccountId", "sa-1")), []).append(c)

    for rule in aggregate_rules:
        metric = rule["metric"]
        if metric in ("hostsPerStamp", "usersPerStamp"):
            for stamp_id, group in sorted(stamps.items()):
                res = evaluate_aggregate_rule(rule, group)
                if not res["passed"]:
                    res["stampId"] = stamp_id
                    joint_violations.append(res)
        elif metric.startswith("storageAccount"):
            for sa_id, group in sorted(storage_accts.items()):
                res = evaluate_aggregate_rule(rule, group)
                if not res["passed"]:
                    res["storageAccountId"] = sa_id
                    joint_violations.append(res)
        else:
            for c in cohorts:
                res = evaluate_aggregate_rule(rule, c)
                if not res["passed"]:
                    res["cohortId"] = c.get("id")
                    joint_violations.append(res)

    return {
        "individuallyPass": individually_pass,
        "jointPass": len(joint_violations) == 0,
        "cohortResults": cohort_results,
        "jointViolations": joint_violations,
    }


def evaluate_cost_guard(
    total_users: int,
    exc_users: int,
    rate_snapshot: dict[str, Any],
    now_date: str | None = None,
    split_kind: str = "pooled-to-personal",
    *,
    storage_tier: str = "v1",
    iops_per_user: float = 50.0,
    throughput_mibps_per_user: float = 0.5,
) -> dict[str, Any]:
    """Price H6.4 fixed-floor Compute Delta + Storage Delta against fallback/no-split.

    Supports Provisioned v1 (``storage_tier="v1"``) and Provisioned v2 3-dimension
    billing (``storage_tier="v2-ssd"`` / ``"v2-hdd"``). Always enforces snapshot
    freshness using UTC today when ``now_date`` is omitted.
    """
    if storage_tier not in ("v1", "v2-ssd", "v2-hdd"):
        raise ValueError(
            f"Unsupported storage_tier {storage_tier!r}; expected 'v1', 'v2-ssd', or 'v2-hdd'."
        )

    common_required = (
        "d8adsV5HourlyUsd",
        "d4adsV5ProxyHourlyUsd",
        "p10OsDiskMonthlyUsd",
        "activeHoursPerMonth",
        "pooledSessionsPerHost",
        "pooledMinHosts",
        "pooledHeadroomRatio",
        "profileBaseGibPerUser",
        "profilePackingFactor",
        "snapshotDate",
        "freshnessDays",
    )
    if storage_tier == "v1":
        tier_required = ("premiumFilesV1PerGibMonthlyUsd", "filesV1MinGib")
    elif storage_tier == "v2-ssd":
        tier_required = (
            "filesV2SsdGibHourUsd",
            "filesV2SsdIopsHourUsd",
            "filesV2SsdThroughputMibpsHourUsd",
        )
    else:
        tier_required = (
            "filesV2HddGibHourUsd",
            "filesV2HddIopsHourUsd",
            "filesV2HddThroughputMibpsHourUsd",
        )

    for k in common_required + tier_required:
        if rate_snapshot.get(k) is None:
            return {
                "status": "unknown",
                "reason": f"missing-retail-rate:{k}",
                "splitKind": split_kind,
                "deltaCompMo": None,
                "deltaStorMo": None,
            }

    eff_now_date = now_date if now_date is not None else datetime.now(UTC).date().isoformat()
    try:
        snap_dt = date.fromisoformat(str(rate_snapshot["snapshotDate"]))
        cur_dt = date.fromisoformat(str(eff_now_date)[:10])
    except ValueError:
        return {
            "status": "unknown",
            "reason": "invalid-date",
            "splitKind": split_kind,
            "deltaCompMo": None,
            "deltaStorMo": None,
        }
    age_days = (cur_dt - snap_dt).days
    if age_days > int(rate_snapshot["freshnessDays"]) or age_days < 0:
        return {
            "status": "unknown",
            "reason": f"stale-retail-rate-snapshot:{age_days}d",
            "splitKind": split_kind,
            "deltaCompMo": None,
            "deltaStorMo": None,
        }

    d8_hr = float(rate_snapshot["d8adsV5HourlyUsd"])
    d4_hr = float(rate_snapshot["d4adsV5ProxyHourlyUsd"])
    p10_mo = float(rate_snapshot["p10OsDiskMonthlyUsd"])
    hours_mo = float(rate_snapshot["activeHoursPerMonth"])
    sess_per_host = float(rate_snapshot["pooledSessionsPerHost"])
    min_hosts = int(rate_snapshot["pooledMinHosts"])
    headroom = float(rate_snapshot["pooledHeadroomRatio"])
    base_gib = float(rate_snapshot["profileBaseGibPerUser"])
    pack_factor = float(rate_snapshot["profilePackingFactor"])

    if storage_tier == "v1":
        files_gib_mo = float(rate_snapshot["premiumFilesV1PerGibMonthlyUsd"])
        files_min_gib = float(rate_snapshot["filesV1MinGib"])

        def pooled_breakdown(u: int) -> tuple[int, float, float, float]:
            if u <= 0:
                return 0, 0.0, 0.0, 0.0
            hosts = max(min_hosts, math.ceil(u * (1.0 + headroom) / sess_per_host))
            comp = hosts * d8_hr * hours_mo
            prov_gib = max(files_min_gib, u * base_gib * pack_factor)
            stor = prov_gib * files_gib_mo
            return hosts, prov_gib, comp, stor
    else:
        stor_hours = float(rate_snapshot.get("storageBillableHoursPerMonth", 730.0))
        if storage_tier == "v2-ssd":
            gib_hr = float(rate_snapshot["filesV2SsdGibHourUsd"])
            iops_hr = float(rate_snapshot["filesV2SsdIopsHourUsd"])
            mibps_hr = float(rate_snapshot["filesV2SsdThroughputMibpsHourUsd"])
            v2_min_gib = float(rate_snapshot.get("filesV2SsdMinGib", 32.0))
            v2_free_iops = float(rate_snapshot.get("filesV2SsdFreeIopsBase", 3000.0))
            v2_free_mibps = float(rate_snapshot.get("filesV2SsdFreeThroughputBaseMibps", 100.0))
            v2_min_iops = 3000.0
            v2_min_mibps = 100.0
        else:
            gib_hr = float(rate_snapshot["filesV2HddGibHourUsd"])
            iops_hr = float(rate_snapshot["filesV2HddIopsHourUsd"])
            mibps_hr = float(rate_snapshot["filesV2HddThroughputMibpsHourUsd"])
            v2_min_gib = float(rate_snapshot.get("filesV2HddMinGib", 32.0))
            v2_free_iops = float(rate_snapshot.get("filesV2HddFreeIopsBase", 0.0))
            v2_free_mibps = float(rate_snapshot.get("filesV2HddFreeThroughputBaseMibps", 0.0))
            v2_min_iops = 500.0
            v2_min_mibps = 60.0

        def pooled_breakdown(u: int) -> tuple[int, float, float, float]:
            if u <= 0:
                return 0, 0.0, 0.0, 0.0
            hosts = max(min_hosts, math.ceil(u * (1.0 + headroom) / sess_per_host))
            comp = hosts * d8_hr * hours_mo
            prov_gib = max(v2_min_gib, u * base_gib * pack_factor)
            prov_iops = max(v2_min_iops, u * iops_per_user)
            prov_mibps = max(v2_min_mibps, u * throughput_mibps_per_user)
            stor = (
                prov_gib * gib_hr
                + max(0.0, prov_iops - v2_free_iops) * iops_hr
                + max(0.0, prov_mibps - v2_free_mibps) * mibps_hr
            ) * stor_hours
            return hosts, prov_gib, comp, stor

    all_pers_comp = total_users * d4_hr * hours_mo
    all_pers_stor = total_users * p10_mo
    all_pers_mo = all_pers_comp + all_pers_stor

    if split_kind == "pooled-to-personal":
        base_users = total_users - exc_users
        b_hosts, b_gib, b_comp, b_stor = pooled_breakdown(base_users)
        e_comp = exc_users * d4_hr * hours_mo
        e_stor = exc_users * p10_mo
        split_comp = b_comp + e_comp
        split_stor = b_stor + e_stor
        split_total = split_comp + split_stor
        delta_comp = round(split_comp - all_pers_comp, 2)
        delta_stor = round(split_stor - all_pers_stor, 2)
        savings = round(all_pers_mo - split_total, 2)
        savings_pct = round((savings / all_pers_mo) * 100.0, 1) if all_pers_mo > 0 else 0.0
        out: dict[str, Any] = {
            "status": "priced",
            "splitKind": split_kind,
            "totalUsers": total_users,
            "baseUsers": base_users,
            "excUsers": exc_users,
            "basePooledHosts": b_hosts,
            "baseProvisionedGib": b_gib,
            "allPersonalMo": round(all_pers_mo, 2),
            "splitMo": round(split_total, 2),
            "computeMo": round(split_comp, 2),
            "storageMo": round(split_stor, 2),
            "deltaCompMo": delta_comp,
            "deltaStorMo": delta_stor,
            "savingsVsAllPersonalMo": savings,
            "savingsVsAllPersonalPct": savings_pct,
        }
        if storage_tier != "v1":
            out["storageTier"] = storage_tier
        return out

    if split_kind == "pooled-to-pooled":
        base_users = total_users - exc_users
        s_hosts, _s_gib, s_comp, s_stor = pooled_breakdown(total_users)
        b_hosts, b_gib, b_comp, b_stor = pooled_breakdown(base_users)
        e_hosts, e_gib, e_comp, e_stor = pooled_breakdown(exc_users)
        single_total = s_comp + s_stor
        split_total = b_comp + b_stor + e_comp + e_stor
        delta_comp = round((b_comp + e_comp) - s_comp, 2)
        delta_stor = round((b_stor + e_stor) - s_stor, 2)
        penalty_total = round(delta_comp + delta_stor, 2)
        penalty_pct = round((penalty_total / single_total) * 100.0, 1) if single_total > 0 else 0.0
        out = {
            "status": "priced",
            "splitKind": split_kind,
            "totalUsers": total_users,
            "baseUsers": base_users,
            "excUsers": exc_users,
            "singleHosts": s_hosts,
            "splitHosts": b_hosts + e_hosts,
            "excProvisionedGib": e_gib,
            "singleMo": round(single_total, 2),
            "splitMo": round(split_total, 2),
            "deltaCompMo": delta_comp,
            "deltaStorMo": delta_stor,
            "totalPenaltyMo": penalty_total,
            "penaltyPct": penalty_pct,
            "fixedFloorPenaltyDisclosed": penalty_total > 0.0,
        }
        if storage_tier != "v1":
            out["storageTier"] = storage_tier
        return out

    raise ValueError(f"Unsupported split_kind: {split_kind!r}")


# ---------------------------------------------------------------------------
# T4 avd-design-philosophy/v1 Profile Loader & Coherence Gate
# ---------------------------------------------------------------------------

def _load_json_or_yaml(source: dict[str, Any] | str | Path) -> dict[str, Any]:
    if isinstance(source, dict):
        return dict(source)
    p = Path(source)
    raw = p.read_text(encoding="utf-8")
    if p.suffix.lower() == ".json":
        obj = json.loads(raw)
    else:
        obj = load_yaml_file(p)
    if not isinstance(obj, dict):
        raise ConstraintSchemaError(f"Expected object in {p}.")
    return obj


def load_philosophy_profile(
    profile_or_path: dict[str, Any] | str | Path,
    constraints_data: dict[str, Any] | None = None,
    *,
    node_budget: int = 10000,
) -> dict[str, Any]:
    """Load a T4 avd-design-philosophy/v1 profile, map all 6 stances, and run Sat() coherence."""
    profile = _load_json_or_yaml(profile_or_path)
    if profile.get("schema") != "avd-design-philosophy/v1":
        raise ConstraintSchemaError(
            f"Invalid philosophy schema {profile.get('schema')!r}; expected 'avd-design-philosophy/v1'."
        )
    profile_id = profile.get("profileId")
    if not isinstance(profile_id, str) or not profile_id.strip():
        raise ConstraintSchemaError("T4 profile requires a non-empty string 'profileId'.")

    stances = profile.get("stances", {})
    if not isinstance(stances, dict):
        raise ConstraintSchemaError("T4 profile 'stances' must be a mapping.")
    for dim, val in stances.items():
        if dim in _T4_STANCE_VALUES and val not in _T4_STANCE_VALUES[dim]:
            raise ConstraintSchemaError(
                f"Invalid T4 stance value {val!r} for {dim!r}; expected one of {sorted(_T4_STANCE_VALUES[dim])}."
            )

    declared_subs = profile.get("declaredSubstitutes", [])
    if not isinstance(declared_subs, list):
        raise ConstraintSchemaError("T4 profile 'declaredSubstitutes' must be a list.")
    compliance_overrides = profile.get("complianceOverrides", [])
    if not isinstance(compliance_overrides, list):
        raise ConstraintSchemaError("T4 profile 'complianceOverrides' must be a list.")
    extensions = profile.get("extensions", {})
    if not isinstance(extensions, dict):
        raise ConstraintSchemaError("T4 profile 'extensions' must be a mapping.")

    mapped_priors: dict[str, Any] = {}
    notes: list[str] = []

    infra = stances.get("infraPosture")
    if infra == "consumption-first":
        mapped_priors["infraPosture"] = "near-zero"
    elif infra == "perimeter-enterprise":
        mapped_priors["infraPosture"] = "enterprise"
    elif infra == "sovereign-isolated":
        mapped_priors["infraPosture"] = "enterprise"
        mapped_priors["isolationClass"] = "sovereign-usgov"

    lifecycle = stances.get("hostLifecycle")
    if lifecycle in ("ephemeral-cattle", "managed-rebuild"):
        mapped_priors["poolType"] = "pooled"
    elif lifecycle == "persistent-pet":
        mapped_priors["poolType"] = "personal"

    trust = stances.get("trustBoundary")
    if trust in ("identity-and-endpoint", "hybrid-layered"):
        mapped_priors["endpointPosture"] = "managed"
    elif trust == "network-perimeter" and "infraPosture" not in mapped_priors:
        mapped_priors["infraPosture"] = "enterprise"

    ident = stances.get("identityModel")
    if ident == "cloud-native-entra":
        mapped_priors["identityLane"] = "entra-only"
        mapped_priors["legacyAuthRequired"] = "entra-kerberos-only"
    elif ident == "hybrid-synced":
        mapped_priors["identityLane"] = "hybrid-ad"
    elif ident == "legacy-ad-ds":
        mapped_priors["identityLane"] = "hybrid-ad"
        mapped_priors["legacyAuthRequired"] = "ad-ds-ntlm-ldap"

    tooling = stances.get("toolingStrategy")
    if tooling == "floor-minimal":
        mapped_priors["licenseTier"] = "floor"
    elif tooling == "platform-native-maximize":
        mapped_priors["licenseTier"] = "e5"
    elif tooling == "best-of-breed-overlay" and not declared_subs:
        notes.append("best-of-breed-overlay declared without declaredSubstitutes entries.")

    resiliency = stances.get("resiliencyStance")
    if resiliency == "rebuild-on-demand":
        mapped_priors["availabilityClass"] = "best-effort"
    elif resiliency == "warm-standby":
        mapped_priors["availabilityClass"] = "standard-business"
    elif resiliency == "active-active":
        mapped_priors["availabilityClass"] = "multi-region-active"

    cdata = constraints_data if constraints_data is not None else load_constraints()
    hard = _hard_rules(cdata)
    domains = cdata["domains"]
    sat_status, witness = exists_completion(
        hard, domains, mapped_priors, node_budget=node_budget
    )
    mus: list[tuple[str, Any]] = []
    mcs: list[tuple[str, Any]] = []
    if sat_status == "UNSAT":
        c_prior = sorted(mapped_priors.items())
        try:
            mus = quick_xplain(hard, domains, {}, c_prior, node_budget=node_budget)
            mcs = fast_diag(hard, domains, {}, c_prior, node_budget=node_budget)
        except SatBudgetExceededError:
            sat_status = "UNKNOWN"
            mus = []
            mcs = []

    return {
        "schema": "avd-design-philosophy/v1",
        "profileId": profile_id,
        "preset": profile.get("preset"),
        "stances": dict(stances),
        "declaredSubstitutes": list(declared_subs),
        "complianceOverrides": list(compliance_overrides),
        "extensions": dict(extensions),
        "mappedPriors": mapped_priors,
        "coherenceStatus": sat_status,
        "coherenceWitness": witness,
        "mus": [[k, v] for k, v in mus],
        "mcs": [[k, v] for k, v in mcs],
        "notes": notes,
    }


# ---------------------------------------------------------------------------
# RFC 8785 JSON Canonicalization Scheme (JCS), SHA-256, & Redaction Linter
# ---------------------------------------------------------------------------

def _jcs_number(val: float) -> str:
    if isinstance(val, bool):
        raise TypeError("bool is not a JSON number")
    if isinstance(val, int):
        if abs(val) > MAX_SAFE_INT:
            raise ValueError(f"Integer {val} exceeds IEEE-754 safe integer bound (2^53 - 1).")
        return "0" if val == 0 else str(val)
    if isinstance(val, float):
        if math.isnan(val) or math.isinf(val):
            raise ValueError("Non-finite float is not valid in RFC 8785 JCS.")
        if val == 0.0:
            return "0"
        if val.is_integer():
            if abs(val) > MAX_SAFE_INT:
                raise ValueError(f"Integer {val} exceeds IEEE-754 safe integer bound (2^53 - 1).")
            return str(int(val))
        # Use shortest round-trip repr and normalize to ES6 Number.toString() (RFC 8785)
        s = repr(val)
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
    raise TypeError(f"Unsupported type for JCS number serialization: {type(val).__name__}")


def _jcs_escape_string(s: str) -> str:
    """RFC 8785 section 3.2.2 string escaping with zero Unicode normalization and lone-surrogate rejection."""
    out = ['"']
    for ch in s:
        code = ord(ch)
        if code == 0x08:
            out.append(r"\b")
        elif code == 0x09:
            out.append(r"\t")
        elif code == 0x0A:
            out.append(r"\n")
        elif code == 0x0C:
            out.append(r"\f")
        elif code == 0x0D:
            out.append(r"\r")
        elif code == 0x22:
            out.append(r"\"")
        elif code == 0x5C:
            out.append(r"\\")
        elif code < 0x20:
            out.append(f"\\u{code:04x}")
        elif 0xD800 <= code <= 0xDFFF:
            raise ValueError(f"lone UTF-16 surrogate U+{code:04X} invalid in RFC 8785 JCS")
        else:
            out.append(ch)
    out.append('"')
    return "".join(out)


def jcs_dumps(obj: Any) -> str:
    """Serialize Python primitives to RFC 8785 canonical JSON (UTF-16 key sort)."""
    if obj is None:
        return "null"
    if isinstance(obj, bool):
        return "true" if obj else "false"
    if isinstance(obj, (int, float)):
        return _jcs_number(obj)
    if isinstance(obj, str):
        return _jcs_escape_string(obj)
    if isinstance(obj, (list, tuple)):
        return "[" + ",".join(jcs_dumps(item) for item in obj) + "]"
    if isinstance(obj, dict):
        items = sorted(obj.items(), key=lambda kv: str(kv[0]).encode("utf-16-be"))
        return "{" + ",".join(f"{_jcs_escape_string(str(k))}:{jcs_dumps(v)}" for k, v in items) + "}"
    raise TypeError(f"Unsupported type for JCS serialization: {type(obj).__name__}")


def sha256_jcs(obj: Any) -> str:
    """Return lowercase SHA-256 hex digest over RFC 8785 canonical JSON."""
    return hashlib.sha256(jcs_dumps(obj).encode("utf-8")).hexdigest()


def band_user_count(count: int) -> str:
    """Map an integer user count >= 10 into a disclosure-risk-reduced sampleBand."""
    if count < 10:
        raise RedactionError(
            f"Cohort user count ({count}) is below small-cell threshold 10 and cannot be exported directly."
        )
    if count <= 25:
        return "10-25"
    if count <= 100:
        return "26-100"
    return "100+"


def _detect_ip_in_string(text: str, path: str) -> None:
    if _IPV4_RE.search(text):
        raise RedactionError(f"IPv4 address detected at {path}")
    if _IPV6_RE.search(text):
        raise RedactionError(f"IPv6 address detected at {path}")
    for raw_tok in _IP_TOKEN_SPLIT_RE.split(text):
        tok = raw_tok.strip()
        if not tok:
            continue
        if tok.startswith("[") and "]" in tok:
            tok = tok[1 : tok.index("]")]
        else:
            tok = tok.strip("[]")
        if "%" in tok:
            tok = tok.split("%", 1)[0]
        if ":" not in tok and "." not in tok:
            continue
        try:
            addr = ipaddress.ip_address(tok)
        except ValueError:
            continue
        if isinstance(addr, ipaddress.IPv6Address):
            raise RedactionError(f"IPv6 address detected at {path}")
        raise RedactionError(f"IPv4 address detected at {path}")


def lint_redaction(obj: Any, path: str = "$") -> None:
    """Fail-closed runtime redaction linter rejecting raw IDs, PII, and forbidden export fields."""
    if isinstance(obj, str):
        if _GUID_RE.search(obj):
            raise RedactionError(f"Raw GUID detected at {path}")
        if _EMAIL_RE.search(obj):
            raise RedactionError(f"Email or UPN detected at {path}")
        _detect_ip_in_string(obj, path)
        if _NETBIOS_RE.search(obj):
            raise RedactionError(f"NetBIOS DOMAIN\\user string detected at {path}")
        if _ARM_ID_RE.search(obj):
            raise RedactionError(f"ARM resource ID detected at {path}")
        if _INTERNAL_FQDN_RE.search(obj):
            raise RedactionError(f"Internal FQDN detected at {path}")
        return

    if isinstance(obj, list):
        for idx, item in enumerate(obj):
            lint_redaction(item, f"{path}[{idx}]")
        return

    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in _FORBIDDEN_EXPORT_KEYS:
                raise RedactionError(f"Forbidden raw field {k!r} present in exported artifact at {path}.{k}")
            if k == "sampleBand" and v not in VALID_SAMPLE_BANDS:
                raise RedactionError(
                    f"Invalid sampleBand {v!r} at {path}.{k}; expected one of {sorted(VALID_SAMPLE_BANDS)}"
                )
            if k == "exportedUsers" and isinstance(v, int) and v < 10:
                raise RedactionError(f"Small-cell cohort count ({v} < 10) disallowed at {path}.{k}")
            lint_redaction(str(k), f"{path}.<key:{k}>")
            lint_redaction(v, f"{path}.{k}")


# ---------------------------------------------------------------------------
# End-to-End Deterministic Interrogation Runner
# ---------------------------------------------------------------------------

def _load_default_rate_snapshot(
    *,
    catalog_path: str | Path | None = None,
    lock_path: str | Path | None = None,
    ahub_eligible_attested: bool = False,
) -> dict[str, Any]:
    """Load interrogation rate snapshot from the lockfile-verified canonical pricing catalog.

    Verifies pre-parse raw-LF SHA-256 against retail-catalog.lock.json (ADR 0074)
    and extracts the full snapshot via scripts.sizing_cost_engine.pricing.
    Defaults to non-AHUB ``windowsPaygHourly`` (fail-closed to ``None`` when absent).
    Freshness/missing-rate checks remain fail-closed inside evaluate_cost_guard().
    """
    c_path = Path(catalog_path) if catalog_path is not None else DEFAULT_PRICING_CATALOG_PATH
    l_path = Path(lock_path) if lock_path is not None else DEFAULT_PRICING_LOCK_PATH
    catalog = verify_and_load_catalog(c_path, l_path, strict_stale=False)
    return extract_interrogation_rate_snapshot(
        catalog, ahub_eligible_attested=ahub_eligible_attested
    )


def evaluate_waiver_status(
    waiver: Mapping[str, Any],
    evaluation_date: str,
) -> tuple[bool, str]:
    """Fail-closed ADR 0065 waiver activation check without unsigned ``expired`` flags."""
    if "expired" in waiver:
        return False, "unsigned-expired-field-forbidden"
    check_id = waiver.get("checkId")
    if not isinstance(check_id, str) or not _WAIVER_CHECK_ID_RE.fullmatch(check_id):
        return False, "missing-or-invalid-check-id"
    reason_code = waiver.get("reasonCode")
    if not isinstance(reason_code, str) or reason_code not in _VALID_WAIVER_REASON_CODES:
        return False, "missing-or-invalid-reason-code"
    if not isinstance(evaluation_date, str) or not _ISO_DATE_RE.fullmatch(evaluation_date):
        return False, "invalid-evaluation-date"
    try:
        eval_dt = date.fromisoformat(evaluation_date)
    except ValueError:
        return False, "invalid-evaluation-date"

    approver_role = waiver.get("approverRole")
    if not isinstance(approver_role, str) or approver_role not in _VALID_WAIVER_APPROVER_ROLES:
        return False, "missing-or-invalid-approver-role"

    approved_on = waiver.get("approvedOn")
    if not isinstance(approved_on, str) or not _ISO_DATE_RE.fullmatch(approved_on):
        return False, "missing-or-invalid-approved-on"
    try:
        approved_dt = date.fromisoformat(approved_on)
    except ValueError:
        return False, "missing-or-invalid-approved-on"

    expiry_days = waiver.get("expiryDays")
    if (
        isinstance(expiry_days, bool)
        or not isinstance(expiry_days, int)
        or expiry_days not in _VALID_WAIVER_EXPIRY_DAYS
    ):
        return False, "invalid-expiry-days"

    evidence_hash = waiver.get("evidenceHash")
    if not isinstance(evidence_hash, str) or not _SHA256_PREFIXED_RE.fullmatch(evidence_hash):
        return False, "invalid-evidence-hash"

    try:
        expires_on = approved_dt + timedelta(days=expiry_days)
    except OverflowError:
        return False, "date-overflow"

    if eval_dt < approved_dt:
        return False, "future-approved-on"
    if eval_dt > expires_on:
        return False, "expired"
    return True, "active"


def suppress_small_cohorts(
    cohorts: Sequence[Mapping[str, Any]],
) -> tuple[list[dict[str, Any]], bool]:
    """Suppress `<10`-user cohorts plus complementary cells against exact-N differencing."""
    small: list[dict[str, Any]] = []
    vis: list[dict[str, Any]] = []
    for c in cohorts:
        users = int(c.get("users", 0))
        if (
            users < 10
            or bool(c.get("smallCellIsolated"))
            or bool(c.get("suppressedBelowCellThreshold"))
        ):
            small.append(dict(c))
        else:
            vis.append(dict(c))

    if not small:
        return vis, False

    if len(small) == 1 and len(vis) >= 1:
        smallest = min(
            vis,
            key=lambda c: (int(c.get("users", 0)), str(c.get("id", c.get("cohortId", "")))),
        )
        vis.remove(smallest)

    if len(vis) <= 1:
        vis = []

    return vis, True


def run_interrogation(
    constraints_data: dict[str, Any],
    answers: dict[str, Any] | None = None,
    observed_c11: dict[str, Any] | None = None,
    philosophy_profile: dict[str, Any] | str | Path | None = None,
    subset_splits: list[dict[str, Any]] | None = None,
    ordering: str = "active-info-gain",
    cohort_users: int = 100,
    now_date: str | None = None,
    acknowledged_tensions: list[str] | None = None,
    max_repair_iterations: int = 16,
    max_leaf_cohorts: int = 8,
    *,
    ahub_eligible_attested: bool = False,
    storage_tier: str = "v1",
    node_budget: int = 10000,
    cohort_metrics: Mapping[str, Any] | None = None,
    waivers: Sequence[Mapping[str, Any]] | None = None,
) -> dict[str, Any]:
    """Execute the deterministic T6 interrogation pass and return redacted bundle JSON."""
    if max_repair_iterations < 1:
        raise ValueError("max_repair_iterations must be >= 1.")

    hard = _hard_rules(constraints_data)
    soft = _soft_rules(constraints_data)
    domains = constraints_data["domains"]
    questions = constraints_data["questions"]
    var_scopes = constraints_data.get("variableScopes", {})
    rate_snapshot = (
        constraints_data["retailRateSnapshot"]
        if "retailRateSnapshot" in constraints_data
        else _load_default_rate_snapshot(ahub_eligible_attested=ahub_eligible_attested)
    )
    agg_rules = constraints_data.get("aggregateRules", [])
    eff_now_date = now_date if now_date is not None else datetime.now(UTC).date().isoformat()

    b_bg: dict[str, Any] = dict(observed_c11 or {})
    c_prior_dict: dict[str, Any] = {}
    t4_result: dict[str, Any] | None = None
    if philosophy_profile is not None:
        t4_result = load_philosophy_profile(
            philosophy_profile, constraints_data, node_budget=node_budget
        )
        c_prior_dict = dict(t4_result["mappedPriors"])

    # Stakeholder confirmed answers (C_confirmed)
    c_confirmed: dict[str, Any] = dict(answers or {})
    retired: set[tuple[str, Any]] = set()

    # Check initial satisfiability over B_bg + C_prior + C_confirmed
    c_prior_items = [(k, v) for k, v in sorted(c_prior_dict.items()) if k not in b_bg]
    c_conf_items = [(k, v) for k, v in sorted(c_confirmed.items()) if k not in b_bg]
    c_ordered = c_prior_items + c_conf_items

    merged_known, no_dup = _assertions_to_dict(b_bg, c_ordered)
    if t4_result is not None and t4_result["coherenceStatus"] == "UNKNOWN":
        sat_status = "UNKNOWN"
    else:
        sat_status = "UNSAT"
        if no_dup:
            sat_status, _witness = exists_completion(
                hard, domains, merged_known, retired, node_budget=node_budget
            )

    # Single-pass diagnosis: do not auto-mutate stakeholder answers; exit blocked with MUS/MCS/repairs.
    diagnosis_trace: list[dict[str, Any]] = []
    if sat_status == "UNSAT":
        try:
            if _is_consistent_subset(hard, domains, b_bg, [], retired, node_budget=node_budget):
                mus = quick_xplain(
                    hard, domains, b_bg, c_ordered, retired, node_budget=node_budget
                )
                mcs = fast_diag(
                    hard, domains, b_bg, c_ordered, retired, node_budget=node_budget
                )
                repairs = propose_replacement_repairs(
                    hard, domains, b_bg, c_ordered, mcs, retired, node_budget=node_budget
                )
                diagnosis_trace.append(
                    {
                        "iteration": 1,
                        "mus": [[k, v] for k, v in mus],
                        "mcs": [[k, v] for k, v in mcs],
                        "proposedRepairs": repairs,
                    }
                )
        except SatBudgetExceededError:
            sat_status = "UNKNOWN"
            diagnosis_trace = []

    if sat_status == "UNKNOWN":
        status = "incomplete"
    elif sat_status == "UNSAT":
        status = "blocked"
    else:
        status = "aligned"

    # Question progression simulation (H6.1 trace) over provided answers
    asked_questions: list[str] = []
    gac_deduced_vars: list[str] = []
    asked_answers: dict[str, Any] = dict(b_bg)

    if sat_status == "SAT":
        if ordering in ("active-info-gain", "active-mrv"):
            pruned_init, _ = prune_domains_gac(domains, hard, asked_answers, retired)
            for v, d in sorted(pruned_init.items()):
                if v not in asked_answers and len(d) == 1:
                    gac_deduced_vars.append(v)

        for _ in range(len(questions) + 1):
            nxt = select_next_question(questions, domains, hard, asked_answers, ordering=ordering, retired=retired)
            if nxt is None:
                break
            asked_questions.append(str(nxt["id"]))
            bound_vars = nxt.get("binds", [])
            # Record provided answer or implicit unknown if omitted from scripted answers
            for bv in bound_vars:
                if bv in c_confirmed:
                    asked_answers[bv] = c_confirmed[bv]
                elif bv in c_prior_dict:
                    asked_answers[bv] = c_prior_dict[bv]
                else:
                    asked_answers[bv] = "unknown"

        if ordering in ("active-info-gain", "active-mrv"):
            pruned_final, _ = prune_domains_gac(domains, hard, asked_answers, retired)
            for v, d in sorted(pruned_final.items()):
                if v not in asked_answers and len(d) == 1 and v not in gac_deduced_vars:
                    gac_deduced_vars.append(v)

    # Apply sigma subset splits if provided
    root_cohort: dict[str, Any] = {
        "id": "cohort-root",
        "stampId": "stamp-1",
        "storageAccountId": "sa-1",
        "users": cohort_users,
        "assignments": dict(merged_known),
    }
    if cohort_metrics:
        for mk in _COHORT_METRIC_KEYS:
            if mk in cohort_metrics:
                root_cohort[mk] = cohort_metrics[mk]

    leaf_cohorts: list[dict[str, Any]] = [root_cohort]
    split_records: list[dict[str, Any]] = []
    cost_guards: list[dict[str, Any]] = []

    for split_req in subset_splits or []:
        if len(leaf_cohorts) >= max_leaf_cohorts:
            status = "incomplete"
            break
        target_id = split_req.get("cohortId", leaf_cohorts[0]["id"])
        u_sub = int(split_req["subsetUsers"])
        pred_id = str(split_req.get("predicateId", "app-multisession-incompat"))
        hard_break = bool(split_req.get("hardBreak", True))
        split_kind = str(split_req.get("splitKind", "pooled-to-personal"))
        req_storage_tier = str(split_req.get("storageTier", storage_tier))

        idx = next((i for i, c in enumerate(leaf_cohorts) if c["id"] == target_id), None)
        if idx is None:
            raise ValueError(f"Unknown cohortId {target_id!r} in subsetSplits.")
        target_cohort = leaf_cohorts.pop(idx)
        res = apply_sigma_bifurcation(
            target_cohort,
            u_sub,
            pred_id,
            hard_break=hard_break,
            retired=retired,
            variable_scopes=var_scopes,
        )
        if res["split"] and len(res["cohorts"]) == 2:
            exc_cohort = res["cohorts"][1]
            for mk in _COHORT_METRIC_KEYS:
                if mk in split_req:
                    exc_cohort[mk] = split_req[mk]
        leaf_cohorts.extend(res["cohorts"])
        split_records.append(
            {
                "parentCohortId": target_id,
                "predicateId": pred_id,
                "split": res["split"],
                "folded": res["folded"],
                "resultCohortIds": [c["id"] for c in res["cohorts"]],
            }
        )
        if res["split"] and split_kind in ("pooled-to-personal", "pooled-to-pooled"):
            cost_guards.append(
                evaluate_cost_guard(
                    total_users=int(target_cohort["users"]),
                    exc_users=u_sub,
                    rate_snapshot=rate_snapshot,
                    now_date=eff_now_date,
                    split_kind=split_kind,
                    storage_tier=req_storage_tier,
                )
            )

    # Joint estate aggregate check (sizing hosts proportionally when not supplied)
    sessions_per_host = float(rate_snapshot.get("pooledSessionsPerHost", 32))
    headroom = float(rate_snapshot.get("pooledHeadroomRatio", 0.10))
    sized_cohorts: list[dict[str, Any]] = []
    for c in leaf_cohorts:
        u = int(c["users"])
        pool_type = c.get("assignments", {}).get("poolType", "pooled")
        if "hosts" in c:
            hosts = int(c["hosts"])
        elif pool_type == "personal":
            hosts = u
        else:
            hosts = max(2, math.ceil(u * (1.0 + headroom) / sessions_per_host))
        sized = dict(c)
        sized["hosts"] = hosts
        if "poolCount" not in sized:
            sized["poolCount"] = max(1, math.ceil(hosts / 150))
        sized_cohorts.append(sized)
    joint_check = run_joint_estate_check(sized_cohorts, agg_rules)

    # Evaluate soft tensions (C_soft), joint estate violations, and conditional cost-guard tensions
    ack_set = set(acknowledged_tensions or [])
    active_tensions: list[dict[str, Any]] = []
    seen_tension_ids: set[str] = set()

    def _add_tension(
        rule_id: str,
        *,
        resolutions: list[str] | None = None,
        claims: list[str] | None = None,
        source: str | None = None,
    ) -> None:
        if rule_id in seen_tension_ids:
            return
        seen_tension_ids.add(rule_id)
        entry: dict[str, Any] = {
            "ruleId": rule_id,
            "acknowledged": rule_id in ack_set,
            "resolutions": list(resolutions or []),
            "claims": list(claims or []),
        }
        if source is not None:
            entry["source"] = source
        active_tensions.append(entry)

    for rule in soft:
        if eval_k3(rule["when"], merged_known) == "T":
            _add_tension(
                rule["id"],
                resolutions=list(rule.get("resolutions", [])),
                claims=list(rule.get("claims", [])),
            )

    for viol in joint_check.get("jointViolations", []):
        v_class = viol.get("class")
        if v_class in ("infeasible", "ineligible") and status != "incomplete":
            status = "blocked"
        elif v_class == "tension":
            _add_tension(
                str(viol["ruleId"]),
                resolutions=[
                    f"Keep {viol.get('metric')} ({viol.get('value')}) within limit {viol.get('limit')}."
                ],
                claims=["gap:scale-and-sharding"],
                source="joint-estate-check",
            )

    for cg in cost_guards:
        cg_kind = cg.get("splitKind")
        cg_status = cg.get("status")
        if cg_kind == "pooled-to-pooled" and (
            cg_status == "unknown" or cg.get("fixedFloorPenaltyDisclosed") is True
        ):
            _add_tension(
                "pooled-split-floor-penalty",
                resolutions=[
                    "Acknowledge fixed-floor penalty on pooled-to-pooled split or refresh retail rate snapshot."
                ],
                claims=["ref:t6#h64-cost-guard"],
                source="cost-guard",
            )
        elif cg_kind == "pooled-to-personal" and (
            cg_status == "unknown" or float(cg.get("savingsVsAllPersonalMo") or 0) <= 0
        ):
            _add_tension(
                "pooled-to-personal-cost-jump",
                resolutions=[
                    "Review pooled-to-personal cost guard outcome or refresh retail rate snapshot."
                ],
                claims=["ref:t6#h64-cost-guard"],
                source="cost-guard",
            )

    blockers: list[dict[str, Any]] = []
    for q in questions:
        if not q.get("loadBearing"):
            continue
        if eval_k3(q.get("guard"), asked_answers) == "F":
            continue
        for bv in q.get("binds", []):
            val = asked_answers.get(bv, "unknown")
            if _is_missing_or_epistemic(val) and bv not in gac_deduced_vars:
                blockers.append(
                    {
                        "var": bv,
                        "questionId": q["id"],
                        "epistemicState": val if val in EPISTEMIC_STATES else "unknown",
                    }
                )

    if status == "aligned" and blockers:
        status = "aligned-with-blockers"

    visible_sized_cohorts, has_suppressed = suppress_small_cohorts(sized_cohorts)
    exported_cost_guards = (
        [
            {
                "status": cg.get("status"),
                "splitKind": cg.get("splitKind"),
                "redactedBelowCellThreshold": True,
            }
            for cg in cost_guards
        ]
        if has_suppressed
        else cost_guards
    )
    exported_cohorts = [
        {
            "cohortId": c["id"],
            "stampId": c.get("stampId", "stamp-1"),
            "poolType": c.get("assignments", {}).get("poolType", "pooled"),
            "sampleBand": band_user_count(int(c["users"])),
        }
        for c in visible_sized_cohorts
    ]

    vis_cohort_ids = {c["cohortId"] for c in exported_cohorts}
    vis_stamp_ids = {c["stampId"] for c in exported_cohorts}
    active_visible_waivers: list[dict[str, Any]] = []
    if waivers and visible_sized_cohorts:
        for w in waivers:
            is_active, _reason = evaluate_waiver_status(w, eff_now_date)
            if not is_active:
                continue
            scope_id = str(w.get("scopeId") or "")
            in_scope = (
                scope_id.startswith("est-")
                or (scope_id.startswith("sub-") and scope_id in vis_stamp_ids)
                or (scope_id.startswith("hp-") and scope_id in vis_cohort_ids)
            )
            if not in_scope:
                continue
            proj: dict[str, Any] = {
                "checkId": w["checkId"],
                "scopeId": scope_id,
                "reasonCode": w["reasonCode"],
                "expiryDays": w["expiryDays"],
                "evidenceHash": w["evidenceHash"],
            }
            if "compensatingControlClass" in w:
                proj["compensatingControlClass"] = w["compensatingControlClass"]
            active_visible_waivers.append(proj)
    sorted_visible_waivers = sorted(active_visible_waivers, key=jcs_dumps)

    resolved_scope_vectors = [
        {
            "cohortId": c["id"],
            "poolType": c.get("assignments", {}).get("poolType", "pooled"),
            "sampleBand": band_user_count(int(c["users"])),
            "assignments": {
                k: v
                for k, v in sorted((c.get("assignments") or {}).items())
                if not _is_missing_or_epistemic(v)
            },
        }
        for c in visible_sized_cohorts
    ]
    sorted_visible_vectors = sorted(resolved_scope_vectors, key=jcs_dumps)

    result: dict[str, Any] = {
        "schema": "avd-interrogation-bundle/v2",
        "status": status,
        "orderingMode": ordering,
        "satStatus": sat_status,
        "askedCount": len(asked_questions),
        "askedQuestions": asked_questions,
        "gacDeducedVars": sorted(gac_deduced_vars),
        "diagnosis": diagnosis_trace,
        "splits": split_records,
        "costGuards": exported_cost_guards,
        "jointEstateCheck": joint_check,
        "activeTensions": active_tensions,
        "discoveryBlockers": blockers,
        "hasSuppressedSmallCohorts": has_suppressed,
        "cohorts": exported_cohorts,
    }
    if t4_result is not None:
        result["philosophyProfile"] = {
            "profileId": t4_result["profileId"],
            "preset": t4_result.get("preset"),
            "coherenceStatus": t4_result["coherenceStatus"],
            "declaredSubstitutes": t4_result["declaredSubstitutes"],
            "complianceOverrides": t4_result["complianceOverrides"],
            "extensions": t4_result["extensions"],
        }

    fingerprint_payload = {
        "activeWaivers": sorted_visible_waivers,
        "resolvedScopeVectors": sorted_visible_vectors,
    }
    result["designFingerprint"] = f"sha256:{sha256_jcs(fingerprint_payload)}"
    lint_redaction(result)
    return result


def _ensure_sha256_prefixed(digest: str) -> str:
    cleaned = str(digest).strip().lower()
    if cleaned.startswith("sha256:"):
        return cleaned
    return f"sha256:{cleaned}"


def _derive_cost_guard_outcome(bundle: Mapping[str, Any]) -> str:
    explicit = bundle.get("costGuardOutcome")
    if isinstance(explicit, str) and explicit in ("positive", "non-positive", "unknown"):
        return explicit

    guards = bundle.get("costGuards") or []
    if guards:
        if any(isinstance(g, Mapping) and g.get("status") == "unknown" for g in guards):
            return "unknown"
        for g in guards:
            if not isinstance(g, Mapping):
                continue
            if g.get("fixedFloorPenaltyDisclosed") or float(g.get("totalPenaltyMo") or 0) > 0:
                return "non-positive"
            if g.get("splitKind") == "pooled-to-personal" and float(g.get("savingsVsAllPersonalMo") or 0) <= 0:
                return "non-positive"
        if not any(isinstance(g, Mapping) and g.get("redactedBelowCellThreshold") for g in guards):
            return "positive"

    status = str(bundle.get("status") or "")
    if status in ("blocked", "incomplete", "unsupported-environment"):
        return "unknown"
    joint_pass = bool((bundle.get("jointEstateCheck") or {}).get("jointPass", True))
    unacked_tensions = any(
        isinstance(t, Mapping) and not bool(t.get("acknowledged", False))
        for t in (bundle.get("activeTensions") or [])
    )
    if status == "aligned" and joint_pass and not unacked_tensions:
        return "positive"
    return "non-positive"


def build_intake_from_bundle(
    bundle: Mapping[str, Any],
    *,
    estate: str = "est-00000001",
    answered_on: str | None = None,
    version: str = "v2",
    allow_lossy_v1: bool = False,
    residency_required: bool = False,
    residency_regions: Sequence[str] = (),
    preferred_regions: Sequence[str] = (),
    existing_hub: str = "none",
    working_hours: Mapping[str, Any] | None = None,
    use_cases: Sequence[str] = (),
    identity_constraints: str = "undecided",
    cloud: str = "",
    waivers: Sequence[Mapping[str, Any]] = (),
    control_substitutes: Sequence[Mapping[str, Any]] = (),
    answers: Mapping[str, Any] | None = None,
    constraints_data: Mapping[str, Any] | None = None,
    philosophy_priors: Mapping[str, Any] | None = None,
    cost_guard_outcome: str | None = None,
    rule_set_sha256: str | None = None,
) -> dict[str, Any]:
    """Convert a redacted T6 interrogation bundle (v1 or v2) into C19 avd-intake/v2 (default) or avd-intake/v1."""
    lint_redaction(bundle)
    if version not in ("v1", "v2"):
        raise ValueError(f"unsupported intake version {version!r}")

    bundle_schema = str(bundle.get("schema") or "")
    if bundle_schema not in ("avd-interrogation-bundle/v1", "avd-interrogation-bundle/v2"):
        raise ValueError(f"unsupported bundle schema {bundle_schema!r}")

    if not _V2_ESTATE_RE.fullmatch(estate):
        raise ValueError(f"invalid estate pseudonym {estate!r}; expected est-[0-9a-z]{{4,12}}")

    eff_answered_on = answered_on or datetime.now(UTC).date().isoformat()
    if not _ISO_DATE_RE.fullmatch(eff_answered_on):
        raise ValueError(f"invalid answered_on date {eff_answered_on!r}; expected YYYY-MM-DD")
    date.fromisoformat(eff_answered_on)

    if existing_hub not in _VALID_C19_EXISTING_HUBS:
        raise ValueError(f"invalid existing_hub {existing_hub!r}; expected one of {sorted(_VALID_C19_EXISTING_HUBS)}")

    cohorts_list = list(bundle.get("cohorts") or [])
    if "hasSuppressedSmallCohorts" in bundle:
        has_suppressed = bool(bundle.get("hasSuppressedSmallCohorts"))
    elif "suppressedSmallCohortCount" in bundle:
        has_suppressed = int(bundle.get("suppressedSmallCohortCount") or 0) > 0
    else:
        has_suppressed = any(
            isinstance(ch, Mapping) and (bool(ch.get("smallCellIsolated")) or bool(ch.get("suppressedBelowCellThreshold")))
            for ch in cohorts_list
        )

    if bundle_schema == "avd-interrogation-bundle/v2":
        for d in bundle.get("decisions") or []:
            if isinstance(d, Mapping) and d.get("source") == "llm-proposed" and d.get("confirmed") is not True:
                raise ValueError("bundle contains unconfirmed llm-proposed decision")

    if version == "v1":
        if has_suppressed:
            raise ValueError("Refusing lossy avd-intake/v1 conversion when hasSuppressedSmallCohorts is true")
        if not _STRICT_V1_ESTATE_RE.fullmatch(estate):
            raise ValueError(
                f"Refusing lossy v1 conversion: estate {estate!r} is incompatible with avd-intake/v1 8-hex estateId"
            )
        for col_name in ("cohorts", "decisions", "conflicts", "blockers"):
            for item in bundle.get(col_name) or []:
                if not isinstance(item, Mapping):
                    continue
                cid = str(item.get("cohortId") or "")
                if cid and not _STRICT_V1_SCOPE_RE.fullmatch(cid):
                    raise ValueError(
                        f"Refusing lossy v1 conversion: cohortId {cid!r} is incompatible with avd-intake/v1 8-hex scopeId"
                    )
        if not allow_lossy_v1 and (bundle_schema == "avd-interrogation-bundle/v2" or use_cases or control_substitutes):
            raise ValueError("Refusing lossy v2 -> v1 conversion without allow_lossy_v1=True")

    stamp_by_cohort: dict[str, str] = {}
    distinct_stamps: list[str] = []
    for ch in cohorts_list:
        if isinstance(ch, Mapping) and ch.get("cohortId") and ch.get("stampId"):
            cid_s = str(ch["cohortId"])
            sid_s = str(ch["stampId"])
            stamp_by_cohort[cid_s] = sid_s
            if sid_s not in distinct_stamps:
                distinct_stamps.append(sid_s)

    scope_decls: dict[str, dict[str, Any]] = {}
    top: dict[str, Any] = {}
    host_agents: list[str] = []
    valid_scope_set = set(_VALID_C19_SCOPE_FIELDS)
    valid_top_set = set(_VALID_C19_TOP_FIELDS)
    scope_re = _STRICT_V1_SCOPE_RE if version == "v1" else _V2_SCOPE_RE

    # 1. Extract decisions[] (avd-assess bundle compatibility)
    for d in bundle.get("decisions") or []:
        if not isinstance(d, Mapping):
            continue
        val = d.get("value")
        if _is_missing_or_epistemic(val):
            continue
        field_str = str(d.get("field") or "")
        parts = field_str.split(".")
        prefix = parts[0] if len(parts) > 1 else "hp"
        leaf = parts[-1]
        cid = str(d.get("cohortId") or "")
        if leaf == "identityLane" and val in _VALID_C19_IDENTITY_LANES:
            identity_constraints = str(val)
            continue
        if leaf == "cloud" and val in ("commercial", "usgov"):
            cloud = str(val)
            continue
        if leaf == "hostAgent" and val in _VALID_C19_HOST_AGENTS and str(val) not in host_agents:
            host_agents.append(str(val))
            continue
        if leaf in valid_scope_set:
            if prefix == "est":
                target_scope_id = estate
                if not (target_scope_id.startswith("est-") and scope_re.fullmatch(target_scope_id)):
                    continue
            elif prefix == "sub":
                if cid in stamp_by_cohort:
                    target_scope_id = stamp_by_cohort[cid]
                elif cid.startswith("sub-") and scope_re.fullmatch(cid):
                    target_scope_id = cid
                elif len(distinct_stamps) == 1:
                    target_scope_id = distinct_stamps[0]
                else:
                    continue
                if not (target_scope_id.startswith("sub-") and scope_re.fullmatch(target_scope_id)):
                    continue
            elif prefix == "hp":
                target_scope_id = cid
                if not (target_scope_id.startswith("hp-") and scope_re.fullmatch(target_scope_id)):
                    continue
            else:
                continue
            scope_decls.setdefault(target_scope_id, {"scopeId": target_scope_id})[leaf] = val
            top.setdefault(leaf, val)

    # 2. Extract T6 philosophy priors and stakeholder answers (avd-ops run_interrogation compatibility)
    merged_inputs: dict[str, Any] = {}
    if isinstance(philosophy_priors, Mapping):
        merged_inputs.update(philosophy_priors)
    if isinstance(answers, Mapping):
        merged_inputs.update(answers)

    for k, val in merged_inputs.items():
        if _is_missing_or_epistemic(val):
            continue
        if k == "identityLane" and identity_constraints == "undecided" and val in _VALID_C19_IDENTITY_LANES:
            identity_constraints = str(val)
        elif k == "cloud" and not cloud and val in ("commercial", "usgov"):
            cloud = str(val)
        elif k == "hostAgent" and val in _VALID_C19_HOST_AGENTS and str(val) not in host_agents:
            host_agents.append(str(val))
        elif k in valid_top_set:
            if k == "profileStorageType" and val == "azureFiles":
                top.setdefault(k, "azure-files")
            else:
                top.setdefault(k, val)

    if "profileSolution" not in top and merged_inputs.get("profileAuth") in ("aadkerb", "ad-ds-smb"):
        top["profileSolution"] = "fslogix"
    if "profileStorageType" not in top and top.get("profileSolution") == "fslogix":
        if merged_inputs.get("bcdrModel") == "anf-crr":
            top["profileStorageType"] = "anf"
        else:
            top["profileStorageType"] = "azure-files"
    if "complianceProfile" not in top and top.get("isolationClass") == "regulated-itar-cui":
        top["complianceProfile"] = "itar-cui"

    wh = dict(working_hours) if working_hours else {
        "start": "08:00",
        "end": "17:00",
        "days": ["Mon", "Tue", "Wed", "Thu", "Fri"],
        "timeZone": "UTC",
    }
    intake: dict[str, Any] = {
        "schema": "avd-intake/v2" if version == "v2" else "avd-intake/v1",
        "estate": estate,
        "answeredOn": eff_answered_on,
        "residency": {
            "required": bool(residency_required),
            "regions": list(residency_regions) if residency_required else [],
        },
        "preferredRegions": list(preferred_regions),
        "existingHub": existing_hub,
        "identityConstraints": identity_constraints,
        "workingHours": wh,
    }
    if cloud in ("commercial", "usgov"):
        intake["cloud"] = cloud
    for k in _VALID_C19_TOP_FIELDS:
        if k in top:
            intake[k] = top[k]
    if host_agents:
        intake["hostAgents"] = host_agents
    if scope_decls:
        intake["scopeDeclarations"] = list(scope_decls.values())
    visible_cohorts: list[Mapping[str, Any]] = []
    suppressed_stubs: list[Mapping[str, Any]] = []
    for ch in cohorts_list:
        if not isinstance(ch, Mapping):
            continue
        is_stub = bool(ch.get("smallCellIsolated")) or bool(ch.get("suppressedBelowCellThreshold"))
        if is_stub:
            suppressed_stubs.append(ch)
        elif ch.get("sampleBand") in VALID_SAMPLE_BANDS:
            visible_cohorts.append(ch)

    if has_suppressed:
        if len(suppressed_stubs) == 1 and len(visible_cohorts) >= 2:
            smallest = min(
                visible_cohorts,
                key=lambda ch: (
                    _SAMPLE_BAND_ORDER[str(ch["sampleBand"])],
                    str(ch.get("cohortId") or ""),
                ),
            )
            visible_cohorts.remove(smallest)
        if len(visible_cohorts) <= 1:
            visible_cohorts = []

    if waivers:
        vis_cohorts = {str(ch.get("cohortId") or "") for ch in visible_cohorts}
        vis_stamps = {str(ch.get("stampId") or "") for ch in visible_cohorts}
        validated_waivers: list[dict[str, Any]] = []
        for w in waivers:
            if not isinstance(w, Mapping):
                raise TypeError("Each waiver entry must be a mapping.")
            if "expired" in w:
                raise ValueError("Unsigned 'expired' boolean field is forbidden on C19 waivers.")
            check_id = w.get("checkId")
            if not isinstance(check_id, str) or not _WAIVER_CHECK_ID_RE.fullmatch(check_id):
                raise ValueError(f"Invalid waiver checkId {check_id!r}.")
            reason_code = w.get("reasonCode")
            if not isinstance(reason_code, str) or reason_code not in _VALID_WAIVER_REASON_CODES:
                raise ValueError(f"Invalid waiver reasonCode {reason_code!r}.")
            expiry_days = w.get("expiryDays")
            if (
                isinstance(expiry_days, bool)
                or not isinstance(expiry_days, int)
                or expiry_days not in _VALID_WAIVER_EXPIRY_DAYS
            ):
                raise ValueError(f"Invalid waiver expiryDays {expiry_days!r}.")
            evidence_hash = w.get("evidenceHash")
            if not isinstance(evidence_hash, str) or not _SHA256_PREFIXED_RE.fullmatch(evidence_hash):
                raise ValueError(f"Invalid waiver evidenceHash {evidence_hash!r}.")

            if "approvedOn" in w:
                is_active, reason = evaluate_waiver_status(w, eff_answered_on)
                if not is_active and reason in (
                    "expired",
                    "future-approved-on",
                    "date-overflow",
                    "missing-or-invalid-approved-on",
                ):
                    continue

            if has_suppressed:
                scope_id = str(w.get("scopeId") or "")
                in_vis_scope = bool(vis_cohorts) and (
                    scope_id.startswith("est-")
                    or (scope_id.startswith("sub-") and scope_id in vis_stamps)
                    or (scope_id.startswith("hp-") and scope_id in vis_cohorts)
                )
                if not in_vis_scope:
                    continue

            w_out = dict(w)
            if version == "v2":
                w_out.pop("approverRole", None)
                w_out.pop("approvedOn", None)
            validated_waivers.append(w_out)
        if validated_waivers:
            intake["waivers"] = validated_waivers

    if version == "v2":
        if use_cases:
            intake["useCases"] = list(dict.fromkeys(use_cases))
        exported_bands = [
            str(ch["sampleBand"])
            for ch in visible_cohorts
            if ch.get("sampleBand") in VALID_SAMPLE_BANDS
        ]
        if exported_bands:
            intake["sampleBand"] = exported_bands[0]
        intake["hasSuppressedSmallCohorts"] = has_suppressed
        if control_substitutes:
            intake["controlSubstitutes"] = [dict(cs) for cs in control_substitutes]

        design_fp_raw = bundle.get("designFingerprint")
        if isinstance(design_fp_raw, str) and design_fp_raw:
            design_fp = _ensure_sha256_prefixed(design_fp_raw)
            if not _SHA256_PREFIXED_RE.fullmatch(design_fp):
                raise ValueError(f"invalid designFingerprint {design_fp_raw!r}")
            raw_ruleset = rule_set_sha256 or bundle.get("ruleSetSha256")
            if raw_ruleset:
                ruleset_sha = _ensure_sha256_prefixed(str(raw_ruleset))
            elif constraints_data is not None:
                ruleset_sha = _ensure_sha256_prefixed(sha256_jcs(dict(constraints_data)))
            else:
                ruleset_sha = _ensure_sha256_prefixed(
                    hashlib.sha256(DEFAULT_CONSTRAINTS_PATH.read_bytes()).hexdigest()
                )
            if not _SHA256_PREFIXED_RE.fullmatch(ruleset_sha):
                raise ValueError(f"invalid ruleSetSha256 {ruleset_sha!r}")

            eff_cg = cost_guard_outcome or _derive_cost_guard_outcome(bundle)
            intake["interrogation"] = {
                "ruleSetSha256": ruleset_sha,
                "designFingerprint": design_fp,
                "status": str(bundle["status"]),
                "costGuardOutcome": eff_cg,
            }

    lint_redaction(intake)
    return intake


# ---------------------------------------------------------------------------
# Offline H6.1 & H6.4 Deterministic Sweeps
# ---------------------------------------------------------------------------

def _h61_archetypes() -> list[dict[str, Any]]:
    base = {
        "cloud": "commercial",
        "isolationClass": "standard",
        "hostPlacement": "azure",
        "connectivity": "connected",
        "poolType": "pooled",
        "identityLane": "entra-only",
        "legacyAuthRequired": "none",
        "licenseSku": "m365-e3",
        "hasWindowsClientAddOn": False,
        "desktopOfficeDeployed": True,
        "licenseTier": "floor",
        "infraPosture": "near-zero",
        "availabilityClass": "best-effort",
        "hostAgent": "none",
        "cloudOnlyServiceEnabled": False,
        "sharesBoundaryWithStandard": False,
        "gpuVendor": "none",
        "maxSessionLimit": 25,
        "sentinelGrantMisuseDetected": False,
        "appMultiSessionCompat": "compatible",
        "endpointPosture": "managed",
        "mediaTier": "ssd",
        "externalB2B": False,
        "profileAuth": "aadkerb",
        "bcdrModel": "cloud-cache",
        "usbRedirection": "disabled",
        "clipboardRedirection": "disabled",
        "scpEnabled": "disabled",
        "intuneMamByod": "enabled",
        "regulatedData": False,
        "clientType": "windows-app",
        "delivery": "desktop",
    }
    variants = [
        {},
        {"licenseSku": "m365-e5", "licenseTier": "e5", "infraPosture": "enterprise", "availabilityClass": "standard-business"},
        {"licenseSku": "m365-e7", "licenseTier": "e7", "poolType": "personal", "hostAgent": "sse-ztna-client", "bcdrModel": "asr"},
        {"cloud": "usgov", "isolationClass": "sovereign-usgov", "identityLane": "hybrid-ad", "profileAuth": "ad-ds-smb", "infraPosture": "enterprise"},
        {"externalB2B": True, "identityLane": "entra-only", "profileAuth": "aadkerb"},
        {"regulatedData": True, "endpointPosture": "byod", "scpEnabled": "enabled", "clientType": "mobile-app", "intuneMamByod": "enabled"},
        {"appMultiSessionCompat": "incompatible", "poolType": "personal", "bcdrModel": "asr"},
        {"gpuVendor": "nvidia", "maxSessionLimit": 25, "licenseSku": "m365-e5", "licenseTier": "e5"},
        {"hostPlacement": "azure-local", "connectivity": "connected", "identityLane": "hybrid-ad", "profileAuth": "ad-ds-smb"},
        {"isolationClass": "cleanroom", "cloudOnlyServiceEnabled": False, "sharesBoundaryWithStandard": False, "infraPosture": "enterprise"},
        {"licenseSku": "m365-f3", "desktopOfficeDeployed": False},
        {"licenseSku": "m365-f1", "hasWindowsClientAddOn": True},
    ]
    out: list[dict[str, Any]] = []
    for idx in range(24):
        v = dict(base)
        v.update(variants[idx % len(variants)])
        if idx >= 12:
            v["delivery"] = "remoteapp" if idx % 2 == 0 else "desktop"
            v["mediaTier"] = "hdd" if idx % 3 == 0 else "ssd"
        out.append(v)
    return out


def _median(vals: list[int]) -> float:
    s = sorted(vals)
    n = len(s)
    mid = n // 2
    if n % 2 == 1:
        return float(s[mid])
    return (s[mid - 1] + s[mid]) / 2.0


def run_h61_sweep(constraints_data: dict[str, Any]) -> dict[str, Any]:
    """Run deterministic H6.1 4-mode pruning sweep over 24 archetypes x 3 unknown rates."""
    hard = _hard_rules(constraints_data)
    domains = constraints_data["domains"]
    questions = constraints_data["questions"]
    archetypes = _h61_archetypes()
    all_vars = sorted(domains.keys())
    modes = ("flat-exhaustive", "static-guarded", "active-info-gain", "active-mrv")
    rates = (0.0, 0.20, 0.40)
    results_by_rate: dict[str, Any] = {}
    deductions_total = 0
    deductions_verified = 0

    for rate in rates:
        mode_counts: dict[str, list[int]] = {m: [] for m in modes}
        k_unk = round(len(all_vars) * rate)
        for a_idx, arch in enumerate(archetypes):
            unk_vars = {all_vars[(a_idx * 5 + j * 3) % len(all_vars)] for j in range(k_unk)}
            scenario_answers = {
                k: ("unknown" if k in unk_vars else v) for k, v in arch.items()
            }
            for mode in modes:
                asked = 0
                cur_ans: dict[str, Any] = {}
                for _ in range(len(questions) + 1):
                    q = select_next_question(questions, domains, hard, cur_ans, ordering=mode)
                    if q is None:
                        break
                    asked += 1
                    for bv in q["binds"]:
                        cur_ans[bv] = scenario_answers[bv]
                mode_counts[mode].append(asked)

                if mode in ("active-info-gain", "active-mrv"):
                    pruned, ok = prune_domains_gac(domains, hard, cur_ans)
                    assert ok
                    for var, dom in pruned.items():
                        if var not in cur_ans and len(dom) == 1:
                            deductions_total += 1
                            forced_other = [x for x in domains[var] if x != dom[0]]
                            all_bad = True
                            for alt in forced_other:
                                trial = dict(cur_ans)
                                trial[var] = alt
                                st, _ = exists_completion(hard, domains, trial)
                                if st == "SAT":
                                    all_bad = False
                                    break
                            if all_bad:
                                deductions_verified += 1

        flat_med = _median(mode_counts["flat-exhaustive"])
        stat_med = _median(mode_counts["static-guarded"])
        ig_med = _median(mode_counts["active-info-gain"])
        mrv_med = _median(mode_counts["active-mrv"])
        results_by_rate[f"{int(rate * 100)}%"] = {
            "flatMedian": flat_med,
            "staticMedian": stat_med,
            "activeInfoGainMedian": ig_med,
            "activeMrvMedian": mrv_med,
            "igReductionVsFlatPct": round((flat_med - ig_med) / flat_med * 100.0, 1),
            "igReductionVsStaticPct": round((stat_med - ig_med) / stat_med * 100.0, 1),
        }

    return {
        "schema": "avd-ops-h61-sweep/v1",
        "archetypes": len(archetypes),
        "deductionsTotal": deductions_total,
        "deductionsVerified": deductions_verified,
        "rates": results_by_rate,
    }


def run_h64_sweep(
    constraints_data: dict[str, Any],
    *,
    ahub_eligible_attested: bool = True,
    now_date: str | None = None,
    storage_tier: str = "v1",
) -> dict[str, Any]:
    """Run deterministic H6.4 cost-guard sweep (Sweep 4A + Sweep 4B).

    Defaults ``ahub_eligible_attested=True`` because the H6.4 thesis sweep models
    AVD-entitled base compute (``ahbHourly``) on ``centralus``.
    """
    snap = (
        constraints_data["retailRateSnapshot"]
        if "retailRateSnapshot" in constraints_data
        else _load_default_rate_snapshot(ahub_eligible_attested=ahub_eligible_attested)
    )
    sizes = (20, 50, 100, 250, 500, 1000)
    fractions = (0.02, 0.05, 0.10, 0.15, 0.25, 0.40, 0.50)
    sweep_4a: list[dict[str, Any]] = []
    for n in sizes:
        for f in fractions:
            u_exc = max(1, round(n * f))
            res = evaluate_cost_guard(
                n,
                u_exc,
                snap,
                now_date=now_date,
                split_kind="pooled-to-personal",
                storage_tier=storage_tier,
            )
            res["fraction"] = f
            sweep_4a.append(res)

    sweep_4b: list[dict[str, Any]] = []
    for u_sub in (2, 5, 10, 15, 25, 40, 64):
        res = evaluate_cost_guard(
            200,
            u_sub,
            snap,
            now_date=now_date,
            split_kind="pooled-to-pooled",
            storage_tier=storage_tier,
        )
        sweep_4b.append(res)

    return {
        "schema": "avd-ops-h64-sweep/v1",
        "snapshotId": snap.get("snapshotId"),
        "sweep4a": sweep_4a,
        "sweep4b": sweep_4b,
    }


# ---------------------------------------------------------------------------
# CLI Entrypoint
# ---------------------------------------------------------------------------

def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="T6 deterministic AVD design interrogation engine (stdlib-only, $0 offline)."
    )
    parser.add_argument("--constraints", default=str(DEFAULT_CONSTRAINTS_PATH), help="Path to constraints.yaml")
    parser.add_argument("--philosophy", default=None, help="Optional T4 avd-design-philosophy/v1 JSON/YAML file")
    parser.add_argument("--answers", default=None, help="Optional JSON file of stakeholder answers")
    parser.add_argument("--subset-splits", default=None, help="Optional JSON file of sigma subset split requests")
    parser.add_argument(
        "--ordering",
        default="active-info-gain",
        choices=("active-info-gain", "active-mrv", "static-guarded", "flat-exhaustive"),
        help="Question ordering heuristic (H6.1)",
    )
    parser.add_argument("--cohort-users", type=int, default=100, help="Root cohort user count (default: 100)")
    parser.add_argument("--now", default=None, help="Current ISO date (YYYY-MM-DD) for retail snapshot freshness")
    parser.add_argument("--out", default=None, help="Optional path to write canonical JSON output")
    parser.add_argument("--out-intake", default=None, help="Optional path to write C19 avd-intake/v2 JSON output")
    parser.add_argument("--estate", default="est-00000001", help="Estate pseudonym (est-...) for --out-intake")
    parser.add_argument("--answered-on", default=None, help="ISO date (YYYY-MM-DD) for --out-intake")
    parser.add_argument(
        "--existing-hub",
        default="none",
        choices=("none", "azure-hub", "vwan", "other"),
        help="Existing network hub posture for --out-intake",
    )
    parser.add_argument(
        "--preferred-regions",
        default=None,
        help="Comma-separated preferred Azure regions for --out-intake",
    )
    parser.add_argument(
        "--ahub-eligible-attested",
        action="store_true",
        help="Attest eligible Windows client license for AHUB (ahbHourly) VM rates",
    )
    parser.add_argument(
        "--storage-tier",
        default="v1",
        choices=("v1", "v2-ssd", "v2-hdd"),
        help="Azure Files billing model for cost-guard evaluation (default: v1)",
    )
    parser.add_argument("--h61-sweep", action="store_true", help="Run H6.1 4-mode pruning sweep")
    parser.add_argument("--h64-sweep", action="store_true", help="Run H6.4 cost-guard sweep")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_arg_parser()
    args = parser.parse_args(argv)
    cdata = load_constraints(args.constraints)

    answers_obj: dict[str, Any] | None = None
    if args.h61_sweep:
        output = run_h61_sweep(cdata)
    elif args.h64_sweep:
        output = run_h64_sweep(
            cdata,
            now_date=args.now,
            storage_tier=args.storage_tier,
        )
    else:
        if args.answers:
            answers_obj = json.loads(Path(args.answers).read_text(encoding="utf-8"))
        splits_obj: list[dict[str, Any]] | None = None
        if args.subset_splits:
            splits_obj = json.loads(Path(args.subset_splits).read_text(encoding="utf-8"))
        output = run_interrogation(
            constraints_data=cdata,
            answers=answers_obj,
            philosophy_profile=args.philosophy,
            subset_splits=splits_obj,
            ordering=args.ordering,
            cohort_users=args.cohort_users,
            now_date=args.now,
            ahub_eligible_attested=args.ahub_eligible_attested,
            storage_tier=args.storage_tier,
        )

    if args.out_intake:
        if args.h61_sweep or args.h64_sweep:
            raise SystemExit("--out-intake cannot be combined with --h61-sweep or --h64-sweep.")
        philosophy_priors: dict[str, Any] | None = None
        if args.philosophy:
            philosophy_priors = load_philosophy_profile(args.philosophy, cdata).get("mappedPriors")
        pref_regions = (
            [r.strip() for r in args.preferred_regions.split(",") if r.strip()]
            if args.preferred_regions
            else []
        )
        intake_obj = build_intake_from_bundle(
            output,
            estate=args.estate,
            answered_on=args.answered_on or args.now,
            existing_hub=args.existing_hub,
            preferred_regions=pref_regions,
            answers=answers_obj,
            constraints_data=cdata,
            philosophy_priors=philosophy_priors,
        )
        intake_rendered = json.dumps(intake_obj, indent=2, sort_keys=True) + "\n"
        intake_path = Path(args.out_intake)
        intake_path.parent.mkdir(parents=True, exist_ok=True)
        intake_path.write_text(intake_rendered, encoding="utf-8", newline="\n")

    rendered = json.dumps(output, indent=2, sort_keys=True) + "\n"
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(rendered, encoding="utf-8", newline="\n")
    else:
        sys.stdout.write(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
