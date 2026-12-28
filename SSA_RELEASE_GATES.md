# SSA Release Gates

Verdicts are independent and are never collapsed into one. A gate is only MET
with evidence that corresponds to the exact candidate source tree.

## Current verdicts (2026-12-28, release 6.0.2, candidate `fcc42d1`)

| Verdict | Status | Basis |
|---|---|---|
| ENGINEERING_READY | **PARTIAL** | The repairs in it are complete and reviewed. The cause of #90 and #91 is not known. The notes of the release say so. |
| CI_VERIFIED | **MET** | Documentation (`52205319374`), custom integration (`52205319321`), contracts (`52205319351`, 1,581 required tests, 0 skips), the native build (`52205319400`) and the simulator run (`52205323511`) passed at the exact commit. |
| NATIVE_BUILD_VERIFIED | **MET** | `52205319400` compiled the pinned graph, ran the native suites and packaged the IPA. |
| ARTIFACT_AVAILABLE | **MET** | `LiveContainer-SideStore-v6.0.2.ipa`, 25,689,069 bytes, `sha256 77b713097ea6d3194e8421b589cf825a4096f567fbd1056130324e83d9d79435`, unchanged from the native build, provenance equal to the pins. In the unpublished draft `v6.0.2` (release ID `500844483`). |
| DEVICE_VALIDATION_PENDING | **YES** | A refresh that iOS starts at night; an app with extensions (#84); recovery after an interrupted installation (#86); WireGuard. |
| DEVICE_VERIFIED | **IN PART** | By the owner's report of 2026-12-28: installation over an earlier version, Refresh All with new expiry dates, LiveContainer2, automatic refresh turned on. The sign-in with Remote Mac with `4ead90c`. One device, one account. |
| RELEASE_READY | **NO** | The night and the owner's yes to publish are missing. |

Rollback reference: the public release `v6.0.1`.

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

## Before 6.0.2 is published

1. The result of the night (SSA-AUTO-DEVICE). The notes of the draft say that it is not confirmed yet;
   change that sentence to what happened.
2. The owner's yes to publish. The request for a draft is not that yes.
3. PR #87: the owner agreed on 2026-12-28 that it is merged at that moment. `main` accepts only signed
   commits, and the owner wants no co-author lines (D35). So exactly the files of #87 go to `main` as one
   new signed commit, through a new pull request, and #87 is closed with a link to it. This was rehearsed
   on a temporary branch: the files were the same and every commit was signed. They have to be sent in
   parts of about 1 MB, because GitHub gave up on one commit of 6.5 MB. A squash merge makes one of them.
4. The same commit has the download link, file name and checksum of 6.0.2 in the five project pages, and
   `EXPECTED_RELEASE` in `tests/test_documentation.py`. The link works only after publishing, so the
   release is published right after that commit.
5. The draft gets that commit as its target. `release-provenance.json` names both commits, the one of the
   tag and `fcc42d1`, from which the file was built. Only documentation and its test may differ.
6. Answers in #84, #86, #88, #90, #91 and #92, and closing any of them: only with the owner's yes.

When the text of the draft is changed through the API, name the tag again (`tag_name=v6.0.2`). Without
it GitHub drops the tag name.

## Still open from earlier candidates

- The owner device matrix for #84, #85 and #86.
- Rebase PR #83 and revalidate natively, or close it; close obsolete PR #72. Both need owner approval.
