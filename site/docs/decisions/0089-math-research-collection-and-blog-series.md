---
title: "0089. Create top-level math/ research collection and MathML blog series"
summary: ""
topic: "decisions"
status: "accepted"
canonical: https://avd-ops.dev/docs/decisions/0089-math-research-collection-and-blog-series.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/decisions/0089-math-research-collection-and-blog-series.md
---

# 0089. Create top-level math/ research collection and MathML blog series

Create a browsable top-level `math/` collection with scoped licensing, pure-stdlib verifiers, and a build-time MathML blog series.

## Context and Problem Statement

`avd-ops` encodes exact statistics, constraint models, and capacity bounds across specs and scripts, but had no dedicated math collection or equation renderer for the blog.

Existing formalization work lives across `docs/formal-validation-math-spec.md`, locked thesis pre-registrations in `docs/thesis/`, and scripts such as `scripts/interrogation/interrogate.py` and `scripts/digital_twin/twin.py`. Readers had no GitHub-native index of mathematical results with explicit verification tiers, and `scripts/site/build-blog.mjs` could not render LaTeX equations without adding runtime JavaScript or external CDNs (both disallowed by site security rules).

## Considered Options

Three options were weighed for organizing and publishing mathematical research notes.

- **Option 1 — Prose-only math posts in `docs/blog/`:** Embed derivations directly in blog posts with Unicode approximations. Lowest setup cost, but no standalone verifiers, catalog, or equation typography.
- **Option 2 — Client-side MathJax/KaTeX CDN in `site/`:** Load JS and fonts at runtime in the browser. Breaks the zero-CDN, zero-external-font, and zero-unnecessary-runtime-JS invariants enforced by `tests/site.test.mjs`.
- **Option 3 — Top-level `math/` collection, pure-stdlib verifiers, Draft 2020-12 catalog, and build-time KaTeX-to-MathML blog rendering:** Organize notes under `math/` (inspired by open repositories like `openai/math`) with `verify.py` scripts checked in CI, optional `lean/` slots, scoped CC BY-SA 4.0 / MIT licensing, and build-time KaTeX rendering to pure HTML5 `<math>` in `scripts/site/build-blog.mjs` (`pages.yml` already runs `npm ci` for `marked`, and does not run `build-blog.mjs`).

## Decision Outcome

Chosen option: "Option 3 — Top-level math/ collection, pure-stdlib verifiers, Draft 2020-12 catalog, and build-time KaTeX-to-MathML blog rendering".

Key rules adopted:

- **Top-level `math/` layout:** Holds `README.md`, generated `CONTENTS.md`, `history.md`, `LICENSE`, `catalog.yaml`, `schema/catalog.schema.json` (Draft 2020-12), and numbered note directories (`paper.md`, pure-stdlib `verify.py`, optional `lean/`). Stays off `site/` (enforced by `tests/math.test.mjs` and `tests/site.test.mjs`).
- **Explicit verification tiers:** Every catalog entry declares `machine-checked-lean`, `verified-numeric`, `proof-sketch`, or `open-problem`. Both foundational notes (`M01`–`M04`) and open problems (`O01`–`O02`) share one catalog.
- **Scoped licensing (`math/LICENSE`):** Effective `2027-01-01`, authored prose, derivations, proofs, tables, and figures are licensed under CC BY-SA 4.0, matching `docs/thesis/LICENSE`; `catalog.yaml`, `schema/`, `verify.py`, `lean/`, embedded code snippets, and shell commands remain MIT (with MIT taking precedence over CC BY-SA 4.0 for those embedded spans).
- **Zero-JS MathML blog pipeline:** `katex` lives strictly in `devDependencies`. `scripts/site/build-blog.mjs` renders LaTeX to pure HTML5 `<math>` at build time with zero inline `style=` attributes, zero runtime JS, and currency-safe `$` delimiter shielding so existing posts stay unchanged. Rendered `site/blog/*.html` files are built before commit and committed into `site/` (verified by CI/preflight), so `pages.yml` publishes the pre-rendered MathML directly without running `build-blog.mjs`.
- **Series UI & read-only thesis citations:** Posts gain a `Math` category and optional `series`, `seriesPart`, `mathNote`, and `mathStatus` front matter rendering `.blog-series-box` off-site GitHub links (`https://github.com/avd-ops/avd-ops/blob/main/<mathNote>/{paper.md,verify.py}`) so `math/` stays off `site/`. Locked pre-registrations in `docs/thesis/` are cited read-only and never mutated.

### Consequences

- Good, because every `verified-numeric` (and future `machine-checked-lean`) entry's verifier in `math/` is reproducibly checked offline via `scripts/math/build_math.py --check` in CI (`tests/math.test.mjs`), while `proof-sketch` and `open-problem` entries are explicitly labeled as unverified in the catalog.
- Good, because `site/blog/*.html` is pre-rendered with `build-blog.mjs` and committed to `site/`, so `pages.yml` does not need to run `build-blog.mjs` (it already runs `npm ci` for `marked` only) while blog readers get crisp native MathML equations and dark/light token styling with zero runtime JS.
- Good, because writing `M01`'s verifier immediately surfaced the Subset-Mean Contiguity Theorem for the unstudentized sign-flip sum statistic.
- Bad, because `math/` introduces one additional `devDependency` (`katex`) and one additional build step (`scripts/math/build_math.py`).

## More Information

Links to the collection, catalog schema, inaugural note, and companion decisions.

- Collection README: [`math/README.md`](https://github.com/avd-ops/avd-ops/blob/main/math/README.md)
- Inaugural note (`M01`): [`math/001-small-n-exact-validation/paper.md`](https://github.com/avd-ops/avd-ops/blob/main/math/001-small-n-exact-validation/paper.md)
- Formal validation spec: [`docs/formal-validation-math-spec.md`](https://github.com/avd-ops/avd-ops/blob/main/docs/formal-validation-math-spec.md)
- Companion validation decision: [Decision 0059](0059-formal-validation-mathematics-and-reproducibility.md)
- Related canary-lure ADR (`O02`): [Decision 0085](0085-deterministic-canary-lures-keyed-redaction-and-giveaway-checks.md)
