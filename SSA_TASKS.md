# SSA Task Inventory

States: `DISCOVERED`, `REPRODUCED`, `ROOT_CAUSE_CONFIRMED`, `FIX_IMPLEMENTED`,
`TEST_VERIFIED`, `BUILD_VERIFIED`, `DEVICE_VERIFIED`, `BLOCKED`,
`PLATFORM_LIMITATION`. There is no generic "done".

Source of record: `fix/ssa-84-85-86` @ `52112cb` + local component branch
`fix/ssa-88-clone-framework-closure` @ `c815cd8` (NRG-Wardog/LiveContainer,
unpublished).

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
| SSA-88-PIN | High | SSA candidate graph | Advance LiveContainer pin to the fixed commit | BLOCKED | upstream publication + macOS CI |
| SSA-88-DEVICE | High | Device | Install and launch LiveContainer2 and LiveContainer3 | BLOCKED | physical device |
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
- **Evidence:** validator REJECT→PASS; 12 controls pass.
- **Blocker:** the pin can only advance after the component commit is published
  and passes the macOS build.

### SSA-CI-1
- Discovered by the independent review of my first test placement under
  `tests/ci/packaging`; the repository requires a workflow caller for every CI
  suite. Fixed by moving the dependency-free suite to root discovery.
  `test_ci_suites_remain_explicitly_discoverable` passes.

### SSA-WIN-1
- Host limitation only: POSIX APIs, symlink privilege, Unix modes, CRLF and
  path separators. Not a product defect and not a supported CI platform.
