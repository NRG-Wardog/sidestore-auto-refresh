# SSA Release Gates

Verdicts are independent and are never collapsed into one. A gate is only MET
with evidence that corresponds to the exact candidate source tree.

## Current verdicts (2026-12-09)

| Verdict | Status | Basis |
|---|---|---|
| ENGINEERING_READY | **PARTIAL** | The four fixes plus the UI, feedback, diagnostics, host-identity and bounded-lock work are integrated; native requalification of the final pins and device closure are outstanding. |
| CI_VERIFIED | **IN FLIGHT (baseline MET)** | The preserved baseline `d99141b` is fully green. Runs for the final pins are requalifying; no earlier run is reused for a later commit. |
| NATIVE_BUILD_VERIFIED | **BASELINE MET, requalification pending** | Run `48196388464` succeeded for the baseline and produced the preserved IPA. The final pins must produce their own run. |
| ARTIFACT_AVAILABLE | **BASELINE YES, final pending** | The baseline experimental IPA is preserved; a new IPA is claimed only after a successful final native run. |
| DEVICE_VALIDATION_PENDING | **YES** | No iOS device is available. |
| DEVICE_VERIFIED | **NOT MET** | No physical-device scenario was executed. |
| RELEASE_READY | **NOT MET** | Depends on the gates above and owner approval. |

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
