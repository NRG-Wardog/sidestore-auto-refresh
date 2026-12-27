# SSA Upstream and Incident Review

Snapshot: 2026-12-23. Candidate `a90e4fc23212e0703c97e2ec6eedb02edee2bd28`.

Upstream findings come from reading source, commits and public reports. Nothing
upstream was built or run, and nothing was sent to Apple or to an Anisette
provider with account data. Statements marked *hypothesis* are not proven.

## Conclusion

**UNCONFIRMED: the iLoader authentication failures do not currently explain
the SSA incident.**

- iLoader reports `-29004` as Apple's reply to the first sign-in request. Apple
  is contacted there after Anisette data has already been obtained.
- SSA #90 and #91 (`SS-AUTH-C11-S02-T13-A06`) stop earlier, at the Anisette
  fetch step (`S02`, type `T13`).
- The owner's `SS-SIGN-C11-S14-F21` and #89 happen during refresh, not sign-in.
- A common Apple-side change is possible (*hypothesis*). No evidence shows it.

Evidence that would settle it: from the candidate build, a sanitized diagnostic
showing the Anisette failure type (`T47`–`T54`), `http_status` when present, and
the source step, for one failing sign-in and one failing refresh.

**Reproduced on 2026-12-23:** Apple's sign-in address returns HTTP 503 for the
`macOS;` label and does not for `Mac OS X;` (see SSA-AUTH-6). This affects new
sign-ins only, and is separate from the `-29004` reports. SideSign `b410728`
now offers both spellings.

