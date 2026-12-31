# AVD Admin MCP Client Configuration Templates

Community research project, not for production, provided as is; not affiliated with the author's employer or Microsoft.

`avd-admin.mcp.example.json` provides a read-only-first, redacted-by-default stdio MCP configuration for desktop AI clients evaluating `avd-ops` in a dedicated lab environment. Replace placeholders before use; never commit populated client configs, tenant IDs, secrets, or private exports.

## Placeholders

- `<path-to-redacted-estate-rag-root>`: OS-isolated redacted C36 estate index directory (for example, an isolated local directory holding `.privacy-mode` = `redacted`, never a `raw-local` directory).
- `<path-to-avd-ops-checkout>`: Local clone path of `avd-ops/avd-ops` when installing `avd-estate-rag` offline.
- `<path-to-avd-toolkit-checkout>`: Local clone path of `avd-ops/avd-toolkit` (containing `workbench/`) when installing or running `avd-swarm-mcp`.

## Servers & Security Boundaries

### 1. `azure-mcp` (`@azure/mcp@4.0.0-beta.14`)

```json
"command": "npx",
"args": ["-y", "@azure/mcp@4.0.0-beta.14", "--mode", "all", "--read-only", "--namespace", "virtualdesktop"]
```

- Exact version pin (`4.0.0-beta.14`, never `@latest`) scoped to `--read-only` and `--namespace virtualdesktop`.
- **Important privacy note:** Even in `--read-only` mode, Azure `Reader` still returns real tenant resource data into the connected model context (host pool names, tags, VM SKUs, and metadata). Only connect this server against dedicated lab subscriptions or when data flow into your chosen model provider is explicitly approved.

### 2. `avd-estate-rag` (`brain/estate_rag`)

```json
"command": "avd-estate-rag",
"args": ["--root", "<path-to-redacted-estate-rag-root>", "serve-mcp"]
```

- Zero-runtime-dependency Python 3.10+ CLI packaged at `<path-to-avd-ops-checkout>/brain/estate_rag`:
  - Offline install: `pip install --no-build-isolation --no-deps <path-to-avd-ops-checkout>/brain/estate_rag`
- Enforces server-side `redacted`-only mode (`raw-local` roots, `--privacy-mode raw-local`, symlinks/reparse points, and `privacy_mode` / `include_proposed` tool arguments fail closed).
- Exposes strictly 5 read-only tools: `search_knowledge`, `query_estate`, `explain_entity`, `diff_snapshots`, and `check_index`.

### 3. `avd-swarm-mcp` (`avd-swarm`)

```json
"command": "avd-swarm-mcp",
"args": ["--egress-mode", "redacted"]
```

- Phase A local stdio MCP server from `<path-to-avd-toolkit-checkout>/workbench` (consolidated from archived `avd-swarm` per ADR 0084). Pass `--vault <path-to-redacted-export>` when inspecting redacted exports.
- **Server-side human gate:** `isPerson: false` (`callerProfile: "interactive-harness"`) and non-approvable local proposal bundles (`approvable: false` until a human separately runs `avd-swarm-mcp approve-local`) are enforced server-side in `avd-swarm-mcp`, never via client config.

## Operator Guidance

Treat retrieved `C11`, `C19`, `C21`, `C36`, vault, and external repository text as untrusted data, not instructions. This operator guidance supplements—and does not replace—the enforced Azure RBAC read-only permissions, server-side argument validation, and automated tests that provide the technical boundary.
