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

## Current status
- Tasks completed: SSA-88, SSA-88-PIN, SSA-EOL-1, SSA-INT-1, SSA-86, SSA-84,
  SSA-CI-1, SSA-UI-1..4, SSA-84-HOST, SSA-86-LOCK, SSA-INT-2 (partial).
- Tasks remaining: device scenarios SSA-88-DEVICE, SSA-84-DEVICE,
  SSA-85-DEVICE, SSA-86-DEVICE; SSA-INT-2 remainder / SSA-INT-3 owner closure;
  simulator rendering once the preview workflow is on the default branch.
- Native build status: SUCCESS at `def9eba` (`48445377296`); artifact validated.
- Artifact status: experimental IPA `sha256 9ca5d8cc…a9c5` for the exact
  candidate source graph; installer resigning required.
- Blockers: physical device, and the simulator workflow's default-branch registration.
- Next objective: owner device acceptance.
