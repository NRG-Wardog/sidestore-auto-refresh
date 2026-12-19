# SSA Owner Acceptance Guide

One pass for the experimental candidate. Record the IPA SHA-256, device model,
iOS version and LocalDevVPN version with every result. Never attach pairing
records, credentials, private keys or raw logs.

## Candidate

- IPA: `LiveContainer-SideStore-issues-experimental.ipa`
- SHA-256: `9ca5d8ccad481da3f307faa14446dc4494b81dffb9d52c1b724461675f7da9c5`
- Verified head: `def9eba` (PR #87). This is an experimental candidate, not a
  stable release.

## Prepare

1. Keep the previously installed build and its data (do not delete the app).
2. Install the IPA with iLoader using the **same signing identity** as the
   existing install, keeping the required extensions (including LiveProcess).
3. Place the pairing file for this exact device, connect Wi-Fi and enable
   LocalDevVPN.
4. Sign in under Settings → Account and Signing.

## Scenarios

Status categories are separate and must be recorded individually:
`REGISTER_PASS`, `SCHEDULE_PASS`, actual `TRIGGER`, `OPERATION_START`, verified
`COMPLETE`.

| # | Steps | Expected outcome | Evidence to capture |
|---|---|---|---|
| 1 | Fresh launch after install | App opens, Home shows status without a crash | Screenshot, `Home` health text |
| 2 | Manual Refresh All | Button moves through starting/refreshing/verifying; terminal card lists every app with an outcome | Screenshot before/after, Copy Diagnostics |
| 3 | Refresh All with one app deliberately broken (e.g. stop its extension profile) | Aggregate is orange/partial, the failing app is named with a reason; never a green "all verified" | Screenshot, Copy Diagnostics |
| 4 | Interrupt a refresh (background the app or kill it mid-run), reopen | Run is shown as unconfirmed/recovery, no automatic retry, acknowledgment requires a device check | Screenshot, `run_id`, diagnostics |
| 5 | Acknowledge the exact uncertain attempt after checking the app | Lock clears only for that attempt; renewal is not marked verified; a new run is possible | Screenshot, diagnostics |
| 6 | Open Refresh Manager | Scheduled status, last result and history appear; Copy/Preview Diagnostics show run-correlated detail | Screenshot, Preview Diagnostics |
| 7 | Tap "Refresh SideStore now" | Immediate "Refresh requested" acknowledgement; button disables until a result appears | Screenshot |
| 8 | Background refresh with LocalDevVPN connected | `SCHEDULE_PASS` then actual `TRIGGER`; successful refresh reaches verified `COMPLETE` | Notification, history entry |
| 9 | Background refresh with VPN disconnected | Either a safe stop before mutation or the documented peer-override recovery; never a false success | Notification, history entry |
| 10 | Refresh YouTube (extension whose suffix repeats the parent ID) | No `unexpectedProfileKeys`; extension profiles match the installed appex | Copy Diagnostics |
| 11 | Preservation refresh of Spotify (PR #83 case) | Installed app preserved; only the main profile renewed; expiry observed before/after | Copy Diagnostics |
| 12 | Create LiveContainer2 and LiveContainer3, launch both | Both launch; SideStore UI is absent inside clones | Screenshot |
| 13 | Check expiration after a verified refresh | Expiration actually advanced for the installed profile(s) | Settings screenshot before/after |
| 14 | Wi-Fi loss, wrong VPN interface, unreachable peer | Bounded failure with actionable text; no mutation claimed | Copy Diagnostics |
| 15 | Upgrade from v6.0.1 without deleting data | Account, apps and pairing survive; history is readable | Screenshots |
| 16 | Diagnostic export | Preview matches the copied text; no secrets; error ID present | Preview screenshot |

## Required diagnostics

For any failure, attach: the visible message **and** its Error ID, the Copy/Preview
Diagnostics text (it contains `builder_commit`, `run_id`/`request_id`, stage,
error code, retryability, mutation/acknowledgment status and the recovery
action), the app name, and the step where it stopped.

## Sign-off

Record for each scenario: pass / fail / not reached, plus the category reached
(`REGISTER_PASS` … `COMPLETE`). A scheduled request is not a completed refresh,
and an acknowledgment is not a verified renewal.
