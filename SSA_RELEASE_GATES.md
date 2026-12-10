# SSA Release Gates

Verdicts are independent and are never collapsed into one. A gate is only MET
with evidence that corresponds to the exact candidate source tree.

## Current verdicts (2026-12-10, final head `def9eba`)

| Verdict | Status | Basis |
|---|---|---|
| ENGINEERING_READY | **MET** | Every in-scope critical/high defect is implemented with source, executable-test or packaged-artifact evidence; only hardware-dependent scenarios remain. |
| CI_VERIFIED | **MET** | Documentation (`48445377302`), custom-integration (`48445377476`), bounded-contracts (`48445377308`) and the macOS native build (`48445377296`) all pass at the exact head. |
| NATIVE_BUILD_VERIFIED | **MET** | `48445377296` compiled the pinned graph, ran the native suites and packaged the candidate IPA. |
| ARTIFACT_AVAILABLE | **MET** | `LiveContainer-SideStore-issues-experimental.ipa`, 25,159,790 bytes, `sha256 9ca5d8ccad481da3f307faa14446dc4494b81dffb9d52c1b724461675f7da9c5`, provenance `source_graph` equal to the candidate pins. Run artifact, not a public release. |
| DEVICE_VALIDATION_PENDING | **YES** | Only hardware-dependent scenarios remain (see SSA_TEST_MATRIX.md). |
| DEVICE_VERIFIED | **NOT MET** | No physical-device scenario was executed. |
| RELEASE_READY | **PENDING OWNER DEVICE ACCEPTANCE** | Depends on device verification and owner approval. |

Rollback reference: tag `ssa-baseline-d99141b` and its preserved native artifact.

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
