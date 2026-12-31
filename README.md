# avd-ops

The front door for the three active `avd-ops` repositories published at **<https://avd-ops.dev/>**: `avd-ops` (front-door site, KB, blog, and edge router), [`avd-inspect`](https://github.com/avd-ops/avd-inspect) (physically isolated read-only collector, validator, and `/interrogate/` portal), and [`avd-toolkit`](https://github.com/avd-ops/avd-toolkit) (`standards/`, `deploy/`, `benchmark/`, `workbench/`, and `portals/`), alongside archived read-only reference stubs and `avd-archive`. Each repo stays the source of truth for itself; avd-ops explains how they fit together and links to them ([decision 0002](docs/knowledge/decisions/0002-avd-ops-is-the-front-door.md), [decision 0053](docs/knowledge/decisions/0053-recenter-on-measurement-benchmarking-and-governed-automation.md), [decision 0084](docs/knowledge/decisions/0084-consolidate-org-to-three-active-repos-and-archive-vault.md)).

<!-- generated:disclaimer begin -->
> [!WARNING]
> **Community research project. Use at your own risk. No warranty.**
>
> - Built on my own time for research and learning. Not affiliated with, endorsed by or supported by my employer or Microsoft.
> - Don't run any of it in production or against tenants that matter. Test in a dedicated lab subscription and tenant first.
> - Provided "as is", without warranty of any kind, under each repo's license. You use it at your own risk and own the Azure charges it incurs. See the [MIT License](LICENSE).
> - **Contributions and forks are welcome and encouraged.** See [Contributing](#contributing).
<!-- generated:disclaimer end -->

## The family

Three active public repos (`avd-ops`, `avd-inspect`, `avd-toolkit`) plus archived read-only stubs and `avd-archive`, each the source of truth for itself ([docs/knowledge/repos/](docs/knowledge/repos/README.md)):

<!-- generated:family begin -->
| Layer | Repo | Role | Docs |
|---|---|---|---|
| Assess | [avd-inspect](https://github.com/avd-ops/avd-inspect#readme) | Standalone read-only PowerShell collector, validator, and /interrogate/ portal (replaces avd-current-state, ADR 0084) | [page](docs/knowledge/repos/avd-inspect.md) |
| Intelligence | [avd-toolkit](https://github.com/avd-ops/avd-toolkit#readme) | Unified toolkit monorepo: standards/, deploy/, benchmark/, workbench/, and portals/ (ADR 0084) | [page](docs/knowledge/repos/avd-toolkit.md) |
| Assess | [avd-current-state](https://github.com/avd-ops/avd-current-state#readme) | Archived read-only stub; standalone read-only collector, validator, and /interrogate/ portal moved to avd-ops/avd-inspect (ADR 0084) | [page](docs/knowledge/repos/avd-current-state.md) |
| Assess | [avd-assess](https://github.com/avd-ops/avd-assess#readme) | Archived read-only stub; standards, methods, and shared contracts moved to avd-ops/avd-toolkit (standards/, ADR 0084) | [page](docs/knowledge/repos/avd-assess.md) |
| Assess | [avd-benchmark](https://github.com/avd-ops/avd-benchmark#readme) | Archived read-only stub; benchmark harness, sandbox runner, and explorer moved to avd-ops/avd-toolkit (benchmark/, ADR 0084) | [page](docs/knowledge/repos/avd-benchmark.md) |
| Operate | [avd-remediate](https://github.com/avd-ops/avd-remediate#readme) | Archived read-only; troubleshooting portal, C24 probes, and playbooks folded into avd-toolkit (workbench/remediate/, ADR 0056 & ADR 0084) | [page](docs/knowledge/repos/avd-remediate.md) |
| Operate | [avd-linecheck](https://github.com/avd-ops/avd-linecheck#readme) | Archived read-only; browser network check folded into avd-ops (live at https://avd-ops.app/linecheck/, ADR 0056) | [page](docs/knowledge/repos/avd-linecheck.md) |
| Intelligence | [avd-swarm](https://github.com/avd-ops/avd-swarm#readme) | Archived read-only stub; governed Desktop DevOps agents and AVD Workbench moved to avd-ops/avd-toolkit (workbench/, ADR 0084) | [page](docs/knowledge/repos/avd-swarm.md) |
| Intelligence | [avd-second-brain](https://github.com/avd-ops/avd-second-brain#readme) | Archived read-only; operational KB and runtime engine folded into avd-ops (docs/knowledge/ and brain/, ADR 0056) | [page](docs/knowledge/repos/avd-second-brain.md) |
| Build (maintenance) | [avd-landing-zone](https://github.com/avd-ops/avd-landing-zone#readme) | Archived read-only stub; AI-assisted AVD and Windows 365 landing-zone front door moved to avd-ops/avd-toolkit (deploy/, ADR 0084) | [page](docs/knowledge/repos/avd-landing-zone.md) |
| Build (maintenance) | [avd-hcl](https://github.com/avd-ops/avd-hcl#readme) | Retired read-only HCL IaC reference (no OpenTofu port; adopt Azure/FederalAVD or upstream AVM) | [page](docs/knowledge/repos/avd-hcl.md) |
<!-- generated:family end -->

## Layout

```text
docs/knowledge/            # the docs: a knowledge base in the 2ndbrain format, and an Obsidian vault
site/                      # what GitHub Pages serves
├── index.html             # the overview
├── family/<repo>.html     # one page per public repo
├── docs/                  # generated from docs/knowledge/: start here, concepts, repos, roadmap, decisions, graph
└── assets/                # the avd-ops design system: avd-ops.css, fonts/, brand/ (the logo); site.css and graph.js for this site
docs/family-roles.md       # the family convention: the foundation's three questions, the layer on top, and which way they depend
docs/build-or-adopt.md     # the family convention: adopt an outside tool only if it's the best and open source, else build
docs/design-system.md      # tokens, components, logo, and how other repos vendor assets/
docs/never-delete-the-last-copy.md  # the family convention for teardown, logs and data
docs/never-leave-the-meter-running.md  # the family convention for anything that bills
docs/private-companion-repo.md  # your own private repo for run records and the estate vault
repos.json                 # the public AVD repos avd-ops fronts, read by the tests and the family check
disclaimer.json            # the one research disclaimer, synced into the site, portals, worker, brand profile and README
credits.json               # the one list of credits: what we adopt, read and learn from, and help both ways
scripts/site/build-docs.mjs  # docs/knowledge/ -> site/docs/, with backlinks and graph.json
scripts/site/build-credits.mjs  # credits.json -> site/credits.html (what we build on, help both ways)
scripts/family-check.mjs   # every repo carries the avd-ops line and names no banned project
scripts/kb/                # knowledge base tooling from the 2ndbrain template (Apache-2.0, see its NOTICE)
TRADEMARKS.md              # avd-ops name, tagline, and logo policy (brand/LICENSE is All Rights Reserved)
docs/thesis/               # off-site thesis manuscripts (CC BY-SA 4.0 prose; theses.yaml and code snippets MIT)
docs/research/             # off-site research writing plan (CC BY-SA 4.0 prose; code snippets MIT)
tests/site.test.mjs        # notice on every page, links resolve, avd-ops name, Cloud Shell blocks, design system, docs, banned names
.github/workflows/         # ci (tests), pages (publishes site/), family (weekly), kb-* (knowledge base)
```

Family conventions: [never delete the last copy](docs/never-delete-the-last-copy.md), for every teardown, cleanup and agent step that deletes data, [never leave the meter running](docs/never-leave-the-meter-running.md), for anything that bills, and your [private companion repo](docs/private-companion-repo.md) for run records.

The overview and repo pages are plain HTML. The docs are Markdown in `docs/knowledge/`: after editing one, run `npm ci` once, then `node scripts/site/build-docs.mjs` and `python3 scripts/kb/build.py`, and commit what they write. Every page uses the shared [design system](docs/design-system.md), which the portals in `avd-inspect` and `avd-toolkit` (`portals/`) vendor too. The zero-egress `Azure/FederalAVD` deployment stepper lives in `site/deploy/` ([demo](https://avd-ops.app/deploy/)), alongside the `deploy/` front door in [avd-toolkit](https://github.com/avd-ops/avd-toolkit/tree/main/deploy).

## Docs and the graph

The docs use the same knowledge base format as the other AVD repos, from the [2ndbrain](https://github.com/nickprignano/2ndbrain) template: front matter checked by `scripts/kb/validate.py`, decision records in MADR, and ordinary relative Markdown links. Open `docs/knowledge/` in Obsidian and its graph view shows the pages and their links (keep **Settings > Files and links > Use [[Wikilinks]]** off so new links stay Markdown). The site draws the same graph at [avd-ops.dev/docs/graph.html](https://avd-ops.dev/docs/graph.html) and lists backlinks on every page.

A page here explains and links; a detail belongs in the repo that owns it. Every active AVD repo carries this line under its README title, and the weekly `family` workflow checks it:

> Part of [avd-ops](https://avd-ops.dev/), the open toolkit for Azure Virtual Desktop.

Which repo answers which question, and why the foundation never depends on the layer built on top of it: [three questions, three repos](docs/family-roles.md). When to use an outside tool instead of building one: [build or adopt](docs/build-or-adopt.md).

## Publishing

`pages.yml` publishes `site/` on every push to `main` that changes it, or when run by hand from the Actions tab. The domain's DNS is on Cloudflare; GitHub Pages hosts the site and issues its HTTPS certificate. One-time setup, in this order:

1. **Verify the domain** (so no other repo can claim it): GitHub, the avd-ops organization's **Settings > Pages > Add a domain**, enter `avd-ops.dev`. Add the TXT record it shows in Cloudflare (**DNS > Records**), then click **Verify**.
2. **Point the apex at GitHub Pages** in Cloudflare: the four A records and four AAAA records from [GitHub's list](https://docs.github.com/en/pages/configuring-a-custom-domain-for-your-github-pages-site/managing-a-custom-domain-for-your-github-pages-site#configuring-an-apex-domain), name `@`. Optionally a CNAME `www` to `avd-ops.github.io`. Delete any other A, AAAA or CNAME records on `@` and `www` (parking or forwarding records conflict). Set every one of these records to **DNS only** (gray cloud), not Proxied.
3. **Turn on Pages** in this repo: **Settings > Pages > Source: GitHub Actions**, then **Custom domain: `avd-ops.dev`** and **Save** (Actions deployments need no CNAME file). Wait for the DNS check to pass and the certificate to be issued, then tick **Enforce HTTPS**.
4. **Publish**: run the `pages` workflow once from the Actions tab.

`.dev` is HTTPS-only in every browser, so the site shows a certificate error until GitHub has issued its certificate; that can take a while after the DNS check passes. Keep the records **DNS only**: GitHub needs to see its own IPs to issue and renew the certificate. If you later want Cloudflare's proxy, turn it on only after Enforce HTTPS is set, and set Cloudflare's **SSL/TLS** mode to **Full (strict)** (Flexible causes a redirect loop).

## Contributing

Fork it, open an issue or a pull request. Run `npm ci`, `node --test "tests/*.test.mjs"` and the knowledge base checks in [AGENTS.md](AGENTS.md) before pushing (CI runs the same). Keep the notice on every page, keep vendor references neutral with no implied endorsement, and put no tenant data, secrets or customer names anywhere. Contributions are accepted under the [MIT License](LICENSE).

## Licensing and trademarks

Code, shared workflows, design tokens, and the published site (including `docs/knowledge/` and `docs/blog/`) stay under MIT. Scoped exceptions take effect going forward from `2026-12-27` (prior MIT commits keep their original MIT terms for those versions):

| Scope | License | Notice |
|---|---|---|
| Code, site, `docs/knowledge/`, `docs/blog/`, `.github/workflows/reusable-*.yml`, CSS/JS design tokens, `brand/profile.schema.json` | MIT | [`LICENSE`](LICENSE) |
| Knowledge base tooling (`scripts/kb/`) | Apache-2.0 | [`scripts/kb/NOTICE`](scripts/kb/NOTICE) |
| Self-hosted fonts (`site/assets/fonts/`) | SIL OFL-1.1 | [`site/assets/fonts/LICENSE`](site/assets/fonts/LICENSE) |
| Off-site research prose (`docs/thesis/`, `docs/research/`); embedded code snippets and `theses.yaml` remain MIT | CC BY-SA 4.0 | [`docs/thesis/LICENSE`](docs/thesis/LICENSE), [`docs/research/LICENSE`](docs/research/LICENSE) |
| Brand name, tagline, and logo artwork (`brand/`, `brand-v3/`, `site/assets/brand/`) | All Rights Reserved | [`brand/LICENSE`](brand/LICENSE), [`TRADEMARKS.md`](TRADEMARKS.md) |

`docs/blog/` stays under MIT so the published `avd-ops.dev` site and `site/robots.txt` share one license (a standalone research essay posted there later may carry its own CC notice).

## License and disclaimer

<!-- generated:disclaimer-line begin -->
[MIT](LICENSE). Community research project. Use at your own risk. No warranty. Built on my own time for research and learning. Not affiliated with, endorsed by or supported by my employer or Microsoft.
<!-- generated:disclaimer-line end -->
