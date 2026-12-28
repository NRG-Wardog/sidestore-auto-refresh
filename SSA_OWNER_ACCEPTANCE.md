# SSA Owner Acceptance Guide

One pass for the experimental candidate. Record the IPA SHA-256, device model,
iOS version and LocalDevVPN version with every result. Never attach pairing
records, credentials, private keys or raw logs.

## Current candidate `fcc42d1` (2026-12-28)

- IPA: `%USERPROFILE%\Downloads\SSA-fcc42d1.ipa`
- SHA-256: `77b713097ea6d3194e8421b589cf825a4096f567fbd1056130324e83d9d79435`
- Diagnostics from it show
  `builder_commit=dda108728df2719d4f1bd4217d324724d555f14b`.
- It replaces `44886f0`. The added changes since then are
  SSA-AUTO-1 to SSA-AUTO-5 (automatic refresh can finish its work at night, an app that opens no
  longer cuts it off, and the refresh page says in plain words what it is doing), SSA-FB-16 to
  SSA-FB-20 (every page says what went wrong and then what to do, in plain words) and SSA-MLC-10
  (the app tells when LiveContainer2 has to be installed again).

**Safety:** install over the current app with the same Apple Account that signed it.
Do not delete LiveContainer, do not sign out, and do not use "Reset Remote Mac Identity" or
"Reset adi.pb": Apple refuses most new identities, and the app keeps the ones it has. If a
tool asks to revoke a certificate, cancel and stop. Keep LocalDevVPN installed: Apple no
longer offers it to new users.

| # | Do this | Pass when |
|---|---|---|
| 1 | Install the IPA over LiveContainer with iLoader, and open it | It opens, shows your data, and you are still signed in |
| 2 | Wi-Fi and LocalDevVPN on: tap Refresh All | Every step gets a green tick, and every app shows a new expiry date |
| 3 | Settings, Multiple LiveContainers: install LiveContainer2 again, and open it once | Its first page says "This LiveContainer opens shared apps". Back in LiveContainer, the notice about LiveContainer2 on this page is gone |
| 4 | Home, Open Refresh Manager: turn on "Refresh automatically" and choose "Every six hours" | The page says "Automatic refresh is on", and from when the next refresh is possible |
| 5 | Read "What automatic refresh needs" on the same page, and do it | Background App Refresh is on, Low Power Mode is off, notifications are allowed |
| 6 | Evening, two to four hours before you go to bed: tap Refresh All once more | It is confirmed, and "Next refresh possible from" on the page of automatic refresh shows a time six hours later |
| 7 | Bedtime: Wi-Fi and LocalDevVPN stay on, the phone charges. Open LiveContainer's own screen last, lock the phone, and leave it alone until the morning | - |
| 8 | Morning: open LiveContainer, Home, Open Refresh Manager | The history says "Started by iOS - Refreshed and confirmed", with a time in the night, and the apps have new expiry dates |
| 9 | If step 8 is different: tap "Copy Refresh Diagnostics" there | Send the whole text. It says whether iOS started the refresh, how long it ran and where it stopped |
| 10 | Open your apps | Data is intact |

