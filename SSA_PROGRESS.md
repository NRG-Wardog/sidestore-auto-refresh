# SSA Progress

Source commit: `fix/ssa-84-85-86` @ `def9eba` (all four workflows green; this record's documentation commit follows it).
Component branches: NRG-Wardog/LiveContainer `fix/ssa-ui-feedback-diagnostics`
@ `9a666932` (PR #7) and NRG-Wardog/SideStore `fix/ssa-ui-host-lock-integration`
@ `414674f1` (PR #5), stacked on the earlier fix branches.

## M1 - Reconnaissance
- Fast-forwarded the branch 15 commits; working tree clean.
- Mapped repository layout, docs, CI tooling and the candidate graph.
- No changes to `sources/`.

## M2 - Production state reconstruction
- Candidate pins verified for all owners; `LiveContainer` tree `56cc017d…`
  and `SideStore` tree `e5c60692…` match the graph.
- Workspace checkouts found ahead of the pins (LiveContainer, SideStore,
  LocalDevVPN); no workspace checkout was modified.
- Exact-pin worktrees created with LF bytes for all nine maintained checkouts.

## M3 - Test baseline and triage
- Initial workspace run: 1343 tests, 18 failures, 791 errors, 118 skips
  (704 errors were pin-mismatch; invalid for product judgement).
- Exact-pin LF run: 1407 tests, 16 failures, 115 errors, 177 skips.
- Final run including the new controls: 1418 tests, 15 failures, 115 errors,
  177 skips (11 controls at that time; the suite now has 12, focused run 12/12).
- Every remaining failure triaged to a host/toolchain limitation: missing
  Swift/clang/Xcode, POSIX-only APIs, symlink privilege, CRLF/text-mode writes,
  Windows path separators. No product defect was demonstrated by them.

## M4 - Historical reconciliation
- PR #87 open with a stale body naming older pins, no device evidence and an
  unchecked full-test item; PRs #83/#72 open; SideStore #3 / LiveContainer #5 open.
- v6.0.1 IPA checksum in README verified against the GitHub release asset.
- v6.0.0 provenance equals the current candidate delta baseline; v6.0.1 was
  built from a diverged lineage. `V3OperationRecoveryJournal` exists at v6.0.0,
  v6.0.1 and the candidate (whole-tree grep).

## M5 - Issue work
- #84: root cause confirmed at source level (global parent-ID replacement in
  v6.0.0/v6.0.1 vs leading-component rebase in the candidate). Device cases remain.
- #85: documented platform limitation; cold-VPN projections pass; device
  activation remains.
- #86: journal/admission/reconciliation audited; refresh projections pass;
  device recovery remains.
- #88: root cause confirmed; component fix `c815cd8`; validator added
  (`ci/packaging/clone_dependency_closure.py`), 12 controls pass, validator
  REJECT→PASS.
- New: `SSA-CI-1` (my first test placement had no workflow caller) fixed by
  moving to root discovery.

## M6 - Remote integration
- Pushed root `da4a028` and then the corrected candidate; pushed component
  branch `fix/ssa-88-clone-framework-closure` (`c815cd8`) and opened
  NRG-Wardog/LiveContainer PR #6.
- The first pushed CI run failed the source-integrity contract because the new
  product test was not registered in `ci/contracts/product-tests.json`; fixed
  in `d9ae397`.
- Advanced the LiveContainer candidate pin to `c815cd8` (tree
  `d8761758…`, `LCUtils.m` blob `fa467792…`) and rebound multitask source,
  patch-surface, presentation coverage, owner-fixes delta and the integrity
  manifest.
- LiveContainer Actions are disabled for the repository (HTTP 422 on
  dispatch), so PR #6 cannot run its own workflows. The SSA macOS native build
  compiles the full pinned graph instead.
- PR #87 body reconciled; #83 conflicts in the pin-binding chain; #72 is
  obsolete against the retired layout.

## M7 - Line-ending root cause
- Data: 787 tracked text files were `i/lf w/crlf`; none were stored CRLF.
- Added `* text=auto eol=lf`; forced a clean re-checkout; all 806 text files are
  now `w/lf` on Windows.
- `ci/contracts/integrity/verify.py` passes: 226 reviewed files and the exact
  workflow inventory.
- Regression test covers `core.autocrlf=false/true/input` and binary payloads.
- The five pin-rebound hashes were confirmed equal to their canonical LF content
  before the policy change.

## M8 - Final integration, packaged artifact and CI requalification
- Downloaded the experimental IPA from the successful native runs. Final
  artifact at head `6d2be16` (run `48185026974`): 25,107,656 bytes,
  `sha256 e8da6098160fc42d61e3ee961d014408a0f5af532fd4b81c55fb4a9c43eb5ecb`,
  matching the published `SHA256SUMS`; provenance `source_graph` equals the
  candidate pins exactly. The earlier run `48141372369` produced the same graph
  with `sha256 a6db0987…c582f43`.
- Packaged-artifact validation: 15 embedded Mach-O binaries, all thin arm64,
  every required dependency resolves (`PASS`). Emulating the real clone
  removals (`PlugIns`, `Frameworks/SideStore.framework`,
  `Frameworks/SideStoreApp.framework`) stays `PASS` with 9 binaries. Adding
  `Frameworks/SideStoreSupport.framework` is `REJECT` with unresolved
  `@rpath/SideStoreSupport.framework/SideStoreSupport` from both `LiveContainer`
  and `LiveContainerSwiftUI`, exactly matching the reported dyld crash.
- The bounded-contracts failure at `40fdccb` was one root cause: the LF
  regression test inherited `GIT_ALLOW_PROTOCOL=https`, so its local-path clone
  failed with exit 128. Reproduced as `fatal: transport 'file' not allowed`.
  `3756b84` clears only that variable for the test-owned temporary repository;
  the assertion itself is unchanged.
- Validator hardening `6d2be16`: runtime framework literals are classified per
  statement, so a multiline `dlopen` is still a hard load. 21 clone-closure
  tests pass against the exact-pin checkout.
- Pushed `6d2be16`; `Validate current repository contracts` run `48185026950`
  now **succeeds** (Linux source-integrity job and the full macOS
  bounded-contracts product suite), and native run `48185026974` for the same
  head also **succeeds** with a validated artifact.
- PR dispositions rechecked: #83 is not superseded (its portal/preservation
  projection files are absent from the candidate) but conflicts in the pin
  binding chain and needs a rebase plus native revalidation; #72 edits retired
  paths and is obsolete. Both remain for owner closure.

## M9 - Final product completion: UI, feedback, diagnostics and residual defects
- Baseline preserved: remote tag `ssa-baseline-d99141b` and its native artifact remain the rollback reference.
- Work happened in isolated worktrees from the exact pins; `sources/` was not modified.
- LiveContainer `fix/ssa-ui-feedback-diagnostics` (PR #7, head `9a666932`): per-app
  Refresh All rows and aggregates, non-authoritative monitor timeout, accessible
  cancel bound to the exact run/request, unsuppressed recovery actions,
  renewal-aware history, Error ID preservation, Refresh Manager and completed-run
  diagnostics, preview/copy/export sheet, Dynamic Type and accessibility fixes,
  translated presentation strings, and the preservation portal identity
  diagnostics ported from PR #83 onto the current lineage.
- SideStore `fix/ssa-ui-host-lock-integration` (PR #5, head `414674f1`):
  leading-component host extension identity, bounded/cancellable process lock
  with a typed retryable timeout in both the service and host copies, pre-refresh
  expiration capture, install-level notification wording and the mirrored
  manifest sanitizer.
- Candidate graph advanced to `LiveContainer 9a666932` (tree `7c2e9455…`) and
  `SideStore 414674f1` (tree `b591ada7…`); presentation coverage, patch surface,
  multitask source, owner-fixes delta, direct-fixture delta and every localization
  extension were rebound, and the integrity manifest re-reviewed.
- Verification at `def9eba`: all four workflows pass - documentation
  (`48445377302`), custom integration (`48445377476`), bounded contracts
  (`48445377308`, 20m33s) and the macOS native build (`48445377296`, 55m39s).
  The native artifact `experimental-issues-8f5f6aad…` (25,159,790 bytes,
  `sha256 9ca5d8cc…a9c5`) matches its `SHA256SUMS`; provenance `source_graph`
  equals the candidate pins; closure is `PASS` for 15 binaries and for the real
  clone removals (9 binaries), and an extra `SideStoreSupport.framework`
  removal is `REJECT` for both binaries.
- Product-path measurement (same workload, Swift 6.0.3 `-O`, Linux, median of
  five runs): before → after: 32-target manifest sanitization 495.8 → 450.0 µs,
  target diagnostic rows 286.4 → 261.3 µs, copied details 214.4 → 210.7 µs,
  terminal attempt observation 38.9 → 44.1 µs (the only structural cost: the
  terminal state now builds the per-app rows once). Device timings were not
  measured.
- PR #83: the product diagnostics were ported to the current lineage; the
  historical inverse-projection machinery no longer describes it and was not
  brought over. The one pin-independent prompt-gate commit is integrated
  (`157ab35`).
- Simulator preview: a `simulator-preview.yml` workflow is prepared, but GitHub
  only dispatches manual workflows that exist on the default branch, so it could
  not run in this session. No screenshot is claimed.

## M10 - Delivery infrastructure (product frozen at def9eba)
- Verified product and IPA preserved in a durable location: draft pre-release
  `ssa-candidate-def9eba` holds the IPA
  (`sha256 9ca5d8cc…a9c5`), `SHA256SUMS`, `provenance.json`,
  `native-receipt.json` and `candidate-preservation.json` (component pins,
  qualification run IDs, rollback tag `ssa-baseline-d99141b`). It is draft and
  marked pre-release, not a stable publication.
- Simulator preview: the workflow trigger was fixed to a labeled
  `pull_request` because GitHub only dispatches manual workflows that exist on
  the default branch. Run `48457498114` executed on the candidate branch and
  failed at the simulator build: `GeneratedDependencies/OpenSSL35/OpenSSL.xcframework`
  is produced by the native workflow's crypto pipeline, which the preview does
  not replicate. The launch step no longer suppresses failures; no screenshot
  is claimed because no simulator build or launch occurred.
- Owner acceptance guide added: [SSA_OWNER_ACCEPTANCE.md](SSA_OWNER_ACCEPTANCE.md).
- Documentation-head requalification: at `d2f1c39` and `9d3e3e4` the
  documentation, custom-integration and bounded-contracts workflows pass; the
  native runs requalify documentation-only heads and do not change the frozen
  candidate.

## M11 - Physical-device UAT remediation
- Baseline preserved: candidate `def9eba` and its IPA remain the rollback reference
  (draft pre-release `ssa-candidate-def9eba`); the UAT fixes are a new candidate.
- **UAT-02 fixed and qualified** (`LiveContainer 648681d`, `SideStore 60b1de58`,
  SSA head `9a705cd`): a validated LocalDevVPN readiness observation now reaches
  the safe message instead of degrading to "no safe underlying cause", the
  failure details keep the readiness kind, retry becomes a prerequisite action
  (Connection Settings) instead of a blind retry, and per-app rows say
  "LocalDevVPN is not connected" rather than `Failed: noVPN`.
- **UAT-01 (Spotify) not yet fixed:** the exported evidence cannot identify which
  of the five `unexpectedProfileKeys` throws occurred, and the December 17 cached
  expiration conflicts with the owner's expired observation. Required evidence
  is recorded in SSA_TASKS.md. No fix is claimed.
- **UAT-03 (LiveContainer3) not yet fixed:** `SS-INSTALL-C11` with
  `source_step=unknown` and `safe_cause=unknown`; the clone closure is already
  verified, so the packaging defect is not assumed. Required evidence is
  recorded in SSA_TASKS.md.
- **UAT-04/05 partially improved:** the readiness failure is now typed end to end
  for presentation, retry safety and recovery. The broader shared contract and
  timeline/provisioning/installation evidence fields remain open.
- Simulator preview remains blocked at the generated OpenSSL inputs; the
  existing generation pipeline is invoked, and the last run failed inside it
  (evidence retained in the workflow log).
- New artifact at `9a705cd`: 25,161,928 bytes,
  `sha256 a40856d8…de19`, provenance equal to the candidate pins, closure PASS,
  preserved in draft pre-release `ssa-candidate-9a705cd`.

## M12 - UAT diagnostics qualification
- Qualified candidate `c33353f` (PR #87): all four workflows pass - documentation
  `48742271262`, custom integration `48742271370`, bounded contracts `48742271322`,
  native build `48742271288`.
- IPA `sha256 680e5814...8ce3` (25,165,908 bytes), provenance equal to the
  candidate pins, closure PASS; preserved in draft pre-release
  `ssa-candidate-c33353f`.
- Delivered: typed VPN readiness feedback with a prerequisite action
  (SSA-UAT-2), and a distinct diagnostic token for each of the five profile
  selection rejection sites (SSA-UAT-1-DIAG), with the five explanations reviewed
  in the localization catalog.
- Not resolved: the Spotify root cause and the LiveContainer3 installation
  failure (SSA-UAT-1, SSA-UAT-3); automatic VPN activation and On Demand remain
  device/provider questions. No fix is claimed for those.

## M13 - Install evidence closure, frozen contract rebind and candidate requalification
- Protected baseline: the physically verified `0f68f92` candidate, its IPA
  (`8db6ea41…`) and every existing draft release/rollback candidate are
  preserved; Release ID `482397383` readback still carries the exact IPA. A
  duplicate draft (`482466444`, created by the old supervisor lookup) is left
  in place because releases are never deleted to resolve duplicates.
- Recurring failure class: the capacity/installation integration made
  `CombinedFailure`'s public surface name `V3InstallEvidence`, but the
  source-composed Swift harnesses did not compose that declaration, and the
  app's own evidence type stayed internal. The refresh-truth, wire-copy, portal
  and profile fixtures failed with `cannot find type 'V3InstallEvidence' in
  scope` and cascading inference errors.
- Owner repairs (never by weakening a check):
  - SideStore `708140d9` (`fix/ssa-install-evidence-closure`): the install
    evidence type is public because the public failure API carries it; the
    refresh-failure closure composes the four host declarations; the
    provisioning rebase count records the reviewed four sites.
  - LiveContainer `97f41138` (same branch name): the shared wire helper
    composes the install evidence declarations once, and the profile fixture
    extracts only the install boundary enum its pipeline handler names instead
    of appending the whole file (which duplicated the model).
- SSA rebinding: candidate graph owners/reviewed blobs/trees, presentation
  coverage, patch surface, multitask source, owner-fixes source delta,
  comprehensive-diagnostics contract, setup-state-recovery contract, Russian
  setup extension pair, initial-provider rejection pins, profile static
  closure pins and the integrity manifest.
- Local verification (Windows host plus a Swift 6.0.3 Linux container; not
  native iOS): SideStore refresh-truth contract 8/8 with real `swiftc`; wire
  service/host and profile fixtures compile with only Linux Foundation gaps;
  owner-fixes projection 5/5; Russian setup projection 6/6; repository
  integrity 11/11; current-source bindings pass against the exact-pin
  worktrees. The full Linux discovery (1496 tests) shows only container
  toolchain gaps (missing `CryptoKit`, Objective-C interop, `URLError.Code`
  optionality, `#keyPath`, `NSPredicate(format:)`), never a product defect.
- CI for `c2c95ec`: all five required workflows pass on the exact head
  (documentation `49553894306`, custom integration `49553894228`, bounded
  contracts `49553894286`, native build `49553894334`, simulator preview
  `49553916144`). The simulator evidence remains rendering-only
  (`DEGRADED_UI`, `SS-LAUNCH-C11-L12`), so the capacity and installation
  diagnostic screens are not exercised there.
- Artifact: IPA `3936973c6a0adff5e3dcf89e217a28763b456c97ac4a228e5667a7bda8f0a1e0`
  (25,330,379 bytes, artifact `experimental-issues-385a0ef6…-49553894334-1`),
  verified from the downloaded bytes; its provenance graph equals the candidate
  pins. Preserved as draft pre-release `ssa-supervisor-c2c95ec6`, immutable
  Release ID `483394441`. A duplicate draft (`483781999`) exists because the
  supervisor's release-collection lookup failed despite the existing draft; it
  is preserved, never deleted.
- Delivery: `%USERPROFILE%\Downloads\SSA-c2c95ec.ipa`, local SHA-256 and size
  re-verified after copy; Explorer opened with the file selected. The marked PR
  evidence comment (`7716262025`) was reconciled in place and read back.

## M14 - Secondary container evidence: launch-priority synchronization
- New owner evidence on `c2c95ec`: the clone capacity preflight is displayed
  (seven registered App IDs, one new main App ID required, zero extension App
  IDs, up to three available, active apps `1/3`); LiveContainer3 installed and
  its application UI launched; LiveContainer2 was intentionally not installed
  and is not classified as failed.
- Agent A (secondary container architecture, source determination): the clone
  packaging removes `PlugIns` by design (`LCUtils.m:515`), so a secondary
  container has no `LiveProcess.appex`. `LCUtils.liveProcessBundleIdentifier`
  resolves its own extension first and only guesses the primary's identifier
  for LC2 (`LCUtils.m:90-104`), while the embedded service's
  `discoverExtension()` reads the running app's own bundle and requires its
  local `PlugIns/LiveProcess.appex` (`SideStoreSupport/SideStore.swift:6021-6062`,
  main bundle from `LCBootstrap.m:967`). Cross-container reuse of the primary
  extension or routing through the primary app is therefore not established;
  locating the extension would not prove XPC ownership, authentication or
  lifecycle work across containers. The one-main-ID/zero-extension clone
  architecture is preserved and the mismatch is recorded as
  ROOT_CAUSE_CONFIRMED pending device validation. No speculative
  cross-container redesign was integrated.
- Agent B (correction, implemented at LiveContainer `08097bf9`): the install
  indicator refreshed on foreground activation while the launch priority list
  was rebuilt only on view appearance. `LCMultiLCManagementView` now owns one
  `canOpenURL` observation, passes it to both indicators and the priority
  list, and refreshes on appearance and foreground. Saved ordering is kept.
- Agent C (capacity): active apps is the sum of `requiredActiveSlots` over the
  local `InstalledApp` CoreData inventory with `UserDefaults.activeAppsLimit`
  as the free-account limit (`DeveloperServicesViewModel.swift:42-48`). It is
  a local inventory snapshot, not Apple-authoritative state; the displayed
  `1/3` can lag an installation and is presented as inventory.
- Integration: LiveContainer pin advanced to `08097bf9` with the reviewed
  blobs and tree rebound in the candidate graph, presentation coverage, patch
  surface, multitask source, owner-fixes delta and integrity manifest.
- Qualification: all five required workflows pass on `d9e165b` (documentation
  `50174742284`, custom integration `50174742273`, bounded contracts
  `50174742302`, native build `50174742252`, simulator preview `50174752280`).
  The simulator is rendering-only (`DEGRADED_UI`, `SS-LAUNCH-C11-L12`).
- Artifact: IPA `cdc8bd3ce4c9cca5f72e0f6ad2a9c893fd5140ec14834e9847c654b7a08b011a`
  (25,330,441 bytes), provenance equal to the pins, preserved in draft Release
  ID `487204182` (`ssa-supervisor-d9e165b6`) and delivered to
  `%USERPROFILE%\Downloads\SSA-d9e165b.ipa`, where the local SHA-256 and size
  were recomputed. The corrected supervisor finished with phase `DELIVERED`
  (`verified=True matrix=True checklist=True comment=updated`).

## M15 - Multi-LiveContainer closure batch (2026-12-18)
- Owner evidence: LC3 installed and launched; LC2 installation failed with
  `SS-INSTALL-C11` (`install_origin=pipeline`, `install_boundary=unknown`,
  `install_stage=pre_dispatch`, no admitted/dispatched/acknowledged mutation,
  `retry_safe=not_required`, `install_recovery=reloadStatus`, unknown source
  step and safe cause); capacity showed seven registered App IDs, one required
  main ID, zero extension IDs, up to three available and active apps `1/3`;
  the secondary container reported `SS-DISC-C01-L03`; LC3 was detected but
  absent from Launch Priority. The correlation ID exists nowhere locally, so
  the device export is the only evidence and the diagnostic gap is repaired at
  its source rather than guessed.
- Investigation: six parallel read-only agents (pipeline boundaries,
  localization, secondary startup, guest launch, capacity, install UI); one
  live ledger at `.audit/local/task-ledger.md`.
- Owner implementations:
  - LiveContainer `7a831f4a` (`fix/ssa-multi-lc-observation-sync`): one
    installation observation feeds the clone indicator and Launch Priority and
    refreshes on appearance and foreground; the install flow is single-owner
    with an immediate busy state, visible error alert, off-main package
    generation and a checked built-in handoff; positive container placement
    (`livecontainer2/3` only) gates the embedded service snapshot, mutation and
    cleanup paths and Home shows an explicit route to the primary instead of a
    false fault; the twelve install explanation/recovery strings are in the
    host catalog for en/he/ru/zh-Hans/zh-Hant.
  - SideStore `81c70f31` (`fix/ssa-install-evidence-closure`): the
    readiness/preflight preserving boundary now keeps typed evidence for a
    homogeneous install population instead of returning the raw error; and the
    install evidence type is public because the public failure API carries it.
- Determinations (source, not device): the LiveProcess extension is the
  primary app's, a clone requests it by identifier and hosts its scene, and
  cross-container authorization, app-group sharing, IPC ownership and
  lifecycle are unestablished - locating the extension is not proof. The
  active-app figure is local CoreData inventory, not Apple capacity. The guest
  launch path's three-second shared handoff has stale, duplicate and
  non-atomic consume behavior; no guest readiness is claimed from a PID, open
  call or window.
- SSA rebinding: both owner pins with every reviewed blob and tree,
  presentation coverage, patch surface, multitask source, owner-fixes delta,
  six native projection records and the integrity manifest.
- Local verification: LiveContainer capacity 7/7 (real Swift 6.0.3),
  placement 4/4, install localization regression 1/1, language suites pass,
  `swiftc -parse` clean on every edited Swift file; SideStore refresh-truth
  8/8, install diagnostics 9/9, provisioning identity composition reaches the
  Linux-only `NSPredicate(format:)` gap; SSA projection and repository suites
  41/41.
- Qualification: pending at the time of writing; the five-workflow result and
  the artifact are recorded at delivery.

## Status at M15 (2026-12-18)
- Candidate: `c2c95ec` on `fix/ssa-84-85-86`; component pins
  LiveContainer `97f41138`, SideStore `708140d9`.
- Qualification: all five required workflows pass on `c2c95ec`.
- Artifact: IPA `3936973c…a1e0` (25,330,379 bytes) preserved in draft Release
  ID `483394441`; delivered to `%USERPROFILE%\Downloads\SSA-c2c95ec.ipa`.
- Successor: LiveContainer `08097bf9` (launch-priority observation
  synchronization) is qualified at `d9e165b` and its IPA `cdc8bd3c…011a` was
  delivered to Downloads.
- Physical acceptance stays with the owner: T02, T03, T04, T05, T06 and the
  device halves of T01/T07/T10 are not transferable from CI. The original LC2
  install failure remains ROOT_CAUSE_PENDING; the new diagnostics are the
  evidence path for the next attempt.
- No merge and no stable release: PR #87 stays draft and every preserved
  release stays a draft pre-release.

## M16 - Refresh Anisette failure and Remote Mac identity (2026-12-23)
- Owner evidence on the `c1f82ab` candidate: manual refresh of LiveContainer and
  Spotify failed with `SS-SIGN-C11-S14-F21`, `source_step=certificateValidation`,
  `safe_cause=unknownSigningCause`; the certificate was present, the network
  preflight passed and no installation was dispatched.
- Findings: normal sign-in saves a Remote Mac identity that refresh reuses; it
  had no reachable reset; a refresh-time Anisette failure lost its type and was
  reported as a certificate failure (SSA-AUTH-1, SSA-AUTH-2).
- Repairs: SideStore `302c1967`, LiveContainer `26f6e991`; SSA rebound at
  `3fc36a1`, `3cf7f12`, `9f5e1c6`, `a90e4fc`. Three CI rounds found a diagnostic
  code collision, stale fixtures and two unbound source records, all corrected
  without relaxing a check.
- Upstream review and correlation: [SSA_UPSTREAM_REVIEW.md](SSA_UPSTREAM_REVIEW.md).
- Qualification of `a90e4fc`: documentation `51357081261`, custom integration
  `51357081306`, contracts `51357081312` (1,502 required tests, 0 skips), native
  build `51357081299`, simulator preview `51357071967`, all successful. The
  simulator is rendering-only (`DEGRADED_UI`).
- Artifact: IPA `bb3c8da3…4e61` (25,348,107 bytes), preserved as draft
  pre-release ID `494814161` (`ssa-supervisor-a90e4fc2`) and delivered to
  `%USERPROFILE%\Downloads\SSA-a90e4fc.ipa`. Releases `489089569` and
  `482397383` are unchanged.
- Device state: not verified. The cause of the owner's failure is unconfirmed.

## M17 - Sign-in client spelling (2026-12-23)
- Finding: Apple's sign-in address answered HTTP 503 for the `macOS;` client
  description the app sent and did not for `Mac OS X;`. Reproduced without an
  account (SSA-AUTH-6).
- Owner decision: support both, because Apple may reverse which one it blocks
  (D21).
- Repair: SideSign `b410728` sends `Mac OS X;` to the sign-in address and falls
  back to `macOS;` only on the refused opening handshake. SideStore `41c2d0df`
  moves the submodule pointer; SSA rebound at `f56d9c0`.
- Qualification of `f56d9c0`: documentation `51398143410`, custom integration
  `51398143585`, contracts `51398143337` (1,504 required tests, 0 skips), native
  build `51398143370`, simulator preview `51398179636`, all successful.
- Artifact: IPA `ba8c8edb…0117` (25,415,524 bytes), preserved as draft
  pre-release ID `495077739` (`ssa-supervisor-f56d9c07`) and delivered to
  `%USERPROFILE%\Downloads\SSA-f56d9c0.ipa`. The `a90e4fc` and `c1f82ab` files
  and releases are unchanged.
- Code size: the SideStore binary's code grew by 184,064 bytes. A rebuild of the
  previous pins differs by 256 bytes, with the same Xcode and packages, so the
  growth comes from this change. Compiler duplication at call sites is a likely
  but unconfirmed explanation.
- Device state: not verified. No real sign-in has used the new build.

## M18 - Rejected Anisette identity and library removal (2026-12-25)
- Owner evidence on `f56d9c0`: refresh failed with `SS-SIGN-C11-S14-F80-T52`
  (`anisetteRemoteInvalidResponse`), nothing dispatched; "Delete from Library"
  on the expired Spotify entry then returned an operation error. The app did not
  crash. The error text of the removal was not recorded.
- Findings: the Remote Mac server now rejects older identities with `-45061`
  (SSA-AUTH-8); removal ran the signing pipeline and needed an account, a route
  and a device connection (SSA-LIB-1). The two share the failed state the phone
  was in, not a code defect.
- Repairs: SideSign `9bc37322`, SideStore `e9198199`, LiveContainer `1153415b`.
- CI rounds: `0af0ac1` failed one new assertion, whose test context held a key
  the validator rejects, and the remote-identity wiring guard, because removal
  had been folded into the account admission. The test was corrected and the
  admitted path restored statement for statement; the guard is unchanged. The
  `06e284c` native build was cancelled because it still had the second fault.
  Both applications compiled on macOS at `0af0ac1`.
- Local checks (2026-12-25): the four new tests pass with Swift 6.0.3 on Linux.
  Full discovery on Linux, and again with a test-only stand-in for CryptoKit,
  fails the same test IDs before and after the change. Harnesses that need
  Apple frameworks or Foundation behavior, including the two extended here for
  account diagnostics and operation retry, do not compile on Linux; macOS CI ran
  them. SideStore's portable tests show no new failure.
- Qualification of `da1be1a`: documentation `51806119531`, custom integration
  `51806119599`, contracts `51806119544` (1,508 required tests, 0 skips), native
  build `51806119543`, simulator preview `51806167394`, all successful. The
  simulator run is `DEGRADED_UI`: it proves rendering only, and none of its
  screens shows the new messages.
- Artifact: IPA `dff81a6f…5f9e` (25,431,585 bytes), preserved as draft
  pre-release ID `497496980` (`ssa-supervisor-da1be1a9`) and delivered to
  `%USERPROFILE%\Downloads\SSA-da1be1a.ipa`. The `f56d9c0` file and release are
  unchanged. Compared with `f56d9c0`, no packaged file was added or removed; the
  new messages are in the binaries and their four translations are present.
- Device state: not verified.

## M19 - Install VPN step and named install failures (2026-12-25)
- Owner evidence on `da1be1a`: with LocalDevVPN off an install failed with
  `SS-CMD-C11-S36` (`noVPN`); with it on, `SS-SIGN-C11-S14-F21`
  (`unknownSigningCause` at `certificateValidation`). Nothing was dispatched in
  either. The first also showed a placeholder in place of its advice.
- Findings: SSA-VPN-1, SSA-AUTH-9 and SSA-UI-ADVICE. SSA-AUTH-9 is a gap in the
  previous repair, which named Anisette failures for refresh only.
- Repairs: SideStore `fab2ad81`, LiveContainer `3d9cb30f`. SideSign is unchanged.
- CI round 1 (`73e91ab`, SideStore `bf592068`, LiveContainer `a691e88d`):
  documentation, custom integration and contracts passed and both applications
  compiled, but native run `51823311257` failed two source-owned fixtures. The
  repair had added a condition to the reviewed retry rule, and showed the VPN
  message on the failure kind alone. Both were corrected in the product; the
  fixtures are unchanged. They had not been run locally before that push.
- Local checks of the corrected commits: both retry tests that failed in CI pass
  on Linux, and the VPN message failure reproduces on the first commit and is gone
  on the second. The full suite ran 1,507 tests with no new failing test.
- Local checks before CI round 1: on Linux with Swift 6.0.3, the new policy harness and the extended
  portal-failure harness (an install now ends `T55`) run and pass. Both need a
  local source rewrite for Linux Foundation, which CI does not use. The 51 test
  modules with known Linux failures ran on the code before this pass's repairs and
  on the new pins: 524 tests each, with the same failing entries. Fourteen modules
  that cannot be loaded by dotted name ran through discovery instead: 142 tests
  each, with the same single failure. 84 portable steps of the native workflow
  pass; the other 16 need tools or built outputs missing on this host. The VPN
  refresh fixture stops at the same case on the shipped and new code on Linux.
- CI round 2: at `f7daa10` documentation, custom integration and contracts passed
  and both applications compiled. Native run `51831652080` then failed in our log
  checker: the build tool had broken one clang note across two lines and the checker
  parsed it as a command. No IPA was produced. The checker now skips compiler
  messages, and a broken compiler command still stops the build.

## M20 - Apple's -20970 sign-in refusal (2026-12-25)
- The owner reset the Remote Mac identity and signed out, as advised for `T55`.
  Apple then refused the new sign-in with `-20970`, with Remote Mac and with
  On-Device. While signed out, refresh and install cannot work.
- Other sideloading tools report the same code from the same day. Issue #92
  records it and links the SideInstaller report.
- SideInstaller's change was reviewed before use. The part that names the app was
  taken. The part that makes new device identities until one is accepted was not.
- An account-free check from this host did not show a difference from the name, so
  the repair rests on SideInstaller's measurements and one reported sign-in.
- Pins: SideSign `d78bc15e`, SideStore `ef568628`, LiveContainer `d27410ae`.
- Local checks: on Linux with Swift 6.0.3 the sign-in request test runs and passes,
  and the full suite ran 1,509 tests with no test failing that did not fail before.
- CI at `a744910`: all four workflows passed, and native run `51839414389` produced an
  IPA whose hash, provenance and pins match. It was not handed over, because M21
  replaces it. Device state: not verified.

## M21 - Automatic retry after Apple refuses an identity (2026-12-25)
- The owner decided that sign-in tries new Remote Mac identities by itself when
  Apple answers `-29004`. This is an exception to three mission rules, limited to
  that answer. The limits are in SSA-AUTH-10.
- Until now a new identity could not replace a saved one at all, so a refused saved
  identity needed a manual reset. It is now replaced after a new one signs in.
- Pins: SideSign `8d36b786`, SideStore `00260932`, LiveContainer `55825d01`.
- Local checks: the retry tests run and pass on Linux with Swift 6.0.3, and the full
  suite ran 1,514 tests with no test failing that did not fail before. Deliberate
  faults (too many tries, retry after a proof, replacing a saved identity without
  the flag) are caught.
- The first version broke two source checks: a SideStore check no longer saw the
  sign-in call after the server choice, and a host check found a second leave
  handler in the sign-in screen. The local runs caught both before a push here.
  The product code was changed, not the checks.
- CI at `8fc1ecd`: documentation, custom integration and contracts passed and both
  applications compiled. Native run `51848610627` failed in one source check, which
  no longer saw the cancel guard and the sign-in call together. No IPA was produced.
  SideStore `00260932` keeps them together, so every try checks for Cancel first. The
  local copy of the workflow had skipped that step. It now runs all 47 commands of it,
  with the same results as `a744910`, whose native build passed.
- At `00260932` the full suite ran 1,514 tests, again with no new failing test.
- Qualification of `f58b038`: documentation `51856516313`, custom integration
  `51856516294`, contracts `51856516287` (1,518 required tests, 0 skips) and native
  build `51856516284`, all successful.
- Artifact: IPA `4c131333…9305` (25,390,883 bytes), preserved as draft pre-release ID
  `497823532` (`ssa-supervisor-f58b0386`) and delivered to
  `%USERPROFILE%\Downloads\SSA-f58b038.ipa`. The `da1be1a` and `f56d9c0` files are
  unchanged. The retry is in the binaries and its message has four translations.
- Installing it needs a sign-in in another tool, which meets the same refusals from
  Apple. iLoader has no release with a fix yet; SideInstaller 2.7.1 reports one.
- Device state: not verified.

## M22 - Reusing an identity Apple accepted (2026-12-26)
- Device result of `f58b038`: naming the app removed `-20970`. Apple then refused all
  20 new identities with `-29004`, so the sign-in failed.
- iLoader works on the owner's computer because it keeps one identity that Apple
  accepted earlier, on the same server the app uses. The app had none: the saved one
  was reset on 2026-12-25 after the server stopped taking it (`-45061`).
- Published measurements put acceptance of new identities at one in twelve on 25
  December and one in thirty-two on 26 December. Twenty tries were too few. The app
  now makes up to 200 within five minutes, keeps the first accepted one at once, and
  can start from the one iLoader uses.
- Apple's sign-in server says now and then that it is busy. The app asks again up to
  four times, except with a password proof. One such reply used to end the sign-in.
- `scripts/copy_iloader_sign_in.py` copies that one entry from the owner's computer
  to the phone over USB. It was tested against a simulated iPhone only and has not
  been run on the owner's data.
- iLoader 2.4.6 appeared on 2026-12-26 at 04:35 UTC. Its sign-in code is unchanged, but
  it now starts with the server `ani.iloader.app`, "as a temporary workaround for
  `-29004`". Cartouche had tested that server and the app's on 23 and 25 December and
  found no difference, so the app keeps its server. If the new server does not take the
  saved identity, iLoader replaces it. The copy program now stops unless iLoader uses the
  app's server, and all five guides say which server to choose. Its decision was checked
  with both real iLoader programs and synthetic data; 16 of 16 deliberate faults caught.
- Sign-in now reports five steps on screen and in plain words on top of the copied
  diagnostics.
- Pins: SideSign `9a7aee9f`, SideStore `1d1d3750`, LiveContainer `b80a629b`.
- Local checks on Linux with Swift 6.0.3: 1,527 tests ran. 60 test names fail;
  all of them failed before this change, because they need macOS. Compared error by
  error with `f58b038`, nothing is new. 84 portable workflow steps pass, and the same
  16 as before lack tools or built outputs here. The 47 commands of the native
  diagnostics step end as they do at `f58b038`, whose native build passed.
- Deliberate faults: 94 of 94 caught, among them 600 tries, a second password
  proof, a lost or never dropped identity, an identity shown as another Mac, a file
  removed before it is stored and a copy to a device this computer was not paired with.
- An independent review of the component changes found three defects: a kept identity
  that fails without an explanation blocked every later sign-in, a saved identity could
  be shown to Apple as another Mac, and a cancel just after Apple's acceptance could end
  the app. All three are repaired, and each has its own test.
- A component suite that needs AnisetteKit's sources was run with them for the first
  time here. It showed that the contract file shared by SideStore and LiveContainer
  had been changed in one of them only. Both now hold the same file.
- Two test breaks of this change were found and repaired before the push. One was
  hidden: its class failed while being set up, under the same name as an older local
  failure. The comparison now keeps the class name and compares the error texts too.
- First CI round (SSA `40f02eb`): on macOS 1,530 of 1,531 required tests passed. The
  one that failed also stopped the native build before the apps were compiled. It builds
  the account store from product files, and its list lacked the new report file. The
  product was not at fault. The list is complete now, and the test also checks what the
  store does with a report. Seven deliberate faults in that code are all noticed.
- The gap did not show locally: on Linux this test stopped at an import only macOS has,
  which hid everything after it. The local stand-in now gets past that line. With it, 52
  test names fail on Linux instead of 60, all of them known.
- Qualification of `4ead90c`: documentation `51898567641`, custom integration
  `51898567685`, contracts `51898567661` (1,531 required tests, 0 skips) and native
  build `51898567642`, all successful.
- Artifact: IPA `ac11ae79…11a2` (25,453,003 bytes), preserved as draft pre-release ID
  `498087650` (`ssa-supervisor-4ead90c7`) and delivered to
  `%USERPROFILE%\Downloads\SSA-4ead90c.ipa`. The `f58b038`, `da1be1a` and `f56d9c0` files are
  unchanged. The new parts are in the binaries and their texts have four translations.
- Simulator preview `51900584568` failed at one check. All eight screen tests and
  all picture comparisons passed. In the Hebrew setup test the simulator's extension
  service did not answer the app's start request for 33 seconds, until the test ended.
  The app still showed "Checking", which was right, and had not yet written the VPN line
  the check looks for; it writes that line when the start has ended. In nine earlier
  runs the slowest answer took 9.7 seconds. The code that sends the request is the same
  as at `da1be1a`, whose run passed. The check was not changed.
- The repeat on the same commit, run `51904705835`, passed. The same Hebrew test again
  waited 32.6 seconds for an answer, but this time it ran long enough. Over both runs 3
  of 19 starts took more than ten seconds; in the nine earlier runs none of 90 did. The
  middle value is 1.1 seconds in both groups. The program that is slow to start is
  byte-identical in the `da1be1a` and `4ead90c` files, and the code that starts it, the
  project and the screen tests did not change, so the test machines are the likely
  cause. Not proven: `da1be1a` was not run again on the same day.
- `f074d44` adds the copy program's server check, the guides and these records on the
  same pins. It passed the four workflows (documentation `51904972711`, custom
  integration `51904972558`, contracts `51904972519` with 1,533 required tests and 0
  skips, native build `51904972652`).
- Found on the way, not changed: the VPN row of the setup screen needs only local facts,
  but it waits until the embedded service has started or failed, at most 45 seconds.
- Device result (2026-12-26): the owner reports that the sign-in worked. It is the first
  reported sign-in in the app since 2026-12-25. The instructions named `4ead90c`, Remote Mac
  and no copied identity. No diagnostic text came with it, so the build and the number of
  tries are not confirmed. Refresh and install have not been reported.
- Checked on the way: iLoader #1640 says that `-29004` comes from the outdated Mac that
  Anisette servers describe. The app already sends a newer one, the same Mac Cartouche
  describes, and got `-29004` with it. Cartouche found the same share of refusals with
  another newer Mac (13 of 24, its decision 245). No change was made for it.

## M23 - Plain words when Wi-Fi, the VPN or the pairing stops something (2026-12-26)
- Device result of `4ead90c`: the owner's diagnostics now name this build, so the sign-in
  reported in M22 was made with it. An install with LocalDevVPN off opened LocalDevVPN by
  itself and went on after the return. The error showed for a moment first.
- Without Wi-Fi the same screen said only that "SideStore did not start the installation".
  The reason, `refresh_failure_kind=noConnection`, was in the technical details. The owner
  asked for messages a person can act on, for links, and for steps through the whole process.
- An install, an update or a refresh now shows its steps while it runs and marks where it
  stopped. Seven connection problems are named in plain words, with what to do in order: no
  Wi-Fi, VPN app missing, VPN off, VPN on but not working, pairing file missing, pairing
  file not accepted, SideStore not ready. While LocalDevVPN opens, the steps stay on the
  screen instead of the error. Every text has five languages.
- LocalDevVPN left the App Store around 9 December 2026. Its page is dead, so the app links
  to WireGuard, which SideStore supports as the alternative, and to a new VPN guide in the
  five READMEs. The WireGuard way was checked in the source only. It has never been tried
  on a device with this app, and the guide says so.
- The guide's link opens the section only when the default branch has it. That update waits
  for the owner. Until then the link opens the top of the README.
- Found by the component's own tests: the first version offered "Try Again" also where the
  app's own rule blocks a retry, for example after a refresh whose answer got lost. The help
  now asks that rule first, and a blocked retry stays blocked.
- Found on the way: two "keep the app open" notices at the same time could let the phone lock
  too early, or keep its screen on for good. One counter now serves all of them.
- Two of our own checks depended on the test machine and are repaired (SSA-CI-8). One of them
  is the reason why contracts run `51941734095` of `5222b41` failed. Native build
  `51941734092` of the same commit ended because GitHub lost its Mac runner. That commit only
  changed records; its pins are those of `f074d44`, which passed all four workflows.
- Pins: LiveContainer `58c7288c`. SideStore and SideSign are unchanged.
- Local checks on Linux with Swift 6.0.3: 1,537 tests ran. 52 test names fail, all of
  them known, because they need macOS. One more, the staged-file check, failed by chance and
  passes since its repair. Nothing else is new.
- The 16 refresh truth suites, the setup recovery step and the portable steps of the native
  workflow (84 pass, 16 lack tools or built outputs here) end as they do at `4ead90c`.
- The changed screens cannot be compiled here. They were checked for types against stand-ins
  for Apple's SwiftUI. That is not a build: the native build must still pass on macOS.
- Deliberate faults: 57 of 57 caught, among them no Wi-Fi called a VPN problem, a link to
  an app that is not installed, a blocked retry that opens and a step shown as done too
  early. The first round missed one, a time-out of a later step read as "not ready". The
  code was right, the test did not feed it in; it does now.
- An independent review of the change was still running at this commit. It found nine
  problems, see M24.
- CI, native build and device state: not verified at this commit. The native build failed,
  see M24.

## M24 - "Completed" only when this device confirms it (2026-12-26)
- The review of M23 found nine problems. Each was checked in the source and is repaired in
  LiveContainer `6acbe6ab`:
  - An app from a link or a shared file, and a refresh of one app, ended with a green
    "Completed" also when nothing had confirmed the result. A good first install ended with
    "Renewal not confirmed", because it has no earlier expiration date to compare with.
    `4ead90c` has both, too. "Completed" now needs the profile and the certificate that this
    device read back; anything else says that the result is not confirmed (SSA-FB-2).
  - With the VPN off, the app could say that the VPN is on but does not work, because iOS
    keeps tunnels of its own. It now looks for a connected VPN itself.
  - Refresh All and the Setup Assistant told people who use WireGuard to get a VPN app.
  - Some steps ended with "tap Try Again" where that button was not shown. "Check Wi-Fi and
    the VPN" could be ticked too early. "Pairing file not accepted" never appeared. A screen
    reconnected to an earlier operation offered a new try that could only fail.
- The review found no way in which the help opens a retry that the app's own rule blocks.
- A new test runs the real end of an operation with the service's own replies. It found one
  more case: a link install without an answer said "completed, but SideStore has not
  confirmed that its backend session settled". It now says that the result could not be
  confirmed.
- `9adce95`, the commit of M23, did not pass its native build. Both reasons were in the
  change, and the local checks had missed them (SSA-CI-9):
  - The connection guide lacked `import SideStoreSupport`. The local type check had put all
    files into one module, which hides that. It now keeps each file's own imports.
  - The native build demands a fixed list of the component's test cases, and the new cases
    were not on it. The list has 163 names now, before 118: 45 added, none removed or moved.
- The local copy of the CI steps found one more of that kind before the push: the setup step
  has its own list of texts, and one new text was not on it. Tests that run on every
  computer now find each of these mistakes at once.
- The documentation, custom integration and contracts workflows passed at `9adce95`. The
  contracts run also passed the repaired check of SSA-CI-8 on macOS. The simulator preview
  failed for the missing import.
- Pins: LiveContainer `6acbe6ab`. SideStore and SideSign are unchanged.
- Local checks on Linux with Swift 6.0.3: the full run was still in progress at this commit.
  The component's own tests end as they did at `b80a629b` in all 41 files. The texts are
  complete in five languages.
- The 16 refresh truth suites, judged by the native build's own rule, the setup recovery
  step and the portable steps of the native workflow (84 pass, 16 lack tools or built outputs
  here) end as they do at `4ead90c`. The 111 VPN recovery cases of the native build pass, the
  changed hand-off to LocalDevVPN among them.
- Deliberate faults: 120 of 120 noticed in the rules and the screens, 12 of 12 in the type
  check and 12 of 12 in the lists. One more was the same rule written differently and was
  taken out.
- CI, native build and device state: not verified at this commit. CI ran afterwards, see M25.

## M25 - WireGuard for new users, without switching it on by hand (2026-12-26)
- Apple removed LocalDevVPN from the App Store, as its developer writes. The owner wants
  WireGuard suggested to new users, and asked whether an install or a refresh can switch it
  on like LocalDevVPN (SSA-FB-3).
- This app cannot do that. The newest WireGuard (1.0.16, from 2023) has no link and no
  Shortcuts action, so no other app can reach its switch. This was read in its public source.
- WireGuard can do it itself. With On-Demand Activation for Wi-Fi, iOS turns the tunnel on
  whenever the device uses Wi-Fi. The guide has this step now, in five languages, with the
  names that the WireGuard app shows. Only SideStore's own address goes through the tunnel,
  so the internet traffic of the device does not.
- LiveContainer `de72dca3`:
  - An install or Refresh All that stopped because no VPN was on goes on by itself once one
    is on, whichever app the VPN belongs to. It is Try Again without the tap: once for each
    tap, only while this app is in front, for ten minutes at most, and every check runs again.
    An install still opens LocalDevVPN a second time only after a tap.
  - When a VPN is on but does not work, people without LocalDevVPN also read that WireGuard
    EMP must be on, and that closing and opening the app starts its helper again. After a long
    pause iOS can stop that helper; SideStore knows this as issue 1839.
- The front page of the repository still sent new users to LocalDevVPN, with a link that no
  longer opens. PR #93 replaces that with this guide. It waits for the owner's yes; until
  then, the guide link in the app opens the top of the page.
- With the owner's yes, issue #92 now says that build `4ead90c` signed in on a real iPhone.
- CI at `445c03a` (M24): the documentation, custom integration and contracts workflows and
  the simulator preview passed; contracts with 1,546 required tests, none skipped. The native
  build passed every step and then could not save its result, because GitHub's machine did not
  find GitHub's storage. It was started again without a change.
- Pins: LiveContainer `de72dca3`. SideStore and SideSign are unchanged.
- Local checks on Linux with Swift 6.0.3: the full run was repeated after the push. The
  run before it, on an unpublished version of this change, ran 1,544 tests and found one new
  failure: the app could open LocalDevVPN a second time without a tap. That is repaired in
  this commit. The component's own tests end as they did at `b80a629b` in all 41 files. The
  texts are complete in five languages.
- The 16 refresh truth suites, judged by the native build's own rule, and the portable steps
  of the native workflow (84 pass, 16 lack tools or built outputs here) end as they do at
  `445c03a`. The 111 VPN recovery cases of the native build pass.
- Deliberate faults: 37 of 37 noticed in the new behaviour, 18 of 18 in the type check of
  the new code.
- One check of PR #93 fails, and not because of the page: the contracts check on `main` reads
  the files of every branch and does not know a newer file of this one. Any change to `main`
  meets it until this branch is merged.
- Not proven: nobody has tried WireGuard with this app on a real iPhone.
- CI, native build and device state: not verified at this commit. CI ran afterwards, see M26.

## M26 - The app says how WireGuard turns on by itself (2026-12-26)
- With the owner's yes, the VPN guide is on the front page of the repository: PR #93 is merged
  as `3a5397d`. The help link in the app now opens its VPN section. `main` accepts only signed
  commits, so the same commit was made again through GitHub, which signs it; no rule was
  passed over. Taking `main` into this branch changed no file of it.
- The contracts check on `main` fails, as M25 said it would: one of its 1,452 tests, about a
  newer file of this branch. It is not about the page.
- The owner asked that the app suggests On-Demand Activation in the first setup to people who
  use WireGuard (SSA-FB-4). Until now only the guide on GitHub said so.
- LiveContainer `9a2da5a2`:
  - A short tip names the option and where to find it, in the words that the WireGuard app
    shows in each language. It is in the setup guide and on the Connection page when
    LocalDevVPN is not on the device or the WireGuard EMP switch is on, next to that switch
    while it is on, and with "VPN app needed" when an install or a refresh stops. People who
    only use LocalDevVPN do not see it.
  - The WireGuard EMP switch now says that the app must be closed and opened after a change,
    as SideStore's own settings do. The setup guide names the switch as well.
  - Found on the way: without LocalDevVPN on the device, the setup guide still said "Enable
    LocalDevVPN", an app that new users cannot get. It now says "VPN app needed", or what to
    check when another VPN is on. With LocalDevVPN on the device, nothing changed there.
- The app can only suggest it. It cannot set that option, and cannot see whether it is on.
- CI at `9a51d9d` (M25): the documentation, custom integration and contracts workflows and the
  simulator preview passed; contracts with 1,548 required tests, none skipped. The
  native build had passed its test steps and was still compiling at this commit.
- Pins: LiveContainer `9a2da5a2`. SideStore and SideSign are unchanged.
- Local checks on Linux with Swift 6.0.3: the version before the last addition,
  the tip for people who have both VPN apps, ran all 1,545 tests with no new failing one.
  The 51 that need macOS and the 22 skips are the same as before. The run of this exact
  commit was still going on.
- The component's own tests end as they did at `b80a629b` in all 41 files, and the texts are
  complete in five languages. The 16 refresh truth suites, judged by the native build's own
  rule, and the portable steps of the native workflow (84 pass, 16 lack tools or built outputs
  here) end as they do at `9a51d9d`. The 111 VPN recovery cases of the native build pass.
- Deliberate faults: 32 of 32 noticed in the new behaviour.
- Not proven: nobody has tried WireGuard with this app on a real iPhone.
- CI, native build and device state: not verified at this commit.
- Qualification of `b24be29`: documentation `51985056632`, custom integration
  `51985056574`, contracts `51985056580` (1,549 required tests, 0 skips) and native
  build `51985056514`, all successful. The simulator preview
  `51985053740` passed as well.
- The full local run of the exact commits: 1,545 tests, no new failing one. The 51 that need
  macOS and the 22 skips are the same as before.
- The native build `51978121838` of `9a51d9d` (M25) ended successfully, too. Its IPA was not
  delivered, because this version followed.
- Artifact: IPA `58d93ad4…4b9c` (25,502,854 bytes), preserved as draft pre-release ID
  `498746991` (`ssa-supervisor-b24be296`) and delivered to
  `%USERPROFILE%\Downloads\SSA-b24be29.ipa`. The `4ead90c` file and the older ones are
  unchanged. The new parts are in the binaries, their texts have four translations, and the
  app may ask iOS whether LocalDevVPN is installed.
- Device state: not verified.

## M27 - Every message can be read, and the operation screen can always be closed (2026-12-26)
- A temporary version of the simulator preview took pictures of the new help, in English,
  Hebrew, Russian and Chinese and with very large text (runs `51987883786`, `52006529467`,
  `52014466340` and `52022145514`; its branches are deleted). The pictures, a reading of the
  code and new tests showed flaws that `b24be29` and the versions before it have.
- LiveContainer `26d3c912`:
  - The operation screen could not be closed after "I checked" when the device gave no clear
    answer about an installation (SSA-FB-5). SideStore keeps answering "unknown" then, so the
    screen stayed locked until the app was force-quit. The check now closes it, as soon as
    SideStore accepted the check and nothing runs any more. The result stays "not confirmed",
    and nothing is repeated by itself.
  - Failure texts that name an action or a step without words were shown as "Some details are
    unavailable in the selected language.", in English too: 646 lines in English and Hebrew
    together (SSA-FB-6). All of them can be read now, in the five languages. A failure without a
    known cause says so in plain words, and what to do next. 120 messages that named parts inside
    the app, such as "device transport heartbeat" or "retryability unknown", say what happened.
  - The question that SideStore asks for every app with extensions, such as a widget or a share
    button, was shown as "Some details are unavailable in the selected language." too, and so were
    the question after it, the one about another iOS version, both messages of the Anisette page
    and two lines of the refresh history (SSA-FB-10). They say now what each button does.
  - Error alerts never showed "What you can do" and the advice below it, because iOS shows only
    the first text of an alert (SSA-FB-9). Both are one text now.
  - The result of Refresh All, app by app and with its dates, was English in every language,
    and VoiceOver did not read the dates (SSA-FB-7).
  - Small things on the screen: the direction of Hebrew lines that start with an English name and
    of lists inside a Hebrew sentence, arrows that did not follow the direction or were drawn
    twice, breaks inside "Wi-Fi" and inside words at very large text, and cut-off reasons and
    dates in the list of Refresh All (SSA-FB-8).
  - "Stopped here" could stand at a step before the one that failed (SSA-FB-12).
  - An action that was cancelled right at the start said "Tap Retry" without a Retry button
    (SSA-FB-13).
  - Pages that open over another one, such as the setup and the screen of an installation, had
    Hebrew words but ran from left to right when the phone itself has another language
    (SSA-FB-14).
  - Found and left open: the alert before a second LiveContainer is installed is English only
    (SSA-FB-11).
- Not changed: when a retry is allowed, what counts as a confirmed result, and every check of
  accounts, certificates and profiles.
- Pins: LiveContainer `26d3c912`. SideStore and SideSign are unchanged.
- Local checks on Linux with Swift 6.0.3: 1,557 tests ran
  against the exact commits, no new failing one. The 51 that need macOS and the 22 skips are
  the same as before.
- The component's own tests end as they did at `b80a629b` in all 41 files. The 16 refresh truth
  suites, judged by the native build's own rule, and the portable steps of the native workflow
  (84 pass, 16 lack tools or built outputs here) end as they do at `b24be29`.
- Deliberate faults: 114 of 114 noticed at `91c14e09`, the 3 for SSA-FB-13 at `4cdfde50`, the 5 for
  SSA-FB-14 at `ac921dd1` and the 3 for the setup check at `26d3c912`. The 4 unchanged controls pass.
- First push `a4b4a775` (LiveContainer `4cdfde50`), not built:
  - Its contracts run `52030008116` failed in one of 1,559 tests, a new one. Apple systems put two
    invisible marks around a value inside a Hebrew sentence, Linux does not, and the test did not
    expect them. The app was right. The test now compares without the marks; an imitation of them
    on Linux shows the failure before and none after.
  - Its native build `52030008102` compiled both apps, but one check failed, so there is no IPA.
    Five messages of the setup have plainer words in this version, and the check that runs the
    actual setup texts still wanted the old ones. The new words are intended, so the check now
    knows these five pairs (LiveContainer `26d3c912`; the app itself is the one of `ac921dd1`). It reads
    them from the app's own list and fails for one more, one less, other words or a missing
    translation. The local run on Linux had stopped before this check, because other parts of
    it need a Mac. It is one of the product tests now, and those run on Linux too.
  - Its simulator run `52030003965` passed, and its picture of the Hebrew setup showed SSA-FB-14.
- CI, native build and device state: not verified at this commit.
- Qualification of `9bfd2ca`: documentation `52037724385`, custom integration
  `52037724312`, contracts `52037724361` (1,561 required tests, 0 skips) and native
  build `52037724364`, all successful. The manual simulator
  run `52037719097` passed too: its picture of the Hebrew setup runs from right to left, and
  the other pictures are as before.
- Artifact: IPA `3ca2e4cb…d20a` (25,578,946 bytes), preserved as draft pre-release ID
  `499096029` (`ssa-supervisor-9bfd2ca4`) and delivered to
  `%USERPROFILE%\Downloads\SSA-9bfd2ca.ipa`. The `b24be29` file and the older ones are
  unchanged. The new parts are in the binaries, and their texts have four translations.
- Device state: not verified.

## M28 - Signing in with On-Device, and a LiveContainer2 without apps (2026-12-27)
- Two reports from the owner's iPhone:
  - Build `4ead90c`: a sign-in with On-Device Anisette ends with `-22410` (SSA-AUTH-11). A
    sign-in with Remote Mac works. A refresh works while the On-Device switch is on. New expiry
    dates were not mentioned.
  - LiveContainer2 was installed and opens, and its list of apps is empty (SSA-MLC-9). The
    picture does not show which build it is.
- What that means:
  - Apple refused the On-Device data at the first request, before the password was used. Public
    reports tie `-22410` to data that is shown as another Mac than the one it was made as. The
    library makes On-Device data as `macOS;`, and since `f56d9c0` the app says `Mac OS X;` at the
    sign-in, because Apple blocks the other spelling there. That this is the cause here is
    inferred, not proven: the saved data does not say as which Mac it was made.
  - The refresh does not show that On-Device works. After a sign-in with Remote Mac, every
    refresh uses the Remote Mac identity, whatever the switch says (SSA-AUTH-5). Health names the
    source under "Sign-in Anisette".
  - An empty LiveContainer2 is intended: it opens only the apps that are shared with it. The app
    did not say so.
- SideStore `b2a4eadb` and LiveContainer `98e825fa`:
  - `-22410` has its own message and code (`A19`) instead of "unknown": Apple did not accept the
    sign-in data, and the password is not the problem. After On-Device the page offers "Sign In
    with Remote Mac", which starts a normal sign-in. Nothing is switched by itself.
  - "Try providers in order" goes on when Apple refuses On-Device before the password is used.
    Until now it stopped there.
  - Both On-Device switches say that a normal sign-in, and the refreshes after it, use Remote Mac.
  - The pages of LiveContainer2 say what it is for and how an app gets into it, with the names of
    the buttons to tap. SideStore's buttons, which cannot work there, are gone. "Multiple
    LiveContainers" has the same steps. All of it is in the five languages.
  - LiveContainer2 looks for shared apps again when it comes back to the front. Until now it read
    the folder only when it started. An app keeps the data folder that the other LiveContainer
    gave it.
  - Found on the way, High: LiveContainer2 ran the whole refresh scheduler on the store that it
    shares with the first LiveContainer (SSA-MLC-8). Opening it could report a running refresh of
    the first one as interrupted, and plan runs that cannot work. It leaves that store alone now.
- Left out on purpose (D25): no advice to reset the On-Device data, because Apple refuses new
  On-Device data at the moment; no made-up serial number; no guess how the data was made.
- LiveContainer2 is a copy of the app. An update of the first LiveContainer does not change it: it
  has to be installed again under Settings, Multiple LiveContainers.
- Pins: LiveContainer `98e825fa`, SideStore `b2a4eadb`. SideSign is unchanged.
- Local checks on Linux with Swift 6.0.3: 1,568 tests ran
  against the exact commits, no new failing one. The 51 that need macOS and the 22 skips are
  the same as before. In a first run three more failed: test programs that copy single
  functions out of the app did not know the new ones. They know them now, and also try the
  new behaviour.
- The component's own tests end as before in 40 of 41 files. The last one, about the pages of
  LiveContainer2, failed since `b80a629b` and passes now. The 16 refresh truth suites, judged by
  the native build's own rule, end as at `9bfd2ca`.
- The portable steps of the native workflow: 84 pass, 16 lack tools or built outputs here, the
  same as before. One of them found that the list of files which a check reads lacked a file
  of SideSign. The list names it now. The native build would have stopped there.
- Deliberate faults: 12 of 12 noticed in the scheduler, 26 of 26 in the pages and the list of
  LiveContainer2, 29 of 29 in the sign-in.
- A temporary version of the simulator preview took 119 pictures of the new pages and messages,
  in the five languages and with very large text (run `52131038036`; its branches are deleted).
  They show what they should. One of its tests puts an app into the shared folder while
  LiveContainer2 is in the background: the app is in the list after the return, and gone after
  it was taken back. Dark mode was not seen, because the pictures for it came out light. Two
  older flaws of texts were found (SSA-FB-15).
- CI, native build and device state: not verified at this commit.
- Qualification of `44886f0`: documentation `52135869387`, custom integration
  `52135869375`, contracts `52135869357` (1,572 required tests, 0 skips) and native
  build `52135869378`, all successful. The manual simulator
  run `52135867652` passed too: 8 tests. Its pictures were looked at, and the eight main ones show
  no visible difference from those of `9bfd2ca`. The pages of LiveContainer2 are not among them;
  they were seen in the temporary preview.
- Artifact: IPA `929e44e9…6f69` (25,598,617 bytes), preserved as draft pre-release ID
  `499803032` (`ssa-supervisor-44886f03`) and delivered to
  `%USERPROFILE%\Downloads\SSA-44886f0.ipa`. The `9bfd2ca` file and the older ones are
  unchanged. The new parts are in the binaries, and their texts have four translations.
- LiveContainer2 on the owner's iPhone, 2026-12-27: after the steps for sharing an app the
  owner reports "LC2 works!". That is the copy from before this version. Whether two apps were
  open side by side was not said.
- Refresh on the owner's iPhone: asked whether the apps showed a new expiry date after the last
  refresh, the owner answers yes (2026-12-27). This is the first report of it. The build is most
  likely `4ead90c`, the one in the owner's report of the same day. With it the recovery of
  SSA-AUTH-8 is complete: identity reset, new sign-in, refresh. Whether it was Refresh All, how
  many apps it was, and a refresh that starts by itself were not mentioned.
- Issue #92, with the owner's yes: its last item is split. The sign-in with Remote Mac is ticked,
  the one with On-Device stays open.
- Device state of `44886f0`: not verified.

## M29 - Automatic refresh at night (2026-12-27)
- Automatic refresh was the last step that nobody had ever reported from a device. Before asking
  the owner for a night with it, the whole path was read, and the app's own scheduler was run
  with doubles for iOS. It could not work: iOS was told "finished" while the refresh was still
  running (SSA-AUTO-1). The owner was asked not to test it with `44886f0` or older.
- More faults of the same path were found and repaired in LiveContainer `2694f0ac`:
  - Opening an app cut off a refresh that had just started by itself, and automatic refresh
    stayed paused after that (SSA-AUTO-2).
  - The plan warned in every cycle, left out the night before a morning target and stopped after
    three failed tries (SSA-AUTO-3).
  - One app inside LiveContainer with an invalid signature made every refresh count as failed
    (SSA-AUTO-4).
- The refresh page, Home and the history say in plain words, in the five languages, what
  automatic refresh is doing, what it waits for and what it needs at night (SSA-AUTO-5).
- SideStore and SideSign are unchanged. SideStore's own time limit in the background is a
  possible further obstacle. Nothing proves it, so it was not touched (D30). The app now writes
  down how long each run took.
- Pictures of the new page in the five languages showed two flaws, which are repaired: entries of
  the history in two narrow columns, cut off in Russian, and a Hebrew sentence that ran from
  left to right. The repaired places were seen in a second
  set of 68 pictures, run `52168495326`.
- An independent reader checked the scheduler change and had twelve points. Two were faults of
  the change itself: a task that arrived after the other refresh had sent something still
  answered at once, and a result that had just arrived was thrown away when iOS took its time
  back. Ten are repaired, among them SSA-AUTO-4. Two are left: the question is not asked on
  iOS 17.0 to 17.3 for an app with JIT and a window, and Home's diagnostics name the apps of a
  finished Refresh All, which SSA-UI-3 wanted.
- Pins: LiveContainer `2694f0ac`; SideStore `b2a4eadb` and SideSign `9a7aee9f` as before.
- Local checks on Linux with Swift 6.0.3: 1,573 tests ran against the exact
  commits, no new failing one. The 51 that need macOS and the 22 skips are the same as before.
  In a first run two more failed: they still described the old alarm and the old way in which
  Home starts a refresh. They describe the reviewed ones now.
- The component's own tests and the 16 refresh truth suites end as at `44886f0`. The portable
  steps of the native workflow: 84 pass, 16 lack tools or built outputs here, the same as
  before.
- Deliberate faults: 72 of 72 noticed in the scheduler, the plan and the page. One of them had first
  shown a fault of the change itself: a refresh that ended at the same moment as iOS's time
  stayed "running" for ever. It is repaired. After the pictures, 8 of 8 in the page and its
  texts.
- CI, native build and device state: not verified at this commit.
- Qualification of `ff9ec9c`: documentation `52170257335`, custom integration
  `52170257300`, contracts `52170257282` (1,577 required tests, 0 skips) and native
  build `52170257317`, all successful.
- The manual simulator run `52170265710` failed in all three attempts, each time in one check:
  the setup page had not shown the state of the VPN when the log ended. Its eight UI tests passed
  each time. The page waited for SideStore, and the process of SideStore started 10.5 seconds
  after it was asked for, or had not started when the log ended 11 and 14 seconds after that.
  - The same code passed this check in two more runs (`52182755152`, `52182763878`), with starts
    of 0.2 seconds. The second run failed elsewhere: the test tool could not get hold of the app
    in time.
  - `44886f0` passed it three times (`52178258290`, `52182750650`, `52182759306`). In the last run
    the start took 3.5 seconds, and a test failed because SideStore's alert came late.
  - Four of these five runs kept the log of the system too. In the slow start, 3.44 of the 3.5
    seconds passed after the system had created the process and before it ran. No code of the app
    runs in that time. The three failed attempts have no such log.
  - Two readings of the change, one of them independent, found no cause in the app. So few runs
    cannot exclude an effect. M30 looks for the VPN before it waits for SideStore, and the
    simulator run keeps the log of the system from now on.
- Artifact: IPA `c71d6970…4638` (25,660,665 bytes), preserved as draft pre-release ID
  `500061708` (`ssa-supervisor-ff9ec9c2`). The new parts are in the binaries, and their texts have
  four translations.
- `ff9ec9c` was not given to the owner. M30 replaces it, so that they install and test one version
  (D32).
- Device state of `ff9ec9c`: not verified.

## M30 - What went wrong, on every page (2026-12-28)
- While `ff9ec9c` was being built, the texts of failures were checked further, because the owner
  had asked for feedback that is easy to understand.
  - Many pages showed only the advice for a failure. They say first what went wrong now
    (SSA-FB-17).
  - A longer test found four messages of the sign-in page that no language had words for
    (SSA-FB-16).
  - The question before a second LiveContainer is installed was partly English in every language.
    It says in plain words how many App IDs are needed and left (SSA-FB-11).
  - A switch of the Anisette servers read like one for the screen, two buttons had only an English
    name for VoiceOver, and four older Hebrew sentences ran from left to right (SSA-FB-15).
- LiveContainer tells when LiveContainer2 may be from an earlier version (SSA-MLC-10).
- The setup page shows the state of the VPN at once (SSA-FB-18).
- An independent reader checked the change before it was built and found three faults and three
  smaller points. All are repaired: a LiveContainer2 that nobody had opened yet was called an
  older one, the refresh page named LiveContainer2 where LiveContainer3 was meant, people with a
  paid account read "Active apps: 0" (SSA-FB-19), the row of the VPN changed for a moment without
  Wi-Fi, one failure was told twice on the sign-in page, and some error IDs stood between the
  problem and the advice.
- Nothing changed in signing in, signing, installing or the refresh itself.
- Pins: LiveContainer `cc58a5ec`, SideStore `0493ed8a`. SideSign is unchanged.
- Local checks on Linux with Swift 6.0.3: 1,577 tests ran against the exact
  commits, no new failing one. The 51 that need macOS and the 22 skips are the same as before. The
  component's own tests, the 16 refresh truth suites and the portable steps of the native
  workflow end as at `ff9ec9c`.
- Deliberate faults: 17 of 17 noticed before the review, 21 of 21 after its repairs.
- A temporary version of the simulator preview took 65 pictures of the changed pages in the five
  languages and with very large text (run `52176418762`; its branches are deleted). They show what
  they should. They also showed the same message twice on the page of the Anisette servers;
  it is shown once now. The pictures are from before the review.
- The new rule for messages of several lines was compared with the old one: the 1,318 messages
  that existed before look the same in the five languages. Without the rule, 390 of the new ones
  would have lost their words.
- CI, native build and device state: not verified at this commit.
- After the review, 69 more pictures (run `52190795775`; its branches are deleted) show the changed pages
  in the five languages and with very large text: both notices about another LiveContainer, the step
  on the refresh page, and three failures on the sign-in page. They show what they should.
- Qualification of `0cfa26b`: documentation `52192801842`, custom integration
  `52192801847`, contracts `52192801825` (1,581 required tests, 0 skips) and native
  build `52192801820`, all successful.
- The manual simulator run `52192817425` passed, and so did two more of the same commit
  (`52192821204`, `52192825392`). Where `ff9ec9c` had been slow, the process of SideStore started
  after 0.2, 1.5 and 0.2 seconds, and 1.44 of the 1.5 seconds passed in the system again.
- Two open questions about the night (SSA-AUTO-DEVICE) were measured in the simulator with iOS 26.2.
  A small program asked iOS for time as SideStore does, in the same kind of process, while
  LiveContainer was in the background (runs `52195121921` and `52199348796`; never merged):
  - iOS started the process from the background in four of four cases.
  - While LiveContainer had time, the process had no limit. It still ran after 76 seconds, and the
    half minute after which SideStore stops had not begun to count.
  - Once the time of LiveContainer itself was over, the process had about 30 seconds more. Then the
    limit ended it, before iOS could suspend it in the middle of something. So the limit stays (D33).
  - What counts at night is how long iOS lets LiveContainer run. A simulator cannot show that.
- Artifact: IPA `98685bbd…e1c8` (25,670,735 bytes), preserved as draft pre-release ID
  `500197948` (`ssa-supervisor-0cfa26b4`) and delivered to
  `%USERPROFILE%\Downloads\SSA-0cfa26b.ipa`. The `44886f0` file and the older ones are
  unchanged. The new parts are in the binaries, and their texts have four translations.
- Device state of `0cfa26b`: not verified.

## M31 - Plain words for signing in (2026-12-28)
- The pictures of M30 showed that the sign-in page says first what went wrong, but still in
  technical words. The app has 68 plain sentences for 84 of these now (SSA-FB-20).
- Nothing else changed. The pin is LiveContainer `3a56f3be`.
- Local checks on Linux with Swift 6.0.3: 1,577 tests ran against the exact commits, no new
  failing one. The 51 that need macOS and the 22 skips are the same as before. Deliberate faults:
  5 of 5 noticed.
- CI, native build and device state: not verified at this commit.
- Qualification of `fcc42d1`: documentation `52205319374`, custom integration
  `52205319321`, contracts `52205319351` (1,581 required tests, 0 skips), native
  build `52205319400` and simulator run `52205323511`, all successful.
- Artifact: IPA `77b71309…9435` (25,689,069 bytes), preserved as draft pre-release ID
  `500277073` (`ssa-supervisor-fcc42d1e`) and delivered to
  `%USERPROFILE%\Downloads\SSA-fcc42d1.ipa`. The `0cfa26b` file and the older ones are
  unchanged. All 188 new texts since `44886f0` have four translations in it.
- In that simulator run the process of SideStore needed 8.8 seconds to start, and 8.74 of them passed
  in the system. This is the first long one that has a log of the system. The setup page showed the
  state of the VPN all the same (SSA-FB-18).
- The plan for the owner has one step more: a refresh by hand in the evening, so that the next
  automatic one falls into the middle of the night.
- It was ready before the owner had reported on `0cfa26b`, so the night is planned with this one.
  A night with `0cfa26b` counts as well.
- Device state of `fcc42d1`: not verified.

## M32 - The owner's result, and a draft of release 6.0.2 (2026-12-28)
- The owner reports that the four daytime steps work, which are steps 1 to 5 of the plan in
  SSA_OWNER_ACCEPTANCE.md: installed over the earlier version with iLoader, Refresh All,
  LiveContainer2 installed again and opened, automatic refresh turned on.
- The report names no build and has no diagnostics. The build follows from step 1, the installation
  of `fcc42d1`. The evening, the night and the morning (steps 6 to 10) are open.
- The owner asked for a draft of release 6.0.2. It exists as release ID `500844483`, tag name
  `v6.0.2`, and it is not published. GitHub creates the tag only when it is published. The public
  release is still `v6.0.1`.
- Its IPA is the unchanged file of native build `52205319400`, under the name
  `LiveContainer-SideStore-v6.0.2.ipa`. It points to `fcc42d1`, the commit that was built and tested
  (D34). The files were read back from GitHub and are the same.
- Its notes say what is not confirmed: the night, apps with extensions (#84), #90, #91 and WireGuard.
- What has to happen before it is published is in SSA_RELEASE_GATES.md.
- The owner wants no co-author lines in commits. New commits have none, and the tag of 6.0.2 will go to
  a new commit on `main` without one (D35).
- The draft pre-releases with test builds ("SSA experimental candidate ...") were removed from GitHub at
  the owner's request: 21 of them, two more were gone already. Where this file and SSA_EVIDENCE.json name
  one of them, the numbers and checksums are history, and the file is no longer there.

## M33 - Release 6.0.2 goes public (2026-12-28)
- The owner wrote "make the last draft publish" and "merge all the branchs to main that releted". That is
  the yes that was missing. The result of a night was not there yet, and the notes say so (D36).
- This commit brings the work of #87 to `main` as one signed change, together with the front pages for
  6.0.2. The tag `v6.0.2` names this commit, and the release is made public right after it. This file was
  written before that, so it does not say how it went.
- The IPA is still the file that was built from `fcc42d1` and tested by the owner. What differs between
  `fcc42d1` and this commit is listed in SSA_RELEASE_GATES.md. The native build uses none of it.
- The other branches do not belong to 6.0.2. What #72 removes is gone already. #83 and
  `validation/mapping-prompt-native-gates-wip-nov13` replace parts of the app that were built and tested,
  and they conflict with the present files. `automation/supervisor-delivery` changes only a helper script,
  and #87 has a newer version of it.
- Every issue has one type now (Bug, Feature, Improvement, Task, Research, Question), and the labels say
  only what the type does not (D37). All 53 issues were moved over without losing a text or a comment.
  The issue forms were repaired: GitHub had refused the one for device tests, so nobody could use it.
- The newest commit on `main` of that morning had a co-author line. With the owner's yes it was replaced by
  one with the same files and without the line.

## M34 - After the release (2026-12-29)
- The guide says now that LocalDevVPN puts its own addresses back when they are changed for the first time (#97).
- With the owner's yes, #85, #86, #88, #90, #91 and #92 were closed. Each got a note that says what nobody has
  confirmed yet. #1, #3 and #84 stay open.
- The reporter of #90 could not sign in with 6.0.2 either and sent the diagnostics. They show the cause: the server
  no longer takes the sign-in data saved on that iPhone (`-45061`). The way out was written in #90 and #91. In #90
  it worked: the sign-in succeeded, and the issue is closed again.
- The app could do this by itself. The owner wanted it written down and not built: "TODO for SSA-AUTH-4" in
  SSA_TASKS.md, D38. No source of the app has changed since 6.0.2.

## Current status
- Candidate: `fcc42d1`, the source of the file in release 6.0.2. The work of PR #87 is in `main` with this
  commit.
- ENGINEERING_READY: yes for the repairs above; the open items are in SSA_TASKS.
- CI_VERIFIED: yes for `fcc42d1`. NATIVE_BUILD_VERIFIED: yes for `fcc42d1` (unsigned release
  build).
- DEVICE_VALIDATION_PENDING: yes, for `fcc42d1`. DEVICE_VERIFIED: in part. By the owner's statements
  these work with `fcc42d1`: the installation over an earlier version, Refresh All with new expiry
  dates, LiveContainer2, and turning on automatic refresh. With earlier versions: the sign-in with
  Remote Mac and the VPN step of an install (`4ead90c`), and the launch of LiveContainer3.
- RELEASE_READY: by the owner's decision, not because every gate is met. The night is missing.
- Next: the evening, the night and the morning of the plan in SSA_OWNER_ACCEPTANCE.md. Never reported
  from a device: a refresh that starts by itself in the background.
