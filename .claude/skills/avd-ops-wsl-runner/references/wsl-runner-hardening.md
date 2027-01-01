# WSL2 Self-Hosted GitHub Actions Runner Hardening

Durable configuration and troubleshooting guide for private-repo WSL2 GitHub Actions runners (complements `templates/github-private-runner/` and ADR 0026/0032).

## Security Rules

- **Private repos only:** Persistent self-hosted runners must only register on private repositories owned by you or your trusted team. Public repositories use GitHub-hosted runners (`ubuntu-latest`).
- **Ephemeral registration tokens:** Request a 1-hour registration token via `gh api -X POST repos/<owner>/<private-repo>/actions/runners/registration-token` and `unset` it immediately after `./config.sh`.
- **No cross-repo credential bleed:** Scope one runner directory (`<runner-dir>`) per repository and avoid placing shared long-lived secrets in shell profiles.

## WSL2 Configuration Files

### `/etc/wsl.conf` (inside the WSL2 distro)

```ini
[boot]
systemd=true

[interop]
appendWindowsPath=true
```

Restart the distro once after editing: `wsl --terminate <distro>`.

### `%USERPROFILE%\.wslconfig` (on Windows host)

```ini
[wsl2]
vmIdleTimeout=-1
memory=8GB
swap=2GB
```

`vmIdleTimeout=-1` prevents Windows from shutting down an idle WSL2 VM while the runner waits for queued workflow jobs.

## Keep-Alive Across Windows Reboots

Create a hidden logon Scheduled Task under the **same Windows user and elevation context** that owns the distro:

```powershell
$distro = '<distro>'
$action = New-ScheduledTaskAction -Execute 'wsl.exe' -Argument "-d $distro --exec sleep infinity"
$trigger = New-ScheduledTaskTrigger -AtLogOn
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero)
Register-ScheduledTask -TaskName "WSL-KeepAlive-$distro" -Action $action -Trigger $trigger -Settings $settings -Description "Keep $distro running for private-repo GitHub Actions runner"
```

## Windows 11 Admin Protection Gotcha

When Windows Admin Protection is enabled, WSL distributions registered under one account/elevation context are hidden from the other context, reporting *"no installed distributions"* alongside an Admin Protection notice. Follow this split-shell rule:

- **Elevated shell (if the runner distro was registered elevated):** run `wsl.exe -d <distro> -u <runner-user> -- ...`, Scheduled Task registration, and `runner_doctor.py --check-wsl`. Always pass `-d <distro>` explicitly so commands never land on a default distro (such as `Ubuntu`).
- **Non-elevated user shell:** run `gh` and `az` CLI commands (which hold user OAuth/CLI sessions) and check `if ($LASTEXITCODE -ne 0) { throw ... }` after every native call.

## Line-Ending Hygiene (`.gitattributes`)

Editing `.sh` files on Windows can silently introduce CRLF (`\r\n`), causing `/usr/bin/env: 'bash\r': No such file or directory` on the runner. Pin LF line endings in the repo root `.gitattributes`:

```gitattributes
*.sh text eol=lf
```

## Azure PowerShell (`Az.*`) & Bicep Baseline

For unattended Azure/AVD deployment workflows, install and verify both the `Az.*` modules and Bicep under the runner service user (replacing `<distro>` and `<runner-user>`):

