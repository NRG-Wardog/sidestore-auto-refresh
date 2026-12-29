# SSA Task Inventory

States: `DISCOVERED`, `REPRODUCED`, `ROOT_CAUSE_CONFIRMED`, `FIX_IMPLEMENTED`,
`TEST_VERIFIED`, `BUILD_VERIFIED`, `DEVICE_VERIFIED`, `BLOCKED`,
`PLATFORM_LIMITATION`. There is no generic "done".

Source of record: `fix/ssa-84-85-86` @ `6d2be16` + component branch
`fix/ssa-88-clone-framework-closure` @ `c815cd8` (NRG-Wardog/LiveContainer,
published as PR #6).

## TODO

- **SSA-AUTH-4:** when the server no longer takes the saved sign-in data, the app should make new data and go on
  by itself. Not started. What to change, and where: [TODO for SSA-AUTH-4](#todo-for-ssa-auth-4).

## Inventory

| ID | Severity | Component | Task | State | Depends on |
|---|---|---|---|---|---|
| SSA-84 | High | SideStore, SideSign | Extension/profile identity rebase produces unexpected identities | BUILD_VERIFIED | device for closure |
| SSA-84-DEVICE | High | Device | YouTube / Spotify(PR #83) preservation refresh on hardware | BLOCKED | physical device |
| SSA-85 | High | LiveContainer, minimuxer, LocalDevVPN | Establish VPN readiness automatically before scheduled refresh | PLATFORM_LIMITATION | iOS/provider ownership |
| SSA-85-DEVICE | High | Device | Background trigger + On Demand activation + RSD readiness | BLOCKED | physical device |
| SSA-86 | High | SideStore, LiveContainer | Unconfirmed refresh / persistent recovery lock | BUILD_VERIFIED | device for closure |
| SSA-86-DEVICE | High | Device | Interrupted installation, host replacement, relaunch recovery | BLOCKED | physical device |
| SSA-88 | High | LiveContainer | LC2/LC3 clones crash: SideStoreSupport.framework deleted | DEVICE_VERIFIED | by the owner's reports; pages of the clones: SSA-MLC-9 |
| SSA-88-PIN | High | SSA candidate graph | Advance LiveContainer pin to the fixed commit | BUILD_VERIFIED | - |
| SSA-88-DEVICE | High | Device | Install and launch LiveContainer2 and LiveContainer3 | DEVICE_VERIFIED | by the owner's reports |
| SSA-EOL-1 | Medium | SSA repository | CRLF checkouts make canonical digests appear changed | TEST_VERIFIED | - |
| SSA-INT-1 | Medium | SSA PR #87 | Reconcile stale PR body with current pins | TEST_VERIFIED | - |
| SSA-INT-2 | Medium | SSA PR #83 | Reconcile portal-identity validation branch | BLOCKED | rebase + native revalidation |
| SSA-INT-3 | Low | SSA PR #72 | Reconcile obsolete language-switch recipe retirement | PLATFORM_LIMITATION | owner closure |
| SSA-84-HOST | Low | SideStore | Host-extension original ID still uses global `replacingOccurrences` (`DatabaseManager.swift:409-410`) | BUILD_VERIFIED | - |
| SSA-86-LOCK | Low | SideStore | `V3AppGroupProcessLock` blocks on `flock` without timeout or cancellation (`AppDelegate.swift:7219`) | BUILD_VERIFIED | - |
| SSA-UI-1 | High | LiveContainer | Refresh All terminal section hides per-app outcomes although `manifest_summary["target_diagnostics"]` exists | BUILD_VERIFIED | device rendering |
| SSA-UI-2 | Medium | LiveContainer, SideStore | Refresh feedback truthfulness: 600 s monitor reports "failed" while the run is active; no Refresh All cancel; recovery actions suppressed for non-verified outcomes; history records "completed" for unconfirmed; Error ID truncated | BUILD_VERIFIED | device rendering |
| SSA-UI-3 | Medium | LiveContainer, SideStore | Diagnostic completeness: Refresh Manager copy duplicates the label, completed copies omit per-app rows, expiration before/after is dropped, recovery action missing | BUILD_VERIFIED | device rendering |
| SSA-UI-4 | Low | LiveStore UI | Accessibility/polish: Refresh All title cannot wrap at large Dynamic Type, history/progress lack labels, service notification is install-level, no immediate Refresh Manager acknowledgement | BUILD_VERIFIED | device rendering |
| SSA-UAT-2 | High | LiveContainer, SideStore | A known VPN readiness failure degraded to "no safe underlying cause" and offered a blind retry | BUILD_VERIFIED | device activation |
| SSA-UAT-1 | High | SideStore, SideSign | Spotify refresh failed with unexpectedProfileKeys; stale expiration metadata | DISCOVERED | device evidence |
| SSA-UAT-1-DIAG | High | SideStore | The five unexpectedProfileKeys rejection sites were indistinguishable in exported diagnostics | BUILD_VERIFIED | device reproduction |
| SSA-UAT-3 | High | LiveContainer | LiveContainer3 installation failed with an uninformative SS-INSTALL-C11 | DISCOVERED | device evidence |
| SSA-CI-1 | Medium | SSA test layout | New CI test had no workflow caller | TEST_VERIFIED | - |
| SSA-CI-2 | Medium | SSA CI | Native workflow consumed skipped database-recovery evidence and stale refresh-truth/localization closures | TEST_VERIFIED | macOS native rerun |
| SSA-CI-3 | High | SideStore, LiveContainer | Composed Swift harnesses omitted the install evidence declarations now named by the public failure model | TEST_VERIFIED | native build |
| SSA-CI-4 | Medium | SSA records | The frozen Russian setup contract pair could not advance with a source pin | TEST_VERIFIED | - |
| SSA-CI-5 | High | SideStore | The public failure API exposed an internal install evidence type | TEST_VERIFIED | native build |
| SSA-CI-6 | Medium | SSA projections | Initial-provider and profile projections pinned stale harness bytes | TEST_VERIFIED | - |
| SSA-MLC-1 | High | LiveContainer | Clone indicator and Launch Priority consumed different installation observations | TEST_VERIFIED | native build |
| SSA-MLC-2 | High | LiveContainer, SideStore | Secondary containers remove their LiveProcess extension while the embedded service requires it | ROOT_CAUSE_CONFIRMED | device validation |
| SSA-MLC-3 | Medium | SideStore | Active-app count is local inventory, not authoritative device state | DISCOVERED | device evidence |
| SSA-MLC-4 | High | LiveContainer | Secondary containers started the embedded service that requires their removed LiveProcess extension | BUILD_VERIFIED | device run |
| SSA-MLC-5 | High | LiveContainer | Repeated taps started overlapping clone installs with no busy state or visible error | TEST_VERIFIED | native build |
| SSA-MLC-6 | Medium | LiveContainer | Install explanation and recovery prose was absent from every localization catalog | TEST_VERIFIED | - |
| SSA-MLC-7 | High | SideStore | Pre-dispatch install failures lost their typed source step and safe cause | TEST_VERIFIED | native build |
| SSA-MLC-8 | High | LiveContainer | LiveContainer2 ran the refresh scheduler on the store that it shares with the first LiveContainer | BUILD_VERIFIED | device run |
| SSA-MLC-9 | Medium | LiveContainer | LiveContainer2 was empty, did not say why, and showed buttons that cannot work there | BUILD_VERIFIED | device run |
| SSA-MLC-10 | Medium | LiveContainer | The app did not say that LiveContainer2 has to be installed again after an update | BUILD_VERIFIED | device run |
| SSA-AUTH-1 | High | SideStore, LiveContainer | Saved Remote Mac identity could not be reset, and refresh depends on it | DEVICE_VERIFIED | by the owner's statements |
| SSA-AUTH-2 | High | SideStore, LiveContainer | Refresh Anisette failure reported as a certificate failure (#89) | DEVICE_VERIFIED | by the owner's diagnostics and statements |
| SSA-AUTH-3 | High | Device | Cause of the owner's refresh failure is not identified | DEVICE_VERIFIED | the refresh works again; the cause stays inferred, SSA-AUTH-8 |
| SSA-AUTH-4 | High | SideStore, LiveContainer | **TODO:** a sign-in fails every time when the server no longer takes the saved sign-in data, and the Sign In page does not name the way out (#90, probably #91) | ROOT_CAUSE_CONFIRMED | not started, by the owner's decision (D38) |
| SSA-AUTH-5 | Medium | LiveContainer, SideStore | On-Device Anisette setting does not apply to normal sign-in or its refresh | ROOT_CAUSE_CONFIRMED | owner decision |
| SSA-AUTH-6 | High | SideSign | Apple's sign-in endpoint rejects the `macOS;` client identity the app sends | DEVICE_VERIFIED | by the owner's statements |
| SSA-AUTH-7 | Low | SideStore | "Reset adi.pb" keeps the device identifier | DISCOVERED | owner decision |
| SSA-AUTH-8 | Critical | SideSign, SideStore, LiveContainer | Server rejection of the saved Remote Mac identity was unnamed and had no recovery path | DEVICE_VERIFIED | by the owner's statements |
| SSA-LIB-1 | High | SideStore | Remove from Library required an account, a route and a device connection | BUILD_VERIFIED | device run |
| SSA-HEALTH-1 | Medium | SideStore, LiveContainer | Health showed an unused server count and not the sign-in Anisette source | BUILD_VERIFIED | device rendering |
| SSA-VPN-1 | High | LiveContainer, SideStore | An install with LocalDevVPN off failed instead of opening LocalDevVPN as a refresh does | DEVICE_VERIFIED | - |
| SSA-VPN-2 | High | Apple, LocalDevVPN | LocalDevVPN is no longer offered to new users in the App Store | PLATFORM_LIMITATION | WireGuard try on a device |
| SSA-FB-1 | High | LiveContainer | A failed install or refresh did not say in plain words what is missing or what to do | BUILD_VERIFIED | device run |
| SSA-FB-2 | High | LiveContainer | An install or a refresh could read "Completed" without a confirmed result, and a good first install read "Renewal not confirmed" | BUILD_VERIFIED | device run |
| SSA-FB-3 | Medium | LiveContainer, guide | New users cannot get LocalDevVPN any more, and WireGuard had to be switched on by hand before each install or refresh | BUILD_VERIFIED | device run |
| SSA-FB-4 | Medium | LiveContainer | The app did not say how WireGuard turns on by itself, and its setup guide told people without LocalDevVPN to enable it | BUILD_VERIFIED | device run |
| SSA-FB-5 | High | LiveContainer | The operation screen could not be closed after "I checked" when the result of an installation stayed unknown | BUILD_VERIFIED | device run |
| SSA-FB-6 | High | LiveContainer | Failures that name an action or a step were shown as "Some details are unavailable in the selected language.", in English too | BUILD_VERIFIED | device run |
| SSA-FB-7 | Medium | LiveContainer | The result of Refresh All and the Developer Data page were English in every language | BUILD_VERIFIED | device run |
| SSA-FB-8 | Low | LiveContainer | Direction of Hebrew lines, arrows, and line breaks at very large text | BUILD_VERIFIED | device run |
| SSA-FB-9 | High | LiveContainer | Error alerts never showed their advice | BUILD_VERIFIED | device run |
| SSA-FB-10 | High | LiveContainer | The question about the extensions of an app was shown as "Some details are unavailable in the selected language." | BUILD_VERIFIED | device run |
| SSA-FB-11 | Low | LiveContainer | The alert before a second LiveContainer is installed is English only | BUILD_VERIFIED | device run |
| SSA-FB-12 | Medium | LiveContainer | "Stopped here" could stand at a step before the one that failed | BUILD_VERIFIED | device run |
| SSA-FB-13 | Low | LiveContainer | An action cancelled right at the start said "Tap Retry" without a Retry button | BUILD_VERIFIED | device run |
| SSA-FB-14 | Low | LiveContainer | In Hebrew, pages that open over another one ran from left to right on a phone in another language | BUILD_VERIFIED | device run |
| SSA-FB-15 | Low | LiveContainer | Older texts: one names a button of the Sign In page that is called differently there; a switch and four Hebrew sentences are repaired | DISCOVERED | one name for the button |
| SSA-FB-16 | High | LiveContainer | Four messages of the sign-in page were shown as "Some details are unavailable in the selected language.", in English too | BUILD_VERIFIED | device run |
| SSA-FB-17 | Medium | LiveContainer, SideStore | Many pages showed only the advice for a failure, not what went wrong | BUILD_VERIFIED | device run |
| SSA-FB-18 | Low | LiveContainer | The setup page showed the state of the VPN only after SideStore had answered | BUILD_VERIFIED | device run |
| SSA-FB-19 | Low | LiveContainer | People with a paid Apple account always read that they had 0 active apps | BUILD_VERIFIED | device run |
| SSA-FB-20 | Medium | LiveContainer | 84 sentences about signing in, storage, sources and App IDs still used technical words | BUILD_VERIFIED | device run |
| SSA-AUTO-1 | High | LiveContainer | iOS was told "finished" while its automatic refresh was still running | BUILD_VERIFIED | device run |
| SSA-AUTO-2 | High | LiveContainer | Opening an app cut off a refresh that had just started by itself, and automatic refresh then stayed paused | BUILD_VERIFIED | device run |
| SSA-AUTO-3 | Medium | LiveContainer | The plan of automatic refresh: a warning in every cycle, no night before a morning target, and nothing more after three failed tries | BUILD_VERIFIED | device run |
| SSA-AUTO-4 | High | LiveContainer | One app inside LiveContainer with an invalid signature made every refresh count as failed, and it could start again at once | BUILD_VERIFIED | device run |
| SSA-AUTO-5 | Medium | LiveContainer | The refresh page, Home and the history said in technical words what automatic refresh does | BUILD_VERIFIED | device run |
| SSA-AUTO-DEVICE | High | Device | A refresh that iOS starts by itself at night, with new expiry dates | BLOCKED | physical device, one night |
| SSA-AUTH-9 | High | SideStore | An install reported a failed Anisette request as an unknown signing cause | BUILD_VERIFIED | device run |
| SSA-AUTH-10 | Critical | SideSign, SideStore, LiveContainer | Apple refuses most new sign-ins before it looks at the account since 2026-12-25 (#92) | DEVICE_VERIFIED | Remote Mac only; On-Device Anisette is refused, SSA-AUTH-11 |
| SSA-AUTH-11 | High | SideStore, LiveContainer | A sign-in that Apple refuses with `-22410` was reported as unknown, and "Try providers in order" stopped there | BUILD_VERIFIED | device run |
| SSA-UI-ADVICE | Medium | LiveContainer | Recovery advice was replaced by "Some details are unavailable in the selected language." | BUILD_VERIFIED | device rendering |
| SSA-UPSTREAM-1 | Medium | SideSign, SideStore, CodeSignKit | Applicable upstream repairs not yet ported | DISCOVERED | review, device |
| SSA-SIGN-1 | Medium | LiveContainer | App transport rules block cleartext OCSP requests | DISCOVERED | design review |
| SSA-SIGN-2 | Low | SideStore | A failed intermediate certificate fetch stays cached | DISCOVERED | - |
| SSA-SIGN-3 | Low | SideStore | Diagnostic certificate digest records the Active certificate, not the verified signer | DISCOVERED | - |
| SSA-SIGN-4 | Medium | LiveContainer | Process death during the VPN round trip blocks resume | BUILD_VERIFIED | device run; repaired in SSA-AUTO-2 |
| SSA-SIGN-5 | Low | SideStore | Certificate selection requires profiles that contain the verified signer | DISCOVERED | device |
| SSA-SIGN-6 | Low | Apple | Free team App ID limit (10) | PLATFORM_LIMITATION | - |
| SSA-CI-7 | Low | SideStore | `init_diagnostics` and `adi_consumption` component harnesses fail and SSA CI does not run them | DISCOVERED | - |
| SSA-CI-8 | Low | SSA tests | Two checks depended on the speed of the test machine or on how it rounds file dates | TEST_VERIFIED | - |
| SSA-CI-9 | Medium | SSA tests | The local checks missed a missing import and new test cases that the native build's list did not name | BUILD_VERIFIED | - |
| SSA-WIN-1 | Low | Audit host | Windows cannot run POSIX/native lanes | PLATFORM_LIMITATION | - |
| SSA-REL-1 | High | SSA repository | Publish release 6.0.2 | BUILD_VERIFIED | the result of a night, which belongs to SSA-AUTO-DEVICE |

## Detail

### SSA-84
- **Affected component:** SideStore pipeline; SideSign profile/signing models.
- **Reproduction:** issue #84: YouTube refresh on v6.0.1 → `SS-CMD-C11-S35`.
- **Root cause:** global `replacingOccurrences` of the parent bundle ID rewrites
  parent occurrences inside extension suffixes; v6.0.1 also keyed profiles by
  the original extension ID. Confirmed by comparing v6.0.0/v6.0.1 sources with
  the candidate (`V3ExtensionIdentifier.rebase`).
- **Implementation owner:** SideStore/SideSign maintainers.
- **Acceptance criteria:** YouTube with repeated-parent extension suffixes and
  Spotify preservation cases complete a verified refresh on device; extension
  profile UUID/application-identifier match the installed appex; no identity
  check weakened.
- **Evidence:** pinned source diff; passing preservation/extension projections.

### SSA-85
- **Affected component:** LiveContainer preflight/waiter, minimuxer readiness,
  LocalDevVPN provider.
- **Reproduction:** issue #85: scheduled refresh fails when VPN disconnected.
- **Root cause / limitation:** SSA cannot control a VPN profile owned by another
  provider from a background task; On Demand matching does not guarantee that a
  numeric probe activates it.
- **Acceptance criteria:** on-device trigger from disconnected VPN with explicit
  peer override; owned CoreDevice/RSD readiness; verified expiration advance;
  safe stop before mutation otherwise.
- **Evidence:** [docs/README.md](docs/README.md) device protocol; cold-VPN
  projections passing; no device execution here.

### SSA-86
- **Affected component:** SideStore `V3OperationRecoveryJournal`, admission,
  install/refresh pipeline; LiveContainer service bridge.
- **Reproduction:** issue #86: `SS-REFRESH-UNKNOWN` after an unconfirmed
  installation; acknowledging did not restore refresh.
- **Root cause:** an uncertain mutation must be reconciled against authoritative
  device state without auto-retry or success-from-acknowledgment. The journal
  exists in v6.0.0/v6.0.1/candidate; the candidate reviewed delta adds the
  reconciliation and admission controls audited here.
- **Acceptance criteria:** exact-run acknowledgment preserved; no new run while
  uncertain; no automatic mutation retry; actionable recovery; per-app results.
- **Evidence:** source audit of reserve/dispatch/settle + device-check
  reconciliation; passing refresh/recovery projections; device pending.

### SSA-88
- **Affected component:** LiveContainer `LCUtils.m`.
- **Reproduction:** issue #88: LC2/LC3 dyld crash
  (`Library not loaded: @rpath/SideStoreSupport.framework/SideStoreSupport`).
- **Root cause:** clone packaging deletes a framework linked by the host
  executable and LiveContainerSwiftUI and dlopened by LCBootstrap.
- **Implementation:** `c815cd8` keeps it; isolation stays via
  `SideStoreApp.framework` removal.
- **Acceptance criteria:** clone IPA launches, SideStore UI is absent from the
  clone, and the packaging validator passes for LC2 and LC3.
- **Evidence:** clone-closure validator `REJECT`→`PASS`; 21 controls pass; the
  packaged IPA resolves every dependency, passes with the real clone removals,
  and rejects an extra `SideStoreSupport.framework` removal for both binaries.
- **Integration:** component branch pushed to NRG-Wardog/LiveContainer and PR #6
  opened (base `fix/ssa-vpn-on-demand-uncertainty-recovery`). Root candidate
  graph advanced to `c815cd8` with its reviewed tree and `LCUtils.m` blob, and
  every pin-bound record rebound. The macOS native build succeeded for the
  integrated graph at the final head (`48185026974`) and produced the validated
  experimental IPA.
- **Device evidence, by the owner's reports:** LiveContainer3 opened on `c2c95ec`
  (2026-12-17), LiveContainer2 on 2026-12-27. The picture of LiveContainer2 shows
  its list of apps, not its build. It also shows SideStore's buttons, see SSA-MLC-9.
  Installed again with `fcc42d1`, LiveContainer2 opened on 2026-12-28.
- **Limit:** the LiveContainer repository's own Actions are disabled (HTTP 422), so
  its component workflows cannot run.

### SSA-EOL-1
- 787 tracked text files were LF in Git but CRLF in the Windows worktree because
  no eol policy existed and `core.autocrlf=true`.
- Root fix: `* text=auto eol=lf` in `.gitattributes`; regression test proves LF,
  CRLF and input checkout configurations produce identical text bytes and keep
  binary payloads. The integrity verifier now passes on Windows with the same
  canonical digests as macOS/Linux (226 reviewed files).

### SSA-INT-1/2/3
- #87 body replaced with the current pins and verification state.
- #83 was re-inspected, not abandoned: a rebase onto the current candidate was
  attempted in an isolated worktree. All nine commits touch pin-bound records,
  and their owner "after" commits are neither current nor reachable from the
  candidate in either direction. The one pin-independent commit (`d2cf463`,
  deterministic prompt-gate scheduling with strict settlement controls) was
  cherry-picked into the candidate as `157ab35` with all pin-bound records left
  at the candidate values. The rest (portal identity, preservation evidence,
  functional recovery projections) needs a deliberate re-pin against the
  current graph and native revalidation, and remains with the owner.
- #72 edits retired paths (`language-switch-native.yml`, `ci/source-integrity`,
  `ci/issue52-integration`) and is obsolete; closure is owner work.

### SSA-84-HOST
- Independent review found `AltStore/Core/Model/DatabaseManager/DatabaseManager.swift:409-410`
  used a global `replacingOccurrences(of: localAppBundle.bundleIdentifier, …)`
  for host-extension original IDs.
- **Implemented** on SideStore `fix/ssa-ui-host-lock-integration` (commit
  `def829fa`, PR #5): `V3ExtensionIdentifier.rebase(resignedBundleID, from:to:) ??
  resignedBundleID`. Shipped extension suffixes cannot repeat the parent today,
  but the path accepts disk identifiers, so the same defect class as #84 is
  closed. No identity, authorization or signing check changed.
- **Regression:** `tests/installation/test_v3_provisioning_extension_identity.py`
  extracts the production loop and asserts the canonical call while a negative
  control rejects the historical global-replacement spelling. It fails on the
  pre-fix pin and passes with the fix.

### SSA-86-LOCK
- Independent review found `V3AppGroupProcessLock` acquired a blocking
  `flock(LOCK_EX)` with no timeout or cancellation.
- **Implemented** on SideStore `fix/ssa-ui-host-lock-integration` (commit
  `4822c7d8`, PR #5) and mirrored in LiveContainer's `V3UnifiedShell.swift` lock
  copy: opt-in `WaitPolicy` with a monotonic deadline, `LOCK_EX | LOCK_NB`
  polling, Task cancellation and a typed retryable
  `appGroupLockUnavailable`/ETIMEDOUT. Timeout throws before the critical
  section, so it can never run unlocked or take over a live lock; `LOCK_UN` is
  deferred only after acquisition. The journal and secret-handoff paths opt in;
  the Keychain file lock keeps the blocking wait because its callers collapse
  lock errors into missing values.
- **Tests:** the SSA template lock is mirrored, a source-contract test asserts the
  bounded API and call sites, and the journal harness gained a `--lock-timeout`
  child mode (held lock → typed timeout; released → acquired). Native execution
  requires macOS CI; Windows reports skips, never passes.

### SSA-UI-1..4
- Independent UI/UX review of the pinned sources (V3UnifiedShell,
  LCEmbeddedSideStoreRefreshView, SideStoreSupport, AppDelegate).
- **Implemented** on LiveContainer `fix/ssa-ui-feedback-diagnostics`
  (`98d11e3`, PR #7) and SideStore `fix/ssa-ui-host-lock-integration`
  (`c0be3a8a`, PR #5):
  - UI-1: Refresh All renders one row per target from the bounded
    `target_presentation` (name, bundle ID, verified/installed/unconfirmed/
    failed/skipped, reason, observed and previous expiration) plus aggregate
    counts. A partial batch is orange and never reads as fully verified, a
    skipped app prevents a fully verified aggregate, each row's symbol and
    colour follow its outcome, and missing per-target data can never look
    verified.
  - UI-2: the 600 s monitor window sets a non-terminal `monitorExpired` state
    with Check Again / Stop Waiting instead of a false failure; Cancel Refresh
    cancels the in-flight work task for both manual and BGTask runs, matched by
    exact run or request identity, and states that a dispatched change stays
    unconfirmed until reconciled; recovery/retry actions are no longer
    suppressed for non-verified outcomes; history records the renewal outcome;
    the Error ID survives message bounding.
  - UI-3: target presentation (including expiration) is merged into copied
    details, Refresh Manager copies the real run-record detail with its run ID
    and recovery action, completed-run copies include counts and rows, and a
    preview/copy/export sheet was added.
  - UI-4: the Refresh All title wraps at large Dynamic Type, progress and
    history rows have accessibility treatment, the background notification is
    install-level, and Refresh Manager acknowledges a manual request
    immediately (cleared on a history or health change).
- **Verification:** every modified Swift file passes `swiftc -parse`
  (Swift 6.0.3 on Linux); the refresh-all harness gained executable cases for
  full success, partial success, unconfirmed, skipped and missing data plus the
  monitor timeout. Rendering and native execution are verified by the SSA macOS
  native build; no screenshot is claimed without a simulator.
- **Not applied:** translations for the new English presentation strings (the
  catalog falls back to English unless a key exists).

### SSA-UAT-2
- **Physical-device evidence:** refresh failed with `source_step=refreshReadiness`,
  `refresh_failure_kind=noVPN`, `refresh_readiness_reason=vpnUnavailable`, yet
  `safe_cause=unknown`; the UI said "Refresh failed during request, but no safe
  underlying cause was available" and offered "Retry (retryability unknown)".
- **Root cause:** `CombinedFailure.messageWithoutDiagnosticCode` consulted the
  finite local observations only for selection preconditions, so the validated
  VPN readiness cause was discarded. `V3OperationFailureDetails` had no readiness
  identity, so it could not choose a prerequisite action.
- **Fix (`LiveContainer 648681d`):** every validated local observation now feeds
  the safe message; the failure details retain the readiness kind, return
  `.prerequisite` instead of a blind retry, route to Connection Settings, and
  name the concrete next action. Per-app rows now say "LocalDevVPN is not
  connected" instead of "Failed: noVPN".
- **Tests:** `tests/fixtures/v3_refresh_all_attempt_harness.swift` asserts the
  message names the VPN connection, never degrades to unknown, and the recovery
  directs to the VPN; executed locally with Swift 6.0.3.
- **Remaining:** whether the tunnel can be activated from a background task is a
  device question; the automatic-activation flow was not changed.

### SSA-UAT-1
- Spotify failed with `SS-CMD-C11-S35` (`unexpectedProfileKeys`) while
  LiveContainer verified. The reported previous expiration (December 17) conflicts
  with the owner's observation that Spotify had expired. The selection path has
  five distinct `unexpectedProfileKeys` throws, so the exported evidence is not
  yet sufficient to name the exact one. Required next evidence: expected and
  actual profile key counts/categories, installed versus target extension
  identity match result, and the authoritative installed expiration with its
  observation source. No fix is claimed.

### SSA-UAT-3
- LiveContainer3 installation failed with `SS-INSTALL-C11`,
  `source_step=unknown`, `safe_cause=unknown`, and still offered a retry. The
  packaged clone closure is already verified, so this is not assumed to be the
  same defect. Required next evidence: installation service response and
  acknowledgment, mutation state, signing result and clone identifiers. No fix is
  claimed.

### SSA-SIMBOX-1
- Evaluated https://github.com/anshpay/simbox (repository inspected 2026-12-11).
- **License:** MIT for source; trademark/branding restrictions apply to forks.
- **Requirements:** Python 3.12+ on Linux; orchestrates x86sim (ARM64
  translation + Metal-over-Vulkan), xtool, Darling and QEMU/KVM. Hardware
  matrix covers NVIDIA/AMD/Intel Vulkan or CPU `lavapipe`, on x86_64 or ARM64.
- **Assets it does not supply:** Apple's simulator runtimes, Xcode/`Xcode.xip`
  and the SDK must be obtained by the user through Apple; the project
  distributes no Apple software.
- **Feasibility here:** WSL2 Ubuntu 24.04 is x86_64 and could run the headless
  CPU path, but this host has no Apple simulator runtime or Xcode assets, and
  installing them is multi-GiB owner-provided software. Official macOS CI
  already provides real Xcode and simulators, so Simbox adds nothing to the
  release path.
- **Disposition:** suitable in principle for Mac-free Linux hosts with
  owner-provided Apple assets; not installed here, no privileged scripts
  executed, no qualification claimed.

### SSA-CI-1
- Discovered by the independent review of my first test placement under
  `tests/ci/packaging`; the repository requires a workflow caller for every CI
  suite. Fixed by moving the dependency-free suite to root discovery.
  `test_ci_suites_remain_explicitly_discoverable` passes.

### SSA-CI-2
- **Failure report:** `.audit/supervisor/reports/09d98887-421f5ed1441d.md`
  (candidate `09d9888`).
- **Root causes:** `coverage_settings` ran after an earlier failure even though
  the `database_recovery_tests` step that produces
  `evidence/database-recovery-tests.json` was skipped; the refresh-truth receipt
  still described the pre-pin seven-test LiveContainer closure; the preservation
  localization successor still named the pre-pin generator and contract bytes.
- **Fix:** `coverage_settings` now also requires `database_recovery_tests`
  success; `refresh_truth_receipt.py` requires the reviewed eight-test closure
  and its ten retry-admission case markers; the preservation pins and
  single-sourced localization counts are applied at `c793b4e`.
- **Tests:** `ci/contracts/integrity/verify.py`;
  `test_workflow_failure_collection.py`; `test_refresh_truth_receipt.py`;
  `test_preservation_native_qualification.py`;
  `test_preservation_localization_projection.py`;
  `test_observed_constraints_localization_projection.py`; the setup
  localization chain reproduced the pinned generator's exact 2235 names and
  counts from the retained artifact. Remaining Windows errors are host
  limitations (symlink/mode/Swift/clang), identical at the `c793b4e` baseline.

### SSA-CI-3
- **Failure class:** every source-composed Swift harness that carries `CombinedFailure` failed after the install-evidence integration: `cannot find type 'V3InstallEvidence' in scope` plus cascading "cannot infer contextual base" errors in the refresh-truth, wire-copy, portal and profile fixtures.
- **Root cause:** `CombinedFailure`'s public initializer names `V3InstallEvidence`, but the harness composition lists only pulled `V3ProfileSelectionInvariant/Evidence` from the host, and the service-side declaration lives in `InstallFailureBoundary.swift`, which the harnesses do not compile.
- **Fix:** at the owners, not in the harness by weakening a check. SideStore `708140d9` and LiveContainer `97f41138` (branch `fix/ssa-install-evidence-closure`) compose the four host declarations (`V3InstallRetryDisposition`, `V3InstallOrigin`, `V3InstallRecoveryAction`, `V3InstallEvidence`) once, and the profile fixture extracts only the install boundary enum its handler names instead of appending the whole file.
- **Verification:** real `swiftc` 6.0.3 execution in a Linux container - SideStore refresh-truth 8/8; wire service/host and profile fixtures compile with only Linux Foundation gaps; the provisioning identity harness reaches Linux's unavailable `NSPredicate(format:)` after the parent lookups compose. Native iOS remains CI evidence.

### SSA-CI-4
- **Failure class:** `ValueError: Russian extension frozen contract differs` and `Unbound initial provider rejection source` after a source pin advance.
- **Root cause:** `setup-state-recovery-contract.json` must track exact candidate source bytes, and the Russian extension manifests bind its digest. The reviewed manifest blobs in history only carried one digest generation, so any contract rebind made every historical blob look unreviewed.
- **Fix:** rebound the contract and both extension manifests, and extended the repository allowlist to an explicit reviewed digest set (`858…`, `6bfe…`) - exact digests only, never a wildcard. The initial-provider projection's wire pin was rebound to the reviewed source bytes.
- **Verification:** `tests.test_repository` 11/11, Russian setup projection 6/6, initial-provider projection and profile static closure suites pass locally.

### SSA-CI-5
- **Failure class:** `property cannot be declared public because its type uses an internal type` at `SideStore/AltStore/AppDelegate.swift:16464`.
- **Root cause:** `CombinedFailure.installContext` is public but `V3InstallEvidence` was internal.
- **Fix:** `V3InstallEvidence` is public (SideStore `708140d9`); no identity, authorization or signing check changed, and the reviewed AppDelegate delta is untouched.
- **Verification:** access-control probe with Swift 6.0.3 proves a public type over internal members is sufficient; the full app compile is native CI.

### SSA-CI-6
- **Failure class:** `Unbound initial provider rejection source` in `project_candidate_contracts`.
- **Root cause:** `initial_provider_rejection_projection.py` and `profile_static_closure_projection.py` pin exact sha256 of the harness generators, which the install-evidence closure changed.
- **Fix:** rebound both pins to the reviewed source bytes of the advanced pins.
- **Verification:** `test_owner_fixes_projection` 5/5 and both projection suites pass locally.

### SSA-MLC-1
- **Owner evidence:** LiveContainer3 installed and launched, yet did not appear in the Launch Priority list while its detection indicator was green.
- **Root cause:** `InstallAnotherLCButton` refreshed `canOpenURL` on foreground activation, but `LCMultiLCManagementView` rebuilt the priority list only on view appearance, so an install completed while the view was visible updated one consumer and not the other.
- **Fix:** LiveContainer `08097bf9` (branch `fix/ssa-multi-lc-observation-sync`): the management view owns one installation observation, passes it to both indicators and the priority list, and refreshes on appearance and foreground. Saved ordering is preserved for still-installed containers.
- **Verification:** `swiftc -parse` clean; `tests/test_developer_capacity.py` 7/7 in a Swift 6.0.3 container including the new synchronization regression. Native rendering is CI/simulator evidence.

### SSA-MLC-2
- **Owner evidence:** inside the secondary LiveContainer, `SS-DISC-C01-L03` ("The embedded LiveProcess extension is missing or unavailable"); the primary app is unaffected.
- **Root cause (source-confirmed):** clone packaging removes `PlugIns` by design (`LCUtils.m:515`), so a secondary container has no `LiveProcess.appex`. The embedded service's `discoverExtension()` requires the running app's own `PlugIns/LiveProcess.appex` (`SideStoreSupport/SideStore.swift:6021-6062`), while `LCUtils.liveProcessBundleIdentifier` only guesses the primary extension identifier for LC2 (`LCUtils.m:90-104`).
- **Determination:** neither securely reusing the primary extension nor routing through the primary app is established. Locating the primary extension would not prove cross-container XPC ownership, authentication or lifecycle, and no cross-container IPC surface exists today. The one-main-ID/zero-extension clone architecture is preserved; this is recorded as a root cause, not redesigned speculatively.
- **Required next evidence (device):** whether a secondary container can launch the primary extension at all, app-group permissions across containers, IPC ownership, concurrency and service lifecycle.

### SSA-MLC-3
- **Owner observation:** active apps displayed as `1/3`.
- **Source determination:** the value is the sum of `requiredActiveSlots` over the local `InstalledApp` CoreData inventory, with `UserDefaults.activeAppsLimit` as the free-account limit (`DeveloperServicesViewModel.swift:42-48`). It is a local inventory snapshot refreshed on foreground, not an Apple-authoritative count, so it can lag an installation.
- **No change claimed:** the presentation already labels the rows as inventory; authoritative device comparison remains owner evidence.

### SSA-MLC-4
- **Evidence:** a clone opens with `SS-DISC-C01-L03`; the primary works.
- **Root cause:** clone packaging removes `PlugIns` (`LCUtils.m:515`) while `discoverExtension()` requires the running app's own `PlugIns/LiveProcess.appex` (`SideStoreSupport/SideStore.swift:6021-6062`).
- **Fix (LiveContainer `7a831f4a`):** `V3ContainerPlacement` reads only the shipped URL-scheme family; `livecontainer2/3` are secondary, everything else stays on the primary path so a damaged primary still reports its real error. `reload`, `reloadAndWait`, orphan cleanup and `perform` are guarded, and Home shows an explicit route to the primary instead of the false fault.
- **Not done then:** refresh-scheduler guards in `App/AppDelegate.swift` were deferred because the owner-fixes delta is an exact inverse-edit record. They are done in SSA-MLC-8.

### SSA-MLC-5
- **Evidence:** the owner needed several taps before the install UI responded, and the failure had no visible error presentation.
- **Fix (LiveContainer `7a831f4a`):** one attempt owns the view (`installInFlight`), the first tap shows a busy indicator and disables the buttons, package generation runs off the main actor with Sendable captures, `errorShow/errorInfo` now back a real alert, and a rejected `stageSharedIPA` handoff surfaces its error instead of returning silently.

### SSA-MLC-6
- **Evidence:** both explanation and recovery showed "Some details are unavailable in the selected language" in an English UI.
- **Root cause:** the twelve install-specific strings had no exact catalog key in any language (the fail-closed `V3Localization.prose` fallback); SideStore has no catalog at this pin.
- **Fix (LiveContainer `7a831f4a`):** all twelve entries added with en/he/ru/zh-Hans/zh-Hant, plus `tests/test_install_diagnostic_localization.py`, which derives every branch from the production switches and requires a translated entry per language.

### SSA-MLC-7
- **Evidence:** `SS-INSTALL-C11` with `source_step=unknown`, `safe_cause=unknown`, `retryable=unknown`, `install_stage=pre_dispatch`.
- **Root cause:** `V3RefreshEarlyFailureBoundary.preserving` enriched only all-refresh populations, so a readiness or preflight failure in an install pipeline returned the raw error and lost its typed identity.
- **Fix (SideStore `81c70f31`):** the guard accepts a homogeneous install population as well; the checks and throws are unchanged. The install boundary token and safe cause remain unknown by design until a reviewed admission token exists.

### SSA-MLC-8
- **Severity / repository:** High; NRG-Wardog/LiveContainer.
- **Finding (reading the source, after the owner's report of 2026-12-27):** LiveContainer2 has no built-in SideStore, but it opens the same refresh store as the first LiveContainer and ran the whole scheduler on it. Opening it could report a running refresh of the first one as interrupted, judge its handoff, and plan or record runs of its own. SSA-MLC-4 had left this open. `9bfd2ca` and every version before it have this. It has not been reported from a device.
- **Repair:** LiveContainer `0388b69a`, `V3_SECONDARY_REFRESH_OWNERSHIP_V1`. Every entry point of the scheduler first asks which LiveContainer this is. In another LiveContainer the shared store stays untouched. Background work, a reminder and an alarm that an earlier version planned there are withdrawn. Both background tasks are still registered and end at once, because iOS keeps such requests across an update and ends an app that has no handler for one.
- **Not changed:** the scheduler of the first LiveContainer.
- **Tests:** `tests/refresh/test_refresh_scheduler.py` runs the production scheduler as LiveContainer2 against a store with a running refresh, and wants that store unchanged to the byte.
- **Rollback:** restore the LiveContainer pin to `26d3c912`.
- **Mission status:** BUILD_VERIFIED at `44886f0`; DEVICE_VERIFICATION_REQUIRED.

### SSA-MLC-10
- **Severity / repository:** Medium; NRG-Wardog/LiveContainer.
- **Finding:** LiveContainer2 is a copy of the app. An update of LiveContainer does not change it, and only the project page said so. A copy from before `44886f0` writes into the plan of automatic refresh each time it is opened (SSA-MLC-8).
- **Repair:** LiveContainer `cc58a5ec`, `V3_CONTAINER_BUILDS_V1`. A copy writes down which build it is from, each time it starts, in the store that all LiveContainers share. The first one compares that with its own build. "Multiple LiveContainers" says when a copy may be from an earlier version and has to be installed again. The refresh page names that copy and points there.
- A copy that never said anything is either new or from before M30, and both look the same until it is opened. The app asks for that first, and for a new installation only if the notice stays (D31).
- **Limits:** a copy that was installed again says so only after it was opened once; the notice asks for that too.
- **Tests:** `tests/host/test_another_livecontainer.py`, `tests/refresh/test_automatic_refresh.py`.
- **Rollback:** restore the LiveContainer pin to `2694f0ac`.
- **Mission status:** BUILD_VERIFIED at `0cfa26b`; DEVICE_VERIFICATION_REQUIRED.

### SSA-MLC-9
- **Severity / repository:** Medium; NRG-Wardog/LiveContainer.
- **Evidence (owner device, 2026-12-27):** LiveContainer2 was installed and opens. The owner asks why it shows none of the apps of the first LiveContainer, and how to check that it works. The picture shows an empty list and SideStore's buttons.
- **Device result (2026-12-27):** after the steps for sharing an app the owner reports "LC2 works!". That is the copy from before this repair. Whether two apps were open side by side was not said.
- **Finding:** the empty list is intended. LiveContainer2 opens only shared apps, and most likely none was shared. The app said "Convert to shared app to show in LiveContainer2" in small print and offered buttons that need the SideStore that LiveContainer2 does not have. Its Settings asked that service as well and showed an error, by the source; the owner did not report one.
- **Repair:** LiveContainer `98e825fa`, `V3_SECONDARY_CONTAINER_V1`.
  - The first page and the empty list of LiveContainer2 say what it is for and how an app gets into it, step by step with the names of the buttons, and offer to open the first LiveContainer. "Multiple LiveContainers" in the first one has the same steps.
  - The Sources tab, the account, the refresh pages and SideStore's list of installed apps are left out there. A link to SideStore says where it belongs.
  - The list follows the shared folder when LiveContainer2 comes back to the front, and before the first LiveContainer starts an app in it. It was read only once, at the start.
  - An app that the other LiveContainer opened first keeps the data folder it got there. A second, empty one would look like lost data.
- **Limits:** settings of a shared app that were changed in one LiveContainer are seen by the other after its next start. An app whose signing was interrupted appears in LiveContainer2 after its next start. JIT through SideStore cannot work there. LiveContainer2 is a copy: it gets all this only when it is installed again.
- **Tests:** `tests/host/test_another_livecontainer.py`, `tests/settings/test_v3_settings_layout.py`, `tests/test_container_placement.py` of the component.
- **Rollback:** restore the LiveContainer pin to `0388b69a` and the SideStore pin to `1d1d3750`.
- **Mission status:** BUILD_VERIFIED at `44886f0`; DEVICE_VERIFICATION_REQUIRED.

### SSA-AUTH-1
- **Severity / repositories:** High; NRG-Wardog/SideStore, NRG-Wardog/LiveContainer.
- **Files and functions:** `SignInOperation.swift` (`manualAttempt`, `continuationAttempt`), `AnisetteProvider.swift` (`V3RemoteIdentityContinuity.resetExplicitly`), `Keychain.swift` (`resetRemoteIdentity`), `AppDelegate.swift` (`anisetteRemoteReset`), `V3UnifiedShell.swift` ("Remote Mac Identity").
- **Original evidence:** owner device with a signed-in account and a certificate valid until 2027 could not refresh; Anisette screen showed 0 servers with On-Device Anisette on.
- **Cause:** normal sign-in selects the Remote Mac route and saves its identity; every later refresh restores it and never re-provisions; Sign Out keeps it; `resetExplicitly()` had no caller, so a rejected or stale identity had no in-app recovery. That this identity caused the owner's failure is **not** proven.
- **Reproduction:** source reading; not reproduced on a device.
- **Repair:** an owner-confirmed "Reset Remote Mac Identity" action. Nothing resets automatically. Certificates and the pairing file are kept.
- **Regression coverage:** command admission and localization producer contracts; native compile. **Gap:** no behaviour test drives the reset itself.
- **Verification:** native build `51357081299`, contracts `51357081312` (`scripts/run_required_tests.py`, 1,502 tests, 0 skips).
- **Candidate:** `a90e4fc` (SideStore `302c1967`, LiveContainer `26f6e991`).
- **Remaining risks:** after a reset, refresh stops until Sign Out and a new sign-in, which Apple may refuse. Do not reset while the current sign-in still works.
- **Device result:** the owner reset the identity on 2026-12-25 (`da1be1a`), signed in again on 2026-12-26 (`4ead90c`) and got new expiry dates from a refresh, reported on 2026-12-27. A reset today can end without a new sign-in, because Apple refuses most new identities.
- **Mission status:** DEVICE_VERIFIED, by the owner's statements of 2026-12-26 and 2026-12-27.

### SSA-AUTH-2
- **Severity / repositories:** High; NRG-Wardog/SideStore, NRG-Wardog/LiveContainer.
- **Files and functions:** `PipelineExecutor.swift` (refresh catch), `AppDelegate.swift` (`v3RefreshSessionDataFailureContext`, `v3AccountOperationFailure`, `CombinedFailure.SafeCause.anisetteDataUnavailable`), `SideStoreSupport/SideStore.swift`, `V3UnifiedShell.swift`.
- **Original evidence:** `SS-SIGN-C11-S14-F21`, `source_step=certificateValidation`, `safe_cause=unknownSigningCause`, on the owner device and in #89.
- **Cause:** an Anisette failure raised inside the certificate step lost its type and was mapped to the generic certificate cause.
- **Reproduction:** source reading; the Swift harness feeds the finite error types to the production classifier.
- **Repair:** cause `anisetteDataUnavailable` (`F80`), types `T47`-`T54`, `http_status` for provider HTTP errors, and recovery text that keeps certificates and pairing. The stage stays `signing` so the scheduler does not treat it as a sign-in stop.
- **Regression coverage:** `tests/fixtures/v3_account_diagnostics_harness.swift` (run by `tests/authentication/test_v3_account_diagnostics.py`), decoder boundary and localization contracts.
- **Verification:** `py -3.12 -B -m unittest discover -s tests/authentication -t . -p test_v3_account_diagnostics.py -v` (executes Swift on macOS); contracts `51357081312` ran it with 0 skips; native build `51357081299`.
- **Candidate:** `a90e4fc`.
- **Remaining risks:** this names the failure; it does not by itself make refresh succeed.
- **Device acceptance:** a failing refresh shows the Anisette message with a `T` code, or refresh succeeds and the expiry advances.
- **Device result:** both happened. The failing refresh of 2026-12-25 (`f56d9c0`) showed the Anisette message with `T52`, see SSA-AUTH-8, and a refresh with new expiry dates was reported on 2026-12-27.
- **Mission status:** DEVICE_VERIFIED, by the owner's diagnostics and statements.

### SSA-AUTH-3 / SSA-AUTH-4
- **Evidence:** owner device `SS-SIGN-C11-S14-F21`; #90 (iOS 27.0) and #91 (iOS 27.2.1) `SS-AUTH-C11-S02-T13-A06`.
- **Known:** both sign-ins failed at Anisette fetch. No dispatched mutation on the owner device.
- **Not known:** why. A rejected Remote Mac provisioning or the `macOS;` identity are hypotheses.
- **Needed:** a sanitized diagnostic from the candidate build.
- **SSA-AUTH-3, device result (2026-12-27):** the refresh works again since the rejected identity was replaced, with new expiry dates. That fits SSA-AUTH-8. The server's answer to the old identity was never captured from the device, so the cause stays inferred.
- **SSA-AUTH-4, cause of #90 (2026-12-29, public 6.0.2):** the reporter's diagnostics say `SS-AUTH-C11-S02-T55-A06`, `typed_error=anisetteRemoteReprovisionRequired`, `server_code=-45061`, stopped at step 1, with data saved on this device. The server no longer takes the saved Remote Mac identity, as in SSA-AUTH-8. 6.0.1 showed the same step as `T13`, without the reason. For #91, also `T13`, the same cause is likely and not proven.
- **SSA-AUTH-4, way out today:** Settings, Services, Anisette Servers, "Reset Remote Mac Identity", then sign in again. By the source this needs no signed-in account. It was written in #90 and #91 on 2026-12-29. The reporter of #90 answered the same day that it works and the sign-in succeeded (iPhone 15, iOS 27.0, public 6.0.2). From #91 there is no answer yet.
- **SSA-AUTH-4, what is missing in the app:** the Sign In page says only "Check Anisette Servers in Settings, then start a new sign-in.", and every new sign-in fails in the same way. After a failed refresh the app does name the button.
- **Mission status:** SSA-AUTH-3 DEVICE_VERIFIED for the refresh, by the owner's statement. SSA-AUTH-4 ROOT_CAUSE_CONFIRMED for #90, and the way out by hand works there, by the reporter's statement. Nothing is repaired in the app.

### TODO for SSA-AUTH-4
Not started. On 2026-12-29 the owner wanted this written down and not built (D38). Ask the owner before starting, because it changes D22.

1. **Go on by itself.** `v3IdentityVerdict` in SideStore `SignInOperation.swift` returns `.nothing` when the server refuses a *saved* identity with `-45061` (`ILoaderRemoteError.reprovisionRequired`), so the sign-in ends. It should return `.unknownToServer` there, as it does for a spare one. `replacingRefusedIdentities` then goes on with new identities within its present limits, as after `-29004`. The comment above the function has to change with it.
2. **Keep what protects people.** Only in a sign-in that the person started, and only before the password proof was sent. Never in a refresh or in the background. The saved identity is replaced only when the new sign-in is complete; `V3RemoteAnisetteAttempt.replaced(by:)` works that way already.
3. **Name the way out if it still fails.** The Sign In page has to say "Reset Remote Mac Identity". `V3AuthTerminalFailureActionPolicy.guidance` sees only the kind `anisette`, not the reason. It exists twice, in SideStore `AppDelegate.swift` and in LiveContainer `V3UnifiedShell.swift`. The text is needed in all five languages.
4. **Prove it.** A test for each point above, new pins, and a try on a device whose saved identity the server refuses.

The names are those of SideStore `0493ed8a` and LiveContainer `3a56f3be`, the sources of 6.0.2. iLoader makes new data by itself in this case since 2.4.0, see [SSA_UPSTREAM_REVIEW.md](SSA_UPSTREAM_REVIEW.md).

### SSA-AUTH-5
- **Files:** `V3UnifiedShell.swift` (`usesRemoteMacAnisetteForSubmit`), `SignInOperation.swift` (`v3ResolveAnisetteRouteAfterCredentials`).
- **Finding:** normal sign-in submits `anisetteProvider = remoteMac` whenever the service offers it, and the following refreshes use that identity. The sign-in sheet and README disclose it. The On-Device setting does not change it.
- **Consequence:** the acceptance item "On-Device Anisette with zero remote servers" cannot pass through normal sign-in on this candidate.
- **Not changed:** the documented contract keeps native On-Device manual because its cancellation cannot be bounded. Changing the default is an owner decision.
- **2026-12-27:** the owner took a refresh with the switch on as one with On-Device Anisette. By the source it used the Remote Mac identity of the sign-in. Both On-Device switches say so now (LiveContainer `98e825fa`). A normal sign-in that followed the switch would fail today, see SSA-AUTH-11.
- **Mission status:** OPEN.

### SSA-AUTH-6
- **Severity / repositories:** High; NRG-Wardog/SideSign, AnisetteKit.
- **Files:** `ILoaderRemoteAnisette.swift` (`decodeProfile` passes the server value through), `ILoaderAuthenticationPolicy.swift` (`lookupClientInfo`), AnisetteKit `Constants.swift` (`defaultClientInfo`).
- **Evidence (2026-12-23, account-free requests from a Windows PC, three tries each, both the On-Device and Remote Mac identities):** `POST https://gsa.apple.com/grandslam/GsService2` returns HTTP 503 with `macOS;` and is not blocked with `Mac OS X;` (401 for the upstream #1745 command). The lookup, machine-provisioning and developer-service addresses answered both labels alike.
- **Consequence:** a new sign-in is expected to fail on this candidate and on v6.0.1. Refresh reuses the saved session and does not call this address, so this does not explain the owner's refresh failure.
- **Not tested:** a real sign-in with either label, from a device.
- **Reproduction:** upstream SideStore #1745.
- **Repair:** SideSign `b410728` (`OwnedODAAuthenticationContext.swift`, `V3_GRANDSLAM_CLIENT_SPELLING_V1`) through SideStore `41c2d0df` (D21). Requests to the sign-in address are sent with `Mac OS X;`. Only if the opening handshake (`o=init`) gets the HTML 503 is it sent once more with `macOS;`, and the spelling that got through is kept until the app restarts. Other addresses, identifiers, one-time passwords and saved state are unchanged.
- **Tests:** `tests/authentication/test_grandslam_client_spelling.py` compiles the pinned transport with a scripted front door (7 cases); run with Swift 6.0.3 on Linux on 2026-12-23. SideSign `.ci/owned-oda/run.sh` passed with the changed file. At `f56d9c0` macOS CI ran 1,504 required tests with 0 skips (run `51398143337`) and the native build passed (run `51398143370`).
- **Device evidence (2026-12-25, candidate `da1be1a`):** the opening request got HTTP 200, so this block no longer applies. The sign-in then failed for another reason, SSA-AUTH-10.
- **Device result (2026-12-26 and 2026-12-27, candidate `4ead90c`):** complete sign-ins with Remote Mac, see SSA-AUTH-10.
- **Still unproven:** whether a saved Remote Mac identity provisioned under `macOS;` keeps working with `Mac OS X;`. Nothing resets it. For saved On-Device data see SSA-AUTH-11.
- **Rollback:** restore the pins to SideSign `3036cfb7` and SideStore `302c1967`.
- **Mission status:** ROOT_CAUSE_CONFIRMED for the edge rejection; repair DEVICE_VERIFIED with Remote Mac, by the owner's statements.

### SSA-AUTH-7 / SSA-UPSTREAM-1
- See [SSA_UPSTREAM_REVIEW.md](SSA_UPSTREAM_REVIEW.md). **Mission status:** OPEN.

### SSA-SIGN-1..6 / SSA-CI-7
- **SIGN-1:** `LiveProcess/Info.plist` and `LiveContainer/Info.plist` transport rules.
- **SIGN-2:** `SideStore/Core/Certificates/OCSPValidator.swift`, intermediate cache.
- **SIGN-3 to SIGN-5:** found by source reading during this pass; none is established as a cause of a reported failure.
- **SIGN-6:** Apple limit; report it, do not work around it.
- **CI-7:** component-repository harnesses, broken before this candidate.
- **Mission status:** OPEN (SIGN-6: EXTERNAL_BLOCKER).

### SSA-WIN-1
- Host limitation only: POSIX APIs, symlink privilege, Unix modes, CRLF and
  path separators. Not a product defect and not a supported CI platform.

### SSA-AUTH-8
- **Severity / repositories:** Critical; NRG-Wardog/SideSign, SideStore, LiveContainer.
- **Evidence (owner device, 2026-12-25, candidate `f56d9c0`):** manual refresh failed with `SS-SIGN-C11-S14-F80-T52`, `typed_error=anisetteRemoteInvalidResponse`, `source_step=certificateValidation`, no mutation dispatched.
- **Cause:** refresh restores the saved Remote Mac identity and never provisions. The server now rejects identities made before its profile change with `-45061`, and the client read any non-header reply as an invalid response. The rejection was reproduced with a synthetic identity from a Windows PC; the reply to the owner's device was not captured, so that link is inferred.
- **Not a regression of ours:** the Remote Mac route mapped this reply the same way before `f56d9c0`; the change is on the server. The date it changed is unknown.
- **"Anisette Servers 0":** that screen counts a separate v3 server list which Remote Mac sign-in and refresh never read.
- **Repair:** SideSign `9bc37322` raises `reprovisionRequired` only for `GetHeadersError` with `-45061`; SideStore reports `anisetteRemoteReprovisionRequired` (`T55`, `server_code=-45061`) with the reset as the recovery; LiveContainer offers "Open Anisette Servers". Nothing is reset or provisioned automatically.
- **Tests:** `tests/refresh/test_anisette_reprovision_and_removal.py`, the account-diagnostics and operation-retry harnesses; all ran on macOS at `da1be1a` (run `51806119544`, 1,508 required tests, 0 skips). Native build `51806119543` passed.
- **Device evidence (2026-12-25, candidate `da1be1a`):** the owner reset the identity and signed out, and a new identity was provisioned. The sign-in that recovery needs was then refused, SSA-AUTH-10, so the recovery is not complete.
- **Device evidence (2026-12-26):** the owner reports that this sign-in now works, see SSA-AUTH-10. An install works again as well, see SSA-VPN-1.
- **Device evidence (2026-12-27, candidate `4ead90c`):** the owner reports that a refresh works. Asked for them, the owner answers that the apps showed new expiry dates. That completes the recovery: reset, new sign-in, refresh.
- **Remaining risks:** Apple may refuse the new identity or the sign-in.
- **Mission status:** DEVICE_VERIFIED, by the owner's statements. The build of the refresh is most likely `4ead90c`; no diagnostics of it exist.

### SSA-LIB-1
- **Severity / repositories:** High; NRG-Wardog/SideStore.
- **Evidence (owner device, 2026-12-25):** after the failed refresh, "Delete from Library" on the expired Spotify entry returned an operation error; the app kept running. The error text was not recorded.
- **Cause (source reading):** removal ran the signing pipeline, which needs a token-backed session, an admitted remote route, device readiness through the VPN and team preflight. None is needed to forget a library entry. Which of them failed on the device is **unknown**.
- **Repair:** SideStore `e9198199` removes the entry locally (`PipelineRunnerLibraryRemoval.swift`): backups, database row, durable save, widget list, under the profile transaction lane. Every other operation keeps its admission steps unchanged. Removing an entry that is already gone succeeds. A failed save rolls back and reports the store's own domain and code.
- **Scope:** the app's buttons are "Remove from Library" and "Delete from Device". The owner's "Delete from Library" was read as the first. "Delete from Device" uninstalls the app, still needs the device connection and is unchanged.
- **Tests:** `tests/fixtures/v3_library_removal_harness.swift` (doubles, not a real Core Data store). Native build `51806119543` passed at `da1be1a`.
- **Mission status:** BUILD_VERIFIED; DEVICE_VERIFICATION_REQUIRED.

### SSA-HEALTH-1
- **Severity / repositories:** Medium; NRG-Wardog/SideStore, LiveContainer.
- **Finding:** Health did not say which Anisette source sign-in and refresh would use, so "Anisette Servers 0" read as the cause.
- **Repair:** a "Sign-in Anisette" row (saved Remote Mac identity, on this iPhone, not set up, sign-in required) and a note that the server count is not used by Remote Mac. It reports saved state only and makes no request, so it does not claim the server accepts the identity.
- **Mission status:** BUILD_VERIFIED at `da1be1a`; DEVICE_VERIFICATION_REQUIRED.

### SSA-VPN-1
- **Severity / repositories:** High; NRG-Wardog/LiveContainer, SideStore.
- **Evidence (owner device, 2026-12-25, candidate `da1be1a`):** an install with LocalDevVPN off failed with `SS-CMD-C11-S36`, `source_step=refreshReadiness`, `refresh_failure_kind=noVPN`, nothing dispatched. A refresh in the same state opens LocalDevVPN.
- **Cause:** only refresh had the VPN step. The install screen never called it, and the service removed the finite readiness reason from every operation except refresh.
- **Repair:** SideStore `fab2ad81` keeps that reason for install and update, and names the VPN in the message only when that exact reason was recorded. LiveContainer `3d9cb30f` opens LocalDevVPN once and starts one new attempt on return, only when the evidence says nothing was admitted, dispatched or acknowledged, the backend has settled, and no refresh is running. Returning from LocalDevVPN is not treated as proof: the new attempt checks readiness again. It stores no refresh marker, so a relaunch cannot start a refresh.
- **Not covered:** Activate, Deactivate, Delete from Device, Backup, Restore and JIT still need the VPN turned on by hand.
- **Tests:** `tests/installation/test_install_vpn_recovery.py`.
- **Device result (2026-12-26, candidate `4ead90c`):** the owner reports that an install with Wi-Fi on and LocalDevVPN off opened LocalDevVPN and worked after the return. The build is named by the diagnostics of an attempt without Wi-Fi from the same message; the successful install left no diagnostic text. The error was on the screen for a moment first; SSA-FB-1 removes that.
- **Mission status:** DEVICE_VERIFIED at `4ead90c` by the owner's statement.

### SSA-VPN-2
- **Severity / owner:** High; Apple and the developer of LocalDevVPN.
- **Finding:** LocalDevVPN left the App Store around 9 December 2026. Sources: jkcoxson/LocalDevVPN and SideStore/SideStore #1826. People who downloaded it before can still get it from their purchases. New users can only sign it themselves, which needs a paid developer account.
- **What the app and the guides do:** they say so, and link to WireGuard as the alternative SideStore supports. Its switch "WireGuard EMP" and the address rules were read in the pinned sources. It is **not tested on a device** with this app, and SideStore #1839 describes a loss of the connection after a long pause.
- **Remaining risk:** a new user may have no working way until someone confirms the WireGuard one.
- **Mission status:** PLATFORM_LIMITATION; DEVICE_VERIFICATION_REQUIRED for WireGuard.

### SSA-AUTO-1
- **Severity / repository:** High; NRG-Wardog/LiveContainer.
- **Finding (the app's own scheduler, run with doubles for iOS, 2026-12-27):** iOS starts the closed app for a refresh and hands over its task right after the launch. The launch itself began a refresh as well (`launch_or_resume`). The task then found a refresh running and answered "finished: true" while it was still going on. iOS may suspend the app from that moment. The run also had the wrong origin, so the check for a VPN that turns on by itself was not used. Every version up to `44886f0` has this by the source. It was never seen on a device.
- **Repair:** LiveContainer `2694f0ac`.
  - A launch only settles what happened before. A refresh starts with iOS's task, by hand, or on an open screen (SSA-AUTO-2).
  - iOS gets its answer last, after the result is written down and the next task is requested. A task that finds another refresh running waits for it and answers with its result, also when that refresh has sent something already.
  - When iOS takes its time back, the end is claimed first and written down before the answer. A result that is already there counts. Without one, a refresh that has sent nothing is tried again, and one that has sent something waits for a check by the person, as before.
  - A second request stands by during a refresh, in case iOS ends the whole app.
- **Tests:** `tests/refresh/test_refresh_scheduler.py` runs the production scheduler through these cases.
- **Rollback:** restore the LiveContainer pin to `98e825fa`.
- **Mission status:** BUILD_VERIFIED at `ff9ec9c`; DEVICE_VERIFICATION_REQUIRED.

### SSA-AUTO-2
- **Severity / repository:** High; NRG-Wardog/LiveContainer. May be a cause of reports like #86; this is not proven.
- **Finding (reading the source):** opening an app without a window of its own ends LiveContainer with SIGKILL. A refresh that was due started at the moment LiveContainer opened, so a person who came to open an app cut it off. The next start marked it as unknown, and automatic refresh stayed paused until a check and a confirmed refresh by hand. The same happened to a run that ended while LocalDevVPN was open (SSA-SIGN-4).
- **Repair:** LiveContainer `2694f0ac`.
  - A refresh that is due starts after LiveContainer's own screen has been open for ten seconds, not while SideStore is busy or an app is being opened, and only in the time that iOS may use for it or when it is already missing.
  - An app that is opened: a refresh that started by itself and has sent nothing steps aside and stays due. For every other running refresh the app asks "Wait" or "Open Anyway".
  - A run that ended while its check of Wi-Fi and VPN was still pending has sent nothing. It leaves no mark, and the return from LocalDevVPN goes on. Every other interrupted run is marked as before.
  - Without iOS's task, a refresh asks for iOS's extra time after the app is left, and keeps the screen on.
- **Limits:** the extra time is about half a minute, given by iOS. On iOS 17.0 to 17.3 an app that needs JIT also replaces LiveContainer when a window was chosen; there the app does not ask.
- **Tests:** `tests/refresh/test_refresh_scheduler.py`, `tests/refresh/test_automatic_refresh.py`.
- **Rollback:** as SSA-AUTO-1.
- **Mission status:** BUILD_VERIFIED at `ff9ec9c`; DEVICE_VERIFICATION_REQUIRED.

### SSA-AUTO-3
- **Severity / repository:** Medium; NRG-Wardog/LiveContainer.
- **Finding (reading the source):** with "Every six hours" the deadline was the first moment at which a refresh was allowed, so the warning came in every cycle. A daily or weekly target opened one hour before its time, so a morning target left out the night. After three failed tries nothing was requested until somebody opened LiveContainer. The next task was requested only after iOS had its answer.
- **Repair:** LiveContainer `2694f0ac`. A daily target opens 12 hours before its time, a weekly one 24 hours. A refresh before the target counts for it. A refresh is missing after a whole day, and the message and the optional alarm come between 9:00 and 21:00, once a day. When the tries are used up, the next target is planned at once. Tries on an open screen do not count for the night. What happens by itself makes no sound.
- **Tests:** `tests/refresh/test_refresh_scheduler.py`, with fixed dates and time zones for the warnings.
- **Mission status:** BUILD_VERIFIED at `ff9ec9c`; DEVICE_VERIFICATION_REQUIRED.

### SSA-AUTO-4
- **Severity / repository:** High; NRG-Wardog/LiveContainer. Found by an independent review of this version; older than it (`888e9b6`).
- **Finding (reading the source):** after every confirmed refresh the app checked the signatures of all apps inside LiveContainer. One that did not pass turned the whole refresh into a failure, although a refresh does not sign them. Apps without LiveContainer's signature never pass: without its certificate, 32-bit apps, and those set to "Don't Sign". Nothing was written down that holds the next refresh back, so it could start again at once.
- **Repair:** LiveContainer `2694f0ac`. A result that this device confirmed stays confirmed. A signature that does not pass is a message and a history entry of its own: LiveContainer signs the app again when it is opened. Apps that LiveContainer does not sign are left out.
- **Not weakened:** the evidence for the refresh itself (profiles and certificate read back from the device) is unchanged.
- **Tests:** `tests/refresh/test_refresh_scheduler.py`.
- **Mission status:** BUILD_VERIFIED at `ff9ec9c`; DEVICE_VERIFICATION_REQUIRED.

### SSA-AUTO-5
- **Severity / repository:** Medium; NRG-Wardog/LiveContainer, project pages.
- **Finding:** "Protection: Standard", "Daemon Health", "Deadline watchdog" or "Background processing" do not tell a person whether automatic refresh works or what to do. The diagnostics could be copied only when there was an error, so not when iOS never starts a refresh. While a refresh was running, the page said that the previous result is uncertain.
- **Repair:** LiveContainer `2694f0ac`, `V3_AUTOMATIC_REFRESH_V1`. The page and Home show one state in plain words with what to do about it: running, paused, off, not allowed by iOS, Low Power Mode, missing, or on. Below are the last confirmed refresh, the last one that iOS started, and from when the next one is possible. The page lists what automatic refresh needs at night. The history and the messages use the same words, in the five languages. The copied text has the plan, what iOS allows and the last six runs with their duration, and no names of accounts, devices or apps. The five project pages have the same list under Troubleshooting.
- **From the pictures (run `52162122705`):** an entry of the history stood in two narrow columns, and long ones were cut off in Russian; a Hebrew sentence that begins with "iOS" ran from left to right. Both are repaired, with four older places of the same kind (a switch, two labels and a heading). A new test finds such Hebrew lines in the whole app.
- **Tests:** `tests/refresh/test_automatic_refresh.py`, `tests/presentation/test_on_screen_text.py`, the setup localization contract of the component.
- **Mission status:** BUILD_VERIFIED at `ff9ec9c`; DEVICE_VERIFICATION_REQUIRED.

### SSA-AUTO-DEVICE
- **Never seen on a device:** a refresh that iOS starts by itself.
- **Only a device can show:**
  - whether LocalDevVPN stays connected all night (SSA-85);
  - what iOS does when an app inside LiveContainer is open in its place at that moment. By the source, no refresh can start then, and the page says so.
  - how long iOS lets LiveContainer run at night, and whether that is enough for all apps. The copied diagnostics show how long each run took.
- **Seen in the simulator (2026-12-28, iOS 26.2, EV-AUTO-NIGHT):** iOS lets LiveContainer start the kind of process that SideStore runs in from the background. The half minute after which SideStore stops a refresh does not count while iOS gives LiveContainer time. Once that time is over, it counts and ends the refresh (D30, D33). The program that measured this was not SideStore itself, and a simulator is not an iPhone.
- **Acceptance:** one night with the phone charging; the history says "Started by iOS" and "Refreshed and confirmed", and the expiry dates are new.
- **So far (2026-12-28, candidate `fcc42d1`):** the owner reports that a refresh by hand works and that automatic refresh is turned on. The night is open.

### SSA-AUTH-9
- **Severity / repositories:** High; NRG-Wardog/SideStore.
- **Evidence (owner device, 2026-12-25, candidate `da1be1a`):** with LocalDevVPN on, an install failed with `SS-SIGN-C11-S14-F21`, `source_step=certificateValidation`, `safe_cause=unknownSigningCause`, nothing dispatched.
- **Cause of the missing name:** the SSA-AUTH-2 and SSA-AUTH-8 naming was attached only to refresh, although an install acquires the same Apple session at the same step.
- **Cause of the failure:** inferred, not proven. The other errors this step can throw carry their own type, operation kind or allowlisted domain, and the diagnostic has none of them. That leaves an Anisette error, most likely the SSA-AUTH-8 rejection. The installed certificate was present and was not reported as expired or revoked.
- **Repair:** SideStore `fab2ad81` names an Anisette failure for every pipeline. It changes the report, not the outcome: if the server rejects the identity, the SSA-AUTH-8 reset is still needed.
- **Tests:** `tests/fixtures/v3_portal_failure_harness.swift` (install case ending `T55`).
- **Device result (2026-12-26, candidate `4ead90c`):** an install works since the sign-in of SSA-AUTH-10, so the failure itself is gone. The better name for it has not been seen on a device.
- **Mission status:** BUILD_VERIFIED at `f58b038`; DEVICE_VERIFICATION_REQUIRED for the message.

### SSA-AUTH-10
- **Severity / repositories:** Critical; NRG-Wardog/SideSign, SideStore, LiveContainer. Issue #92.
- **Evidence (owner device, 2026-12-25, candidate `da1be1a`):** sign-in failed with `SS-AUTH-C11-S03-T01-A00`, `server_code=-20970`, on the first request and with HTTP 200. The owner reports the same code with Remote Mac and with On-Device Anisette.
- **Elsewhere:** FrizzleM/SideInstaller #260, altstoreio/AltStore #1922 and barismd/BariStore #118 report the same code from the same day, for correct accounts.
- **Cause:** reported by SideInstaller, not confirmed here. Apple answers `-20970` when the opening request names no app, without looking at the account. Our request named none on either route.
- **Our own check was inconclusive:** account-free requests with an empty address through a shared public identity got `-20970` with and without a name, for our client description and for SideInstaller's. SideInstaller measured newly made identities. None was made for this check.
- **Reviewed upstream change:** SideInstaller `02dea161` has two parts. Its maintainer reports that a real account signed in with the same change in siboot.
  - Naming the app in `init` and `complete`: taken. SideSign `d78bc15e` sends `SideStore` and `com.SideStore.SideStore` as constants, because the installed identifier contains the owner's team.
  - Making up to 20 new identities on each of two servers until Apple accepts one: first left out, because the mission rules forbid invented device identities, working around Apple's environment check and automatic Anisette resets.
- **Owner decision (2026-12-25):** after this conflict was explained, the owner chose that the app tries new identities by itself, so that the person signing in does not need to understand them. This is an exception for `-29004` during sign-in only. Every other rule stays.
- **Automatic retry, first version:** SideSign `8d36b786`, SideStore `00260932`, LiveContainer `55825d01`. All tests for it ran on macOS at `f58b038` (run `51856516287`, 1,518 required tests, 0 skips). Native build `51856516284` passed.
  - It continues only after Apple's own `-29004` reply to the opening request, in a sign-in the person started, with Remote Mac, and before any password proof is sent.
  - At most 20 identities or three minutes, one after the other, on the same server. There is no second server, unlike SideInstaller.
  - It stops at the first accepted identity, at any other answer, and on Cancel.
  - A saved identity is replaced only after a new one has completed the sign-in. If all are refused, the saved identity, session and certificates are unchanged.
  - Refresh, install and silent sign-in never make an identity.
  - The sign-in screen says that the app is still trying, and keeps the screen on while it does.
- **Device result (2026-12-26, candidate `f58b038`):** naming the app works, Apple no longer answers `-20970`. The sign-in still failed: `SS-AUTH-C11-S03-T01-A18`, `server_code=-29004`. The retry ran as designed, and Apple refused all 20 new identities in about two minutes.
- **Why iLoader still signs in:** its own log on the owner's computer shows that it loads an identity it already had, made on the same server the app uses, and signs in with it without a code. It makes no new one. That identity was not read. New identities from iLoader are refused like ours (nab138/iloader #1591 and #1611).
- **What is known about Apple's side:** no official statement was found. Cartouche (PR #603 and #606) and SideInstaller (#260) measured that Apple refuses more than nine in ten new identities (385 of 419 on 2026-12-25, 186 of 192 on 2026-12-26), never changes its answer for one identity, and keeps taking the ones it accepted before. Its sign-in server also answers HTTP 503 now and then: 66 sign-ins on 31 devices ended that way from 19 to 21 December.
- **Second version:** SideSign `9a7aee9f`, SideStore `1d1d3750`, LiveContainer `b80a629b`. All tests for it ran on macOS at `4ead90c` (run `51898567661`, 1,531 required tests, 0 skips). Native build `51898567642` passed.
  - Up to 200 identities instead of 20, within five minutes instead of three, still on one server. The search stops at the first one Apple accepts, after about 32 on average at the rate of 2026-12-26. Up to four are made ahead, half a second apart, because making one takes seconds and begins with a request to Apple. Apple is asked about one at a time. The higher numbers are an implementation choice within the owner's decision and are reported to the owner.
  - When Apple's sign-in server says that it is busy (HTTP 5xx or 429), the opening request and the token request are sent again after 0.5, 1, 2 and 4 seconds. Before, one such reply ended the whole sign-in. If Apple stays busy, the app says that the service is unavailable (`A05`) or asks to wait (`A04`) instead of naming an unknown reason. The password proof is still sent only once.
  - When no answer arrives, because the connection drops or the server fails, the app asks again about the same identity, up to three times in all. Before, one dropped connection ended the whole sign-in. A sign-in log another tool's user posted on 2026-12-26 showed such drops; it has been taken down since. A timeout still ends the sign-in, and nothing is repeated after a password proof.
  - An identity is kept as soon as Apple lets it past the opening request, together with the Mac it was made as. A wrong password or an abandoned code no longer costs it. The saved identity still changes only after a completed sign-in.
  - The app can start from the identity iLoader uses. `scripts/copy_iloader_sign_in.py` runs on the owner's computer, reads that one Windows credential and copies it over USB into SideStore's Documents folder. It sends nothing over the internet and reads no account, password or certificate. It stops before reading if iLoader uses another server than the app; iLoader 2.4.6 does so by default. The app takes the file only when a Remote Mac sign-in is submitted, and removes it once the content is stored.
  - An identity that is asked about first never blocks the others. If it gets no usable answer before the password proof, the sign-in goes on with the saved or a new one. If the proof itself is refused without an explanation, that sign-in ends and the next one starts with another identity. Apple's or the server's clear refusal removes it. Found in two reviews: without this, one bad identity would have ended every sign-in until a manual reset.
  - Every identity keeps the description of the Mac it was made as, also after it is saved. Apple refuses an identity that is shown as another Mac (`-22410`). Found in review.
  - Apple's request to repeat a step with fresh data (`hsc` 434) can carry the code 0. It no longer counts as an acceptance. Found in review.
  - The sign-in screen shows five steps, where the sign-in stopped and how many tries Apple turned away. Copy Diagnostics starts with the same report in plain words; the technical text follows unchanged.
  - Found on the way: the simulator fixture of the sign-in screen (`scripts/run_p0_signin_rendering.py`) names `V3DiagnosticProviderPlan` since `7d4a6c0` without taking it from production, so it could not compile. It takes this type from production since M28. No pull-request workflow builds the fixture, so whether it compiles now is not known.
  - Found in review: after a cancel, the app could create a WebSocket or a request in a session that had already ended, which raises an exception on iOS. Both check first now.
- **Messages:** `-20970` (`A17`) and `-29004` (`A18`) have their own message and advice. Both were shown as an unknown reason. The `-29004` advice no longer promises that waiting a few minutes helps, and names the iLoader route.
- **Tests:** `tests/authentication/test_grandslam_client_spelling.py` (the name is sent in the two password steps and nowhere else), `tests/authentication/test_remote_identity_retry.py` (limits, Cancel, saved and kept identity, the file from the computer, the report, no retry after a proof), `tests/test_copy_iloader_sign_in.py` (the program against a simulated iPhone), `test_v3_auth_errors.py`, `tests/test_v3_diagnostic_codes.py`, the setup localization contract.
- **Device result (2026-12-26, second version):** the owner reports that the sign-in worked. The instructions were to install `4ead90c`, leave Remote Mac selected and sign in without the copied identity. Diagnostics of an install the owner tried half an hour later name this build. The number of tries is not known, because a successful sign-in leaves no report. On-Device Anisette has not been tried since `da1be1a`.
- **Remaining risks:** one reported sign-in does not show how often it works. Cartouche saw 6 of 192 new identities accepted on 2026-12-26. At that rate 20 tries fail in about half of all sign-ins, 60 in one of seven and 200 in one of five hundred. If Apple refuses every new identity, only one it accepted before helps. One public report says that Apple stopped making new identities for one phone for about 40 minutes after many in a row.
- **Not tested:** the USB copy with a real iPhone, and iLoader's real entry. Neither the entry nor the phone was touched, because that needs the owner's explicit yes.
- **Rollback:** to return to the first version, restore the pins to SideSign `8d36b786`, SideStore `00260932` and LiveContainer `55825d01`. To drop only the retry, restore SideSign `d78bc15e`, SideStore `ef568628` and LiveContainer `d27410ae`. To drop both parts, restore SideSign `9bc37322`, SideStore `fab2ad81` and LiveContainer `3d9cb30f`.
- **Device result (2026-12-27, candidate `4ead90c`):** the owner reports again that Remote Mac signs in. On-Device Anisette is refused with another number, see SSA-AUTH-11.
- **Mission status:** DEVICE_VERIFIED at `4ead90c` for Remote Mac, by the owner's statements. On-Device Anisette is SSA-AUTH-11.

### SSA-AUTH-11
- **Severity / repositories:** High; NRG-Wardog/SideStore, LiveContainer. Issue #92.
- **Evidence (owner device, 2026-12-27, candidate `4ead90c`):** "Try providers in order" with On-Device first ended with `SS-AUTH-C11-S03-T01-A00`, `server_code=-22410`, `typed_error=sideSignServerReportedError`, on the first request (`o=init`), with HTTP 200 and before the password proof. The saved On-Device data was used; none was made. The screen named an "unknown typed reason", and Remote Mac was not tried next.
- **What the number means:** public reports tie it to sign-in data that is shown as another Mac than the one it was made as, see [SSA_UPSTREAM_REVIEW.md](SSA_UPSTREAM_REVIEW.md). It says nothing about the password.
- **Likely cause here, inferred:** the library makes On-Device data as `macOS;`. Apple's sign-in address blocks that spelling, so the app says `Mac OS X;` there since SSA-AUTH-6. The saved data does not say as which Mac it was made. The letter case of the device number, a second known trigger, is the same when the data is made and when it is shown.
- **Why it cannot be repaired here:** Apple refuses new On-Device data at the moment (public reports: HTTP 401 at the last step, then `-45063`). A reset would lose the old data without a replacement, so the app does not suggest one.
- **Repair:** SideStore `b2a4eadb`, LiveContainer `98e825fa`.
  - `-22410` and `-80045` are the kind `anisetteIdentityNotAccepted` (`A19`): "Apple did not accept the sign-in data the app used. Your password is not the problem." After On-Device the advice is a normal sign-in with Remote Mac, with a button for it. After Remote Mac it is one more sign-in, and then the existing reset.
  - "Try providers in order" goes on when Apple refuses an On-Device identity or a configured server before the password proof (`-22410`, `-29004`). The transport's own record of that attempt decides, not the number alone. A refusal of Remote Mac still ends the order, because its answer is the one a person needs. Answers about the account still end it as well.
  - The result list says "Refused by Apple".
  - Found on the way: four codes of this list (`A13` to `A16`) were used by the app and missing in `ci/diagnostics/error-codes-v1.json`. A test now compares both lists.
- **Not done:** a saved On-Device identity could keep the description of its Mac, as Remote Mac identities do. It has no effect while Apple makes no new ones.
- **Tests:** `tests/authentication/test_v3_auth_errors.py`, `tests/authentication/test_remote_identity_retry.py`, `tests/test_v3_diagnostic_codes.py`, `.ci/initial-provider-rejection` of SideStore, the setup localization contract.
- **Rollback:** restore the pins to SideStore `1d1d3750` and LiveContainer `0388b69a`.
- **Mission status:** BUILD_VERIFIED at `44886f0`; DEVICE_VERIFICATION_REQUIRED. A sign-in with On-Device stays refused by Apple.

### SSA-FB-1
- **Severity / repositories:** High; NRG-Wardog/LiveContainer.
- **Evidence (owner device, 2026-12-26, candidate `4ead90c`):** an install without Wi-Fi ended with `SS-CMD-C11-S36`, `source_step=refreshReadiness`, `refresh_failure_kind=noConnection`, nothing dispatched. The screen said that SideStore did not start the installation and offered "Open Connection Settings" and "Retry (retryability unknown)". Nothing on it named the missing Wi-Fi.
- **Owner request:** say when the VPN app is missing and link to it; when a VPN is on but does not work, say that its settings are the likely reason and link to the instructions on GitHub; more feedback through the whole process.
- **Repair:** LiveContainer `58c7288c`, corrected by `6acbe6ab`.
  - `V3ConnectionProblem` reads the finished failure and names one of seven problems: no Wi-Fi, VPN app missing, VPN off, VPN on but not working, pairing file missing, pairing file not accepted, SideStore not ready. Each has a title, a sentence, numbered steps and its links. Any other failure keeps its own message.
  - The app can now ask iOS whether LocalDevVPN is installed (`localdevvpn` in `LSApplicationQueriesSchemes`). It cannot see its settings, so the text says "most likely".
  - `V3OperationSteps` shows how far an install, an update, a refresh of one app or Refresh All got, from the phases the service reports. A step never counts as done because it started, and Refresh All shows all steps done only when every new expiry date is verified.
  - While LocalDevVPN opens, the steps stay on the screen instead of the error.
  - "Try Again" appears when the steps to fix the problem are on the screen. A retry that the app's own rule blocks stays blocked. The first version did not keep that rule; the component's own tests found it before the push.
  - The Setup Assistant and the Connection page offer the same help and links.
- **Corrected after an independent review:**
  - A VPN counts as connected only when the app finds a VPN interface with an IPv4 address. iOS keeps tunnels of its own, so a VPN that was off had read as one with wrong settings.
  - Refresh All and the Setup Assistant recognise another connected VPN, for example WireGuard, and do not ask for a VPN app then.
  - Every list of steps ends with a button that is on the screen: "Try Again", or start again where a retry is not possible.
  - An app from a link is downloaded before the connection is checked, so its steps have their own order. Refresh All has its own steps, too.
  - "Pairing file not accepted" appears when the device refuses the file before the first step.
  - When LocalDevVPN cannot be opened, the first reason stays on the screen.
- **Unchanged:** when a refresh or an install is allowed, the order of its checks, the automatic LocalDevVPN step, and the technical details. Three values are added to them: `connection_problem`, `localdevvpn_installed` and `vpn_connected`. One rule is stricter: a screen that was reconnected to an earlier operation offers no new try, because it no longer knows the app.
- **Not covered:** Activate, Deactivate, Delete from Device, Backup, Restore and JIT still give no finite reason, so they keep the general message.
- **Known leftover:** a reconnected screen that asks for a missing source adds the source and then stays as it is. It has not been seen; closing the screen and starting again works.
- **Guide link:** it reaches the VPN section since PR #93 is on the default branch (`3a5397d`, with the owner's yes).
- **Tests:** `tests/installation/test_connection_guide.py`, `tests/installation/test_install_vpn_recovery.py`, `tests/authentication/test_remote_identity_retry.py`, the setup localization contract and the refresh truth suite of the component.
- **Rollback:** restore the LiveContainer pin to `b80a629b`. `58c7288c` alone does not build.
- **Mission status:** BUILD_VERIFIED at `b24be29`; DEVICE_VERIFICATION_REQUIRED.

### SSA-FB-2
- **Severity / repository:** High; NRG-Wardog/LiveContainer.
- **Finding (independent review, confirmed in the source; also in `4ead90c`):** an install from a link or a shared file, and a refresh of one app, were not judged by the evidence of this device. They ended with a green "Completed" and "completed successfully" even when nothing had confirmed the result. The opposite was wrong as well: a good first install ended with "Renewal not confirmed", because it has no earlier expiration date to compare with.
- **Repair:** LiveContainer `6acbe6ab`.
  - `V3DirectProfileVerificationPolicy.confirms` decides alone whether an install, an update or a refresh reads "Completed". An install or an update needs an acknowledged installation, the matching profile on this device and a valid certificate. A refresh needs a later expiration date, read from this device.
  - Everything else reads "Result not confirmed" or "Renewal not confirmed", with what to do next. The technical details name the missing part.
  - The renewal history gets that same result, not a general "completed".
  - A link install without an answer says that its result could not be confirmed. Before, it said "completed, but SideStore has not confirmed that its backend session settled". It was and is held until someone has looked at the device.
- **Device rule kept:** a retry that was blocked before stays blocked. A refresh of one app may run again after a failure, except when the installation was requested and never answered.
- **Tests:** `tests/installation/test_operation_result.py` runs the real screen code with the service's own replies; 29 new cases in the refresh truth suite of the component.
- **Rollback:** as SSA-FB-1.
- **Mission status:** BUILD_VERIFIED at `b24be29`; DEVICE_VERIFICATION_REQUIRED.

### SSA-FB-3
- **Severity / repositories:** Medium; NRG-Wardog/LiveContainer and the guide in this repository.
- **Evidence:** the developer of LocalDevVPN writes that Apple removed it from the App Store; the old App Store page answers "not found". People who had it can download it again. New users need WireGuard.
- **Owner request:** suggest WireGuard to new users, and have it switched on during an install or a refresh as LocalDevVPN is.
- **Limit of the platform:** the newest WireGuard app (1.0.16) registers no link and no Shortcuts action. No other app can switch its tunnel on. An app signed with a free Apple Account cannot bring its own VPN either.
- **Repair:** LiveContainer `de72dca3` and the five guide pages.
  - The guide sets up On-Demand Activation for Wi-Fi in WireGuard. iOS then turns the tunnel on by itself, so nothing has to be opened before an install or a refresh. This should help scheduled refreshes as well, which cannot open another app.
  - When no VPN was on, the app now watches for one and goes on by itself (`V3VPNReturn`): once for each tap, only while it is in front, for ten minutes at most. It follows the rules of Try Again, so a blocked retry stays blocked and every check runs again. An install still opens LocalDevVPN a second time only after a tap. A VPN that was on all the time does not start anything.
  - The help for a VPN that does not work names the WireGuard EMP switch and closing the app, for people without LocalDevVPN only.
- **Not proven:** WireGuard with this app on a real iPhone. The guide says so.
- **Known fault of SideStore (issue 1839):** after a long pause iOS can stop the helper that WireGuard needs. Closing and opening the app starts it again. The proposed upstream repair (em_proxy PR 5) is not merged and not taken over.
- **Front page:** the guide is on the default branch since PR #93 (`3a5397d`, with the owner's yes).
- **Tests:** `tests/installation/test_connection_guide.py`, `tests/installation/test_install_vpn_recovery.py`, the setup localization contract of the component.
- **Rollback:** restore the LiveContainer pin to `6acbe6ab`.
- **Mission status:** BUILD_VERIFIED at `b24be29`; DEVICE_VERIFICATION_REQUIRED.

### SSA-FB-4
- **Severity / repository:** Medium; NRG-Wardog/LiveContainer.
- **Owner request (2026-12-26):** the app suggests On-Demand Activation in the first setup when somebody uses WireGuard.
- **Finding:** only the guide on GitHub named that option. The setup guide also said "Enable LocalDevVPN" where that app is missing, although new users cannot get it, and nothing next to the WireGuard EMP switch said that the app must be restarted after a change.
- **Repair:** LiveContainer `9a2da5a2`.
  - `V3WireGuardTip` names the option in the words of the WireGuard app, in five languages. The setup guide and the Connection page show it when LocalDevVPN is missing or the WireGuard EMP switch is on. It is also next to that switch while it is on, and in the help for "VPN app needed".
  - The setup guide reads that switch once, after SideStore has answered. A setup guide without an answer asks nothing more.
  - The switch says that the app must be closed and opened after a change.
  - Without LocalDevVPN, the tunnel row and the list "Still Needed" use words that fit every VPN app. What counts as done is unchanged.
- **Limit of the platform:** no other app can turn that option on or see whether it is on, so the tip stays even when it is on already.
- **Tests:** `tests/installation/test_connection_guide.py`, the setup localization contract of the component.
- **Rollback:** restore the LiveContainer pin to `de72dca3`.
- **Mission status:** BUILD_VERIFIED at `b24be29`; DEVICE_VERIFICATION_REQUIRED.

### SSA-FB-5
- **Severity / repository:** High; NRG-Wardog/LiveContainer.
- **Reproduction:** run the real screen code against SideStore's own reply code. The device is asked to install an app and gives no good answer; tap "Reconcile After Checking Device" and "I checked".
- **Root cause:** SideStore records "sent, not acknowledged" before the native installation, and from then on reports the result as unknown for good (`V3DirectInstallEvidencePolicy.applying`). It accepts the person's check once, but the next poll still says "unknown", and the screen waited for a proven end. Only force-quitting the app helped. `b24be29` and earlier versions have this.
- **Repair:** LiveContainer `4cdfde50`, `V3DeviceCheck`. The check closes the attempt when SideStore accepted it and nothing runs any more. While work still runs, or without an answer from a service that still knows the operation, the screen says so and stays locked. A closed attempt reads "Result not confirmed": not done, not failed, not cancelled. A late reply does not open it again.
- **Not changed:** the mirrored reconciliation, completion and cancellation policies.
- **Tests:** `tests/installation/test_device_check.py` drives the production screen code and SideStore's reply code through 15 kinds of ends, work that still runs, lost answers and a relaunch.
- **Rollback:** restore the LiveContainer pin to `9a2da5a2`.
- **Mission status:** BUILD_VERIFIED at `9bfd2ca`; DEVICE_VERIFICATION_REQUIRED.

### SSA-FB-6
- **Severity / repository:** High; NRG-Wardog/LiveContainer.
- **Finding:** the code can produce 15,779 different failure texts. 646 lines of them (English and Hebrew counted) were replaced by "Some details are unavailable in the selected language.", for example "The network connection was lost during signIn." 17 names of actions and 26 names of steps had no words. Messages that end with "The … request was cancelled" were taken apart by a pattern that is too general, and two messages showed the raw word "refreshVerification".
- **Repair:** words for all these names, the general pattern behind the exact ones, and plain sentences for those two messages. Failures without a known cause, and the advice for them, use plain words instead of "no safe underlying cause was available" or "reload authoritative app status". The same holds for the messages about the way to this device, the start of SideStore, the signing files from Apple, a stopped action, an unclear request and a refresh, and for three buttons: 120 messages in all. The step of the temporary sign-in trace stays in the copied diagnostics and off the screen. Diagnostics keep the names of the code and the original sentences.
- **Tests:** `test_every_failure_and_question_can_be_read` in `tests/presentation/test_on_screen_text.py` asks the production code for every failure, and wants each text readable and without a code word in the five languages. The text contract of the component binds the names to the code, so a new action or step without words fails there. `test_plainer_words_reach_the_screen` makes sure that no view shows the original sentence instead.
- **Rollback:** restore the LiveContainer pin to `9a2da5a2`.
- **Mission status:** BUILD_VERIFIED at `9bfd2ca`; DEVICE_VERIFICATION_REQUIRED.

### SSA-FB-7
- **Severity / repository:** Medium; NRG-Wardog/LiveContainer.
- **Finding:** the counts, the rows with their reasons and dates, and the state that VoiceOver reads were English in every language. With skipped apps, a good result read "Some details are unavailable". The Developer Data page was English only.
- **Repair:** `V3RefreshResultText` puts the result into the language of the screen; VoiceOver reads the same line, with the date. When a date is not proven, the text says so, as before.
- **Tests:** `tests/presentation/test_on_screen_text.py`.
- **Rollback:** restore the LiveContainer pin to `9a2da5a2`.
- **Mission status:** BUILD_VERIFIED at `9bfd2ca`; DEVICE_VERIFICATION_REQUIRED.

### SSA-FB-8
- **Severity / repository:** Low; NRG-Wardog/LiveContainer.
- **Finding, from the pictures:** Hebrew lines that start with an English name ran from left to right. Rows of the setup guide had two arrows. Arrows pointed the wrong way in Hebrew. The commas of a list inside a Hebrew sentence were on the wrong side, because iOS takes the direction of an inserted part from its first letters but not from the parts inside it. "Wi-Fi" was split at its hyphen, and "Stopped here" and the status of the operation screen inside a word at very large text. The list of Refresh All cut off long reasons and the earlier date.
- **Repair:** `V3OnScreenText` prepares a text for the screen, a part inside a line included; stored texts and diagnostics stay as they are. System arrows that follow the direction, a line of its own for the mark of a step and for a status at very large text (`V3ValueRow`), and rows that take as many lines as they need.
- **Tests:** `tests/presentation/test_on_screen_text.py`; pictures in runs `51987883786`, `52006529467`, `52014466340` and `52022145514`.
- **Rollback:** restore the LiveContainer pin to `9a2da5a2`.
- **Mission status:** BUILD_VERIFIED at `9bfd2ca`; DEVICE_VERIFICATION_REQUIRED.

### SSA-FB-9
- **Severity / repository:** High; NRG-Wardog/LiveContainer.
- **Finding, from a simulator picture of an earlier run:** the error alert showed what happened, but neither "What you can do" nor the advice, although the code sets one for that failure.
- **Root cause:** `V3IssueAlert` gave the alert three texts. iOS shows only the first text of an alert. Every version so far has this.
- **Repair:** `V3IssueAlertText` makes one text of what happened, the heading and the advice, in the language of the screen.
- **Tests:** `test_an_alert_has_one_text` in `tests/presentation/test_on_screen_text.py` reads every alert and dialog of the app and wants one text in each. The words of the alert are checked in the five languages.
- **Rollback:** restore the LiveContainer pin to `9a2da5a2`.
- **Mission status:** BUILD_VERIFIED at `9bfd2ca`; DEVICE_VERIFICATION_REQUIRED.

### SSA-FB-10
- **Severity / repository:** High; NRG-Wardog/LiveContainer.
- **Finding:** SideStore asks before it installs an app with extensions; this is the default (`customizeAppExtensions` = ask). Its explanation has a number and a name in it, and LiveContainer had no words for it, so the person saw "Some details are unavailable in the selected language." above its buttons, in English too. The same happened to the question that follows when the extensions cannot share the App ID of the app, to the reasons in it, to the question about an app that needs another iOS version, to both messages of the Anisette page, and to two lines of the refresh history. One button was half translated, and "Append Team ID" was a text field with the word "true" in it.
- **Repair:** plain words in the five languages: what an extension is, what each button does, and that a free account gets 10 App IDs in 7 days. "Append Team ID" is a switch that sends the same two answers. SideStore still decides what is asked and what each answer does.
- **Tests:** `test_every_failure_and_question_can_be_read` reads all 18 questions out of SideStore's own code, makes the explanations with that code, and wants every text readable in the five languages. `test_every_text_of_the_app_has_words` wants words for every text in LiveContainer's own screens.
- **Rollback:** restore the LiveContainer pin to `9a2da5a2`.
- **Mission status:** BUILD_VERIFIED at `9bfd2ca`; DEVICE_VERIFICATION_REQUIRED.

### SSA-FB-11
- **Severity / repository:** Low; NRG-Wardog/LiveContainer.
- **Finding:** `LCMultiLCManagementView` shows `V3CloneInstallPreflight.summary` and "The install could not be started." before a second LiveContainer is installed. Both are plain strings, so they are English in every language. They can be read, and nobody loses a message, so this was left out of M27.
- **Repair:** LiveContainer `cc58a5ec`. The question says whether a new App ID is needed, how many the Apple account has left, and for a free account how many apps are active. When none is left, it says when one is free again. The errors of this page are translated too.
- **Tests:** `tests/host/test_another_livecontainer.py`, `tests/test_developer_capacity.py` of the component.
- **Mission status:** BUILD_VERIFIED at `0cfa26b`; DEVICE_VERIFICATION_REQUIRED.

### SSA-FB-16
- **Severity / repository:** High; NRG-Wardog/LiveContainer.
- **Finding, from an extended test:** the sign-in page put four messages together from two sentences in one line: another sign-in is active, a retry of the device setup could not start for that reason, and twice that its result could not be confirmed. No screen has words for such a line, so it read "Some details are unavailable in the selected language.", in English too. Every version so far has this. Nobody reported it.
- **Repair:** LiveContainer `cc58a5ec`. Each sentence stands on a line of its own, and the one that was made of two halves has its own translation. A text whose lines all have words is translated line by line before a longer pattern can take two lines together.
- **Tests:** `test_every_failure_and_question_can_be_read` in `tests/presentation/test_on_screen_text.py` puts the messages of the sign-in page together as the page does, for every failure of a sign-in and in the five languages.
- **Rollback:** as SSA-MLC-10.
- **Mission status:** BUILD_VERIFIED at `0cfa26b`; DEVICE_VERIFICATION_REQUIRED.

### SSA-FB-17
- **Severity / repository:** Medium; NRG-Wardog/LiveContainer, NRG-Wardog/SideStore.
- **Finding (reading the source):** on the pages of certificates, developer data, pairing, settings, Anisette servers, SideSign, backups, logs and health, a failure showed only its advice and its error ID. When SideStore could not start, the page said "Reload the current status to check the result", but not that SideStore could not start.
- **Repair:** LiveContainer `cc58a5ec` and SideStore `0493ed8a`: what went wrong comes first, then what to do, and the error ID once at the end. On the sign-in page the ID stood between the two in six messages. The operation screen and the alerts had the right order already.
- A failure of a sign-in attempt that is also the one of the device setup is told once on that page.
- **Tests:** the same test goes through every failure of every action; `test_the_same_failure_is_said_once`; `tests/fixtures/v3_setup_and_semantic_ux_harness.swift`.
- **Rollback:** as SSA-MLC-10, and the SideStore pin to `b2a4eadb`.
- **Mission status:** BUILD_VERIFIED at `0cfa26b`; DEVICE_VERIFICATION_REQUIRED.

### SSA-FB-18
- **Severity / repository:** Low; NRG-Wardog/LiveContainer.
- **Finding, from the simulator run of `ff9ec9c`:** the setup page looked for the VPN only after SideStore had answered or had failed to start. In the simulator SideStore once needed more than 14 seconds (EV-M29-START), and the row said "Checking" for that long.
- **Repair:** LiveContainer `cc58a5ec`. The page looks for the VPN first, which needs no SideStore. Without Wi-Fi the row keeps asking for that until Wi-Fi was looked at again.
- **Limits:** the check of this row in the simulator run no longer notices a slow start of SideStore. The run keeps the log of the system instead.
- **Tests:** `test_the_row_of_the_vpn_does_not_wait_for_sidestore` in `tests/installation/test_connection_guide.py`.
- **Mission status:** BUILD_VERIFIED at `0cfa26b`; DEVICE_VERIFICATION_REQUIRED.

### SSA-FB-19
- **Severity / repository:** Low; NRG-Wardog/LiveContainer.
- **Finding, from the review of M30:** SideStore counts active apps for free accounts only and sends 0 for the others. The page Developer Services showed "0 active (no limit reported)" to people with a paid account.
- **Repair:** LiveContainer `cc58a5ec`. The number is shown for free accounts only, there and in the question before a second LiveContainer is installed.
- **Tests:** `tests/test_developer_capacity.py` of the component.
- **Mission status:** BUILD_VERIFIED at `0cfa26b`; DEVICE_VERIFICATION_REQUIRED.

### SSA-FB-20
- **Severity / repository:** Medium; NRG-Wardog/LiveContainer.
- **Finding, from the pictures of M30:** what went wrong comes first now, but on the sign-in page it still read "could not reserve a safe response slot" or "Resolve the displayed prerequisite", with no prerequisite on the screen. A list of every sentence that a failure can show had 84 of this kind.
- **Repair:** LiveContainer `3a56f3be`, `V3_PLAIN_SIGN_IN_V1`. The app shows 68 plain sentences for them, in the five languages. Its checks and the texts that are copied as diagnostics are the same.
- **Left as they are:** the names of steps ("preparing the service response") and of Apple's services, and the labels "Provisioning needs attention" and "Retry Provisioning" (SSA-FB-15).
- **Tests:** `tests/presentation/test_on_screen_text.py`; a failure may not use these words any more, nor begin in the middle of a sentence. Deliberate faults: 5 of 5 noticed.
- **Rollback:** restore the LiveContainer pin to `cc58a5ec`.
- **Mission status:** BUILD_VERIFIED at `fcc42d1`; DEVICE_VERIFICATION_REQUIRED.

### SSA-FB-12
- **Severity / repository:** Medium; NRG-Wardog/LiveContainer.
- **Finding, from the pictures:** the steps of an installation showed "Stopped here" at an earlier step when signing on the device failed before a status check had seen it begin. A Refresh All that failed in the work on the apps showed it at "Find Wi-Fi and the VPN" when the app had not seen the VPN itself.
- **Repair:** `V3OperationSteps.stop` also reads the failed step "local code signing", and for Refresh All the stage of the failure. No step moves back, and a step counts as done only when the work of a later one had begun. A result that is missing or cannot be checked proves no renewal, so it moves nothing.
- **Tests:** `tests/fixtures/v3_connection_guide_harness.swift` goes through every stage of a failure.
- **Rollback:** restore the LiveContainer pin to `9a2da5a2`.
- **Mission status:** BUILD_VERIFIED at `9bfd2ca`; DEVICE_VERIFICATION_REQUIRED.

### SSA-FB-13
- **Severity / repository:** Low; NRG-Wardog/LiveContainer.
- **Finding, from a picture and SideStore's code:** an installation that is cancelled while SideStore still starts showed "Tap Retry when you want to start it again." and no Retry button. `b24be29` and the versions before it have this.
- **Root cause:** SideStore sends evidence about the phone only after its own work has begun. Without evidence, `V3DirectProfileVerificationPolicy.blocksRetry` keeps the button away. The text did not look at that.
- **Repair:** the text names Retry only when the button is on the screen. Otherwise it says that Done closes the screen and that the action can be started again. The rule for the button is not changed.
- **Tests:** `tests/fixtures/v3_device_check_harness.swift` cancels an installation before and after SideStore has begun, and wants the word and the button together or not at all.
- **Rollback:** restore the LiveContainer pin to `9a2da5a2`.
- **Mission status:** BUILD_VERIFIED at `9bfd2ca`; DEVICE_VERIFICATION_REQUIRED.

### SSA-FB-14
- **Severity / repository:** Low; NRG-Wardog/LiveContainer.
- **Finding, from the picture `setup-he-rtl` of simulator run `52030003965`:** the setup had Hebrew words, but its titles, icons and arrows ran from left to right. The pictures of `da1be1a`, `4ead90c` and earlier versions show the same.
- **Root cause:** the app sets the direction of the chosen language on its main screen. iOS does not pass it on to a page that opens over another one; such a page takes the direction of the phone's language. This concerns people who chose Hebrew in the app on a phone in another language. The temporary pictures of the new help did not show it, because that preview was no such page.
- **Repair:** LiveContainer `ac921dd1`, `V3PageDirection`. The screen of an operation, sign-in, setup, connection, Anisette, certificates, pairing, the preview of the diagnostics and the review of a replacement get the direction of the chosen language, like the main screen. Copied diagnostics stay from left to right.
- **Not included:** LiveContainer's own older pages of this kind: sorting, choosing a container, managing sources, help, JIT and the crash report.
- **Tests:** `test_a_page_over_another_one_has_the_direction_of_the_chosen_language` in `tests/presentation/test_on_screen_text.py` reads every place in the shell that opens such a page. The picture `setup-he-rtl` shows the result.
- **Rollback:** revert LiveContainer `ac921dd1` and move the pin.
- **Result:** the picture `setup-he-rtl` of simulator run `52037719097` runs from right to left.
- **Mission status:** BUILD_VERIFIED at `9bfd2ca`; DEVICE_VERIFICATION_REQUIRED.

### SSA-FB-15
- **Severity / repository:** Low; NRG-Wardog/LiveContainer.
- **Finding, from the pictures of run `52131038036`:**
  - A sign-in that ends for an unknown reason says "Copy Details to help identify the cause." The button has this name where a sign-in asks again, but is called "Copy Diagnostics" where it has ended.
  - "Disable Rotation" on the page of the Anisette servers means that only one server is used. The Hebrew text says that the screen does not turn, and the other languages can be read that way.
- Both are older than M28 and hide nothing, so they were left out of it.
- **Finding, from a new test in M29:** four explanations on the pages of LiveContainer itself begin with its name, so the Hebrew sentence runs from left to right and its full stop stands at the wrong end: JIT, the default container, "Don't Sign", and the alert before a second LiveContainer. They can be read. One of these files belongs to frozen evidence, so they were left out of M29; `tests/presentation/test_on_screen_text.py` names them.
- **Repaired in M30**, LiveContainer `cc58a5ec`: the switch is called "Use Only One Server", and the four Hebrew sentences run from right to left. The test of the Hebrew lines has no exception any more.
- **Next:** one name for the button. Recorded contracts of the sign-in page name it, so it was left out of M30.
- **Mission status:** DISCOVERED.

### SSA-CI-8
- **Severity / repository:** Low; sidestore-auto-refresh, tests only.
- **Finding 1:** the check that Cancel ends the search for an identity measured the whole time since the start, so it also measured how fast the machine was. It failed on macOS in contracts run `51941734095`. It now measures from the moment of the cancel and takes the quickest of at most three tries; the limit of 1.2 seconds is unchanged.
- **Finding 2:** the check of staged files stored a file date and asked for it in the same instant. The file system rounds the date, sometimes upwards, and a file from the future is removed. On Linux 22 of 60 runs failed by chance; with a time in whole seconds none of 60 did. The app never asks in the instant it stores.
- **Product impact:** none in both cases.
- **Mission status:** TEST_VERIFIED on Linux and on macOS (contracts run `51955109550` of `9adce95`).

### SSA-CI-9
- **Severity / repository:** Medium; sidestore-auto-refresh, tests only.
- **Evidence:** native build `51955109553` and simulator preview `51955127083` of `9adce95` failed. No IPA was made.
- **Finding 1:** `V3ConnectionGuide.swift` used types of `SideStoreSupport` without importing it. The local type check compiled all files as one module, where the import is not needed.
- **Finding 2:** the native build demands exactly the cases listed in `LC_TRUTH_CASES`. The component's suite had new cases, and the list did not.
- **Finding 3, before the push:** the setup recovery step has its own list of texts, and the new text of the Setup Assistant was not on it. The local copy of the CI steps found it.
- **Repair:** the import; 45 names and one text added to the two lists, with nothing removed, renamed or moved; the type check keeps each file's own imports; the local copy now judges each suite with the native build's own rule. `tests/test_native_build_lists.py` and `test_every_file_of_the_app_imports_the_shared_module_it_uses` find each of the three mistakes on every computer, without a compiler.
- **Product impact:** none; no build was delivered.
- **Mission status:** BUILD_VERIFIED at `b24be29` (native build `51985056514`).

### SSA-REL-1
- **Severity / repository:** High; sidestore-auto-refresh.
- **State:** the owner asked for a draft of release 6.0.2 on 2026-12-28 and, on the same day, to publish it. The release (ID `500844483`, tag `v6.0.2`) has the unchanged IPA of `fcc42d1`, `release-provenance.json` and `SHA256SUMS`. It is made public right after the commit with this text reaches `main`, and its tag names that commit.
- **Not known yet:** whether a refresh works that iOS starts at night (SSA-AUTO-DEVICE). The notes of the release say so.
- **Found on the way:** GitHub drops the tag name of a draft when its text is changed through the API without naming the tag again. It was restored and read back.
- **Mission status:** BUILD_VERIFIED at `fcc42d1` (native build `52205319400`).

### SSA-UI-ADVICE
- **Severity / repositories:** Medium; NRG-Wardog/LiveContainer.
- **Cause:** a sentence missing from the string catalog, even in English, is shown as a placeholder. Twelve recovery sentences were missing.
- **Repair:** LiveContainer `3d9cb30f` adds them, and the new messages, in all five languages. A test now fails when a recovery sentence is not in the catalog.
- **Mission status:** BUILD_VERIFIED at `f58b038`; DEVICE_VERIFICATION_REQUIRED.

<!-- ssa-supervisor-delivery:start -->
Candidate: `d9e165b63d8787c81318a02468b82be430e2fb6f` on branch `fix/ssa-84-85-86`
CI: `QUALIFIED`
- Check current documentation: run `50174742284` = `success`
- Verify reusable custom integration contracts: run `50174742273` = `success`
- Validate current repository contracts: run `50174742302` = `success`
- Build and package pinned maintained graph (6.0.1 basis): run `50174742252` = `success`
- Simulator UI preview: run `50174752280` = `success`
Components: AnisetteKit@25fc5b5d, idevice@72c0044c, idevice/cpp/plist_ffi@66e6e636, jktcp@a46594f6, LiveContainer@08097bf9, LiveContainer/litehook@a7e9f599, LiveContainer/OpenSSL@623c84da, RemotePairingKit@e3f70d16, SideStore@708140d9, SideStore/Dependencies/minimuxer@254097c2, SideStore/Dependencies/SideSign@3036cfb7
IPA: `cdc8bd3ce4c9cca5f72e0f6ad2a9c893fd5140ec14834e9847c654b7a08b011a` (25330441 bytes, artifact `experimental-issues-f559d876777a4aa1982d3b641b2ef4cf138c9a72-50174742252-1`, run `50174742252`)
Preservation: draft pre-release `ssa-supervisor-d9e165b6` verified by readback
Acceptance record: .audit\supervisor\acceptance.json (10 task record(s))

| Task | Capability | Status | Basis |
|---|---|---|---|
| T01 | Foreground automatic VPN activation | verified | device record: PHYSICAL_DEVICE_VERIFIED; Owner-confirmed on 0f68f92 (builder 514f9493598f05e4fafcd07b51fdd6d0179e13d0) (candidate 0f68f92c); Foreground activation only. T02 background On Demand remains pending. |
| T02 | Background VPN On Demand | not-established | durable record: implemented-pending-device |
| T03 | LiveContainer2/3 installation | not-established | durable record: failed; Owner-observed on 0f68f92 (builder 514f9493598f05e4fafcd07b51fdd6d0179e13d0); ROOT_CAUSE_PENDING: Apple account capacity versus implementation defect is not established. |
| T04 | Installation diagnostics | not-established | durable record: implemented-pending-device |
| T05 | Unified error contract | not-established | durable record: implemented-pending-device |
| T06 | Safe retry and reconciliation | not-established | durable record: implemented-pending-device; CI verification only; live reconciliation against the device service is unverified. |
| T07 | Authoritative expiration reconciliation | verified | device record: PHYSICAL_DEVICE_VERIFIED; Owner-confirmed on 0f68f92 (builder 514f9493598f05e4fafcd07b51fdd6d0179e13d0) (candidate 0f68f92c); For the two tested applications only. |
| T08 | Native simulator infrastructure | verified | device record: SIMULATOR_VERIFIED; Simulator UI preview workflow on the SSA candidate branch (candidate 0f68f92c); Simulator verification only; it does not establish device signing, installation, VPN activation or background execution. |
| T09 | Simbox feasibility | not-established | durable record: not-established; No qualification was attempted; nothing is claimed. |
| T10 | Spotify provisioning remediation | verified | device record: PHYSICAL_DEVICE_VERIFIED; Owner-confirmed on 0f68f92 (builder 514f9493598f05e4fafcd07b51fdd6d0179e13d0) (candidate 0f68f92c); Does not establish every Spotify configuration. |
<!-- ssa-supervisor-delivery:end -->
