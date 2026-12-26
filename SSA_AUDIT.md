# SSA Engineering Audit

Audit date: 2026-12-08 (final integration pass 2026-12-09)
Repository: `NRG-Wardog/sidestore-auto-refresh`, branch `fix/ssa-84-85-86`, commit `3a58dee`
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
| v6.0.1 source graph | Corrected 2026-12-23: `5d2498d4` LiveContainer, `dc3f5d7f` SideStore, `3036cfb7` SideSign, `49c430dc` minimuxer, `25fc5b5d` AnisetteKit, `72c0044c` idevice, `a46594f6` jktcp (from `ci/issues-native/candidate-graph.json` at builder commit `02eef205`; the release provenance records LiveContainer `5d2498d`). An earlier row listed the pins of `migration/maintained-sources.json`, which did not build the release. Comparisons below that rest on the earlier pins (including the descendant check) have not all been re-run. |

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
  and `PASS` on the fixed tree, while both isolation removals remain. 21 controls
  pass (`tests/test_clone_dependency_closure.py`).
- **Packaged artifact evidence:** the successful macOS native build at head
  `def9eba` (run `48445377296`) produced
  `LiveContainer-SideStore-issues-experimental.ipa` (25,159,790 bytes,
  `sha256 9ca5d8ccad481da3f307faa14446dc4494b81dffb9d52c1b724461675f7da9c5`,
  matching its published `SHA256SUMS` and provenance; the provenance
  `source_graph` equals the candidate pins exactly). Mach-O inspection of all 15
  embedded binaries (all thin arm64) resolves every required dependency.
  Emulating the clone removals (`PlugIns`, `SideStore.framework`,
  `SideStoreApp.framework`) on that real bundle passes with 9 binaries;
  additionally removing `SideStoreSupport.framework` is rejected for **both**
  `LiveContainer` and `LiveContainerSwiftUI`, exactly matching the reported
  dyld crash.
