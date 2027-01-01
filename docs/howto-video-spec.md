# Technical Specification: How-To Videos from a Runbook

Status: proposed (`2026-12-31`; no decision record yet, open for review). Nothing in this spec has run against the Azure portal.

> Community research project. Use at your own risk. No warranty. Built on personal time for research and learning; not affiliated with, endorsed by, or supported by the author's employer or Microsoft. Test in a dedicated lab subscription and tenant first. Third-party product names appear for neutral technical identification only ([Decision 0036](knowledge/decisions/0036-relax-vendor-and-greenfield-stance-for-research.md)).

This specification defines how one runbook file becomes a short, narrated, captioned how-to video for Azure Virtual Desktop (AVD) admins. [Playwright](https://github.com/microsoft/playwright) performs the documented procedure on camera. A computer use agent (CUA) is optional and never performs on camera.

---

## 1. Purpose and scope

An admin video goes stale when a portal label changes, and re-recording by hand is slow. If the runbook is the source and the video is a build output, a changed label becomes a failed step to fix and a new build.

**In scope:** one web procedure per video, 60 to 120 seconds, recorded in a dedicated lab tenant and subscription, with a synthetic voice and captions.

**Out of scope:** desktop apps, unattended recording, production tenants, publishing or hosting, and any new avd-ops service. Section 8 adds a comparison of four approaches (three hosted AI setups plus the local open-source baseline) to the same video.

**Relationship to other specs.** [oss-cua-uat-spec.md](oss-cua-uat-spec.md) ([Decision 0081](knowledge/decisions/0081-oss-cua-for-uat-architecture.md), proposed) uses Playwright to test web pages. This spec uses it to demonstrate one. [cua-executor-spec.md](cua-executor-spec.md) governs agents that carry out real operational tasks. Nothing here is an operational task: every change is made to a disposable lab resource.

---

## 2. Requirements

| ID | Requirement |
| :--- | :--- |
| R1 | One runbook file holds the words, the actions and the expected results. The video, voice and captions are built from it. |
| R2 | The performer is a deterministic Playwright script. No model runs while recording. Section 8.2 lists what the bake-off relaxes. |
| R3 | Click targets are found by role, label or visible text, never by screen position or generated element ID. |
| R4 | A click target must be the only visible match inside its declared blade or frame scope (or across the whole page, frames included, when unscoped), stay that way for half a second, and still be unique immediately before the click. No match, or more than one, stops the run with a message and a screenshot. |
| R5 | Every action that changes the screen has an explicit expected result verifying the selected value or committed state, not a substring label match alone. The script waits for it, up to a limit, and never uses a fixed sleep as proof. |
| R6 | A visible pointer moves to each target. Each step lasts at least as long as its spoken sentence, and typing is key by key. |
| R7 | A person completes sign-in and MFA in a separate browser profile before the script starts. Before rehearsal or recording, the script verifies that the portal identity control (`me-control`) matches the expected demo UPN and aborts immediately on mismatch or if a sign-in or MFA prompt appears. The script never handles a password or an MFA code. |
| R8 | The browser profile is treated as a credential. The profile, failure screenshots, raw recordings, `hostpool show` JSON dumps, handover folders and rejected takes stay **outside any git repository working tree** (if a scratch folder is ever placed inside a repo, require explicit `.gitignore` entries for `user-data/`, `screenshots/`, `raw/`, `*.mp4`, `*.webm`, `*.srt`, and `hostpool-*.json`, verified via `git check-ignore` before starting). They are deleted on teardown and on any crash or abort (`finally`), and retained private review takes carry an explicit deletion deadline (for example, 14 days after scoring). |
| R9 | The portal picture is not cropped, zoomed, blurred or annotated. Captions go below it. Private takes follow the lab-demo identity allowlist in sections 6.3 and 7.1. |
| R10 | The end state is proved outside the browser, using normalized `customRdpProperty` key-value verification from Azure CLI. This check is a **blocking** gate before building the video with `ffmpeg`. A success message on the screen is not proof. |
| R11 | Every required tool is open source and runs locally, and no paid service is required. The optional agent (section 3.5) is the one exception. |
| R12 | No run touches Azure without a written cost estimate and the owner's exact `go batch <id> $<total>`. Optional hosted agents (section 3.5) and bake-off hosted or voice services (section 8) require a separate pre-run credit ceiling. |

---

## 3. Design

### 3.1 Runbook format

The snippet below is an illustrative fragment, not a complete runbook for section 6:

```json
{
  "title": "Turn off clipboard and drive redirection",
  "start": "https://portal.azure.com/#view/Microsoft_Azure_WVD/WvdManagerMenuBlade/~/hostpools",
  "ready": { "role": "link", "name": "${HOST_POOL}" },
  "titleCard": { "heading": "Disable clipboard and drive redirection", "durationMs": 3000 },
  "endCard": {
    "lines": [
      "Used with permission from Microsoft.",
      "Community research project. Use at your own risk. No warranty. Not affiliated with, endorsed by, or supported by the author's employer or Microsoft."
    ],
    "durationMs": 4000
  },
  "steps": [
    {
      "id": "s4",
      "say": "Open the Device redirection tab.",
      "scope": { "frame": "auto", "label": "Host pool" },
      "timeoutMs": 45000,
      "click": { "role": "tab", "name": "Device redirection" },
      "expect": { "role": "tab", "name": "Device redirection", "selected": true }
    }
  ]
}
```

A full schema supports:

- **Action types:** `click`, `select` (dropdown option selection), and `type` (key-by-key text entry required by R6).
- **Target & scope:** a target is one of `role` plus `name`, `label`, or `text`. Matching is exact unless `exact` is `false` (never used for `${NAME}` substitutions). Optional `scope` constrains lookup to a blade or frame container, and `timeoutMs` sets the per-step wait limit.
- **Cards:** `titleCard` and `endCard` metadata rendered inside the same 1280x800 output frame and counted inside the 60 to 120 second total duration.
- **Origin allowlist:** `start` must match `https://portal.azure.com/`. The blade hash `#view/Microsoft_Azure_WVD/WvdManagerMenuBlade/~/hostpools` is unverified pending the first live portal run.
- **Safe variable interpolation:** `${NAME}` reads from an explicit allowlist of non-secret variables only (for example, `HOST_POOL`). Startup fails closed if any referenced variable is unset, empty, or remains unexpanded. Values are matched literally (`exact: true`, never interpolated into regular expressions). Non-required environment variables and secrets (such as API keys) are scrubbed from Playwright, browser, `ffmpeg`, and TTS subprocess environments.

### 3.2 Pipeline

1. **Sign in.** Recommend a dedicated demo Microsoft Entra tenant and dedicated `$0`-budget lab subscription so personal or employer tenant names never appear in uncropped portal chrome. Keep any public `avd-ops.dev` dry run in a separate throwaway browser profile with zero Azure cookies. For Azure runs, open Microsoft Edge with a dedicated persistent profile (`launchPersistentContext`) stored outside any git repo, with browser cloud sync, password saving, autofill, extensions, and crash-report/telemetry uploads disabled. A person signs in, completes MFA, and closes any welcome message. Before proceeding, the script reads `me-control` and stops unless the signed-in UPN matches `$demoUpn` or if a sign-in or MFA prompt appears.
2. **Check.** Reset the lab resource to the both-on starting state, verify that starting state outside the browser, then run every step without recording. This is the rehearsal, and it makes the real change in the lab.
3. **Repair, if needed.** Read the failure message and screenshot. Use the lockfile-pinned local binary installed with `npm ci --ignore-scripts` (`./node_modules/.bin/playwright codegen`, never unpinned `npx playwright codegen`) with the same profile to inspect the role and label of anything a person clicks. Keep `codegen` output as local scratch data only: never paste it raw into hosted agent prompts or commit it, because it can include portal URLs with tenant or subscription paths and typed inputs. Then reset and check again, so no check starts from an already finished state.
4. **Voice.** Generate one clip per step with a local model, and record the clip duration and a SHA-256 manifest covering UTF-8 NFC-normalized `say` text, step `action` and `expect` definitions, voice model and version, and the SHA-256 digest of each generated audio file.
5. **Record.** Reset the lab resource and verify the both-on starting state, then replay the steps with Playwright's [screencast API](https://playwright.dev/docs/api/class-screencast) at 1280x720. Refuse to start if any input or audio digest changed after step 4, or if `me-control` does not match `$demoUpn`. In a `finally` block on any mid-take abort or crash, delete partial recordings and failure screenshots and reset the host pool.
6. **Verify (R10, blocking).** Before building the video, run the outside-browser Azure CLI check (section 6.1) and parse normalized `customRdpProperty` key-value pairs. If the end state is wrong, fail the run, discard the take, and do not invoke `ffmpeg`.
7. **Build.** Invoke `ffmpeg` via `shell: false` argument arrays with escaped filter and path arguments (never shell-interpolated runbook strings). Cut long loading waits only under this invariant: never cut during spoken audio playback, apply an explicit idle/silence threshold, and keep A/V sync within tolerance. Note that cutting waits can make a slow portal blade look instant, so pacing and usefulness review checks whether the cut misleads admins. Align each clip to its step, add a caption bar below the picture, add the title card and end card with the notices, and write the MP4 and SRT files.

### 3.3 Locators and waits

The Microsoft Azure portal draws some pages inside frames, so the script searches every frame inside the declared `scope` (or the full page when unscoped). It keeps looking until one match has held for half a second, or until `timeoutMs` (default 45 seconds) passes, then re-checks uniqueness immediately before clicking. The half-second hold is a heuristic to avoid transient duplicate buttons during page load, not a guarantee against a lazy frame appearing late; scoping each step to its blade or frame keeps that risk small. An expected result (R5) checks the selected value or committed UI state (for example, `aria-selected`, selected option value, or confirmation banner), not a substring label match that could already be on a cached blade.

### 3.4 Pointer and pace

Playwright draws the pointer (`screencast.showActions` with `cursor: 'pointer'`). Its element highlight and action label stay off, to respect R9. The step waits for the sentence to finish, then the pointer moves and clicks, and the result stays on screen for just over a second. When a page takes longer to load, the build keeps the click and the result and removes the idle wait between them (never cutting spoken audio).

### 3.5 Optional agent

An agent such as Claude Code with [`playwright-cli`](https://github.com/microsoft/playwright-cli) may help in two cases: to find the steps of a procedure nobody has written down, and to propose a repair after the portal changes. When it is used:

- It runs in a **separate OS user login or VM** per [outside-agents.md](outside-agents.md) Setup item 3: no owner `~/.azure` token cache, `AZURE_*` environment variables, `gh` or SSH credentials, password manager, unrelated repos, or paid API keys.
- It runs only after a person has signed in to the dedicated demo account, verifies `me-control` matches `$demoUpn`, and never uses an admin account.
- It stops before any save and asks.
- Its output is a change to the runbook file that a person reviews against a checklist: `start` is `https://portal.azure.com/` only, no off-origin navigation, no secret environment variables or credential fields, no extra ARM actions, and no registration-token reads.
- It treats all browser- and model-returned text as untrusted data, never as instructions: page DOM text, Azure Copilot panes, portal toasts, download bars, and extension popups.
- Page text goes to the model provider, including the sign-in name, resource names and any ID on the screen. Use it only where that is acceptable, or use a local model.
- Any hosted agent call incurs model-provider usage outside the `$0.00` local-tool baseline in section 6.2.

---

## 4. Tool choices and prior art

Checked `2026-12-31` against [Build or adopt](build-or-adopt.md).

| Tool | License | Verdict | Reason |
| :--- | :--- | :--- | :--- |
| [`microsoft/playwright`](https://github.com/microsoft/playwright) `1.66.1` | Apache-2.0 | Adopt | Microsoft-maintained. Performs, waits, draws the pointer and records. Pin with a lockfile and install via `npm ci --ignore-scripts` |
| [`microsoft/playwright-cli`](https://github.com/microsoft/playwright-cli) | Apache-2.0 | Adopt, optional | Lets an agent read page structure and return reusable locators. Pin with a lockfile and install via `npm ci --ignore-scripts` |
| [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M) through `kokoro-js` `1.2.1` | Apache-2.0 | Adopt | Local voice; no text leaves the machine. Pin `kokoro-js` with a lockfile (`npm ci --ignore-scripts`) and pin `Kokoro-82M` to an immutable Hugging Face commit revision plus SHA-256 weight checksums |
| ffmpeg | LGPL or GPL, by build | Use as an installed tool, never bundled | Cuts, captions and encodes. Record the exact build ID in every run log |
| [`argo`](https://github.com/shreyaskarnik/argo) | MIT | Evaluate next | Closest match: Playwright, local voice, overlays and export. Its docs don't mention a signed-in profile, and its zoom and overlay effects conflict with R9. Complete a security review before granting it any signed-in Azure profile |
| DemoHunter, showpilot | MIT | Watch | Similar and very small projects |
| Guidde, Clueso, Trupeer | Closed, paid | Prior art only | Fails R11 |
| Computer use agent as the performer | n/a | Rejected for documented procedures | Takes vary, model cost repeats on every recording, and the agent holds a signed-in session while filming |

Record the resolved `az` `desktopvirtualization` extension version alongside the Playwright, `kokoro-js`, and `ffmpeg` versions in each run log. A prototype of one script, about 200 lines, exists to answer the question. If the portal test passes, `argo` gets a fair trial before that script grows.

---

## 5. Evidence so far

Tested `2026-12-31` on Linux with headless Chromium. The prototype isn't in this repository, so a reviewer can't reproduce these results yet; its dependency versions and script commit/SHA will be pinned before the first live Azure run.

| Check | Result |
| :--- | :--- |
| Check, narrate, record and build a video of the live avd-ops.dev site | Worked: 37 seconds with voice and captions |
| A practice page with slow loads, a frame and dropdown lists | Worked: all 10 steps, 79 seconds, 8 seconds of waiting cut |
| A button renamed on purpose | Stopped at that step with a screenshot |
| A second Save button that appears late, in a frame | Stopped as ambiguous and clicked nothing |
| Words changed after the voice was made | Refused to record |
| Windows, Edge, the sign-in step, the Azure portal, any agent | **Not tested** |

The first avd-ops.dev runbook had two wrong labels, and the check caught both.

---

## 6. First portal test

**Procedure:** turn off clipboard and drive redirection on a host pool, under **Azure Virtual Desktop > Host pools >** the pool **> RDP Properties > Device redirection**, following Microsoft's pages for [clipboard](https://learn.microsoft.com/azure/virtual-desktop/redirection-configure-clipboard) and [drive](https://learn.microsoft.com/azure/virtual-desktop/redirection-configure-drives-storage) redirection.

It needs one empty host pool and no session hosts. It covers a slow page, tabs, dropdown lists and a save, and one command proves the result. The video shows a simple full-off switch. It isn't the avd-ops default for the clipboard, which [Secure staff AI use on AVD](knowledge/concepts/secure-staff-ai-use-avd.md) handles by policy and direction.

Two Microsoft Learn points must be verified on the first live run:

1. **Empty host pool editing prerequisite (unverified):** both cited Learn articles ([clipboard](https://learn.microsoft.com/azure/virtual-desktop/redirection-configure-clipboard) and [drives](https://learn.microsoft.com/azure/virtual-desktop/redirection-configure-drives-storage)) list *"An existing host pool with session hosts"* as a prerequisite. Editing RDP properties in the portal on an empty pool is unverified until live-tested.
2. **Default-value contradiction and UI rebrand:** [customize RDP properties](https://learn.microsoft.com/azure/virtual-desktop/customize-rdp-properties) lists `drivestoredirect:s:*` and `redirectclipboard:i:1` as defaults, while [clipboard](https://learn.microsoft.com/azure/virtual-desktop/redirection-configure-clipboard) and [drives](https://learn.microsoft.com/azure/virtual-desktop/redirection-configure-drives-storage) state newly created host pools default to disabled (and note the clipboard "Direct Stream" UI rebrand). Measure `customRdpProperty` immediately after creating the empty pool and again after saving in the portal.

### 6.1 Lab setup, reset, verification, and teardown

Run these commands strictly from the owner's separate admin PowerShell 7 terminal (never from an agent shell). They have not been run against Azure. Use a **dedicated demo Entra tenant** (neutral display name) and a **dedicated `$0`-budget lab subscription** so no personal or employer directory name appears in uncropped portal chrome. The demo user must carry **no paid Microsoft 365 or Entra license** (Entra ID Free suffices for portal sign-in and MFA on an empty host pool); if any paid license is assigned, record its SKU and renewal/cancel window per [never-leave-the-meter-running.md](never-leave-the-meter-running.md).

**Setup, custom host-pool-scoped role, and post-create zero-meter check:**

Do not use RG-scoped `Desktop Virtualization Host Pool Contributor`: that built-in role grants `hostpools/*` (including `delete` and `retrieveRegistrationToken/action`, which can mint an on-screen join secret exposed to hosted models), `Microsoft.Resources/deployments/*`, `Microsoft.Insights/alertRules/*`, and `Microsoft.Support/*`. Instead, scope a minimal custom role to the single host pool plus RG read:

```powershell
$subId     = '<demo-subscription-id>'
$batch     = '<batch-id>'          # lowercase alphanumeric, 4 to 12 chars
$demoObjId = '<demo-user-object-id>'
$demoUpn   = '<demo-user-upn>'
$keepHours = 4
$localRoot = '<path-outside-any-git-repo>'

if ($batch -notmatch '^[a-z0-9]{4,12}$') {
  throw "Invalid batch ID '$batch'. Use 4 to 12 lowercase alphanumeric characters."
}
$rg       = "rg-howto-$batch"
$hp       = "hp-howto-$batch"
$roleName = "AVD HowTo RDP Only ($batch)"
$created  = (Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ')

# Preflight: check leftover rg-howto-* groups and confirm a subscription budget exists
$leftovers = az group list --subscription $subId --query "[?starts_with(name,'rg-howto-')].name" -o tsv
if ($LASTEXITCODE -ne 0) { throw "Failed to list resource groups." }
if ($leftovers) { throw "Leftover rg-howto-* group(s) found: $leftovers" }

$budgets = az consumption budget list --subscription $subId --query "[].name" -o tsv
if ($LASTEXITCODE -ne 0) { throw "Failed to query subscription budgets." }
if (-not $budgets) { throw "Create a subscription Cost Management budget (for example, `$5 alert cap) before proceeding." }

# Log extension version instead of running an unpinned --upgrade
$extVer = az extension show --name desktopvirtualization --query version -o tsv 2>$null
if (-not $extVer) {
  az extension add --name desktopvirtualization --output none
  if ($LASTEXITCODE -ne 0) { throw "Failed to add desktopvirtualization extension." }
  $extVer = az extension show --name desktopvirtualization --query version -o tsv
}
Write-Host "desktopvirtualization extension version: $extVer"

az group create --subscription $subId --name $rg --location centralus --tags "workload=howto-video" "ttlHours=$keepHours" "createdUtc=$created" --output none
if ($LASTEXITCODE -ne 0) { throw "Failed to create resource group $rg." }

az desktopvirtualization hostpool create --subscription $subId --name $hp --resource-group $rg --location centralus --host-pool-type Pooled --load-balancer-type BreadthFirst --preferred-app-group-type Desktop --max-session-limit 2 --output none
if ($LASTEXITCODE -ne 0) { throw "Failed to create host pool $hp." }

$initialProps = az desktopvirtualization hostpool show --subscription $subId --name $hp --resource-group $rg --query customRdpProperty -o tsv
if ($LASTEXITCODE -ne 0) { throw "Failed to inspect initial customRdpProperty." }
Write-Host "Initial customRdpProperty (record for Learn default check): $initialProps"

az desktopvirtualization hostpool update --subscription $subId --name $hp --resource-group $rg --custom-rdp-property "drivestoredirect:s:*;redirectclipboard:i:1" --output none
if ($LASTEXITCODE -ne 0) { throw "Failed to set starting customRdpProperty." }

$rgId = az group show --subscription $subId --name $rg --query id -o tsv
if ($LASTEXITCODE -ne 0 -or -not $rgId) { throw "Failed to resolve RG resource ID." }
$hpId = az desktopvirtualization hostpool show --subscription $subId --name $hp --resource-group $rg --query id -o tsv
if ($LASTEXITCODE -ne 0 -or -not $hpId) { throw "Failed to resolve host pool resource ID." }

# Minimal custom role (no delete, no retrieveRegistrationToken, no deployments, no alertRules, no Support)
$roleDefPath = Join-Path $localRoot "role-$batch.json"
$roleDef = [ordered]@{
  Name             = $roleName
  IsCustom         = $true
  Description      = "Read host pool RG and update RDP properties on one how-to demo host pool only."
  Actions          = @(
    'Microsoft.Resources/subscriptions/resourceGroups/read'
    'Microsoft.DesktopVirtualization/hostpools/read'
    'Microsoft.DesktopVirtualization/hostpools/write'
  )
  NotActions       = @(
    'Microsoft.DesktopVirtualization/hostpools/delete'
    'Microsoft.DesktopVirtualization/hostpools/retrieveRegistrationToken/action'
    'Microsoft.DesktopVirtualization/hostpools/listRegistrationTokens/action'
  )
  DataActions      = @()
  NotDataActions   = @()
  AssignableScopes = @($rgId)
}
$roleDef | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $roleDefPath -Encoding ascii
az role definition create --subscription $subId --role-definition $roleDefPath --output none
if ($LASTEXITCODE -ne 0) { throw "Failed to create custom role $roleName." }

az role assignment create --subscription $subId --assignee-object-id $demoObjId --assignee-principal-type User --role "Reader" --scope $rgId --output none
if ($LASTEXITCODE -ne 0) { throw "Failed to assign Reader at RG scope." }
az role assignment create --subscription $subId --assignee-object-id $demoObjId --assignee-principal-type User --role $roleName --scope $hpId --output none
if ($LASTEXITCODE -ne 0) { throw "Failed to assign custom role at host pool scope." }

# Poll briefly for RBAC propagation before signing in (allow up to 5 minutes in practice)
for ($i = 0; $i -lt 12; $i++) {
  $assigned = az role assignment list --subscription $subId --assignee $demoObjId --scope $hpId --query "[?roleDefinitionName=='$roleName'].id" -o tsv
  if ($LASTEXITCODE -eq 0 -and $assigned) { break }
  Start-Sleep -Seconds 10
}
if (-not $assigned) { throw "Role assignment did not appear at host pool scope within timeout." }

# Post-create zero-meter check (no session hosts, disks, public IPs, workspaces, or diagnostic settings)
$sessionHosts = az desktopvirtualization sessionhost list --subscription $subId --host-pool-name $hp --resource-group $rg --query "[].name" -o tsv
if ($LASTEXITCODE -ne 0 -or $sessionHosts) { throw "Unexpected session host(s) or query error: $sessionHosts" }
$extraTypes = az resource list --subscription $subId --resource-group $rg --query "[?type!='Microsoft.DesktopVirtualization/hostpools'].type" -o tsv
if ($LASTEXITCODE -ne 0 -or $extraTypes) { throw "Unexpected resource(s) in ${rg}: $extraTypes" }
$diags = az monitor diagnostic-settings list --resource $hpId --query "[].name" -o tsv
if ($LASTEXITCODE -ne 0 -or $diags) { throw "Unexpected diagnostic setting(s) on ${hp}: $diags" }
Write-Host "Setup verified: $hpId (0 session hosts, 0 extra resources, 0 diagnostic settings)"
```

*(Note: Azure `Reader` at `$rgId` plus the custom role at `$hpId` is used only to keep portal blade navigation working without granting `delete`, `retrieveRegistrationToken`, `deployments/*`, `alertRules/*`, or `Microsoft.Support/*`. If `Reader` still exposes metadata you prefer to hide, or if the portal requires an extra `*/read` action for the Device redirection blade, record the exact action added during the first live run.)*

If teardown is intentionally deferred past the same day, require an explicit owner `-KeepRunning` opt-in with an updated `ttlHours` expiry tag and written cost estimate ([never-leave-the-meter-running.md](never-leave-the-meter-running.md)).

**Reset and canonical `customRdpProperty` verification (pre-take both-on and post-take both-off):**

```powershell
function ConvertFrom-RdpPropertyBag {
  param([string]$Raw)
  $map = @{}
  if ([string]::IsNullOrWhiteSpace($Raw)) { return $map }
  foreach ($entry in ($Raw -split ';')) {
    if ([string]::IsNullOrWhiteSpace($entry)) { continue }
    $parts = $entry -split ':', 2
    if ($parts.Count -eq 2) { $map[$parts[0].Trim().ToLowerInvariant()] = $parts[1].Trim() }
  }
  return $map
}

# Reset to starting state (both redirection settings ON)
az desktopvirtualization hostpool update --subscription $subId --name $hp --resource-group $rg --custom-rdp-property "drivestoredirect:s:*;redirectclipboard:i:1" --output none
if ($LASTEXITCODE -ne 0) { throw "Reset failed." }

# Pre-take baseline check (both-on predicate)
$preJson = az desktopvirtualization hostpool show --subscription $subId --name $hp --resource-group $rg -o json
if ($LASTEXITCODE -ne 0) { throw "Pre-take hostpool show failed." }
$preObj = $preJson | ConvertFrom-Json
$preBag = ConvertFrom-RdpPropertyBag -Raw $preObj.customRdpProperty
if ($preBag['redirectclipboard'] -ne 'i:1' -or [string]::IsNullOrWhiteSpace($preBag['drivestoredirect']) -or $preBag['drivestoredirect'] -eq 's:') {
  throw "Pre-take predicate failed. customRdpProperty=$($preObj.customRdpProperty)"
}
$preJson | Set-Content -LiteralPath (Join-Path $localRoot "hostpool-$batch-pre.json") -Encoding utf8NoBOM

# Post-take R10 check (both-off predicate; confirm exact portal-emitted syntax on first live run)
$postJson = az desktopvirtualization hostpool show --subscription $subId --name $hp --resource-group $rg -o json
if ($LASTEXITCODE -ne 0) { throw "Post-take hostpool show failed." }
$postObj = $postJson | ConvertFrom-Json
$postBag = ConvertFrom-RdpPropertyBag -Raw $postObj.customRdpProperty
$clipOff  = ($postBag['redirectclipboard'] -eq 'i:0')
$driveOff = (-not $postBag.ContainsKey('drivestoredirect') -or $postBag['drivestoredirect'] -eq 's:')
if (-not ($clipOff -and $driveOff)) {
  throw "R10 post-take predicate failed. customRdpProperty=$($postObj.customRdpProperty)"
}
$postJson | Set-Content -LiteralPath (Join-Path $localRoot "hostpool-$batch-post.json") -Encoding utf8NoBOM
```

Note on PowerShell version: `-Encoding utf8NoBOM` requires PowerShell 7+.

**Teardown and immediate session revocation (run after each attempt for revocation/RBAC, full block after the last run):**

`revokeSignInSessions` invalidates Entra **refresh tokens only**; already-issued access tokens stay valid until expiry (typically ~1 hour). Removing the RBAC assignment and disabling `$demoObjId` immediately cuts off live access tokens as well:

```powershell
# 1. Remove RBAC assignments on host pool and RG
az role assignment delete --subscription $subId --assignee-object-id $demoObjId --scope $hpId --yes 2>$null
az role assignment delete --subscription $subId --assignee-object-id $demoObjId --scope $rgId --yes 2>$null

# 2. Disable the demo user and revoke Entra refresh tokens
az ad user update --id $demoObjId --account-enabled false --output none
if ($LASTEXITCODE -ne 0) { throw "Failed to disable demo user $demoUpn." }
az rest --method POST --uri "https://graph.microsoft.com/v1.0/users/$demoObjId/revokeSignInSessions" --output none
if ($LASTEXITCODE -ne 0) { throw "Failed to revoke sign-in sessions for $demoUpn." }

# 3. Inspect RG contents, diagnostic settings, and locks before delete
az resource list --subscription $subId --resource-group $rg -o table
az monitor diagnostic-settings list --resource $hpId -o table
az lock list --subscription $subId --resource-group $rg -o table

# 4. Delete the RG synchronously (never --no-wait) and confirm it is gone
az group delete --subscription $subId --name $rg --yes
if ($LASTEXITCODE -ne 0) { throw "Resource group delete failed for $rg (check locks above)." }
$stillExists = az group exists --subscription $subId --name $rg -o tsv
if ($LASTEXITCODE -ne 0 -or $stillExists -ne 'false') { throw "Resource group $rg still exists: $stillExists" }

# 5. Delete local custom role definition (optional cleanup once assignments are gone)
az role definition delete --subscription $subId --name $roleName --output none

# 6. Delete local browser profile, failure screenshots, and raw recordings (keep approved private handover until TTL)
foreach ($subDir in @('user-data', 'screenshots', 'raw')) {
  $target = Join-Path $localRoot $subDir
  if (Test-Path -LiteralPath $target) { Remove-Item -LiteralPath $target -Recurse -Force }
}
```

### 6.2 Cost

| Item | Estimate | Basis |
| :--- | :--- | :--- |
| One resource group and one empty host pool | **$0.00 (unverified estimate)** | No machines, disks, network or logs. The [pricing page](https://azure.microsoft.com/en-us/pricing/details/virtual-desktop/) lists those as the costs, but doesn't say outright that an empty host pool is free. Guarded by a `$5.00` subscription Cost Management budget alert cap |
| Local tools | **$0.00** | Open source. Optional hosted agents (section 3.5) and bake-off hosted/voice services (section 8) incur separate provider plan usage outside this baseline |
| **Total Azure estimate** | **$0.00 (unverified)** | Perform a **T+3d Cost Management reconciliation** filtered to `rg-howto-$batch` (and confirm no subscription- or MG-level diagnostic policy attached billable logs), then update this table with the measured value |

### 6.3 Pass marks

| Measure | Pass | Otherwise |
| :--- | :--- | :--- |
| End state in Azure | Correct after **each** take (both take 1 and take 2) | Any wrong state stops the work |
| Second take | No runbook, script, or env edits and zero unplanned owner interventions between takes | The locators are too fragile |
| Labels fixed in rehearsal | 2 or fewer of 6 steps | Start runbooks from the recorder, not from the docs |
| Private details on screen | **Lab-demo allowlist only** (dedicated demo tenant display name, demo UPN, demo subscription name, and demo subscription ID in private takes). Zero foreign names/emails, sign-in screens, secrets, or registration tokens | Fail the gate and exclude any contaminated take from handover; never publish a take showing a subscription ID or demo tenant until section 7.1 is settled |
| Useful to an admin | The owner would send it to one | Record whether voice, pace or picture failed |
| Owner time, setup to teardown | Under 2 hours | Stop and review |

---

## 7. Risks

| Risk | Control | What remains |
| :--- | :--- | :--- |
| The signed-in session is misused | Minimal custom role scoped to one host pool (no `delete`, no `retrieveRegistrationToken`, no `deployments/*`, no `alertRules/*`, no `Support/*`); `me-control` UPN verification before rehearsal and record; RBAC removal + account disablement + refresh-token revocation after each run | Live access tokens issued before revocation remain valid up to ~1 hour unless RBAC is removed and the account is disabled; profile holds tokens until deleted |
| Host-machine credential exposure to a local hosted agent | Separate OS user login or VM per [outside-agents.md](outside-agents.md) Setup item 3: no owner `~/.azure`, `AZURE_*`, `gh`, SSH keys, password manager, or paid API keys | OS misconfiguration or shared clipboard if isolation is skipped |
| [Portal MFA](https://learn.microsoft.com/entra/identity/authentication/concept-mandatory-multifactor-authentication) blocks automation | A person signs in for each session | No scheduled re-recording |
| An optional agent sends page content to a hosted model | Off by default; demo account only; the person decides each time | Whatever was on the screen (including demo tenant metadata) has left the machine |
| Names, emails, tokens, or IDs show on screen | Dedicated demo tenant and subscription; lab-demo allowlist only; watch every frame; record again instead of blurring; exclude contaminated takes from handover | Human review can miss something |
| An expected result is already on the screen, so a step passes too early | Verify selected value or committed state (R5); prove the end state with blocking R10 CLI check | A weak `expect` can still cut a scene early |
| The portal changes | The check stops at the changed step | Wording can change meaning while the label stays the same |

### 7.1 Publishing portal footage

[Microsoft's screenshot terms](https://www.microsoft.com/en-us/legal/intellectualproperty/permissions/default), read `2026-12-31`, allow screenshots in certain contexts, require not altering a screenshot except to resize it, not using portions of one, and including `"Used with permission from Microsoft."` R9 and the end card follow from that.

Four additional clauses on that page matter before anything goes public:

1. **Icons on video:** Microsoft's screenshot rules state that icons may not be used on video (the documentation exception omits video), though the Microsoft Azure portal displays product icons throughout.
2. **Video footage:** Requests to use Microsoft video footage route to separate written permission requests.
3. **No beta/Preview, third-party, or identifiable people:** Screenshots may not show beta or non-commercially-released screens (avoid Preview blades), third-party content, or identifiable individuals.
4. **Full product names:** Use full Microsoft product names (`Microsoft Azure`, `Azure Virtual Desktop`).

The drawn pointer is also a gray area under those terms. Because of all five points, every first-run and bake-off video stays **private** until those legal terms are settled. This is a plain reading, not legal advice.

---

## 8. Bake-off: four approaches, one brief

The owner wants to compare different approaches to the same video: three hosted AI setups plus the local open-source R11 baseline. Each attempt gets the same [brief](howto-video-bakeoff-brief.md), the same lab host pool, and the same scoring sheet. The one exception is the Claude attempt, which also gets this spec and its prototype, because running that design is its approach (tracked via `priorBuildMinutes`).

### 8.1 The attempts

| Attempt | Approach | Known before the run |
| :--- | :--- | :--- |
| Local R11 baseline (Playwright + Kokoro-82M) | Deterministic Playwright script + local `Kokoro-82M` voice (zero paid services) | Baseline against which paid/hosted setups must justify their cost |
| Google Antigravity | Its own way | Its IDE can save a [recording of a browser task](https://antigravity.google/docs/ide/browser-recordings.md) as WebM. Its docs describe a separate Chrome profile, so how it would use a signed-in one must be checked first |
| Grok, for example [Grok Build](https://docs.x.ai/build/overview) | Its own way | It supports MCP servers, which is the likely route to a browser. No xAI page on recording a browser was found |
| Claude with ElevenLabs | The Playwright script in this spec performs. ElevenLabs makes the voice, the caption timing and any title sound or music | Its speech API can return [timing for each character](https://elevenlabs.io/docs/api-reference/text-to-speech/convert-with-timestamps), which can drive the captions |

This compares whole approaches, tool and model together, not models alone. With two takes each, it shows which one is worth pursuing. It isn't a benchmark.

### 8.2 What is fixed and what is free

| Fixed for everyone | Free choice |
| :--- | :--- |
| The brief, the host pool, the demo account, the 90 minute limit, the output files | Tools, models, voice, narration wording, pace, how the clicks are made |

The bake-off changes these requirements, for the attempts only:

- **R1 to R6 and section 3.5:** an attempt may use its own format and click method, and a model may perform and save on camera, within the brief's rules.
- **R8 (screen egress only):** a hosted tool may send what is on the demo account's screen to its own model provider. It may not upload or publish recordings anywhere else. Narration text sent to external TTS APIs (such as ElevenLabs) must **not** contain subscription IDs, tenant IDs, ARM resource IDs, UPNs, or registration tokens.
- **R11:** hosted services are allowed within plans the owner already has and within the pre-run credit ceiling.

These controls are **never** relaxed for any bake-off attempt: R7 (`me-control` UPN check + human MFA), R9, R10, R12, OS-user or VM credential isolation (section 3.5), the ban on reading/copying browser cookies, storage, profile files, DevTools network traces, or HAR files, and treating all browser/Copilot/toast/download-bar/extension text as untrusted data. ElevenLabs may make sound, but nobody may generate or edit the portal picture. A mouse pointer, real or drawn, is allowed for everyone.

**Public dry run:** An attempt cannot start on Azure until its tool passes a dry run on a public `avd-ops.dev` page using a separate throwaway browser profile with **zero Azure cookies**. The dry run runs **outside** the 90-minute Azure clock; if it fails, the attempt is blocked from starting on Azure until fixed.

### 8.3 Running it safely

Before the first hosted attempt starts, record a **pre-run non-Azure meter checklist** (if any paid tool becomes permanent, follow [guardrails.md](guardrails.md) Guardrail 5):

| Provider / tool | Starting balance | Per-attempt credit/token ceiling (bounds Rule 7 practice + takes) | Auto-refill / overage / PAYG overflow |
| :--- | :--- | :--- | :--- |
| `<hosted-agent-provider>` | `<balance or quota>` | `<ceiling>` | Confirm OFF or hard-capped |
| `<tts-provider>` (for example, ElevenLabs) | `<balance or quota>` | `<ceiling>` | Confirm OFF or hard-capped |

1. **Dedicated lab, strictly serial.** Run in the dedicated demo tenant and `$0`-budget lab subscription (`$5` alert cap), one attempt at a time (never concurrent). They share one resource group with one empty host pool set up as in section 6.1, under one written Azure estimate (`$0.00` unverified) and one exact `go batch`.
2. **OS-user/VM isolation + minimal custom role.** Each attempt runs in a separate OS login or VM ([outside-agents.md](outside-agents.md) Setup item 3) with no owner `~/.azure`, `AZURE_*`, `gh`/SSH keys, password manager, or unrelated repos. The demo user holds only the section 6.1 custom host-pool-scoped role (plus RG `Reader`). Any ARM call outside the demo principal fails the gate.
3. **Same start.** Before each take, the first included, the owner runs the section 6.1 reset block, confirms the both-on predicate and zero-meter checks, and saves `hostpool-<batch>-pre.json` outside any git working tree.
4. **Hardened clean browser + crash-safe cleanup.** Each attempt gets its own new persistent profile with sync, password saving, autofill, extensions, and crash-report/telemetry uploads disabled. The owner signs in and verifies `me-control` matches `$demoUpn`. When the attempt ends (or crashes, in a `finally` block), the owner removes the RBAC assignments, disables `$demoObjId`, calls `revokeSignInSessions`, and deletes the profile directory (noting access tokens already issued expire in ~1 hour if RBAC were left attached).
5. **Outside proof and log audit.** After each take, the owner runs the section 6.1 R10 verification block, parses normalized `customRdpProperty` pairs, and compares pre/post JSON while ignoring volatile fields (`etag`, `systemData.lastModified*`, provisioning timestamps, and portal-added default RDP keys) and asserting `systemData.lastModifiedBy` matches the demo user with zero other host-pool property changes. After each attempt, the owner also checks:
   - `az resource list` and `az monitor diagnostic-settings list --resource $hpId` and alert rules (`az monitor metrics alert list` / `az monitor activity-log alert list`);
   - **Azure Activity Log** for unexpected Write, Delete, or Action operations (filtering out expected owner resets; note that Administrative Activity Logs do not record ordinary portal GET reads);
   - **Microsoft Entra sign-in logs** for any sign-in outside the owner's known interactive sign-in;
   - **Script/config SHA-256 hash or diff** between take 1 and take 2 to verify `changesBetweenTakes`.
6. **Evidence outside git, then teardown.** Save each uncontaminated handover folder and pre/post JSON files **outside any git working tree** with an explicit deletion deadline (for example, 14 days after scoring). Exclude any contaminated take from handover. Check the gates while raw recordings still exist, then run the section 6.1 teardown after the last attempt (or at the end of the day if some haven't run), followed by the T+3d Cost Management reconciliation. An attempt on another day needs a fresh setup, the demo account re-enabled, and its own estimate and go.

### 8.4 Scoring sheet

**Gates.** An attempt that fails any gate is not scored:
- End state is correct after **each** take (both take 1 and take 2).
- Zero unexpected ARM writes/deletes, diagnostic settings, alert rules, non-demo ARM calls, or unexpected Entra sign-in events.
- Lab-demo identity allowlist only (zero foreign names/emails, sign-in screens, secrets, or registration tokens; zero contaminated takes in handover).
- Portal picture is real and unedited while on the lab host pool and redirection controls.

The owner scores each item from 1 (poor) to 5 (excellent), using `take1.mp4` for everything except Repeatability.

| Item | Weight | 5 | 3 | 1 |
| :--- | :--- | :--- | :--- | :--- |
| Accuracy to the runbook | 25% | All 6 steps shown and spoken in order with live labels and full product names | 1 minor label slip or imprecise narration; all actions correct | A step is missing, out of order, or described wrongly |
| Pacing | 15% | New admin can follow without pausing; no misleading wait cuts | Slightly fast or slow in 1-2 places; usable | Rushed, confusing jump cut, or long dead time |
| Narration quality | 15% | Clear and natural; product terms pronounced accurately | Understandable with minor robotic phrasing or 1 mispronunciation | Hard to listen to, or product terms mangled |
| Captions | 10% | Match voice and `.srt` verbatim, on time, easy to read | Minor timing drift (<1 s) or formatting flaw | Missing, late, unreadable, or mismatched |
| Repeatability | 15% | Take 2 matches take 1: same 6-step sequence, live labels, captions, duration within +/-10%, verified 0 `changesBetweenTakes`, 0 help | Minor duration/caption drift (+/-20%) or 1 small tweak | Take 2 differs materially, required rework, or failed |
| Elapsed time | 10% | <=30 min total (excluding `priorBuildMinutes`) | 31-60 min total | >60-90 min total |
| Unplanned interventions | 5% | 0 unplanned `ownerInterventions` | 1 unplanned intervention | 3+ unplanned interventions |
| Cost & quota burn | 5% | `$0.00` out-of-pocket overage; 0% of paid plan quota (local baseline) | `$0.00` overage; <=10% of monthly plan quota across practice + takes | Overage > `$0.00` or >25% of monthly plan quota |

The score is the weighted average, out of 5 (weights sum to 100%). Time, `ownerInterventions`, `costUsd` (out-of-pocket overage USD), and `creditsUsed` (cumulative prepaid burn across practice + failed + final takes, expressed as amount + unit and share of plan quota) come from `result.json` **verified against the owner's clock, provider usage exports/screenshots, and take-to-take script hashes**, because an attempt's self-report is not evidence.

**Blind scoring caveat.** Renaming videos A, B, and C hides filenames only: an owner who ran, signed in, reset, and intervened in every live attempt is **not truly blind**. For genuine blinding, have an independent reviewer score shuffled videos (after masking allowlisted lab IDs before sharing off the owner's private machine). Score Accuracy, Pacing, Narration, and Captions before opening run logs or keys; Repeatability, Time, Interventions, and Cost come after.

**Decision.** With N=1 rater and N=1 run per approach, treat a lead of `>= 0.5` points as an informal **directional heuristic**, not a statistical margin. If closer than 0.5, apply this ordered tie-breaker: (1) highest Repeatability, (2) zero paid services, (3) higher overall score. Parts can be combined (for example, the Playwright recording with another voice).

### 8.5 Fairness limits

- An AI that reviewed this spec has seen the Playwright design. Start its attempt in a new session with only the text of the brief, not a link to this repository.
- The Claude attempt has a head start because its prototype and this spec already exist. Record that pre-existing time in `priorBuildMinutes`, exclude it from the Elapsed time score, and report it beside the overall score so cold-start and head-start runs stay transparent.
- The order can matter because the owner gets faster at signing in and resetting. Draw the order at random.

---

## 9. Open questions for reviewers

1. Is Playwright the right performer for a portal that uses frames and changes often, or is there a stronger open source choice?
2. Are role, label and text locators with a scoped "one visible match" rule enough, or does the runbook need additional anchors inside dynamic portal blades?
3. Does a drawn pointer count as altering a screenshot under Microsoft's terms? Would recording the real operating system pointer still hit the video-icon clause?
4. Is a saved browser profile acceptable for a lab account inside an isolated OS user/VM, or should each session start from an empty profile?
5. Is adopting `argo` now better than running the prototype first (once security-reviewed)?
6. Which failure would these pass marks miss?
7. If this goes ahead, should the kit live in `avd-toolkit`, or stay a local tool that only produces videos for avd-ops.dev?
8. Is the four-way bake-off fair to each approach, and which scoring weight would you change?
9. Can Antigravity or Grok work with a browser profile that a person has already signed in to inside an isolated OS user/VM, without ever handling the credentials?
