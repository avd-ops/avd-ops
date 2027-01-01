# `math/` — Applied Mathematics & Formal Research Notes

> Community research project, not for production, as is; not affiliated with the author's employer or Microsoft.
> Every mathematical note states its exact assumptions, scope, and verification tier.
> A listed open problem or proof sketch is not a proven theorem or an empirically replicated result.
>
> **License:** Authored mathematical prose, derivations, proofs, tables, and figures in `math/` are licensed under **CC BY-SA 4.0** effective `2027-01-01` ([`LICENSE`](LICENSE)). `catalog.yaml`, `schema/`, `verify.py`, `lean/`, embedded code snippets, and shell commands remain **MIT** ([`../LICENSE`](../LICENSE)). Brand marks remain governed by [`../TRADEMARKS.md`](../TRADEMARKS.md).

`math/` is the browsable GitHub collection of mathematical foundations, derivations, numeric verifiers, and open problems supporting `avd-ops` and its companion blog series, **The Math of AVD Operations** (`https://avd-ops.dev/blog/`). Inspired by open research repositories like `openai/math`, this collection adapts formal write-ups and reproducible verification artifacts to applied Azure Virtual Desktop operations engineering.

This directory stays off the published `avd-ops.dev` site (enforced by `tests/math.test.mjs`) and cites locked pre-registrations in [`docs/thesis/`](../docs/thesis/README.md) without modifying them.

## Navigation

- [`CONTENTS.md`](CONTENTS.md) — Generated index of all published and planned notes across both tracks (do not edit by hand; regenerate via `py -3 scripts/math/build_math.py`).
- [`catalog.yaml`](catalog.yaml) — Machine-readable catalog (`avd-ops-math/v1`), validated against [`schema/catalog.schema.json`](schema/catalog.schema.json).
- [`history.md`](history.md) — Append-only publication, verification, and correction log.
- [`LICENSE`](LICENSE) — Scoped CC BY-SA 4.0 / MIT licensing notice.

## Tracks

1. **Foundational notes (`M01`–`M04`, ...):** Formal derivations and pure-stdlib verifiers documenting the mathematics already built into `avd-ops` specs, simulations, and validators.
2. **Open problems & research notes (`O01`, `O02`, ...):** Explicit statements of unsolved or partially formalized problems in AVD operations, capacity planning, and security hygiene, with falsifiable criteria and known bounds.

## Verification tiers

Every entry in [`catalog.yaml`](catalog.yaml) declares one explicit epistemic standing:

| Tier | Meaning | Required artifacts |
|---|---|---|
| `machine-checked-lean` | Key lemmas are formally proved and kernel-checked in Lean 4 with zero `sorry` axioms. | `paper.md`, `verify.py`, `lean/` |
| `verified-numeric` | All tables, witnesses, edge cases, and algebraic identities in `paper.md` are independently recomputed and asserted offline by a pure-stdlib verifier run in CI. | `paper.md`, `verify.py` |
| `proof-sketch` | Analytical argument is written out with explicit assumptions, but full numeric/symbolic checking is incomplete. | `paper.md` |
| `open-problem` | Formal problem statement, candidate bounds, or conjecture without a completed proof or verifier. | `paper.md` (when drafted) |

## Reproducing checks offline

All `verify.py` scripts use pure Python 3.10+ standard library modules with zero network access and zero third-party packages. The catalog validator (`scripts/math/build_math.py`) uses `pyyaml` and `jsonschema` from `scripts/kb/requirements.txt`.

```powershell
# Windows (PowerShell)
py -3 math/001-small-n-exact-validation/verify.py
py -3 -m pip install -q -r scripts/kb/requirements.txt
py -3 scripts/math/build_math.py --check
```

```bash
# Linux / macOS
python3 math/001-small-n-exact-validation/verify.py
python3 -m pip install -q -r scripts/kb/requirements.txt
python3 scripts/math/build_math.py --check
```

## Epistemic boundaries

- Numeric verification (`verified-numeric`) proves **internal mathematical consistency** over exact rationals, closed-form identities, finite enumerations, and stated tolerances. It does not substitute for empirical cloud replication or Lean 4 formal proof checking.
- Locked thesis pre-registrations remain frozen in [`docs/thesis/`](../docs/thesis/README.md). When a note in `math/` cites a thesis, it links to it as read-only source material.

## Citing

When citing a note from `math/`, credit Nick Prignano, reference the exact note ID (for example `M01`), link to the file or commit on GitHub (or [`../CITATION.cff`](../CITATION.cff)), and state the note's verification tier and date from [`history.md`](history.md).
