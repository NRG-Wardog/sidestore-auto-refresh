# SSA Progress

Source commit: `fix/ssa-84-85-86` @ `14b857d` plus the M9 working tree changes.
Component branches: NRG-Wardog/LiveContainer `fix/ssa-ui-feedback-diagnostics`
@ `0f455655` (PR #7) and NRG-Wardog/SideStore `fix/ssa-ui-host-lock-integration`
@ `95c72fcf` (PR #5), stacked on the earlier fix branches.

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
- Baseline preserved: remote tag `ssa-baseline-d99141b` and the native artifact of
  run `48196388464` remain the rollback reference.
- Work happened in isolated worktrees from the exact pins; `sources/` was not
  modified.
- LiveContainer `fix/ssa-ui-feedback-diagnostics` (PR #7, head `8b1ba6c9`):
  per-app Refresh All rows and aggregates, non-authoritative monitor timeout,
  accessible cancel, unsuppressed recovery actions, renewal-aware history,
  Error ID preservation, Refresh Manager and completed-run diagnostics,
  preview/export sheet, Dynamic Type and accessibility fixes.
- SideStore `fix/ssa-ui-host-lock-integration` (PR #5, head `c0be3a8a`):
  leading-component host extension identity, bounded/cancellable process lock
  with a typed retryable timeout, pre-refresh expiration capture and
  install-level notification wording.
- Candidate graph advanced to `LiveContainer 0f455655` (tree
  `5705ea69…`) and `SideStore 95c72fcf` (tree `1be6d849…`); presentation
  coverage, patch surface, multitask source, owner-fixes delta and the integrity
  manifest were rebound to the same commits.
- Independent acceptance review of `6a6fd5e` found: the cancel was inert for
  manual runs, LiveContainer's own lock copy was still unbounded, a skipped app
  still allowed a "fully verified" aggregate, non-verified rows rendered a green
  check, failed targets lost their app identity, and
  `ci/qualification/native/refresh-observation-setup-extension.json` held stale
  source hashes. All were corrected: cancel tracks the manual work task by exact
  run/request identity, the LiveContainer lock is bounded at its four handoff
  sites, aggregates require zero skipped, row symbols/colours match the outcome,
  failure rows carry the installed name, and the extension record was rebound to
  the final pins (the `test_owner_fixes_projection` and
  `test_preservation_localization_projection` modules now pass, 9/9).
- Verification: 13 modified Swift files pass `swiftc -parse` (Swift 6.0.3); the
  bounded-lock contract passes on Windows with two native skips; provisioning
  identity and clone closure pass (24 tests); the full local suite ran 1431
  tests (12 failures, 115 errors, 177 skips) with exactly one new failing ID,
  now fixed and its suite green (20/20), and two previously failing IDs now
  passing; the remaining IDs are the documented Windows host limitations.
- PR #83: rebase attempted in an isolated worktree; only the pin-independent
  prompt-gate commit was integrable (`157ab35`); the rest binds owner commits
  outside the current lineage and needs a re-pin against the current graph.
- Native requalification for the new pins is the next gate; no new artifact is
  claimed until it succeeds.

## Current status
- Tasks completed: SSA-88 (static + integrated pin + packaged artifact),
  SSA-88-PIN, SSA-EOL-1, SSA-INT-1, SSA-86 (source projections),
  SSA-84 (root cause), SSA-CI-1, SSA-UI-1..4 implementation, SSA-84-HOST
  implementation, SSA-86-LOCK implementation, SSA-INT-2 (partial).
- Tasks remaining: native requalification of the new pins, SSA-88-DEVICE,
  SSA-84-DEVICE, SSA-85-DEVICE, SSA-86-DEVICE, SSA-INT-2 (remainder)/3.
- Native build status: successful for the integrated graph at the final head
  `6d2be16` (`48185026974`, IPA downloaded and validated); earlier same-graph
  success at `40fdccb` (`48141372369`).
- Artifact status: experimental IPA available for the exact candidate source
  graph; no artifact is claimed for a source graph that differs from it.
- Blockers: LiveContainer Actions disabled; no device.
- Next objective: execute the device matrix.
