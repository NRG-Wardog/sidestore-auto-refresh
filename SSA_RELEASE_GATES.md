# SSA Release Gates

Verdicts are independent and are never collapsed into one. A gate is only MET
with evidence that corresponds to the exact candidate source tree.

## Current verdicts (2026-12-08)

| Verdict | Status | Basis |
|---|---|---|
| ENGINEERING_READY | **NOT MET** | #88 fix is not integrated into the candidate graph; #84–#86 have no device closure; no native build here. |
| CI_VERIFIED | **NOT ESTABLISHED for this candidate** | PR #87 is open; its own checklist still shows the full test run unchecked. No same-commit macOS workflow result was produced in this session. |
| NATIVE_BUILD_VERIFIED | **NOT MET** | No Xcode/Swift/macOS toolchain in this environment; no IPA was built. |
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

1. Publish NRG-Wardog/LiveContainer `fix/ssa-88-clone-framework-closure`
   (`c815cd8`) after macOS CI, then advance the candidate graph pin and update
   `tests/test_clone_dependency_closure.py` (the ratchet does this
   automatically once the fix commit is in the pinned history).
2. Produce a same-run macOS build + packaging evidence for the new pin.
3. Execute the owner device matrix for #84, #85, #86, #88.
4. Reconcile PR #87's stale body with the current pins.
