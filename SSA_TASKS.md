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
| SSA-CI-3 | High | SideStore, LiveContainer | Composed Swift harnesses omitted the install evidence declarations now named by the public failure model | TEST_VERIFIED | native build |
| SSA-CI-4 | Medium | SSA records | The frozen Russian setup contract pair could not advance with a source pin | TEST_VERIFIED | - |
| SSA-CI-5 | High | SideStore | The public failure API exposed an internal install evidence type | TEST_VERIFIED | native build |
| SSA-CI-6 | Medium | SSA projections | Initial-provider and profile projections pinned stale harness bytes | TEST_VERIFIED | - |
| SSA-MLC-1 | High | LiveContainer | Clone indicator and Launch Priority consumed different installation observations | TEST_VERIFIED | native build |
| SSA-MLC-2 | High | LiveContainer, SideStore | Secondary containers remove their LiveProcess extension while the embedded service requires it | ROOT_CAUSE_CONFIRMED | device validation |
| SSA-MLC-3 | Medium | SideStore | Active-app count is local inventory, not authoritative device state | DISCOVERED | device evidence |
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

### SSA-WIN-1
- Host limitation only: POSIX APIs, symlink privilege, Unix modes, CRLF and
  path separators. Not a product defect and not a supported CI platform.

<!-- ssa-supervisor-delivery:start -->
Candidate: `c2c95ec67df94d4cc14d7727658667078faf09a4` on branch `fix/ssa-84-85-86`
CI: `QUALIFIED` (all five required workflows on this exact head)
- Check current documentation: run `49553894306` = `success`
- Verify reusable custom integration contracts: run `49553894228` = `success`
- Validate current repository contracts: run `49553894286` = `success`
- Build and package pinned maintained graph (6.0.1 basis): run `49553894334` = `success`
- Simulator UI preview: run `49553916144` = `success` (rendering only; embedded service `DEGRADED_UI`, error `SS-LAUNCH-C11-L12`)
Components: AnisetteKit@25fc5b5d, idevice@72c0044c, idevice/cpp/plist_ffi@66e6e636, jktcp@a46594f6, LiveContainer@97f41138, LiveContainer/litehook@a7e9f599, LiveContainer/OpenSSL@623c84da, RemotePairingKit@e3f70d16, SideStore@708140d9, SideStore/Dependencies/minimuxer@254097c2, SideStore/Dependencies/SideSign@3036cfb7
IPA: `3936973c6a0adff5e3dcf89e217a28763b456c97ac4a228e5667a7bda8f0a1e0` (25330379 bytes, artifact `experimental-issues-385a0ef6b0aa7e31c1dfd74733f68216f53a8a53-49553894334-1`, run `49553894334`)
Preservation: draft pre-release `ssa-supervisor-c2c95ec6` verified by immutable Release ID `483394441` (target `c2c95ec`, IPA asset digest and size verified by readback). Duplicate draft `483781999` is left intact; releases are never deleted to resolve duplicate records.
Delivery: `%USERPROFILE%\Downloads\SSA-c2c95ec.ipa`; local SHA-256 and size recomputed from the delivered bytes and equal to the qualified artifact.
Acceptance record: 10 durable task entries in `.audit/supervisor/acceptance.json`. Historical device results keep their original candidate identity and are never transferred by CI.

| Task | Capability | Status | Basis |
|---|---|---|---|
| T01 | Automatic foreground VPN activation and refresh resumption | PHYSICAL_DEVICE_VERIFIED on `0f68f92` | historical device record; not transferred to `c2c95ec` |
| T02 | Background On Demand activation | DEVICE_VALIDATION_PENDING | provider rules inspected; background activation not observed on hardware |
| T03 | LC2 and LC3 installation and launch | ROOT_CAUSE_PENDING | install failed on `0f68f92` (`SS-INSTALL-C11`); the new bounded diagnostics are the next evidence path, not a fix claim |
| T04 | Installation diagnostic coverage | PHYSICAL_DIAGNOSTIC_GAP_CONFIRMED | the device export still reported unknown source step, cause and retry safety |
| T05 | Unified error contract | PARTIAL | typed readiness and selection evidence; broad cross-component contract incomplete |
| T06 | Retry and reconciliation | CI_VERIFIED | fail-closed admission and exact-run identity; physical reconciliation unverified |
| T07 | Authoritative expiration and renewal | PHYSICAL_DEVICE_VERIFIED on `0f68f92` | tested applications only |
| T08 | Simulator UI validation | SIMULATOR_VERIFIED (rendering) at `c2c95ec` | eight scenarios render, but the embedded service is `DEGRADED_UI`; Developer Services capacity and installation diagnostics were not reached |
| T09 | Simbox and external Apple assets | EXTERNALLY_BLOCKED | not a current delivery blocker |
| T10 | Spotify refresh and provisioning | PHYSICAL_DEVICE_VERIFIED on `0f68f92` | tested renewal only; does not establish every configuration |

<!-- ssa-supervisor-delivery:end -->
