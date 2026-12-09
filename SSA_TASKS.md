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
| SSA-84 | High | SideStore, SideSign | Extension/profile identity rebase produces unexpected identities | ROOT_CAUSE_CONFIRMED | device for closure |
| SSA-84-DEVICE | High | Device | YouTube / Spotify(PR #83) preservation refresh on hardware | BLOCKED | physical device |
| SSA-85 | High | LiveContainer, minimuxer, LocalDevVPN | Establish VPN readiness automatically before scheduled refresh | PLATFORM_LIMITATION | iOS/provider ownership |
| SSA-85-DEVICE | High | Device | Background trigger + On Demand activation + RSD readiness | BLOCKED | physical device |
| SSA-86 | High | SideStore, LiveContainer | Unconfirmed refresh / persistent recovery lock | TEST_VERIFIED | device for closure |
| SSA-86-DEVICE | High | Device | Interrupted installation, host replacement, relaunch recovery | BLOCKED | physical device |
| SSA-88 | High | LiveContainer | LC2/LC3 clones crash: SideStoreSupport.framework deleted | TEST_VERIFIED | pin advance |
| SSA-88-PIN | High | SSA candidate graph | Advance LiveContainer pin to the fixed commit | BUILD_VERIFIED | device for launch |
| SSA-88-DEVICE | High | Device | Install and launch LiveContainer2 and LiveContainer3 | BLOCKED | physical device |
| SSA-EOL-1 | Medium | SSA repository | CRLF checkouts make canonical digests appear changed | TEST_VERIFIED | - |
| SSA-INT-1 | Medium | SSA PR #87 | Reconcile stale PR body with current pins | TEST_VERIFIED | - |
| SSA-INT-2 | Medium | SSA PR #83 | Reconcile portal-identity validation branch | BLOCKED | rebase + native revalidation |
| SSA-INT-3 | Low | SSA PR #72 | Reconcile obsolete language-switch recipe retirement | PLATFORM_LIMITATION | owner closure |
| SSA-84-HOST | Low | SideStore | Host-extension original ID still uses global `replacingOccurrences` (`DatabaseManager.swift:409-410`) | DISCOVERED | device/source follow-up |
| SSA-86-LOCK | Low | SideStore | `V3AppGroupProcessLock` blocks on `flock` without timeout or cancellation (`AppDelegate.swift:7219`) | DISCOVERED | source follow-up |
| SSA-UI-1 | High | LiveContainer | Refresh All terminal section hides per-app outcomes although `manifest_summary["target_diagnostics"]` exists | DISCOVERED | next UI cycle |
| SSA-UI-2 | Medium | LiveContainer, SideStore | Refresh feedback truthfulness: 600 s monitor reports "failed" while the run is active; no Refresh All cancel; recovery actions suppressed for non-verified outcomes; history records "completed" for unconfirmed; Error ID truncated | DISCOVERED | next UI cycle |
| SSA-UI-3 | Medium | LiveContainer, SideStore | Diagnostic completeness: Refresh Manager copy duplicates the label, completed copies omit per-app rows, expiration before/after is dropped, recovery action missing | DISCOVERED | next UI cycle |
| SSA-UI-4 | Low | LiveStore UI | Accessibility/polish: Refresh All title cannot wrap at large Dynamic Type, history/progress lack labels, service notification is install-level, no immediate Refresh Manager acknowledgement | DISCOVERED | next UI cycle |
| SSA-CI-1 | Medium | SSA test layout | New CI test had no workflow caller | TEST_VERIFIED | - |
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
- #83 test merge conflicts in `candidate-graph.json`, the integrity manifest,
  `verify.py`, `presentation-coverage.json` and `patch-surface.json`; it needs a
  rebase and native revalidation, and was not merged.
- #72 edits only paths that no longer exist on the candidate branch; it is
  obsolete and left for owner closure.

### SSA-84-HOST
- Independent review found `AltStore/Core/Model/DatabaseManager/DatabaseManager.swift:409-410`
  still derives host-extension original IDs with a global
  `replacingOccurrences(of: localAppBundle.bundleIdentifier, …)`. It is the same
  defect class as #84 on the host path and is not demonstrated to fail. A
  future component change should use leading-component mapping or add a
  regression proving a suffix cannot repeat the parent.

### SSA-86-LOCK
- Independent review found `V3AppGroupProcessLock` acquires a blocking
  `flock(LOCK_EX)` with no timeout or cancellation
  (`SideStore/AltStore/AppDelegate.swift:7219`). The kernel releases it on
  process death, so it cannot persist across a crash, but a suspended holder
  can delay the service. Not demonstrated as a failure; consider bounded
  acquisition with a typed retryable result.

### SSA-UI-1..4
- Independent UI/UX review of the pinned sources (V3UnifiedShell,
  LCEmbeddedSideStoreRefreshView, SideStoreSupport, AppDelegate).
- **SSA-UI-1 (release-critical):** Refresh All's terminal section renders one
  sentence plus Copy/Dismiss; the per-target rows already written to
  `manifest_summary["target_diagnostics"]` are never displayed, so a partial
  run names no failing app. Implement by rendering one row per target
  (verified/skipped/failed + reason) in `V3UnifiedShell.swift` around 8224-8262
  and 2499-2509, reusing the existing rows from `SideStore.swift:464-498`.
- **SSA-UI-2:** `markTimedOut` after 600 s sets `.failed` while the run stays
  active (`V3UnifiedShell.swift:8350-8359`, `2522-2526`); Refresh All has no
  cancel although `opCancel` exists (`SideStore.swift:6002`); `renderFailure`
  suppresses recovery actions when a non-verified outcome exists
  (`8399-8408`); per-app history records `"completed"` for unconfirmed renewals
  (`12047-12055`); `safeMessage` appends the Error ID before a 300-character
  truncation (`AppDelegate.swift:830-840`, `1333-1334`).
- **SSA-UI-3:** Refresh Manager's copy passes the label as both visible and
  technical text (`LCEmbeddedSideStoreRefreshView.swift:177`); completed-run
  copies have only five fields (`V3UnifiedShell.swift:8382-8391`); expiration
  before/after is discarded (`AppDelegate.swift:916-956`,
  `SideStore.swift:461-546`); the recovery action is UI-only.
- **SSA-UI-4:** one-line fixed-size Refresh All title (`V3UnifiedShell.swift:8209-8211`),
  missing history/progress accessibility labels (`8216`, `314-324`),
  install-level service notification wording
  (`BackgroundRefreshAppsOperation.swift:340-341`), no immediate Refresh
  Manager acknowledgement (`LCEmbeddedSideStoreRefreshView.swift:201`,
  `393-406`).
- **Constraint:** no simulator or device is available here, so these are UI
  implementation and rendering tasks for a cycle with native rendering. They
  were not applied to the pinned product source in this candidate because an
  unverified visual change would invalidate the only verified artifact.

### SSA-CI-1
- Discovered by the independent review of my first test placement under
  `tests/ci/packaging`; the repository requires a workflow caller for every CI
  suite. Fixed by moving the dependency-free suite to root discovery.
  `test_ci_suites_remain_explicitly_discoverable` passes.

### SSA-WIN-1
- Host limitation only: POSIX APIs, symlink privilege, Unix modes, CRLF and
  path separators. Not a product defect and not a supported CI platform.
