# SSA Decisions

| ID | Date | Decision | Rationale | Consequences |
|---|---|---|---|---|
| D1 | 2026-12-08 | Materialize exact pinned revisions in isolated `git worktree`s instead of checking out the existing `sources/` trees | Preserve unrelated local state; the workspace checkouts were ahead of the pins | All audits read exact-pin bytes; `sources/` untouched |
| D2 | 2026-12-08 | Create exact-source worktrees with `core.autocrlf=false` | CRLF changes hash-pinned bytes and produced false failures | Hash-pinned checks are meaningful on Windows |
| D3 | 2026-12-08 | Triage failures by root category, never by test name or count | Most failures were host/toolchain limitations, not product defects | No test expectation was edited to make Windows green |
| D4 | 2026-12-08 | Fix #88 in NRG-Wardog/LiveContainer, not by post-processing the clone IPA in SSA | The clone is generated on-device by LiveContainer; SSA cannot intercept it | Component branch `c815cd8`; SSA pin advance required |
| D5 | 2026-12-08 | Keep `SideStoreSupport.framework`; keep removing `SideStoreApp.framework`/`SideStore.framework` | Support is a hard dyld dependency; `sideStoreExist` keys on SideStoreApp, so isolation is preserved | Clone launches; SideStore UI stays disabled |
| D6 | 2026-12-08 | Add the clone closure validator to `ci/packaging` and place its dependency-free tests in root discovery | Packaging owns IPA admission; `tests/ci` requires a workflow caller | `ci/packaging/clone_dependency_closure.py` + `tests/test_clone_dependency_closure.py` |
| D7 | 2026-12-08 | Make the candidate characterization a ratchet keyed to the fix commit | Prevent silent spread of the defect and self-update once the pin contains the fix | `SSA_88_FIX_COMMIT` in the test |
| D8 | 2026-12-08 | Do not push the unverified native fix or update the candidate pin to an unpublished commit | No macOS build/device verification here; owner approval required; a pin must be acquirable | Superseded by D11 once the component commit was published |
| D9 | 2026-12-08 | Treat Windows-only suite failures as host limitations | CI is Linux/macOS; failures come from POSIX APIs, symlink privilege, Unix modes, CRLF and path separators | Documented as SSA-WIN-1; not product regressions |
| D10 | 2026-12-08 | Reconcile historical claims against release provenance and pinned sources | v6.0.1 was built from a different lineage than v6.0.0; journal exists in all revisions | No capability-loss or regression claim is made from topology |
| D11 | 2026-12-08 | Advance the LiveContainer pin to `c815cd8` once the component commit was public | The user required the fix to be integrated, and the SSA native build validates the whole graph on macOS | Pin, tree, `LCUtils.m` blob and every bound record updated together |
| D12 | 2026-12-08 | Declare `* text=auto eol=lf` instead of normalizing hashes inside verifiers | The checkout conversion was the root cause; the verifier's strict byte contract stays intact | All text files check out LF on every platform; binary payloads preserved |
| D13 | 2026-12-08 | Do not push documentation-only commits while the macOS native build runs | A new push cancels the in-flight same-run build evidence | Doc updates are committed locally and pushed after the build completes |
| D14 | 2026-12-08 | Comment on PR #83/#72 rather than merge or close them | #83 conflicts in the pin chain and needs revalidation; #72 is obsolete; owner approval is required | No unverified merge; reconciliation recorded on the PRs |
| D15 | 2026-12-09 | Clear only `GIT_ALLOW_PROTOCOL` for the LF regression's test-owned temporary clone | CI sets `GIT_ALLOW_PROTOCOL=https`, which rejects the local file transport with exit 128; the test creates and controls its own temp repo | The hash-stability assertion is unchanged; no repository-wide protocol restriction was weakened |
| D16 | 2026-12-09 | Validate clone closure on the packaged IPA as well as on source text | Mach-O load commands prove the actual dyld dependency independent of source parsing | `--ipa` mode resolves 15 binaries and emulates the real clone removals |
| D17 | 2026-12-23 | Do not change the `macOS;` client identity without an owner decision | It alters what the client presents to Apple's service and may force new provisioning. The rejection was reproduced without an account on 2026-12-23 (SSA-AUTH-6); the decision was the owner's | Owner decided on 2026-12-23: support both (D21) |
| D18 | 2026-12-23 | Reset the Remote Mac identity only on explicit, confirmed owner action | A new identity can be refused by Apple; automatic reset could strand a working account | Manual recovery only |
| D19 | 2026-12-23 | Do not port upstream automatic re-provisioning or retries | Conflicts with identity preservation and the no-automatic-retry rule | Listed as rejected in the upstream review |
| D20 | 2026-12-23 | Report a refresh Anisette failure as stage `signing` with its own safe cause | `authentication` would stop scheduled retries for a failure that may be temporary | Cause `anisetteDataUnavailable` (`F80`) |
| D21 | 2026-12-23 | Sign in with `Mac OS X;` and fall back to `macOS;` only when the opening handshake gets Apple's HTML 503 | The owner asked for both, so the app keeps working if Apple reverses which one it blocks. That refusal is answered before the request is processed, so sending it once more repeats no change | No other request is retried; no identifier or saved state is reset |
| D22 | 2026-12-25 | Name a server's `-45061` rejection of the saved Remote Mac identity and point to the existing reset; never re-provision automatically | A new identity can be refused, and replacing it is the owner's action (D18, D19). Other replies keep their generic type | Refresh stays stopped until the owner resets the identity, signs out and signs in |
| D23 | 2026-12-25 | Remove from Library uses no account, Anisette, certificate or device connection | It changes only this app's database row, backups and widget list, so none of them is a real dependency. Delete from Device is a separate action and is unchanged | Still serialized by the profile transaction lane; the host app cannot be removed |
| D24 | 2026-12-27 | "Try providers in order" goes on after Apple refuses On-Device before the password proof | The person chose this order, and nothing was sent that could count as a failed sign-in | A refusal of Remote Mac and every answer about the account still end the order |
| D25 | 2026-12-27 | Do not suggest a reset of On-Device data, guess its description or send a made-up serial number | Apple refuses new On-Device data, so a reset would lose the old one without a replacement. The other two would tell Apple something that is not known to be true | A sign-in with On-Device stays refused; Remote Mac is the way the app offers |
| D26 | 2026-12-27 | Another LiveContainer never touches the refresh store | It shares the store and cannot refresh, so every entry it makes there is wrong | Refreshing, its reminders and its history belong to the first LiveContainer |
| D27 | 2026-12-27 | A refresh that is due starts on LiveContainer's own screen only after ten seconds | Most people open LiveContainer to open an app, and that ends it | A short visit starts no refresh; the night does |
| D28 | 2026-12-27 | An app that would end a running refresh asks first, unless the refresh started by itself and has sent nothing | A refresh that is cut off in the middle has an unknown result and pauses automatic refresh | One question more, only while a refresh is running |
| D29 | 2026-12-27 | The signature of an app inside LiveContainer does not decide about a refresh | A refresh does not sign these apps; the evidence for its result is read from the device | Such an app is reported on its own, and LiveContainer signs it again when it is opened |
| D30 | 2026-12-27 | SideStore's time limit in the background stays as it is | Nothing proves that it ends a refresh inside LiveContainer, and its file belongs to frozen evidence | The diagnostics show how long each run took; the first night on a device decides |
| D31 | 2026-12-28 | A LiveContainer2 that never said which build it is from has to be opened once before the app asks for a new installation | A new copy and one from before M30 look the same until then | After this update the notice appears for every copy. For an older one it stays after it was opened, until it is installed again |
| D32 | 2026-12-28 | `ff9ec9c` is not given to the owner, although its build is verified | Its simulator run failed three times in one check, and M30 was nearly ready. One night is a long test, so it is asked for once | M30 contains `ff9ec9c`. The file stays as a draft pre-release |
| D33 | 2026-12-28 | D30 is confirmed: SideStore's time limit in the background stays | Measured in the simulator: it does not count while iOS gives LiveContainer time, and after that it stops SideStore before iOS can suspend it in the middle of something | A refresh at night has as long as iOS gives LiveContainer. The first night on a device shows how long that is |

## Rejected alternatives

- **Rewriting test expectations to obtain a green Windows run** — forbidden by
  the repository's evidence rules and would hide the real product defect.
- **Deleting the clone-payload removal entirely** (including SideStoreApp) —
  would leave SideStore active inside clones and violate instance isolation.
- **Weak-linking SideStoreSupport and neutralizing it at runtime** — larger
  native change, requires Xcode verification, and provides no benefit over
  retaining a framework the binaries already link.
- **Updating `candidate-graph.json` to the local component commit** — CI could
  not acquire that commit; it would knowingly break reproducibility.
