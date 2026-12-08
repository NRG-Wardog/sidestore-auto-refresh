# SSA Progress

Source commit: `fix/ssa-84-85-86` @ `52112cb` (working tree additionally contains
the audit tooling and documentation below).
Component branch: NRG-Wardog/LiveContainer `fix/ssa-88-clone-framework-closure` @
`c815cd867ff7b5f9012a9f4641abe171161ffdab` (local, unpublished).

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

## Current status
- Tasks completed: SSA-88 (static + integrated pin), SSA-EOL-1, SSA-INT-1,
  SSA-86 (source projections), SSA-84 (root cause), SSA-CI-1.
- Tasks remaining: SSA-88-PIN native verification, SSA-88-DEVICE,
  SSA-84-DEVICE, SSA-85-DEVICE, SSA-86-DEVICE, SSA-INT-2/3.
- Native build status: running on GitHub for the integrated commit
  (`native-build` run `48141372369`); no local toolchain.
- Artifact status: no release-candidate IPA was available in-session; the
  same-run workflow produces it when it completes.
- Blockers: LiveContainer Actions disabled; no device; native run not yet
  complete.
- Next objective: read the native build result, download and validate the
  experimental IPA (Mach-O closure, entitlements, signatures, LC2/LC3), then
  execute the device matrix.