```powershell
$ErrorActionPreference = 'Stop'
$distro = '<distro>'
$runnerUser = '<runner-user>'
$wslScript = @'
$ErrorActionPreference = 'Stop'
$needed = @(
    'Az.Accounts', 'Az.Compute', 'Az.DataProtection', 'Az.DesktopVirtualization',
    'Az.KeyVault', 'Az.MarketplaceOrdering', 'Az.Monitor', 'Az.NetAppFiles',
    'Az.Network', 'Az.OperationalInsights', 'Az.PrivateDns', 'Az.RecoveryServices',
    'Az.Resources', 'Az.Storage', 'Az.Subscription'
)
$missing = @($needed | Where-Object { -not (Get-Module -ListAvailable -Name $_) })
if ($missing.Count -gt 0) {
    Set-PSRepository -Name PSGallery -InstallationPolicy Trusted
    foreach ($m in $missing) {
        Install-Module -Name $m -Scope CurrentUser -Force -AllowClobber -Repository PSGallery
    }
}
foreach ($m in $needed) {
    if (-not (Get-Module -ListAvailable -Name $m)) { throw "Missing module: $m" }
}
'@
$encoded = [Convert]::ToBase64String([System.Text.Encoding]::Unicode.GetBytes($wslScript))
wsl.exe -d $distro -u $runnerUser -- pwsh -NoProfile -NonInteractive -EncodedCommand $encoded
if ($LASTEXITCODE -ne 0) { throw "Az module setup failed with exit ${LASTEXITCODE}" }

wsl.exe -d $distro -u $runnerUser -- az bicep install
if ($LASTEXITCODE -ne 0) { throw "az bicep install failed with exit ${LASTEXITCODE}" }
wsl.exe -d $distro -u root -- install -m 0755 "/home/${runnerUser}/.azure/bin/bicep" /usr/local/bin/bicep
if ($LASTEXITCODE -ne 0) { throw "bicep PATH install failed with exit ${LASTEXITCODE}" }
wsl.exe -d $distro -u $runnerUser -- bicep --version
if ($LASTEXITCODE -ne 0) { throw "bicep --version failed with exit ${LASTEXITCODE}" }
```

## `AVD_RUNNER` Routing Matrix

Workflows opt in via `runs-on: ${{ vars.AVD_RUNNER || 'ubuntu-latest' }}`:

| `AVD_RUNNER` value | Target | Cost / Limits | When to use |
|---|---|---|---|
| `wsl` | Local WSL2 Ubuntu runner | `$0` Azure, `$0` GitHub min, no 2 h timeout | Default for workstation-attended and long runs |
| `aca` | Azure Container Apps Job (`templates/github-private-runner/`) | `$0` idle, billed per run second, 2 h cap | Short runs when the local workstation is offline |
| `self-hosted` | First available self-hosted runner | Depends on which picks up | Quick checks only (avoid for `> 2 h` jobs) |
| _(deleted / unset)_ | GitHub-hosted `ubuntu-latest` | 2,000 min/month private pool on GitHub Free (ADR 0026) | Emergency fallback or light CI |

## Troubleshooting Table

| Symptom | Likely cause | Fix |
|---|---|---|
| Runner shows `offline` on GitHub | WSL2 VM stopped or `actions.runner.*` service exited | Verify `wsl -l -v`, restart VM or keep-alive task, run `sudo ./svc.sh start` |
| `wsl -l -v` shows no distros + Admin Protection warning | Token/account context mismatch under Windows 11 Admin Protection | Re-run from the user context that registered `<distro>` |
| Jobs stuck `queued` forever | `AVD_RUNNER` label matches no online runner | Run `runner_doctor.py --online` and fix label mismatch or switch `AVD_RUNNER` |
| `/usr/bin/env: 'bash\r'` error | CRLF line endings committed from Windows | Add `*.sh text eol=lf` in `.gitattributes`, renormalize, push |
| Runner fails checkout or step with `No space left on device` | Accumulated `_work/` build residue | Stop service briefly if busy, remove old `<runner-dir>/_work/*` job folders, restart service |
| Runner stays offline after > 30 days or broken auto-update | Stale runner credentials or corrupt binary | Obtain a fresh 1-hour registration token and re-run `./config.sh --unattended --replace` |
| CI job fails with missing `Az.*` cmdlet/module | `Az.*` modules not installed under runner service user's `CurrentUser` scope | Run the `Az.*` verification snippet with `wsl.exe -d <distro> -u <runner-user>` |
| `bicep: command not found` or `az bicep version` exits `1` | `az bicep install` writes to `~/.azure/bin/bicep`, not system PATH | Run `az bicep install` as `<runner-user>`, then `install -m 0755 /home/<runner-user>/.azure/bin/bicep /usr/local/bin/bicep` as `root` |
