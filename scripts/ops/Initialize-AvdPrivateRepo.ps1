# Personal project, not for production, provided as is; not affiliated with the author's employer, Liquidware or Microsoft.
#requires -Version 7.2

<#
.SYNOPSIS
Creates or verifies your single private companion repository (avd-private) and scaffolds its layout.

.DESCRIPTION
Implements the single-private-repo layout from docs/private-companion-repo.md:
  runs/     Run journals, hash manifests, teardown evidence, compressed logs
  vault/    avd-second-brain estate vault
  config/   Tenant-specific *.bicepparam, *.tfvars, and Intune policy-as-code exports
  swarm/    avd-swarm governance config and runbooks

Defaults to zero GitHub Actions dependencies (no .github/workflows/ folder). Pass
-IncludeWorkflows to scaffold .github/workflows/ for optional GitHub Actions
(GitHub-hosted or private/self-hosted runners).
Refuses to proceed if the target GitHub repository is not private.
Supports -WhatIf and -SkipGitHub (for offline local scaffolding or testing).
#>
[CmdletBinding(SupportsShouldProcess)]
param(
    [Parameter()]
    [ValidatePattern('^[a-zA-Z0-9._-]+$')]
    [string]$RepoName = 'avd-private',

    [Parameter()]
    [ValidatePattern('^[a-zA-Z0-9-]*$')]
    [string]$Owner = '',

    [Parameter()]
    [string]$Path = '',

    [Parameter()]
    [string]$SecondBrainPath = '',

    [Parameter()]
    [switch]$SkipGitHub,

    [Parameter()]
    [switch]$IncludeWorkflows,

    [Parameter()]
    [switch]$PublicSafe,

    [Parameter()]
    [switch]$Force
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

function Invoke-PrivateRepoGh {
    param([string[]]$Arguments)
    $output = & gh @Arguments 2>&1
    if ($LASTEXITCODE -ne 0) {
        $text = ($output | Out-String).Trim()
        throw "gh $($Arguments -join ' ') failed (exit $LASTEXITCODE): $text"
    }
    return ($output | Out-String).Trim()
}

function Assert-GitHubPrivateRepo {
    [CmdletBinding(SupportsShouldProcess)]
    param(
        [Parameter(Mandatory)][string]$RepoSlug,
        [Parameter(Mandatory)][scriptblock]$GhRunner
    )

    $exists = $true
    try {
        $visibility = & $GhRunner @('api', "repos/$RepoSlug", '--jq', '.private')
    }
    catch {
        $exists = $false
        $visibility = ''
    }

    if (-not $exists) {
        if ($PSCmdlet.ShouldProcess($RepoSlug, 'Create private GitHub repository')) {
            $null = & $GhRunner @(
                'repo', 'create', $RepoSlug, '--private',
                '--description', 'Private run records, estate vault, config, and workflows for my AVD sandbox'
            )
            $visibility = & $GhRunner @('api', "repos/$RepoSlug", '--jq', '.private')
        }
        else {
            return 'whatif-created'
        }
    }

    if ($visibility -ne 'true') {
        throw "Refusing to use '$RepoSlug': repository is not private (.private='$visibility')."
    }
    return 'private'
}

function Initialize-PrivateRepoLayout {
    [CmdletBinding(SupportsShouldProcess)]
    param(
        [Parameter(Mandatory)][string]$TargetPath,
        [switch]$IncludeWorkflows,
        [switch]$PublicSafe,
        [switch]$ForceWrite
    )

    $hasRootVault = Test-Path -LiteralPath (Join-Path $TargetPath (Join-Path '.brain' 'state.json'))
    $folders = @('runs', 'config', 'swarm')
    if ($PublicSafe) {
        $folders += (Join-Path 'runs' 'redacted')
    }
    if ($IncludeWorkflows) {
        $folders += (Join-Path '.github' 'workflows')
    }
    if (-not $hasRootVault) {
        $folders = @('runs', 'vault', 'config', 'swarm')
        if ($PublicSafe) {
            $folders += (Join-Path 'runs' 'redacted')
        }
        if ($IncludeWorkflows) {
            $folders += (Join-Path '.github' 'workflows')
        }
    }

    foreach ($rel in $folders) {
        $dir = Join-Path $TargetPath $rel
        if (-not (Test-Path -LiteralPath $dir)) {
            if ($PSCmdlet.ShouldProcess($dir, 'Create directory')) {
                $null = New-Item -ItemType Directory -Path $dir -Force
            }
        }
        $keep = Join-Path $dir '.gitkeep'
        if (-not (Test-Path -LiteralPath $keep)) {
            if ($PSCmdlet.ShouldProcess($keep, 'Create .gitkeep')) {
                Set-Content -LiteralPath $keep -Value '' -Encoding utf8NoBOM -NoNewline
            }
        }
    }

    $gitignorePath = Join-Path $TargetPath '.gitignore'
    if ($ForceWrite -or -not (Test-Path -LiteralPath $gitignorePath)) {
        $gitignoreLines = @(
            '# Secrets, keys, and local state (never commit)'
            '*.key'
            '.brain/facts.key'
            '*.tfvars'
            '*.tfstate'
            '*.tfstate.*'
            '.env'
            '.env.*'
            '*.pfx'
            '*.pem'
        )
        if ($PublicSafe) {
            $gitignoreLines += @(
                ''
                '# Raw unredacted replication outputs (keep git history public-safe from commit 1)'
                'runs/raw/'
                'runs/logs/'
                'config/'
                'vault/'
                '.brain/'
                '*.log'
                '*.zip'
                '*.tar.gz'
            )
        }
        $gitignoreContent = ($gitignoreLines + '') -join "`n"
        if ($PSCmdlet.ShouldProcess($gitignorePath, 'Write .gitignore')) {
            Set-Content -LiteralPath $gitignorePath -Value $gitignoreContent -Encoding utf8NoBOM -NoNewline
        }
    }

    $readmePath = Join-Path $TargetPath 'README.md'
    if ($ForceWrite -or -not (Test-Path -LiteralPath $readmePath)) {
        $readmeLines = @(
            '# Private AVD Companion Repository'
            ''
            'Personal project, not for production, provided as is; not affiliated with the author''s employer, Liquidware or Microsoft.'
            ''
            'This private repository holds tenant-specific state for `avd-ops`:'
            ''
            '- `runs/` — run journals, hash manifests, teardown evidence, and compressed logs'
            '- `vault/` — `avd-second-brain` estate vault'
            '- `config/` — tenant-specific `*.bicepparam`, `*.tfvars`, and Intune policy-as-code exports'
            '- `swarm/` — `avd-swarm` governance config and runbooks'
            '- `.github/workflows/` _(optional, via `-IncludeWorkflows`)_ — GitHub Actions workflows with GitHub-hosted or private/self-hosted runners; omitted by default so core operations use zero Actions minutes'
        )
        if ($PublicSafe) {
            $readmeLines += @(
                ''
                'Initialized with `-PublicSafe`: git history stays open-source-safe from commit 1 (raw `runs/raw/`, `runs/logs/`, `config/`, `vault/`, `.brain/`, and keys are gitignored; commit only redacted `runs/redacted/` and pinned replication artifacts, then run a full-history leak check before publishing to `avd-ops`).'
            )
        }
        $readmeContent = ($readmeLines + @('', 'Never commit secrets, keys, or credentials.', '')) -join "`n"
        if ($PSCmdlet.ShouldProcess($readmePath, 'Write README.md')) {
            Set-Content -LiteralPath $readmePath -Value $readmeContent -Encoding utf8NoBOM -NoNewline
        }
    }

    # Scaffold Meta four-pillar adopter vault structure inside vault/ (or repo root when .brain/state.json is at root).
    $vaultRoot = if ($hasRootVault) { $TargetPath } else { Join-Path $TargetPath 'vault' }
    $vaultDirs = @(
        'inbox',
        'decisions',
        'runbooks',
        'lessons',
        'recipes',
        'environments',
        'scripts'
    )
    foreach ($vRel in $vaultDirs) {
        $vDir = Join-Path $vaultRoot $vRel
        if (-not (Test-Path -LiteralPath $vDir)) {
            if ($PSCmdlet.ShouldProcess($vDir, 'Create vault directory')) {
                $null = New-Item -ItemType Directory -Path $vDir -Force
            }
        }
        $vKeep = Join-Path $vDir '.gitkeep'
        if ($vRel -ne 'scripts' -and -not (Test-Path -LiteralPath $vKeep)) {
            if ($PSCmdlet.ShouldProcess($vKeep, 'Create .gitkeep')) {
                Set-Content -LiteralPath $vKeep -Value '' -Encoding utf8NoBOM -NoNewline
            }
        }
    }

    $routingPath = Join-Path $vaultRoot 'routing.yaml'
    if ($ForceWrite -or -not (Test-Path -LiteralPath $routingPath)) {
        $routingContent = @'
schema: avd-brain-routing/v1
scope: adopter-estate-vault
description: Deterministic intent-to-knowledge routing index for an adopter avd-private estate vault (Decision 0049).

routes:
  - id: daily-triage
    intent: Review daily health, open findings, snapshot age, and drift across environments
    keywords: [daily, health, triage, findings, drift, snapshot]
    position_files:
      - README.md
    recipes:
      - recipes/daily-triage.md
    gateway_checks:
      - scripts/check_vault_health.py

  - id: diagnose-incident
    intent: Investigate a broken session host, FSLogix issue, or validation failure using vault history
    keywords: [incident, broken, error, fail, fslogix, diagnose, troubleshoot]
    position_files:
      - README.md
    recipes:
      - recipes/diagnose-incident.md
    gateway_checks:
      - scripts/check_vault_health.py

  - id: pre-change-blast-radius
    intent: Check blast radius and affected resources before approving or running a change
    keywords: [change, blast radius, impact, dependency, plan, approve]
    position_files:
      - README.md
    recipes:
      - recipes/pre-change-blast-radius.md
    gateway_checks:
      - scripts/check_vault_health.py

  - id: promote-lesson
    intent: Generalize a redacted real-run lesson for upstream review in public avd-ops repos
    keywords: [promote, lesson, harvest, redact, upstream, observation]
    position_files:
      - README.md
    recipes:
      - recipes/promote-lesson.md
    gateway_checks:
      - scripts/check_vault_health.py
'@ + "`n"
        if ($PSCmdlet.ShouldProcess($routingPath, 'Write routing.yaml')) {
            Set-Content -LiteralPath $routingPath -Value $routingContent -Encoding utf8NoBOM -NoNewline
        }
    }

    $recipeFiles = [ordered]@{
        'recipes/README.md' = @'
# Vault Reasoning Recipes

Composable, human-auditable workflows paired with `routing.yaml` (Decision 0049).

- [daily-triage.md](daily-triage.md) - Review daily health, drift, and open findings
- [diagnose-incident.md](diagnose-incident.md) - Triage incidents from vault evidence and runbooks
- [pre-change-blast-radius.md](pre-change-blast-radius.md) - Check blast radius before making changes
- [promote-lesson.md](promote-lesson.md) - Redact and promote reusable lessons upstream
'@
        'recipes/daily-triage.md' = @'
---
id: daily-triage
intent: Review daily health, drift, and open findings across all environments
position_files:
  - README.md
gateway_checks:
  - scripts/check_vault_health.py
exit_criteria:
  - Automated daily health archives live under environments/<env>/health-history/, never inbox/
  - Open FAIL/WARN findings are reviewed and linked to runbooks or decisions
---

# Recipe: Daily triage

1. Review each environment's `environments/<env>/daily-health.md` and latest `environments/<env>/drift/` delta.
2. Check open `FAIL` and `WARN` entries in `environments/<env>/findings.md`.
3. Triage any human quick-capture notes sitting in `inbox/`.
4. Run `python3 scripts/check_vault_health.py` to confirm zero broken links or hygiene issues.
'@
        'recipes/diagnose-incident.md' = @'
---
id: diagnose-incident
intent: Triage an incident using snapshots, drift deltas, decisions, and runbooks
position_files:
  - README.md
gateway_checks:
  - scripts/check_vault_health.py
exit_criteria:
  - Root cause cites concrete snapshots, drift files, or logs
  - Reusable fix is captured in runbooks/ or lessons/
---

# Recipe: Diagnose an incident

1. Inspect recent changes in `environments/<env>/timeline.md` and `environments/<env>/drift/`.
2. Check `decisions/` for intentional quirks before treating behavior as drift.
3. Search `runbooks/` and `lessons/` for matching symptoms or check IDs.
4. After resolving, record what actually happened in `lessons/YYYY-MM-DD-short-slug.md`.
'@
        'recipes/pre-change-blast-radius.md' = @'
---
id: pre-change-blast-radius
intent: Verify dependencies, cost estimate, and rollback path before executing a change
position_files:
  - README.md
gateway_checks:
  - scripts/check_vault_health.py
exit_criteria:
  - Affected pools, hosts, storage, and identities are listed with evidence
  - Owner approval and teardown/rollback steps are recorded
---

# Recipe: Pre-change blast radius

1. Identify all affected resources from the latest inventory snapshot or ephemeral live read.
2. Confirm no last copy of data will be deleted and no meter is left running after the run.
3. Record the decision and rollback plan in `decisions/ADR-NNNN-short-slug.md`.
'@
        'recipes/promote-lesson.md' = @'
---
id: promote-lesson
intent: Redact and generalize a real-run lesson before proposing an upstream PR
position_files:
  - README.md
gateway_checks:
  - scripts/check_vault_health.py
exit_criteria:
  - Zero GUIDs, SAS tokens, IPs, emails, tenant names, or private repo names remain
  - Promoted entry cites only public pinned evidence URLs
---

# Recipe: Promote a lesson upstream

1. Confirm the finding is generalizable beyond your private environment.
2. Strip all tenant identifiers, GUIDs, domains, IPs, emails, and private repo names.
3. Add a `promote:` front-matter block targeting `avd-assess` or `avd-second-brain` and validate locally before opening a PR.
'@
        'scripts/check_vault_health.py' = @'
#!/usr/bin/env python3
"""Deterministic stdlib-only health check for an adopter avd-private estate vault (Decision 0049).

Checks:
  1. All relative Markdown links resolve on disk.
  2. Every environments/<env>/ directory has README.md, findings.md, timeline.md, snapshots/, and drift/.
  3. inbox/ contains zero automated health-*.md files (keeps inbox/ human-only).
  4. Paths listed in routing.yaml resolve on disk (when routing.yaml exists).
  5. Reports (non-fatal) orphan lessons and runbooks with zero inbound links.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

LINK_RE = re.compile(r"(?<!!)\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
FENCE_RE = re.compile(r"```.*?```", re.DOTALL)
INLINE_CODE_RE = re.compile(r"`[^`\n]+`")
YAML_PATH_RE = re.compile(r"^\s*-\s+([A-Za-z0-9_./-]+\.(?:md|py|ps1|sh|yaml|yml|json))\s*$")


def _strip_code(text: str) -> str:
    return INLINE_CODE_RE.sub("", FENCE_RE.sub("", text))


def check_vault(root: Path) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []

    # 1. Human-only inbox hygiene
    inbox = root / "inbox"
    if inbox.is_dir():
        for p in sorted(inbox.glob("health-*.md")):
            errors.append(
                f"inbox hygiene: automated archive '{p.name}' must live in environments/<env>/health-history/, not inbox/"
            )

    # 2. Required structure for each environment
    env_root = root / "environments"
    if env_root.is_dir():
        for env_dir in sorted(d for d in env_root.iterdir() if d.is_dir()):
            for req_file in ("README.md", "findings.md", "timeline.md"):
                if not (env_dir / req_file).is_file():
                    errors.append(f"environment '{env_dir.name}': missing {req_file}")
            for req_dir in ("snapshots", "drift"):
                if not (env_dir / req_dir).is_dir():
                    errors.append(f"environment '{env_dir.name}': missing directory {req_dir}/")

    # 3. Relative Markdown links
    scan_files: list[Path] = []
    if (root / "README.md").is_file():
        scan_files.append(root / "README.md")
    for sub in ("decisions", "runbooks", "recipes", "lessons"):
        d = root / sub
        if d.is_dir():
            scan_files.extend(sorted(d.glob("*.md")))
    if env_root.is_dir():
        for env_dir in sorted(d for d in env_root.iterdir() if d.is_dir()):
            if (env_dir / "README.md").is_file():
                scan_files.append(env_dir / "README.md")

    inbound: dict[Path, int] = {}
    for md in scan_files:
        text = _strip_code(md.read_text(encoding="utf-8", errors="replace"))
        for m in LINK_RE.finditer(text):
            target = m.group(1)
            if re.match(r"^[a-z]+:", target) or target.startswith("#"):
                continue
            file_part = target.split("#", 1)[0]
            if not file_part:
                continue
            dest = (md.parent / file_part).resolve()
            if not dest.exists():
                rel_md = md.relative_to(root).as_posix()
                errors.append(f"broken link in {rel_md}: '{target}'")
            else:
                inbound[dest] = inbound.get(dest, 0) + 1

    # 4. routing.yaml targets
    routing = root / "routing.yaml"
    if routing.is_file():
        for n, line in enumerate(routing.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            m = YAML_PATH_RE.match(line)
            if m:
                rel_target = m.group(1)
                if not (root / rel_target).exists():
                    errors.append(f"routing.yaml:{n}: missing referenced path '{rel_target}'")

    # 5. Non-fatal orphan report for lessons and runbooks
    for sub in ("lessons", "runbooks"):
        d = root / sub
        if not d.is_dir():
            continue
        for md in sorted(d.glob("*.md")):
            if md.name == "README.md":
                continue
            if inbound.get(md.resolve(), 0) == 0:
                warnings.append(f"orphan {sub[:-1]}: {md.relative_to(root).as_posix()}")

    return errors, warnings


def main(argv: list[str] | None = None) -> int:
    default_root = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(description="Check adopter estate vault hygiene and links.")
    parser.add_argument("--root", type=Path, default=default_root, help="Vault root directory.")
    args = parser.parse_args(argv)

    errors, warnings = check_vault(args.root.resolve())
    for w in warnings:
        print(f"INFO {w}")
    for e in errors:
        print(f"ERROR {e}", file=sys.stderr)
    print(f"Vault health: {len(errors)} error(s), {len(warnings)} info item(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
'@
    }

    foreach ($entry in $recipeFiles.GetEnumerator()) {
        $destPath = Join-Path $vaultRoot $entry.Key
        if ($ForceWrite -or -not (Test-Path -LiteralPath $destPath)) {
            $body = $entry.Value.TrimEnd() + "`n"
            if ($PSCmdlet.ShouldProcess($destPath, "Write $($entry.Key)")) {
                Set-Content -LiteralPath $destPath -Value $body -Encoding utf8NoBOM -NoNewline
            }
        }
    }
}

if ($MyInvocation.InvocationName -ne '.') {
    if (-not $Path) {
        $Path = Join-Path $HOME $RepoName
    }

    $repoSlug = $RepoName
    if (-not $SkipGitHub) {
        $null = Invoke-PrivateRepoGh @('auth', 'status')
        if (-not $Owner) {
            $Owner = Invoke-PrivateRepoGh @('api', 'user', '--jq', '.login')
        }
        $repoSlug = "$Owner/$RepoName"
        $null = Assert-GitHubPrivateRepo -RepoSlug $repoSlug -GhRunner ${function:Invoke-PrivateRepoGh}

        if (-not (Test-Path -LiteralPath (Join-Path $Path '.git'))) {
            if ($PSCmdlet.ShouldProcess($Path, "Clone $repoSlug")) {
                $null = Invoke-PrivateRepoGh @('repo', 'clone', $repoSlug, $Path)
            }
        }
    }
    elseif (-not (Test-Path -LiteralPath (Join-Path $Path '.git'))) {
        if ($PSCmdlet.ShouldProcess($Path, 'Initialize local git repository')) {
            if (-not (Test-Path -LiteralPath $Path)) {
                $null = New-Item -ItemType Directory -Path $Path -Force
            }
            & git -C $Path init | Out-Null
        }
    }

    Initialize-PrivateRepoLayout -TargetPath $Path -IncludeWorkflows:$IncludeWorkflows -PublicSafe:$PublicSafe -ForceWrite:$Force

    if ($SecondBrainPath) {
        $vaultScript = Join-Path $SecondBrainPath 'vault' 'avd_second_brain.ps1'
        if (-not (Test-Path -LiteralPath $vaultScript)) {
            throw "Second brain script not found at '$vaultScript'."
        }
        $vaultTarget = Join-Path $Path 'vault'
        if ($PSCmdlet.ShouldProcess($vaultTarget, 'Initialize avd-second-brain estate vault')) {
            & $vaultScript -BrainPath $vaultTarget -Init
        }
    }

    Write-Output "Private companion repo ready at: $Path"
    Write-Output "Next: git -C `"$Path`" add -A && git -C `"$Path`" commit -m `"Initialize avd-private layout`" && git -C `"$Path`" push"
}