**Result so far (2026-12-28, by the owner's report):** steps 1 to 5 work. Steps 6 to 10 are open. The
report has no diagnostics and names no build; step 1 was the installation of this one. The same file is
in the draft of release 6.0.2.

Step 6 comes in the evening because the app waits six hours after a confirmed refresh. The next one is
possible two to four hours after bedtime then, and most of the night is left for it. Without step 6, or
when it was more than six hours ago, a refresh is already due at bedtime and starts ten seconds after
LiveContainer's own screen is opened, and only the last hours of the night are left.

Step 3 comes before the night because LiveContainer2 is a copy that an update does not change:
a copy from before `44886f0` writes into the same plan and can disturb it (SSA-MLC-8). An app that
is open in LiveContainer2 does not get in the way at night. One that is open in LiveContainer does.

Steps 7 and 8 have never been done on a device, so this night can also end without a refresh. The
copied text then says why, and nothing is lost: Refresh All still works.

## Previous candidate `0cfa26b` (2026-12-28)

- IPA: `%USERPROFILE%\Downloads\SSA-0cfa26b.ipa`
- SHA-256: `98685bbdd84373c2a749e7fd81a8c0f514bc513afebdc5fc48a40752fa40e1c8`
- Diagnostics from it show
  `builder_commit=6d5068bbed1b44e33d924129c5f31da7217865e8`.
- The plan above applies to it too. It differs from `fcc42d1` only in the words of 84 sentences
  (SSA-FB-20), so a night with it counts as well.

## Previous candidate `44886f0` (2026-12-27)

- IPA: `%USERPROFILE%\Downloads\SSA-44886f0.ipa`
- SHA-256: `929e44e95296023afe20d3dd3c84f3b6b250d75e65514279003866ce03876f69`
- Diagnostics from it show
  `builder_commit=e5d5027c998781db9c4fd4ce70218b4dc0966f77`.
- It replaces `9bfd2ca`, which was not tried on a device as far as we know. The added changes
  are SSA-AUTH-11 (a sign-in with `-22410` says what happened and offers Remote Mac),
  SSA-MLC-8 (LiveContainer2 leaves the refresh to the first LiveContainer) and SSA-MLC-9
  (LiveContainer2 explains how apps get into it).

**Safety:** install over the current app with the same Apple Account that signed it.
Do not delete LiveContainer, do not sign out, and do not use "Reset Remote Mac Identity" or
"Reset adi.pb": Apple refuses most new identities, and the app keeps the ones it has. If a
tool asks to revoke a certificate, cancel and stop. Keep LocalDevVPN installed: Apple no
longer offers it to new users.

| # | Do this | Pass when |
|---|---|---|
| 1 | Install the IPA over LiveContainer with iLoader, and open it | It opens, shows your data, and you are still signed in |
| 2 | Wi-Fi and LocalDevVPN on: tap Refresh All | Every step gets a green tick, and every app shows a new expiry date |
| 3 | Settings, Multiple LiveContainers: install LiveContainer2 again, then open it | Its first page says "This LiveContainer opens shared apps" |
| 4 | Leave LiveContainer2 open in the background. In LiveContainer: Apps, hold another app under LiveContainer Guests, Settings, Convert to Shared App, Move | The app is still in the list |
| 5 | Go back to LiveContainer2, without closing it first | The app is under Apps there. It opens and has its data |
| 6 | Open another app in LiveContainer, and change between both | Both stay open |
| 7 | Open your apps | Data is intact |

Step 2 matters most. An earlier version gave new expiry dates on 2026-12-27; this one has to do
it too. If it stops, tap Copy Diagnostics and send the whole text. Do step 3 only after it:
LiveContainer2 of an earlier version can disturb a refresh, so do not open it while one runs.

A sign-in is not part of this plan, because you are signed in. If one is needed, use the
normal way. "Try providers in order" with On-Device first should go on to Remote Mac now.

The steps about Wi-Fi, the VPN and the questions of an install are in the plan of `9bfd2ca`
below and still apply.

## Previous candidate `9bfd2ca` (2026-12-27)

- IPA: `%USERPROFILE%\Downloads\SSA-9bfd2ca.ipa`
- SHA-256: `3ca2e4cb8a43ee177f8bddf605d2e265a3b2c2eee86674a1176e1d274427d20a`
- Diagnostics from it show
  `builder_commit=3835df8488976c159abfaf997fce2c7e0f071423`.
- It replaces `b24be29`, which was not tried on a device as far as we know. The added changes
  are SSA-FB-5 (the screen of an install without a clear answer can be closed), SSA-FB-6 and
  SSA-FB-7 (failures and the result of Refresh All can be read, in five languages), SSA-FB-8
  (direction and line breaks), SSA-FB-9 (error alerts show their advice), SSA-FB-10 (the
  question about the extensions of an app can be read), SSA-FB-12 ("Stopped here" stands at
  the step that failed), SSA-FB-13 (a cancelled action names Retry only with its button) and
  SSA-FB-14 (in Hebrew, the setup and similar pages run from right to left on every phone).

**Safety:** install over the current app with the same Apple Account that signed it.
Do not delete LiveContainer, do not sign out, and do not use "Reset Remote Mac Identity":
Apple refuses most new identities, and the app keeps the one it accepted. If a tool asks
to revoke a certificate, cancel and stop. Keep LocalDevVPN installed: Apple no longer
offers it to new users.

| # | Do this | Pass when |
|---|---|---|
| 1 | Install the IPA over LiveContainer with iLoader, and open it | It opens, shows your data, and you are still signed in |
| 2 | Wi-Fi and LocalDevVPN on: tap Refresh All | Every step gets a green tick, and every app shows a new expiry date |
| 3 | Wi-Fi off: install any app | It says "No Wi-Fi" and what to do. Nothing changes on the phone |
| 4 | Wi-Fi on, LocalDevVPN off: tap Try Again there | The steps stay on the screen, LocalDevVPN opens, and after the return the install goes on |
| 5 | Wait until the install ends | "The app was installed.", or "Result not confirmed" with what to do |
| 6 | Only if step 5 asks you to check the device: look, tap "I checked" | The screen says what to do next, and Done closes it |
| 7 | Install an app with a widget or a share button | If the app asks about its extensions, the question and its buttons can be read |
| 8 | Open your apps | Data is intact |

Step 2 matters most: a refresh with new expiry dates has not been reported yet. If it
stops, tap Copy Diagnostics and send the whole text.

WireGuard stays optional: see the plan of `b24be29` below.

## Previous candidate `b24be29` (2026-12-26)

- IPA: `%USERPROFILE%\Downloads\SSA-b24be29.ipa`
- SHA-256: `58d93ad452d398fd0ec8164e2a5cf43aa40f70476007bd0d5b442a2def6a4b9c`
- Diagnostics from it show
  `builder_commit=0255d05695dbea5c5d839b1159444b6e206606db`.
- It replaces `4ead90c`, whose sign-in and install worked on the device. The added changes
  are SSA-FB-1 (plain words, steps and links), SSA-FB-2 (an honest result at the end),
  SSA-FB-3 (WireGuard for new users, and going on by itself once a VPN is on) and SSA-FB-4
  (how WireGuard turns on by itself, in the app).

**Safety:** install over the current app with the same Apple Account that signed it.
Do not delete LiveContainer, do not sign out, and do not use "Reset Remote Mac Identity":
Apple refuses most new identities, and the app keeps the one it accepted. If a tool asks
to revoke a certificate, cancel and stop. Keep LocalDevVPN installed: Apple no longer
offers it to new users.

| # | Do this | Pass when |
|---|---|---|
| 1 | Install the IPA over LiveContainer with iLoader, and open it | It opens, shows your data, and you are still signed in |
| 2 | Wi-Fi and LocalDevVPN on: tap Refresh All | Every step gets a green tick, and every app shows a new expiry date |
| 3 | Wi-Fi off: install any app | It says "No Wi-Fi" and what to do. Nothing changes on the phone |
| 4 | Wi-Fi on, LocalDevVPN off: tap Try Again there | The steps stay on the screen, LocalDevVPN opens, and after the return the install goes on |
| 5 | Wait until the install ends | "The app was installed.", or "Result not confirmed" with what to do |
| 6 | Open your apps | Data is intact |

Step 2 matters most: a refresh with new expiry dates has not been reported yet. If it
stops, tap Copy Diagnostics and send the whole text.

Optional, and only with time for it: set up WireGuard as the guide in README.md says, turn
LocalDevVPN off, and refresh without opening WireGuard. Nobody has tried that on a real
iPhone with this app yet. To go back, turn the tunnel off in WireGuard, turn WireGuard EMP
off in this app, close and open the app, and connect LocalDevVPN.

LocalDevVPN is on this phone, so the setup guide shows the WireGuard tip only while WireGuard
EMP is on (Settings, Installation and Signing Options, Network). It is next to that switch, too.

## Previous candidate `4ead90c` (2026-12-26)

- IPA: `%USERPROFILE%\Downloads\SSA-4ead90c.ipa`
- SHA-256: `ac11ae79776850177c673182d621826a8e95071225aa8a502cc8f90fd5b411a2`
- Diagnostics from it show
  `builder_commit=3d4693db492fd974c7f213593331bf07c3320846`.
- It replaces `f58b038`, whose sign-in failed on the device: Apple refused all 20 new
  identities (`-29004`). The added change is the second version of SSA-AUTH-10.

**Safety:** install over the current app with the same Apple Account that signed it.
Do not delete LiveContainer. If a tool asks to revoke a certificate, cancel and stop.
Do not use "Reset Anisette State" in iLoader: it deletes the data that step 2 needs.
Decline its update to 2.4.6. If it is installed already, choose the server Jkcoxson in
its settings before you sign in there: with the new server it can replace that data.

| # | Do this | Pass when |
|---|---|---|
| 1 | Install the IPA over LiveContainer with iLoader, and open it once | It opens and shows your data |
| 2 | iPhone on USB and unlocked: run `scripts/copy_iloader_sign_in.py` on the PC | It ends with "4. Copied." |
| 3 | Open Sign In in the app | The form says the data from your computer is ready |
| 4 | Sign in once, leave Remote Mac as it is, and keep the app open | Steps 1 and 2 of the list turn green; Apple may ask for a code |
| 5 | Enter the code if asked | Sign-in completes |
| 6 | LocalDevVPN on: refresh LiveContainer | Verified result, and the expiry date advanced |
| 7 | LocalDevVPN off: install an app | LocalDevVPN opens, and the install continues after you return |
| 8 | Open your apps | Data is intact |

Step 2 needs the owner's explicit yes, because it reads one saved entry of iLoader and
writes it to the phone. It has only been tested against a simulated iPhone. Without it,
skip steps 2 and 3: the app tries up to 200 new identities by itself. That can take five
minutes and can still fail, because Apple refused 31 of 32 of them on 2026-12-26.

**Result so far (2026-12-26):** steps 1, 4, 5 and 7 passed by the owner's report, and the
diagnostics name this build. Steps 2 and 3 are not needed any more. Open: steps 6 and 8.

Do not use "Reset Remote Mac Identity" now: the app keeps the identity Apple accepted, and
a new one can be refused.

If the sign-in stops, tap Copy Diagnostics and send the whole text. It starts with a
short report of where the sign-in stopped. Do not change the password or reset anything.

## Previous candidate `f58b038` (2026-12-26)

- IPA: `%USERPROFILE%\Downloads\SSA-f58b038.ipa`
- SHA-256: `4c131333f5e3dee25ebe8fc89efb423278258255fcd586e51d5a2db8d4a89305`
- Diagnostics from it show
  `builder_commit=222e923e91f324669cc7b476e8866635004ba94b`.
- It replaces `da1be1a`; the added changes are SSA-VPN-1, SSA-AUTH-9, SSA-AUTH-10
  and SSA-UI-ADVICE.

**Safety:** install over the current app with the same Apple Account that signed it.
Do not delete LiveContainer. If a tool asks to revoke a certificate, cancel and stop.
The app is signed out, so it cannot install this update itself.

| # | Do this | Pass when |
|---|---|---|
| 1 | Install the IPA over LiveContainer with iLoader, and open it | It opens and shows your data |
| 2 | Sign in once, leave Remote Mac as it is, and keep the app open | Apple asks for a code, at once or after "The app keeps trying by itself" |
| 3 | Enter the code | Sign-in completes |
| 4 | LocalDevVPN on: refresh LiveContainer | Verified result, and the expiry date advanced |
| 5 | LocalDevVPN off: install an app | LocalDevVPN opens, and the install continues after you return |
| 6 | Open your apps | Data is intact |

Step 1 needs a sign-in in iLoader unless it is still signed in. Apple can refuse it
with `-20970` or `-29004`. SideInstaller 2.7.1 or later reports a fix for both and can
install an IPA file you choose, but this project has not tested that route.

If step 2 ends with a message that Apple turned the sign-in away, wait a few minutes
and sign in once more. After a second failure, or any other message, tap Copy
Diagnostics and send the whole text. Do not change the password or reset anything.

Steps 2 to 4 of the previous candidate still apply if you did not finish them.

## Previous candidate `da1be1a` (2026-12-25)

- IPA: `%USERPROFILE%\Downloads\SSA-da1be1a.ipa`
- SHA-256: `dff81a6f562d2d305efbb8efe565fad5a998bdf30b24e77fdbe7a022f8695f9e`
- Diagnostics from it show
  `builder_commit=f92ce9223d34738cfe87a2f54b54a26ffde495e0`.
- It replaces `f56d9c0`; the added changes are SSA-AUTH-8, SSA-LIB-1 and
  SSA-HEALTH-1.

**Safety:** install over the current app with the same signing Apple Account. Do
not delete LiveContainer, revoke a certificate or reset `adi.pb`. If iLoader fails
with `-29004`, stop and report it. For any other failure, tap Copy Diagnostics and
send the whole text before trying anything else.

| # | Do this | Pass when |
|---|---|---|
| 1 | Install the IPA over LiveContainer and open it | It opens and shows your data |
| 2 | Open Health Check | "Sign-in Anisette" says "Remote Mac, saved identity (checked only when used)" |
| 3 | LocalDevVPN off: use "Remove from Library" on the expired Spotify entry | The entry goes without an error; other apps stay |
| 4 | Close and reopen the app | Spotify is still gone from the library |
| 5 | LocalDevVPN on: refresh LiveContainer | Verified result (go to 8), or a code ending `T55` with "Open Anisette Servers" (go to 6) |
| 6 | Tap "Open Anisette Servers", then "Reset Remote Mac Identity"; sign out and sign in | Sign-in completes |
| 7 | Refresh LiveContainer again | Verified result |
| 8 | Compare the expiry date and open your apps | The date advanced and data is intact |

Step 3 erases Spotify's backups in the library, and Spotify must be installed again
to be managed. Skip steps 3 and 4 if you need them. Use "Remove from Library", not
"Delete from Device", which is a different action and is unchanged.

Do step 6 only after a `T55` code. Apple may ask for a verification code and can
refuse the sign-in; refresh then stays unavailable until a sign-in succeeds. The
certificates and pairing file are kept. A failure with another code in step 5 means
the inferred cause is wrong or incomplete: stop and send the text.

## Previous candidate `f56d9c0` (2026-12-23)

- IPA: `%USERPROFILE%\Downloads\SSA-f56d9c0.ipa`
- SHA-256: `ba8c8edb28ca0e417c3e8ea3a879410b94f6505e26dab65a102ade25fd450117`
- Diagnostics from it show
  `builder_commit=c8ad76227fbd04a319113ca4825cb7f4a7a76ea4`.
- It replaces `a90e4fc`; the added change is the sign-in fallback (SSA-AUTH-6).
  Apple refuses a new sign-in on `a90e4fc`.

**Safety:** install over the current app. Do not delete LiveContainer or Spotify
(an expired app keeps its data until deleted). Do not sign out, reset the Remote
Mac identity, reset `adi.pb` or revoke a certificate during this pass (step 15 is
the one sign-out, and it comes last). If iLoader
fails with `-29004`, stop and report it; do not follow advice to delete or
reinstall from scratch.

| # | Do this | Pass when |
|---|---|---|
| 1 | Before installing, open Spotify | It launches |
| 2 | Open LiveContainer, then install the IPA over it with the same signing Apple Account | Both open and show your data |
| 3 | Open Account and Signing | The local certificate status is shown |
| 4 | Open the certificates list | It loads, or names a specific failure with a next step |
| 5 | On-Device Anisette with zero servers | **Not testable:** normal sign-in uses the Remote Mac server (SSA-AUTH-5) |
| 6 | Refresh Spotify only | Verified result, or a named failure |
| 7 | Refresh LiveContainer only | Verified result, or a named failure |
| 8 | Refresh All | Every app has its own outcome |
| 9 | Compare expiry dates | They advanced for each refreshed app |
| 10 | Open both apps | Data is intact |
| 11 | Check LiveContainer2 | Still installed |
| 12 | Launch LiveContainer2 and return | Launches and returns |
| 13 | Open Refresh Manager | Scheduled is not shown as completed |
| 14 | For any failure, use Copy Diagnostics | The text names a cause and recovery, with no secrets |
| 15 | Optional, only after steps 6-8 pass: sign out, then sign in again | Sign-in completes and the next refresh is verified |

Step 15 is the only check of the new sign-in. Signing out discards the saved
session: if sign-in then fails, refresh stops working until a sign-in succeeds.
Do it right after a verified refresh so the apps have their full period left, and
send the diagnostic text if it fails.

For a refresh that fails with an Anisette message, the text now says so instead
of reporting a certificate problem. Send the whole diagnostic text. Simulator
evidence is rendering only (`DEGRADED_UI`) and replaces none of these steps.

# Earlier candidate (kept for reference)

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
