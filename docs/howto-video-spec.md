# Technical Specification: How-To Videos from a Runbook

Status: proposed (`2026-12-31`; no decision record yet, open for review). Nothing in this spec has run against the Azure portal.

> Community research project. Use at your own risk. No warranty. Built on personal time for research and learning; not affiliated with, endorsed by, or supported by the author's employer or Microsoft. Test in a dedicated lab subscription and tenant first. Third-party product names appear for neutral technical identification only ([Decision 0036](knowledge/decisions/0036-relax-vendor-and-greenfield-stance-for-research.md)).

This specification defines how one runbook file becomes a short, narrated, captioned how-to video for Azure Virtual Desktop (AVD) admins. [Playwright](https://github.com/microsoft/playwright) performs the documented procedure on camera. A computer use agent (CUA) is optional and never performs on camera.

---

## 1. Purpose and scope

An admin video goes stale when a portal label changes, and re-recording by hand is slow. If the runbook is the source and the video is a build output, a changed label becomes a failed step to fix and a new build.

**In scope:** one web procedure per video, 60 to 120 seconds, recorded in a lab subscription, with a synthetic voice and captions.

**Out of scope:** desktop apps, unattended recording, production tenants, publishing or hosting, and any new avd-ops service. Section 8 adds a comparison of three AI approaches to the same video.

**Relationship to other specs.** [oss-cua-uat-spec.md](oss-cua-uat-spec.md) ([Decision 0081](knowledge/decisions/0081-oss-cua-for-uat-architecture.md), proposed) uses Playwright to test web pages. This spec uses it to demonstrate one. [cua-executor-spec.md](cua-executor-spec.md) governs agents that carry out real operational tasks. Nothing here is an operational task: every change is made to a disposable lab resource.

---

## 2. Requirements

| ID | Requirement |
| :--- | :--- |
| R1 | One runbook file holds the words, the actions and the expected results. The video, voice and captions are built from it. |
| R2 | The performer is a deterministic Playwright script. No model runs while recording. Section 8.2 lists what the bake-off relaxes. |
| R3 | Click targets are found by role, label or visible text, never by screen position or generated element ID. |
| R4 | A click target must be the only visible match across the whole page, frames included, and stay that way for half a second. No match, or more than one, stops the run with a message and a screenshot. |
| R5 | Every action that changes the screen has an explicit expected result. The script waits for it, up to a limit, and never uses a fixed sleep as proof. |
| R6 | A visible pointer moves to each target. Each step lasts at least as long as its spoken sentence, and typing is key by key. |
| R7 | A person completes sign-in and MFA in a separate browser profile before the script starts. The script never handles a password or an MFA code. |
| R8 | The browser profile is treated as a credential. The profile, failure screenshots, raw recordings and rejected takes stay local, are ignored by git, and are deleted after the session. |
| R9 | The portal picture is not cropped, zoomed, blurred or annotated. Captions go below it. |
| R10 | The end state is proved outside the browser, for example with Azure CLI. A success message on the screen is not proof. |
| R11 | Every required tool is open source and runs locally, and no paid service is required. The optional agent (section 3.5) is the one exception. |
| R12 | No run touches Azure without a written cost estimate and the owner's exact `go batch <id> $<total>`. |

---

## 3. Design

### 3.1 Runbook format

```json
{
  "title": "Turn off clipboard and drive redirection",
  "start": "https://portal.azure.com/#view/Microsoft_Azure_WVD/WvdManagerMenuBlade/~/hostpools",
  "ready": { "role": "link", "name": "${HOST_POOL}" },
  "steps": [
    {
      "id": "s4",
      "say": "Open the Device redirection tab.",
      "click": { "role": "tab", "name": "Device redirection" },
      "expect": { "label": "Clipboard redirection", "exact": false }
    }
  ]
}
```

A target is one of `role` plus `name`, `label`, or `text`. Matching is exact unless `exact` is `false`. `${NAME}` is read from an environment variable, so no resource name is saved in the file.

### 3.2 Pipeline

1. **Sign in.** Open Edge with a separate profile (`launchPersistentContext`). A person signs in, completes MFA, and closes any welcome message.
2. **Check.** Reset the lab resource, then run every step without recording. This is the rehearsal, and it makes the real change in the lab.
3. **Repair, if needed.** Read the failure message and screenshot. `npx playwright codegen` with the same profile shows the role and label of anything a person clicks. Then reset and check again, so no check starts from an already finished state.
4. **Voice.** Generate one clip per step with a local model, and record its length and a hash of the words.
5. **Record.** Reset the lab resource, then replay the steps with Playwright's [screencast API](https://playwright.dev/docs/api/class-screencast) at 1280x720. Refuse to start if the words changed after the voice was made.
6. **Build.** Use ffmpeg to cut long loading waits, align each clip to its step, add a caption bar below the picture, and write an MP4 and an SRT file. Add a title card and an end card with the notices.

### 3.3 Locators and waits

The Azure portal draws some pages inside frames, so the script searches every frame. It keeps looking until one match, counted across all frames, has held for half a second, or until 45 seconds pass. The hold matters because a page that is still loading can briefly show only the wrong Save button. An expected result may match more than one element, but a click target may not.

### 3.4 Pointer and pace

Playwright draws the pointer (`screencast.showActions` with `cursor: 'pointer'`). Its element highlight and action label stay off, to respect R9. The step waits for the sentence to finish, then the pointer moves and clicks, and the result stays on screen for just over a second. When a page takes longer to load, the build keeps the click and the result and removes the wait between them.

### 3.5 Optional agent

An agent such as Claude Code with [`playwright-cli`](https://github.com/microsoft/playwright-cli) may help in two cases: to find the steps of a procedure nobody has written down, and to propose a repair after the portal changes. When it is used:

- It runs only after a person has signed in, only with a least-privilege demo account, and never with an admin account.
- It stops before any save and asks.
- Its output is a change to the runbook file that a person reviews.
- It treats text on the page as data, never as instructions.
- Page text goes to the model provider, including the sign-in name, resource names and any ID on the screen. Use it only where that is acceptable, or use a local model.

---

## 4. Tool choices and prior art

Checked `2026-12-31` against [Build or adopt](build-or-adopt.md).

| Tool | License | Verdict | Reason |
| :--- | :--- | :--- | :--- |
| [`microsoft/playwright`](https://github.com/microsoft/playwright) `1.66.1` | Apache-2.0 | Adopt | Microsoft-maintained. Performs, waits, draws the pointer and records |
| [`microsoft/playwright-cli`](https://github.com/microsoft/playwright-cli) | Apache-2.0 | Adopt, optional | Lets an agent read page structure and return reusable locators |
| [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M) through `kokoro-js` `1.2.1` | Apache-2.0 | Adopt | Local voice; no text leaves the machine |
| ffmpeg | LGPL or GPL, by build | Use as an installed tool, never bundled | Cuts, captions and encodes |
| [`argo`](https://github.com/shreyaskarnik/argo) | MIT | Evaluate next | Closest match: Playwright, local voice, overlays and export. Its docs don't mention a signed-in profile, and its zoom and overlay effects conflict with R9 |
| DemoHunter, showpilot | MIT | Watch | Similar and very small projects |
| Guidde, Clueso, Trupeer | Closed, paid | Prior art only | Fails R11 |
| Computer use agent as the performer | n/a | Rejected for documented procedures | Takes vary, model cost repeats on every recording, and the agent holds a signed-in session while filming |

A prototype of one script, about 200 lines, exists to answer the question. If the portal test passes, `argo` gets a fair trial before that script grows.

---

## 5. Evidence so far

Tested `2026-12-31` on Linux with headless Chromium. The prototype isn't in this repository, so a reviewer can't reproduce these results yet.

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

It needs one empty host pool and no session hosts. It covers a slow page, tabs, dropdown lists and a save, and one command proves the result. New host pools already have both settings off, so the setup turns them on first. The video shows a simple full-off switch. It isn't the avd-ops default for the clipboard, which [Secure staff AI use on AVD](knowledge/concepts/secure-staff-ai-use-avd.md) handles by policy and direction.

### 6.1 Lab setup

These commands are for a local PowerShell 7 terminal and have not been run. They come from [customize RDP properties](https://learn.microsoft.com/azure/virtual-desktop/customize-rdp-properties) and [deploy Azure Virtual Desktop](https://learn.microsoft.com/azure/virtual-desktop/deploy-azure-virtual-desktop).

```powershell
$sub   = '<lab-subscription-name>'
$batch = '<batch-id>'
$demo  = '<demo-user-sign-in-name>'
$rg = "rg-howto-$batch"
$hp = "hp-howto-$batch"
az extension add --name desktopvirtualization --upgrade
az group create --subscription $sub --name $rg --location centralus --output none
az desktopvirtualization hostpool create --subscription $sub --name $hp --resource-group $rg --location centralus --host-pool-type Pooled --load-balancer-type BreadthFirst --preferred-app-group-type Desktop --max-session-limit 2 --output none
az desktopvirtualization hostpool update --subscription $sub --name $hp --resource-group $rg --custom-rdp-property "drivestoredirect:s:*;redirectclipboard:i:1" --output none
$scope = az group show --subscription $sub --name $rg --query id --output tsv
az role assignment create --subscription $sub --assignee $demo --role "Desktop Virtualization Host Pool Contributor" --scope $scope --output none
```

Every command names the lab subscription, so the block doesn't depend on which one is active. The `hostpool update` line is also the reset before each check and each take. `az desktopvirtualization hostpool show --query customRdpProperty` proves the end state. Teardown lists the resource group's contents, deletes the group, confirms it is gone, deletes the browser profile, screenshots and raw recordings, and disables the demo account.

### 6.2 Cost

| Item | Estimate | Basis |
| :--- | :--- | :--- |
| One resource group and one empty host pool | $0.00 | No machines, disks, network or logs. The [pricing page](https://azure.microsoft.com/en-us/pricing/details/virtual-desktop/) lists those as the costs, but doesn't say outright that an empty host pool is free |
| Local tools | $0.00 | Open source |
| **Total** | **$0.00** | |

### 6.3 Pass marks

| Measure | Pass | Otherwise |
| :--- | :--- | :--- |
| End state in Azure | Correct after two takes | Any wrong state stops the work |
| Second take | No runbook edits | The locators are too fragile |
| Labels fixed in rehearsal | 5 or fewer of 10 steps | Start runbooks from the recorder, not from the docs |
| Private details on screen | None | Never publish that take |
| Useful to an admin | The owner would send it to one | Record whether voice, pace or picture failed |
| Owner time, setup to teardown | Under 2 hours | Stop and review |

---

## 7. Risks

| Risk | Control | What remains |
| :--- | :--- | :--- |
| The signed-in session is misused | One [built-in role](https://learn.microsoft.com/azure/virtual-desktop/rbac) on one resource group; the script does only the runbook steps | The profile holds live tokens until it is deleted |
| [Portal MFA](https://learn.microsoft.com/entra/identity/authentication/concept-mandatory-multifactor-authentication) blocks automation | A person signs in for each session | No scheduled re-recording |
| An optional agent sends page content to a hosted model | Off by default; demo account only; the person decides each time | Whatever was on the screen has left the machine |
| Names, emails or IDs show on screen | Neutral demo identity; watch every frame; record again instead of blurring | Human review can miss something |
| An expected result is already on the screen, so a step passes too early | Choose results that only the action can produce; prove the end state with R10 | A weak `expect` can still cut a scene early |
| The portal changes | The check stops at the changed step | Wording can change meaning while the label stays the same |

### 7.1 Publishing portal footage

[Microsoft's screenshot terms](https://www.microsoft.com/en-us/legal/intellectualproperty/permissions/default), read `2026-12-31`, allow screenshots in videos and tutorials. They also say not to alter a screenshot except to resize it, not to use portions of one, and to include "Used with permission from Microsoft." R9 and the end card follow from that.

The drawn pointer is a gray area under those terms. The first video stays private until that point is settled. This is a plain reading, not legal advice.

---

## 8. Bake-off: three approaches, one brief

The owner wants to compare different AI approaches to the same video. Each attempt gets the same [brief](howto-video-bakeoff-brief.md), the same lab host pool and the same scoring sheet. The one exception is the Claude attempt, which also gets this spec and its prototype, because running that design is its approach.

### 8.1 The attempts

| Attempt | Approach | Known before the run |
| :--- | :--- | :--- |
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
- **R8:** a hosted tool may send what is on the demo account's screen to its own model provider. It may not upload or publish recordings anywhere else.
- **R11:** hosted services are allowed within plans the owner already has.

R7, R9, R10, R12 and the rest of R8 still hold. ElevenLabs may make sound, but nobody may generate or edit the portal picture. A mouse pointer, real or drawn, is allowed for everyone.

### 8.3 Running it safely

1. **One at a time.** The attempts share one resource group with one empty host pool, set up as in section 6.1. The estimate stays $0.00 for Azure, under one written estimate and one exact go.
2. **Demo account only.** Each hosted model sees whatever is on the screen, so an admin account is never used. The account holds one role on that one resource group, so Azure refuses changes anywhere else in the subscription.
3. **Same start.** Before each take, the first included, the owner runs the reset command, confirms both settings are on, and saves the full `hostpool show` output as JSON.
4. **Clean browser.** Each attempt gets its own new profile. The owner signs in. When the attempt ends, the owner deletes that profile and revokes the demo account's sessions, because a tool could have kept a copy.
5. **Outside proof.** After each take, the owner saves the full `hostpool show` output again and compares the two files. Only the two redirection values, and timestamps, may differ. Anything else is a failed gate, and the pool is recreated before the next attempt. After each attempt, the owner also lists the resource group's contents and checks its activity log for anything other than the expected host pool updates.
6. **Evidence, then teardown.** Save each hand-over folder and both JSON files outside the lab, and check the gates while the raw recordings still exist. Then run the section 6.1 teardown after the last attempt, or at the end of the day if some haven't run. An attempt on another day needs a new setup, the demo account turned back on, and its own estimate and go.

An attempt can't start until its tool has passed a dry run on a public avd-ops.dev page. That shows it can drive a browser and record without using up lab time.

### 8.4 Scoring sheet

**Gates.** An attempt that fails any gate is not scored: the end state is correct after both takes, nothing outside the two settings changed, no real person's or company's name or email is visible, and the portal picture is real and unedited. The lab's subscription ID can appear on the host pool page. That doesn't fail the gate, but a take that shows it is never published.

The owner scores each item from 1 (poor) to 5 (excellent), using take 1 for everything except repeatability.

| Item | Weight | A 5 looks like | A 1 looks like |
| :--- | :--- | :--- | :--- |
| Accuracy to the runbook | 30% | Every step shown and spoken, in order, with the live labels | A step is missing or described wrongly |
| Pacing | 15% | A new admin can follow without pausing | Rushed, or long dead time |
| Narration quality | 15% | Clear and natural, with product terms said correctly | Hard to listen to, or terms mangled |
| Captions | 10% | Match the voice, on time, easy to read | Missing, late or wrong |
| Repeatability | 15% | Take 2 matches take 1, with no changes or help | Take 2 differs, or needed rework |
| Time | 10% | 30 minutes or less in total, no owner help | The full 90 minutes, or 3 or more unplanned interventions |
| Cost | 5% | Nothing beyond existing plans, few credits | Heavy credit use for one video |

The score is the weighted average, out of 5. Time and cost come from `result.json`, checked against the owner's own clock and account pages, because an attempt's report on itself isn't evidence.

**Blind scoring.** Someone other than the scorer renames the videos A, B and C first. If only the owner is available, a script can shuffle the names and save the key to a file. The owner scores accuracy, pacing, narration and captions before opening the key or the run logs. Repeatability, time and cost need the logs, so they come after.

**Decision.** The highest score wins only if it leads by at least 0.5. Closer than that, prefer the approach that repeats best and needs no paid service. Parts can be combined, for example the Playwright recording with the voice from another attempt.

### 8.5 Fairness limits

- An AI that reviewed this spec has seen the Playwright design. Start its attempt in a new session with only the text of the brief, not a link to this repository.
- The Claude attempt has a head start, because its prototype and this spec already exist. Record that time separately and state it beside the score.
- The order can matter, because the owner gets faster at signing in and resetting. Draw the order at random.

---

## 9. Open questions for reviewers

1. Is Playwright the right performer for a portal that uses frames and changes often, or is there a stronger open source choice?
2. Are role, label and text locators with a "one visible match" rule enough, or does the runbook need a scope, such as "inside this panel"?
3. Does a drawn pointer count as altering a screenshot under Microsoft's terms? Would recording the real operating system pointer be safer?
4. Is a saved browser profile acceptable for a lab account, or should each session start from an empty profile?
5. Is adopting `argo` now better than running the prototype first?
6. Which failure would these pass marks miss?
7. If this goes ahead, should the kit live in `avd-toolkit`, or stay a local tool that only produces videos for avd-ops.dev?
8. Is the bake-off fair to each approach, and which scoring weight would you change?
9. Can Antigravity or Grok work with a browser profile that a person has already signed in to, without ever handling the credentials?
