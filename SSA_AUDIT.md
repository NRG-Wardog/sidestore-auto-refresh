# SSA Engineering Audit

Audit date: 2026-12-08
Repository: `NRG-Wardog/sidestore-auto-refresh`, branch `fix/ssa-84-85-86`, commit `52112cb`
Production definition: [ci/build/candidate-graph.json](ci/build/candidate-graph.json)

## 1. Method

1. Reconciled the workspace: branch fast-forwarded to `origin/fix/ssa-84-85-86` (15 commits), working tree clean.
2. Read the candidate graph and verified every pinned owner commit. Exact pinned
   worktrees were materialized with `git worktree` (`core.autocrlf=false`) instead of
   disturbing the existing `sources/` checkouts.
3. Ran the complete Python suite twice: first against the workspace checkouts, then
   against exact pin worktrees with LF bytes.
4. Triaged every failure by root category (product vs. platform vs. toolchain vs.
   line-ending), never by test name alone.
5. Audited the four named issues in the pinned sources and reconciled the
   historical PR/release claims with GitHub.
6. Implemented the one confirmed product fix in its owning component repository,
   and added a reusable validator and its controls to this repository.

## 2. Environment and limits

| Capability | Status |
|---|---|
| Windows host, PowerShell | present |
| Python 3.12.12 (`py -3.12`) | present |
| Node.js, Git 2.49 | present |
| Xcode / Swift / clang / cargo | **absent** |
| iOS device or simulator | **absent** |
| GitHub CLI (authenticated, read-only use) | present |

Consequence: native Swift builds, IPA packaging, simulator rendering and all
physical-device refresh scenarios **cannot be executed here**. They are reported
as pending, never as passed. The repository's own CI (Linux/macOS) is the
authority for those lanes.

## 3. Production state reconstruction

- Candidate graph schema v1 pins 10 owner paths plus reviewed deltas for
  LiveContainer, SideStore, SideSign and idevice.
- Pinned trees were verified: `LiveContainer` tree `56cc017d…`, `SideStore` tree
  `e5c60692…` match the graph exactly.
- **Workspace observation:** the pre-existing `sources/` checkouts were at
  different revisions than the pins when the audit started
  (LiveContainer `a4a8f28` vs `a555d707`; SideStore `26930581` vs `c5ee3b0c`;
  LocalDevVPN `9d60d8a` vs `ea9a6f49`). The latest component HEAD is not the
  shipped revision. No workspace checkout was modified.

## 4. Historical reconciliation

| Claim | Finding |
|---|---|
| Root PR #87 (issues #84–#86) | **OPEN**, no merge commit. Its body names SideStore `02d9041` and LiveContainer `ba92b59`, which are **not** the current pins (`c5ee3b0c`, `a555d707`). Its checklist still shows the full test run unchecked and states no device evidence. The body is historical, not proof of the current candidate. |
| Root PR #83 (preservation diagnostics) | OPEN, no merge commit. |
| Root PR #72 (retire duplicate language recipe) | OPEN, no merge commit. |
| SideStore PR #3 (extension profile selection) | OPEN. CI run evidence was claimed in #87's body. |
| LiveContainer PR #5 (uncertain refresh locks) | OPEN. |
| Release v6.0.1 | Published 2026-11-05. Asset `LiveContainer-SideStore-v6.0.1.ipa` digest `sha256:eaca3f28…f84d3` **matches the README claim exactly** (verified through the GitHub API). Release provenance and `SHA256SUMS` assets exist. |
| Release v6.0.0 | Published 2026-10-24. Its provenance source graph (`8808211d` LiveContainer, `5afdedc3` SideStore, `483c626d` SideSign, `4ca3af52` minimuxer, `3e670c2e` AnisetteKit, `774f02a6` idevice, `a46594f6` jktcp) is exactly the **baseline** recorded in the current candidate's reviewed deltas. |
| v6.0.1 source graph | `545438e1` LiveContainer, `d507f9e4` SideStore, `c733332b` SideSign, `efbcab05` minimuxer, `e6e9d4aa` AnisetteKit, `803f9368` idevice, `32c0210f` jktcp (from `migration/maintained-sources.json` at builder commit `02eef205`, confirmed as the v6.0.1 builder by its release provenance). |

No claim from an earlier PR body or agent report was accepted as evidence for
the current source graph.

### What actually changed between releases

- v6.0.0, v6.0.1 and the candidate **all** contain `V3OperationRecoveryJournal`
  (verified by whole-tree `git grep` at each revision).