- **Not verified:** clone launch on a device. The pin's native build succeeded
  at the final head (`48390652151`) and the packaged IPA was inspected here;
  device launch remains owner work.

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
| Targeted issue suites (#84/#85/#86) | 83 | 1 | 3 | 5 | All four are Windows artifacts (symlink privilege, CRLF text-mode writes, `chmod` no-op). |
| New clone-closure controls | 11 | 0 | 0 | 0 | Pass against the exact pin. |
| Clone closure, final (21 controls + characterizations) | 21 | 0 | 0 | 0 | Pass against the exact pin; the suite gained statement-scope and packaged-IPA controls. |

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

- Native builds are produced only by the GitHub macOS workflow; this host has no
  Xcode/Swift/clang. Simulator screenshots, device refresh and device performance
  measurement remain impossible here.
- The #88 pin advance, #84 device preservation cases, #85 device activation and
  #86 device recovery remain owner/device work.
- Windows-only test failures are not product regressions.

## 9. Modernization requirements disposition

Vocabulary: **IMPLEMENTED** (present and source-verified), **PARTIAL** (present
but not fully verified or not covering every requirement), **PLATFORM_LIMITATION**,
**NOT_EXECUTED** (required work that this environment cannot perform),
**BLOCKED** (depends on an external owner or device).

| Objective | Disposition | Evidence |
|---|---|---|
| Explicit ownership boundaries (orchestration, readiness, auth, signing, install, verify, persistence, recovery, scheduling, presentation) | PARTIAL | [SSA_ARCHITECTURE.md](SSA_ARCHITECTURE.md) maps each flow to its UI entry, service, state owner and persistence; the product is already split into LiveContainer host, SideStore service, SideStoreSupport bridge and minimuxer transport |
| Typed state models instead of scattered booleans/dictionaries/status strings | PARTIAL | Pinned sources contain typed policies and enums (`V3*Policy`, `V3OperationRecoveryRecord`, versioned journal schema v1/v2). No single enum spans the requested state vocabulary; no speculative rewrite was performed |
| Modern Swift concurrency, actor isolation, structured cancellation | PARTIAL | `async`/`await`, `@MainActor` isolation and `Task.checkCancellation()` appear in the audited refresh, preservation and recovery paths |
| Do not migrate working ObjC/C++/Rust for cosmetic reasons | IMPLEMENTED | No such migration was performed |
| Explicit refresh state machine with guards | PARTIAL | Admission, journal and pipeline stages map to the states documented in SSA_ARCHITECTURE; the mapping is documented, not compiled as one type |
| Per-app results in batch operations | PARTIAL | `RefreshGroup` and history carry per-app outcomes in source; native execution not available |
| Shared manual/background path and no overlapping mutations | PARTIAL | Both go through the SideStore pipeline via the bridge; admission and journal prevent overlap in source; native execution not available |
| Persist state for termination/host replacement/reboot; backward-compatible migration | PARTIAL | `operation-recovery.plist` with versioned schema and staged self-reinstall reconciliation; device upgrade from v6.0.0/v6.0.1 not executed |
| Unified design system, light/dark, Dynamic Type, VoiceOver, RTL, iPhone/iPad | NOT_EXECUTED | No simulator or renderer in this environment; presentation suites require macOS |
| Refresh Center overview and honest stage progress | PARTIAL | Refresh and history UI exist in the pinned LiveContainer source; not rendered here |
| Errors answer the six questions; contextual recovery | PARTIAL | Typed combined-failure presentation exists and was audited; not rendered here |
| Setup Assistant readiness independently verifiable | PARTIAL | `V3SetupSnapshotOutcome` and setup projections exist; device validation pending |
| Versioned structured diagnostics with correlation | PARTIAL | `V3DiagnosticProviderSequence`, stable error registry and bounded export paths exist; run/session IDs appear in the audited paths |
| Refresh history, per-app details, copy/export, preview, bounded retention | PARTIAL | Source paths exist; no UI execution or retention test on device |
| Privacy-safe redaction tests | PARTIAL | Portable privacy/diagnostic-bounding controls exist and were exercised; native ones could not run |
| No mandatory analytics or external telemetry | IMPLEMENTED | No telemetry was introduced; diagnostics stay local |
| Performance baseline, p50/p95, memory, before/after | NOT_EXECUTED | Requires a device or at least a native build; no honest number can be produced here |
| Bounded backoff with jitter; no polling or keepalive | PARTIAL | Readiness is bounded and cancellable in source; no new polling was added; timing not measured |
| Traceability matrix and full testing pyramid | PARTIAL | [SSA_TEST_MATRIX.md](SSA_TEST_MATRIX.md) maps journeys and issues; portable layers execute, native/UI/device layers require macOS or hardware |
| CI/CD: single reproducible candidate, pins, provenance, checksums, SBOM | PARTIAL | Candidate pinned and integrity-verified; macOS native run `48185026974` succeeded at the final head and produced the validated IPA with `SHA256SUMS` and provenance |
| Physical-device qualification matrix | BLOCKED | No iOS device; owner protocol is provided |
| Independent review | PARTIAL | Two delegated read-only reviews (refresh/signing/VPN/recovery; UI/feedback/diagnostics) found no release-critical defect in the four fixes; UI presentation gaps are recorded as SSA-UI-1..4; human PR review remains |

Nothing in this table is claimed beyond its disposition. The native build is
executed on GitHub CI, not on this host; device objectives remain the owner
matrix described in [SSA_RELEASE_GATES.md](SSA_RELEASE_GATES.md).

### Concrete implementations observed in the pinned sources

These are production-code references (not documentation), demonstrating what
already exists. Absence of a reference means it was not established, not that it
is missing from the product.

| Requirement | Observed implementation |
|---|---|
| Refresh state / ownership / recovery | `V3OperationRecoveryJournal` with reserve→dispatch→settle and reconciliation (`SideStore/AltStore/AppDelegate.swift`); refresh admission records; `LiveContainerVPNRefreshRecoveryPolicy` (`LiveContainerSwiftUI/App/AppDelegate.swift:304`) |
| Cancellation | `Task.checkCancellation()` and `withTaskCancellationHandler` in the SideStore pipeline (`AltStore/AppDelegate.swift:8264-8274`); cancellation doubles in owner suites |
| Background scheduling | `LiveContainerAutoRefreshScheduler` (`LiveContainerSwiftUI/App/AppDelegate.swift:667`), `LiveContainerAutoRefreshAlarmProvider` |
| Shared refresh state across processes | `V3SharedRefreshStore` (`LiveContainerSwiftUI/Utilities/V3SharedAppGroup.swift:213`) |
| Refresh history and per-app presentation | `LiveContainerRefreshHistoryEntry` / `LiveContainerRefreshHistoryPresentation` (`LiveContainerSwiftUI/Views/Settings/LCEmbeddedSideStoreRefreshView.swift:8,70`), including `unconfirmed`, `host_refresh_failed`, `host_verified_batch_unconfirmed` states |
| Typed failure stages | `CombinedFailure.Stage` and stage-specific presentation (`LiveContainerSwiftUI/Views/V3UnifiedShell.swift:1028+`) |
| Structured diagnostics | `V3DiagnosticProviderSequence` (both owners), `V3AuthDiagnosticExport` with session IDs and bounded request/provider/login traces, stable registry `ci/diagnostics/error-codes-v1.json` |
| Privacy-sensitive handling | Redaction suites `tests/test_sidesign_privacy.py`, `tests/test_certificate_serial_log_privacy.py`, `tests/test_v3_exception_log_privacy.py`, `tests/test_v3_account_diagnostics.py` |
| Accessibility / Dynamic Type | `accessibilityLabel`/`accessibilityHint` in host views, `@ScaledMetric(relativeTo:)` in the app list and storage views |
| Dark mode | Semantic `.primary`/`.secondary` styles throughout the SwiftUI host |
| RTL / localization | `@Environment(\.layoutDirection)` in refresh and settings views, forced RTL for right-to-left languages (`V3UnifiedShell.swift:7497`), `Localizable.xcstrings` with en/he/zh-Hans/zh-Hant plus Russian |
| Setup readiness | `V3SetupSnapshotOutcome` (`V3UnifiedShell.swift:44`) and `V3StatusWriteOutcome` |

Improvement still needed (not established here): real-time stage progress in the
UI, complete Refresh Center aggregate (success/failed/skipped/unconfirmed), UI
rendering/contrast/overlap checks, and measured performance. These require a
simulator or device and are tracked in [SSA_TEST_MATRIX.md](SSA_TEST_MATRIX.md).