On-Device Anisette is widely reported failing to register a new identity
(`-45063`, HTTP 401; SideStore #1765, #1823, #1790), with no merged upstream
fix. The working upstream workaround is a remote server, including the Remote
Mac server SSA uses, together with the `Mac OS X;` label.

## Runtime relationship

iLoader and `isideload` are not packaged. SSA authentication is SideStore,
SideSign and AnisetteKit at the pins below. Updating iLoader does not change the
installed app's sign-in or refresh. iLoader performs its own sign-in on the
computer when it installs or reinstalls an IPA. The Remote Mac route in SideStore
was ported from `isideload` `fc7a81a6` and does not follow later changes.

## iLoader release by release

| iLoader (commits) | isideload | Reported failure | Upstream change | Relevance to SSA |
|---|---|---|---|---|
| 2.4.0 (`9025975`) | 0.5.0 `fc7a81a` | `-45061`, Anisette not provisioned | Automatic re-provisioning (`8ca39b6`) | Our Remote Mac route derives from this |
| 2.4.1 (`d319ce7`) | 0.5.2 `326e562` | Server client identity outdated | Override to `macOS;27.0` | Superseded |
| 2.4.2 (`7364ae6`) | 0.5.2 | HTTP 503 for `macOS;` | Roll back to `Mac OS X;10.12.6` | Sign-in now sends `Mac OS X;` first; macOS version unchanged |
| 2.4.3 (`f4a605d`) | 0.5.2 | `10.12.6` refused (`-22410`, `-23782`, SMS 403) | Current Mac identity, new User-Agent | Version already current; User-Agent not changed |
| 2.4.4 (`2346148`, `121cb4b`, `114c4be`) | 0.6.0 `a0742ec` | Stale SMS phone ID, repeated keychain prompts | SMS recovery (`001673e`); Anisette state key renamed, forcing re-provisioning | SMS part not applicable (we require a listed number) |
| 2.4.5 (`caa0f66`, `78b103f`) | 0.6.3 `72047a9` | Anisette reset removed the wrong key or failed without a keyring | Reset goes through the storage layer (`9be6fa7`) | We had a comparable reset gap (SSA-AUTH-1, SSA-AUTH-7) |
| unreleased (`06efcb1`, `0e2586b`) | 0.6.4 `aa13fec` | not an authentication fix | error auto-close, certificate filter | none |

No upstream fix for `-29004` existed at the snapshot. Several users reported
that resetting Anisette state helped; others reported continued failures. A
reinstall that was suggested alongside it can lose app data and is **not**
recommended here. Some upstream issue comments push commands that other users
flag as malware; run nothing from those threads.

## Dependency comparison

| Component (pin) | Upstream base | Upstream head | Verdict |
|---|---|---|---|
| SideStore `41c2d0df` (repairs on `22763511`) | `d97ec133` | develop `452e5f97` | No newer authentication or signing commits |
| SideSign `b4107282` (repair on `3036cfb7`) | `752d1ef` | `752d1ef` | No newer commits; open repairs live in AltSign |
| AnisetteKit `25fc5b5d` | `db8b410` | `db8b410` | Client identity is handled in SideSign's sign-in transport |
| minimuxer `254097c2` | `12be70dc` | `f7799c48` | One pairing-file commit, not screened as a repair |
| LiveContainer `26f6e991` (repair on `c17b4ddc`) | `9108ae62` | `8db91242` | Newer signer work deferred; SSA uses ZSign |
| CodeSignKit `d0c67710` (`Package.resolved`) | same | same | ASN.1 bounds fix open upstream |
| GSACryptoKit `eae2590` (`Package.resolved`) | same | same | Keep |
| swift-crypto 4.3.1 (`Package.resolved`) | — | 5.4.0 | Advisories; no affected caller found in SideSign; update later |
| idevice `72c0044c`, jktcp `a46594f6` | fork heads | equal | Transport only |

Not screened: newer `jkcoxson/idevice` commits, libdeflate, RemotePairingKit and
the Unicorn binary.

## Upstream repairs

**Integrated:** none. The repairs in this candidate are local changes to the
maintained forks.

**Missing and applicable (not integrated):**

| Repair | Upstream commit | Why not yet |
|---|---|---|
| SMS 2FA as JSON `PUT` on non-iLoader routes | AltSign `56cd7292`, `468313b6` | Port from a different codebase; needs device sign-in proof |
| User-Agent matches the Anisette identity | AltSign `06c4bdd5`, `a6db2d76` | Tied to the client identity decision |
| Stop repeated 2FA prompts | AltSign `928cd380` | Needs device proof |
| Do not provision removed extensions | SideStore `e4eb1bd9` (PR 1811) | Must change the extension-set check the same way |
| `hsc 434` resync on the legacy path | `5ba595a8` | Lower priority |
| Refresh respects unchecked "Append Team ID" | upstream issue #1831 | Needs our own fix |
| ASN.1 bounds checks | CodeSignKit `3a614286` | Needs a pin and lockfile change |
| ExtensionKit extensions | SideStore PR 1737, SideSign PR 10 | Feature scope |

**Adapted on the owner's decision:** the `Mac OS X;` spelling
(AltStore `f4b8c7a1`; AnisetteKit PR 2 `60c0660d`; isideload `326e5622`,
`a0742ec2`). SideSign rewrites it only on the sign-in address and keeps `macOS;`
as the fallback (see [decision D21](SSA_DECISIONS.md)). It is not yet proven by a
device sign-in.

**Rejected:**

| Change | Reason |
|---|---|
| New identity or re-provisioning on failure, automatic retries (SideStore PR 1842, PR 1809; isideload `8ca39b62`; SideSign PR 1) | Breaks identity preservation and the no-automatic-retry rule |
| `10.12.6` identity (AnisetteKit PR 3) | Users report `-22410` |
| LiveContainer signer fixes `5c4900e1`, `213be7e8` | Patch a signer SSA does not use |

## Incident correlation matrix

Categories: **A** confirmed shared implementation defect, **B** confirmed shared
dependency defect, **C** confirmed upstream disruption, **D** local SSA
regression, **E** configuration-specific, **F** unrelated, **G** insufficient
evidence.

| Date | Incident | Observation | Category | Basis |
|---|---|---|---|---|
| 2026-11-20 | SideStore #1745 | `macOS;` identity receives HTTP 503 | G | Upstream report; no capture from SSA |
| reported on v6.0.1 | SSA #89 (closed) | Refresh, `SS-SIGN-C11-S14-F21` | A for the reporting defect; G for the cause | v6.0.1 and the previous candidate both lost the Anisette error type inside the certificate step |
| before 2026-12-23 | Owner device | Refresh, `SS-SIGN-C11-S14-F21`, certificate present, network preflight passed | A for the reporting defect; G for the cause | Same as above |
| 2026-12-21 | SSA #90 | Sign-in, `S02-T13` | G | Anisette fetch failed; type not recorded by that build |
| 2026-12-22 on | iLoader `-29004` reports | Sign-in rejected by Apple | F against the SSA signatures | Different step; same-cause not excluded |
| 2026-12-23 | SSA #91 | Sign-in, `S02-T13`, iOS 27.2.1 | G | As #90 |
| 2026-12-25 | Owner device | Refresh, `SS-SIGN-C11-S14-F80-T52` (`anisetteRemoteInvalidResponse`) | C for the server's rejection of older identities; the reply to this device was not captured | See "Remote Mac identity rejection" below |

No incident is category B or D on current evidence. The one category C entry is
the server behaviour added on 2026-12-25. The saved Remote Mac
identity route and its unreachable reset exist in the v6.0.1 source
(SideStore `dc3f5d7`) as well as the previous candidate, so they are not a
regression introduced after v6.0.1.

## Authentication state and persistence

| Question | Finding (source reading) |
|---|---|
| Where the remote identity lives | Versioned record and route marker in the keychain service suffixed `.remote-anisette`, device-only, not synchronized |
| Account binding | Route and record are bound to a digest of Apple ID, DSID and token; a mismatch requires a manual sign-in. Team is not part of this record |
| Partial or concurrent writes | Commit runs in a shared transaction, checks current credentials and the expected marker, and reads back; reset advances a generation so an in-flight sign-in cannot restore the old identity |
| Sign Out | Keeps the identity by design |
| Provisioning during refresh | Never (`mayProvision: false`); a state the provider no longer accepts keeps failing until an explicit reset and new sign-in |
| Signed in but unusable | Possible: the account and local certificate stay visible while Anisette data cannot be obtained |
| Upgrade compatibility | This candidate changes no persisted format; v6.0.1 uses the same keys. An install with a token but no route marker is asked to sign in again |
| Equivalent of the upstream reset defect | Yes, two: the remote identity reset had no caller (repaired), and "Reset adi.pb" keeps the device identifier (open, SSA-AUTH-7) |
| Install versus refresh authentication | iLoader signs in on the computer for installation; refresh uses the app's saved session and fetches Anisette data each time |
| Not examined in this pass | Behaviour of the legacy on-device `adi.pb` under concurrent access; migration from builds older than the route marker on a real device |

No authentication state, Anisette state or certificate is cleared, reset or
replaced automatically.

## Packaged dependency provenance

IPA SHA-256 `ba8c8edb28ca0e417c3e8ea3a879410b94f6505e26dab65a102ade25fd450117`
(25,415,524 bytes), artifact
`experimental-issues-c8ad76227fbd04a319113ca4825cb7f4a7a76ea4-51398143370-1`.
The app records `LCBuilderCommit` `c8ad76227fbd04a319113ca4825cb7f4a7a76ea4`,
the pull-request merge commit whose tree equals the candidate's.

| Owner | Commit |
|---|---|
| AnisetteKit | `25fc5b5d634c74280ee714c1ed090e3358cde454` |
| LiveContainer | `26f6e991b6692f131ccb2b1432256f09d507da3d` |
| LiveContainer/OpenSSL | `623c84da314e85363236507ca38a4bde65df21c3` |
| LiveContainer/litehook | `a7e9f599d7f0b3d77008ad62bf10cb10dab6eca9` |
| RemotePairingKit | `e3f70d16c0c551540a533a39d540e78e5b0a60a8` |
| SideStore | `41c2d0dfc4bc1ea38037998807c5560fe26ec7a1` |
| SideStore/Dependencies/SideSign | `b410728252f50eac02f601437e5a069ef90a074c` |
| SideStore/Dependencies/minimuxer | `254097c229ccbe7b37c8b64c055ecfb68243ab4f` |
| idevice | `72c0044c62b4b28e813fb6670dfd4651622bf20a` |
| idevice/cpp/plist_ffi | `66e6e6362b58bc361725c3e1b0a34af498aa2b3a` |
| jktcp | `a46594f6af56b66b6d9342ed9f5ee6d1b7fb9cc9` |

## Remote Mac identity rejection (2026-12-25)

On 2026-12-25 the Remote Mac server answered `v3/get_headers` for a synthetic
identity with HTTP 200, `result: GetHeadersError` and a message containing
`-45061` and "reprovision required". The app mapped every reply other than
headers to `invalidResponse`, so the rejection had no name and no recovery.

| Project (commit read 2026-12-25) | What it does with `-45061` | Adopted |
|---|---|---|
| isideload `aa13fece` (`isideload/src/anisette/remote_v3/mod.rs`) | Treats the reply as not provisioned and provisions again | The recognition rule only; automatic provisioning is not ported (D22) |
| Cartouche `3d2c70a3` (release note 0.11.2) | Reports Apple refusing mismatched sign-in data since October and starts afresh by itself | Not ported |
| iLoader v2.4.3 (2026-11-29), v2.4.5 (2026-12-13) | Adds, then repairs, a "Reset Anisette State" action | SSA already has an owner-confirmed reset (D18) |

LoopSign `ea6ace96` and altkeeper `ee61a7a7` also mention the code; their
handling was not reviewed in detail. Whether Apple accepts a newly provisioned
identity for this account has not been tested: nothing was provisioned from the
audit host.

## Sign-in data shown as another Mac: `-22410` (2026-12-27)

The owner's sign-in with On-Device Anisette ended with this number. What others report:

| Source (read 2026-12-27) | What it says |
|---|---|
| nab138/iloader #1648 | The same identity passes or gets `-22410` depending only on the letter case of the device number. It must be shown exactly as it was made |
| nab138/isideload #37 | Saved data keeps getting it after the server or the client description changed. The maintainer made everyone create new data |
| xtool-org/xtool #538 | It came with an identity made before the client description was rewritten. A new one, made with the description used at the sign-in, worked |
| altstoreio/AltStore #1894 | A fixed Mac model that is not the server's own gets it since 2026-12-12 |
| SideStore/SideStore #1745 | `macOS;` is blocked with 503. After the change to `Mac OS X;` the saved data gets `-22410` |
| SideStore/SideStore #1745, #1765 | Making new On-Device data fails with HTTP 401 at the last step, and then with `-45063` |

Adopted: the meaning, as a message of its own (SSA-AUTH-11). Not adopted: a reset of the
On-Device data, because nothing can replace it at the moment, and the made-up serial number
that some people enter against `-29004` (SideStore #1862). The way that works in #1745 is a
server on a real Mac. A normal sign-in of this app uses one already.

## Background work: what iOS allows (2026-12-27)

What Apple says about the time that automatic refresh depends on:

| Source (read 2026-12-27) | What it says |
|---|---|
| [BGProcessingTask](https://developer.apple.com/documentation/backgroundtasks/bgprocessingtask) | Runs only while the device is idle. The system ends it when somebody starts to use the device |
| [Choosing background strategies](https://developer.apple.com/documentation/backgroundtasks/choosing-background-strategies-for-your-app) | Such work is meant for the night, while the device charges |
| [setTaskCompleted(success:)](https://developer.apple.com/documentation/backgroundtasks/bgtask/settaskcompleted(success:)) | An app that does not answer in time may be ended |
| [Extending background execution time](https://developer.apple.com/documentation/uikit/extending-your-app-s-background-execution-time) | `beginBackgroundTask` gives an app that is left some time to finish. It is not meant for extensions |
| [Low Power Mode](https://support.apple.com/101604) | Turns off Background App Refresh |

Used in SSA-AUTO-1 to SSA-AUTO-3. Not found: a statement of Apple about closing an app in the
app switcher and this kind of task, so the app only asks not to do it.
