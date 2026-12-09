# SSA Release Gates

Verdicts are independent and are never collapsed into one. A gate is only MET
with evidence that corresponds to the exact candidate source tree.

## Current verdicts (2026-12-09, final head `3a58dee`)

| Verdict | Status | Basis |
|---|---|---|
| ENGINEERING_READY | **MET** | Every in-scope critical/high defect is implemented with source, executable-test or packaged-artifact evidence; device-only scenarios are listed separately. |
| CI_VERIFIED | **MET** | Documentation, custom-integration, bounded-contracts (`48390652067`) and the macOS native build (`48390652151`) all pass at the exact head. |
| NATIVE_BUILD_VERIFIED | **MET** | `48390652151` compiled the pinned graph, ran the native suites and packaged the candidate IPA. |
| ARTIFACT_AVAILABLE | **MET** | `LiveContainer-SideStore-issues-experimental.ipa`, 25,154,458 bytes, `sha256 62b5a38a012c7e035e41e502432b49e41ae2001fd138d8d11443c52104ebf7a7`, provenance `source_graph` equal to the candidate pins. Run artifact, not a public release. |
| DEVICE_VALIDATION_PENDING | **YES** | Only hardware-dependent scenarios remain (matrix below). |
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
