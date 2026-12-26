# SSA Release Gates

Verdicts are independent and are never collapsed into one. A gate is only MET
with evidence that corresponds to the exact candidate source tree.

## Current verdicts (2026-12-10, UAT remediation candidate `9a705cd`)

| Verdict | Status | Basis |
|---|---|---|
| ENGINEERING_READY | **PARTIAL** | UAT-02 is fixed and qualified; UAT-01 and UAT-03 root causes are not yet determined from the available device evidence. |
| CI_VERIFIED | **MET** | Documentation (`48538802380`), custom-integration (`48538802363`), bounded-contracts (`48538802752`) and the macOS native build (`48538802455`) all pass at the exact head. |
| NATIVE_BUILD_VERIFIED | **MET** | `48538802455` compiled the pinned graph, ran the native suites and packaged the candidate IPA. |
| ARTIFACT_AVAILABLE | **MET** | `LiveContainer-SideStore-issues-experimental.ipa`, 25,161,928 bytes, `sha256 a40856d86a47644f3a1510c7bb7693ee780ebf4b07c969f512a372b8fc25de19`, provenance equal to the candidate pins; preserved in draft pre-release `ssa-candidate-9a705cd`. |
| DEVICE_VALIDATION_PENDING | **YES** | UAT-01, UAT-03 and all device scenarios still require hardware evidence. |
| DEVICE_VERIFIED | **NOT MET** | No physical-device scenario was executed in this environment. |
| RELEASE_READY | **PENDING OWNER DEVICE ACCEPTANCE** | Depends on device verification and owner approval. |

Rollback reference: candidate `def9eba` and draft pre-release `ssa-candidate-def9eba`.

## Gate definitions

### G1 Engineering readiness
- All in-scope critical/high defects resolved or explicitly blocked.
- #84, #85, #86, #88 have dispositions with evidence.
- No unexplained regression.
- Independent review complete.

### G2 CI verification
- Required Linux/macOS workflows pass on the exact candidate commit.
- No required test is skipped or missing.
- An earlier commit's green run does not qualify a later one.

### G3 Native build verification
- macOS/Xcode build of the pinned graph succeeds.
- IPA admits through the packaging validator (architecture, entitlements,
  signatures, dependency closure, clone variants).
- Artifact SHA-256 and provenance recorded for the same source graph.

### G4 Device validation
- Mandatory scenarios in [SSA_TEST_MATRIX.md](SSA_TEST_MATRIX.md) reach the
  recorded categories (`REGISTER_PASS` … verified `COMPLETE`).
- Expiration advance is independently observed.
- Clones LC2 and LC3 launch.

### G5 Release readiness
- G1–G4 met for the exact artifact.
- Owner approval to publish or merge.
- Remaining limitations documented in the release notes.

## Blocking items for the next candidate

1. ~~Publish NRG-Wardog/LiveContainer `fix/ssa-88-clone-framework-closure`
   (`c815cd8`) and advance the candidate graph pin.~~ Done: PR #6 is open and the
   graph pins `c815cd8`; the closure ratchet covers it.
2. ~~Close the requalification native run (`48185026974`) for the final head.~~
   Done: success with a validated IPA.
3. Execute the owner device matrix for #84, #85, #86, #88.
4. ~~Reconcile PR #87's stale body with the current pins.~~ Done.
5. Rebase PR #83 and revalidate natively, or close it; close obsolete PR #72.
   Both need owner approval.
