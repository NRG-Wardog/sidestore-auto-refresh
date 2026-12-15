# SSA Task Inventory

States: `DISCOVERED`, `REPRODUCED`, `ROOT_CAUSE_CONFIRMED`, `FIX_IMPLEMENTED`,
`TEST_VERIFIED`, `BUILD_VERIFIED`, `DEVICE_VERIFIED`, `BLOCKED`,
`PLATFORM_LIMITATION`. There is no generic "done".

Source of record: `fix/ssa-84-85-86` @ `6d2be16` + component branch
`fix/ssa-88-clone-framework-closure` @ `c815cd8` (NRG-Wardog/LiveContainer,
published as PR #6).

## Inventory

| ID | Severity | Component | Task | State | Depends on |
|---|---|---|---|---|---|
| SSA-84 | High | SideStore, SideSign | Extension/profile identity rebase produces unexpected identities | BUILD_VERIFIED | device for closure |
| SSA-84-DEVICE | High | Device | YouTube / Spotify(PR #83) preservation refresh on hardware | BLOCKED | physical device |
| SSA-85 | High | LiveContainer, minimuxer, LocalDevVPN | Establish VPN readiness automatically before scheduled refresh | PLATFORM_LIMITATION | iOS/provider ownership |
| SSA-85-DEVICE | High | Device | Background trigger + On Demand activation + RSD readiness | BLOCKED | physical device |
| SSA-86 | High | SideStore, LiveContainer | Unconfirmed refresh / persistent recovery lock | BUILD_VERIFIED | device for closure |
| SSA-86-DEVICE | High | Device | Interrupted installation, host replacement, relaunch recovery | BLOCKED | physical device |
| SSA-88 | High | LiveContainer | LC2/LC3 clones crash: SideStoreSupport.framework deleted | BUILD_VERIFIED | device for launch |
| SSA-88-PIN | High | SSA candidate graph | Advance LiveContainer pin to the fixed commit | BUILD_VERIFIED | device for launch |
| SSA-88-DEVICE | High | Device | Install and launch LiveContainer2 and LiveContainer3 | BLOCKED | physical device |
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
| SSA-WIN-1 | Low | Audit host | Windows cannot run POSIX/native lanes | PLATFORM_LIMITATION | - |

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
- **Blocker:** clone launch on device is not verified; the
  LiveContainer repository's own Actions are disabled (HTTP 422), so its
  component workflows cannot run.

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

### SSA-WIN-1
- Host limitation only: POSIX APIs, symlink privilege, Unix modes, CRLF and
  path separators. Not a product defect and not a supported CI platform.

<!-- ssa-supervisor-delivery:start -->
Candidate: `0f68f92c52c071f5364507c03ab465e732a6a3d9` on branch `fix/ssa-84-85-86`
CI: `QUALIFIED`
- Check current documentation: run `49399440496` = `success`
- Verify reusable custom integration contracts: run `49399440283` = `success`
- Validate current repository contracts: run `49399440314` = `success`
- Build and package pinned maintained graph (6.0.1 basis): run `49399440259` = `success`
Components: AnisetteKit@25fc5b5d, idevice@72c0044c, idevice/cpp/plist_ffi@66e6e636, jktcp@a46594f6, LiveContainer@a9d3d338, LiveContainer/litehook@a7e9f599, LiveContainer/OpenSSL@623c84da, RemotePairingKit@e3f70d16, SideStore@1d4b25ea, SideStore/Dependencies/minimuxer@254097c2, SideStore/Dependencies/SideSign@3036cfb7
IPA: `8db6ea41e107858beb95d13da11560aa33fd96dabcd429315fc70eca9eb7edb5` (25268351 bytes, artifact `experimental-issues-514f9493598f05e4fafcd07b51fdd6d0179e13d0-49399440259-1`, run `49399440259`)
Preservation: draft pre-release `ssa-supervisor-0f68f92c` verified by readback
Acceptance record: none (0 task record(s))

| Task | Capability | Status | Basis |
|---|---|---|---|
| T01 | Physical installation and launch | implemented-pending-device | candidate CI and IPA verified; no durable device record |
| T02 | Pairing and account sign-in | implemented-pending-device | candidate CI and IPA verified; no durable device record |
| T03 | Manual refresh and per-app outcomes | implemented-pending-device | candidate CI and IPA verified; no durable device record |
| T04 | Refresh All with a deliberately failing app | implemented-pending-device | candidate CI and IPA verified; no durable device record |
| T05 | Interrupted refresh recovery and exact-run acknowledgment | implemented-pending-device | candidate CI and IPA verified; no durable device record |
| T06 | Preservation refresh (Spotify, PR #83 case) | implemented-pending-device | candidate CI and IPA verified; no durable device record |
| T07 | Background schedule, trigger and VPN readiness | implemented-pending-device | candidate CI and IPA verified; no durable device record |
| T08 | LiveContainer2/3 clone creation and launch | implemented-pending-device | candidate CI and IPA verified; no durable device record |
| T09 | Expiration advance after a verified refresh | implemented-pending-device | candidate CI and IPA verified; no durable device record |
| T10 | Diagnostic export and redaction | implemented-pending-device | candidate CI and IPA verified; no durable device record |
<!-- ssa-supervisor-delivery:end -->