- v6.0.0 and v6.0.1 **both** rebase extension identifiers with a global
  `replacingOccurrences(of: parent, with: target)`; the candidate replaces that
  with leading-component-only rebasing. This is a long-standing defect fixed by
  the candidate, not a v6.0.1-only regression.
- v6.0.0, v6.0.1 and the candidate pin **all** deleted
  `SideStoreSupport.framework` during clone creation. #88 is likewise
  long-standing; it was reported against v6.0.1.
- The v6.0.1 SideStore pin is not a descendant of the v6.0.0 baseline
  (`git merge-base --is-ancestor` fails), so v6.0.1 was built from a different
  integration lineage. No capability-loss claim is made from topology alone.

## 5. Findings

### SSA-88 — LiveContainer2/3 clone missing framework (HIGH, CONFIRMED)

- **Affected component:** LiveContainer, `LiveContainerSwiftUI/Utilities/LCUtils.m`,
  `+archiveIPAWithBundleName:includingExtraInfoDict:error:`.
- **Reproduction (static, deterministic):** at pin `a555d707`, clone packaging
  executes `removeItemAtURL:…/Frameworks/SideStoreSupport.framework` when the
  embedded SideStore exists.
- **Root cause:** `SideStoreSupport.framework` is a hard dependency:
  - the `LiveContainer` app target links it (`PBXFrameworksBuildPhase`
    `17554B6A…`, line 398 of the project file),
  - `LiveContainerSwiftUI.framework` links it (`17413FB22…`, line 364),
  - `LCBootstrap.m` dlopens it at lines 898/900/1167.
  A clone is a copy of the same bundle with the same load commands, so deleting
  the framework aborts the clone in dyld before any UI appears. SideStore
  isolation is actually decided by `+sideStoreExist`, which checks for
  `SideStoreApp.framework` (LCBootstrap.m:1039-1041) — not by removing the
  support framework.
- **Fix:** NRG-Wardog/LiveContainer branch `fix/ssa-88-clone-framework-closure`,
  commit `c815cd867ff7b5f9012a9f4641abe171161ffdab` (5 insertions, 1 deletion):
  keep `SideStoreSupport.framework`; `SideStore.framework` and
  `SideStoreApp.framework` remain removed for isolation.
- **Verification:** the new `ci/packaging/clone_dependency_closure.py` reports
  `REJECT` with `removed_but_required=["SideStoreSupport.framework"]` on the pin
  and `PASS` on the fixed tree, while both isolation removals remain. 12 controls
  pass (`tests/test_clone_dependency_closure.py`).
- **Not verified:** native build and clone launch on a device. The pin cannot
  advance until the component commit is published and CI-qualified.

### SSA-84 — unexpectedProfileKeys (HIGH, root cause confirmed at source level)

