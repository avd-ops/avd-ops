---
name: avd-ops-wsl-runner
description: "Set up, diagnose, recover, harden, and switch private-repo WSL2 self-hosted GitHub Actions runners (with Azure Container Apps Job fallback via templates/github-private-runner/). Use when configuring a WSL runner, troubleshooting offline/stuck actions.runner services, Windows 11 Admin Protection distro-visibility mismatches, systemd persistence, CRLF script failures, _work/ disk cleanup, or switching AVD_RUNNER routing."
argument-hint: "[--repo <owner>/<private-repo> --distro <name>]"
---

# avd-ops WSL Runner

Use this skill to keep private-repo WSL2 self-hosted GitHub Actions runners durable and predictable across Windows reboots, idle timeouts, and runner auto-updates.

## Security Boundary (Non-Negotiable)

- **Private repositories only.** Never register or attach a persistent self-hosted WSL runner to a public repository — any external pull request could execute arbitrary code on the host.
- **No stored or printed tokens.** Obtain 1-hour registration tokens on demand with `gh api -X POST repos/<owner>/<private-repo>/actions/runners/registration-token`, pass them directly to `config.sh`, and `unset` them immediately afterward. Never commit or paste PATs, runner credentials, or private repo names into public repos, issues, or PRs.
- For optional scale-to-zero cloud fallback (`< 2 h` runs when the workstation is offline), see [templates/github-private-runner/](../../../templates/github-private-runner/README.md).

## Procedure

1. **Run diagnostics first.** From the `avd-ops` root (`py -3` on Windows, `python3` on Linux/Cloud Shell):

   ```powershell
   # Offline check and safe recovery plan
   py -3 .claude/skills/avd-ops-wsl-runner/scripts/runner_doctor.py --repo <owner>/<private-repo> --distro <distro>

   # Live GitHub API + local WSL2 diagnostics (verifies repo is private!)
   py -3 .claude/skills/avd-ops-wsl-runner/scripts/runner_doctor.py --repo <owner>/<private-repo> --distro <distro> --online --check-wsl
   ```

   If `runner_doctor.py` reports a **public repository**, stop immediately and refuse registration.
2. **Apply first-time setup & hardening.** Read [WSL runner hardening](./references/wsl-runner-hardening.md) and confirm:
   - `.gitattributes` enforces `*.sh text eol=lf` so scripts edited on Windows never fail with `\r` line-ending errors.
   - `/etc/wsl.conf` sets `[boot]` `systemd=true`.
   - `%USERPROFILE%\.wslconfig` sets `vmIdleTimeout=-1` (with explicit memory/swap limits).
   - A Windows logon Scheduled Task keeps WSL2 resident (`wsl.exe -d <distro> --exec sleep infinity`).
   - Required tools exist on Linux PATH (`az`, `bicep`, `pwsh`, `gh`, `python3`, `jq`, `terraform`). Copy the `az bicep install` binary from `~/.azure/bin/bicep` to `/usr/local/bin/bicep` (`0755`) and install required `Az.*` PowerShell modules under the runner service user (see [WSL runner hardening](./references/wsl-runner-hardening.md)).
3. **Recover an offline or stuck runner.**
   - If `wsl -l -v` prints a Windows Admin Protection warning or hides distros, match the exact Windows account/elevation context used when registering the distro. Always pass `-d <distro> -u <runner-user>` explicitly (never rely on the default distro), and keep `gh`/`az` CLI calls in the non-elevated user shell when Admin Protection separates the elevated WSL context.
   - Inspect service health inside WSL: `sudo ./svc.sh status` and `journalctl -u 'actions.runner.*' -n 50 --no-pager`.
   - Prune stale `_work/` directories when free disk drops below 15 GB.
   - If offline > 30 days or wedged after an auto-update, re-register cleanly with `--unattended --replace` using a fresh 1-hour registration token (exact commands emitted by `runner_doctor.py`).
4. **Switch runner targets without editing workflows.** Update the repository variable `AVD_RUNNER` (matching `runs-on: ${{ vars.AVD_RUNNER || 'ubuntu-latest' }}`):
   - `wsl` — local WSL2 runner (zero Azure cost, no 2 h timeout).
   - `aca` — scale-to-zero Azure Container Apps Job (`< 2 h` runs when workstation is offline).
   - `self-hosted` — any online self-hosted runner (avoid for `> 2 h` jobs if `aca` is online).
   - Clear/delete `AVD_RUNNER` — revert to GitHub-hosted `ubuntu-latest` (mindful of the 2,000 min/month private-repo pool on GitHub Free, ADR 0026).