Reported symptom (issue #84, v6.0.1): non-host app (YouTube) refresh fails with
`SS-CMD-C11-S35 unexpectedProfileKeys`, then an unconfirmed refresh state.

**Root cause (source-confirmed):** v6.0.0 and v6.0.1 both rebased extension
identifiers by replacing *every* occurrence of the parent bundle ID:

```swift
appex.bundleIdentifier.replacingOccurrences(of: appBundle.bundleIdentifier,
                                           with: profile.bundleIdentifier)
```

When an extension identifier contains the parent identifier again in its suffix,
the suffix is rewritten too. The resulting key no longer matches the extension's
real identity, so profile selection sees unexpected app identities. v6.0.1 also
keyed `appexBundleIds` by the *original* extension ID instead of the effective
one.

**Candidate fix (pin `c5ee3b0c`, "Preserve extension suffixes…"):**
`V3ExtensionIdentifier.rebase` requires the parent prefix and replaces only the
leading component (`target + identifier.dropFirst(parent.count)`), and both
`PrepareAppExtensionBundleIDsOperation` and `FetchProvisioningProfilesOperation`
use the same rebased identity as their dictionary key.

Source-level audit of the rest of the lifecycle
(`PreservedProfileDecoder`, SideSign profile/signing models, preservation path):
- the preservation path reuses the installed authorization and never
  registers, removes or reconfigures portal identities; an override candidate
  is corroborated byte-for-byte;
- the decoder binds outer XML to inner DER, checks certificate SHA-256 hashes,
  canonical UUID spelling and lifecycle fields;
- focused source-projection suites (`test_preservation_successor_projection`,
  `test_v3_provisioning_extension_identity`) pass on the pinned sources.

**Not verified:** the actual YouTube IPA (or Spotify preservation cases from PR
#83) on a device. No identity, team, certificate, UUID or expiration check was
weakened.

### SSA-85 — automatic VPN readiness (HIGH, platform-limited)

- The candidate implements a bounded, pre-mutation readiness probe only when an
  explicit SideStore peer override matches LocalDevVPN's Device IP
  (documented in [docs/README.md](docs/README.md)).
- LocalDevVPN (pin `ea9a6f49`) owns its `NETunnelProviderManager`; SSA cannot
  start, edit or stop that profile from a background task. On Demand matching
  does not guarantee that a numeric socket probe activates the provider.
- Cold-VPN source projections (`tests/ci/vpn`) pass on the pinned sources.
- Automatic activation in background, real route establishment and
  CoreDevice/RSD readiness are **not device-verified**. This is a documented
  platform limitation plus pending device qualification, not a claimed fix.

### SSA-86 — unconfirmed refresh and persistent recovery lock (HIGH, source-verified)

- The recovery journal (`V3OperationRecoveryJournal`, AppDelegate) is an
  App-Group-backed plist with a process lock, strict versioned schema,
  reserve → dispatch → settle lifecycle, uncertain records that are never
  auto-retried, and device-check/authoritative reconciliation before a lock is
  released. Refresh admission and direct-mutation records are separate.
- The pinned sources' refresh/recovery projections pass; no failure in the
  pinned run was attributable to this machinery.
- Interrupted-installation recovery, host replacement and relaunch behavior
  remain device-unverified.

### SSA-WIN-1 — Windows host limitations (PLATFORM_LIMITATION)

Portable Python controls run, but the following are impossible on Windows and
appear as failures/skips: POSIX-only APIs (`O_NOFOLLOW`, `mkfifo`, `killpg`),
symlink creation without privilege, Unix file modes, CRLF conversions from
`core.autocrlf=true` and text-mode writes, and Windows path separators in
git pathspecs. These are host limitations; the repository's CI is Linux/macOS.

## 6. Test baseline

| Run | Tests | Failures | Errors | Skips | Interpretation |
|---|---|---|---|---|---|
| Workspace checkouts (initial) | 1343 | 18 | 791 | 118 | Invalid for product judgement: 704 errors were "checkout is not the current pinned owner". |
| Exact pins, LF worktrees | 1407 | 16 | 115 | 177 | Remaining failures all triaged to host/toolchain limits (see below). |
| Final (pins + 11 controls) | 1418 | 15 | 115 | 177 | +11 new tests, no regression from this session's changes. |

The clone-closure suite later gained one more control (call-site-before-definition);
its focused run reports 12 tests, 0 failures.
| Targeted issue suites (#84/#85/#86) | 83 | 1 | 3 | 5 | All four are Windows artifacts (symlink privilege, CRLF text-mode writes, `chmod` no-op). |
| New clone-closure controls | 11 | 0 | 0 | 0 | Pass against the exact pin. |

Every remaining failure in the pinned run falls into one of: missing Swift/clang
toolchain, macOS-only harness, POSIX-only API or symlink privilege, Windows
text-mode/CRLF or path separator. No product defect other than SSA-88 was
demonstrated. The full run is in `SSA_EVIDENCE.json` (local `.audit/` logs).

## 7. Independent review notes

Reviewer role: inspect the final changes without trusting the implementer.

- **Component fix scope:** one framework deletion removed, comment added. No
  identity, entitlement or isolation check weakened; `SideStoreApp.framework`
  removal (the isolation switch) is untouched.
- **Validator false positives:** an initial version classified path probes as
  hard loads. It was corrected to classify dlopen/probe/path/system/removal
  separately and to fail closed only for unclassified uses of a framework that
  is actually removed.
- **Validator false negatives:** removals outside `archiveIPAWithBundleName`
  are excluded by brace-balanced selector extraction (tested with braces inside
  string literals); missing inputs raise instead of returning an empty pass.
- **Test placement:** the first placement under `tests/ci/packaging` violated the
  repository rule that every CI suite has a workflow caller; it was moved to
  ordinary root discovery and the rule test now passes.
- **Unproven claims:** none are made for native builds, clone launch, VPN
  activation, refresh completion or device preservation.

## 8. Accepted limitations

- No native iOS build, IPA, simulator screenshot, device refresh or performance
  measurement could be produced here.
- The #88 pin advance, #84 device preservation cases, #85 device activation and
  #86 device recovery remain owner/device work.
- Windows-only test failures are not product regressions.
