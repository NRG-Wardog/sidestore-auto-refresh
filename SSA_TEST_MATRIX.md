# SSA Test Matrix

Traceability from user journeys and issues to executable evidence or an
explicit device-validation requirement. No row is "covered" by a skipped test.

Legend: **P** = portable Python evidence available in this environment;
**N** = native Swift/clang/Xcode evidence required (macOS CI); **D** = physical
device required. A row is only qualified when every required column is met.

## User journeys

| Journey | Evidence | P | N | D | Status |
|---|---|---|---|---|---|
| Initial installation / IPA admission | `scripts/verify_candidate_ipa.py`, `tests/test_verify_candidate_ipa.py` | yes | yes | yes | P partial; N/D pending |
| Setup Assistant readiness | presentation suite (`V3UnifiedShell`, setup intent) | yes | yes | yes | P partial; N/D pending |
| Pairing | `tests/host/test_v3_shared_app_group.py`, minimuxer contracts | yes | yes | yes | P partial; N/D pending |
| Apple Account authentication | `tests/authentication/*` | yes | yes | yes | D: sign-in with Remote Mac (`4ead90c`), by the owner's reports |
| Anisette authentication | `tests/authentication/test_anisette_isolated_otp.py` | no | yes | yes | D: Remote Mac works; On-Device is refused by Apple with `-22410` (2026-12-27) |
| VPN setup and connection | `tests/ci/vpn/test_runner.py`, cold-VPN projections | yes | yes | yes | P partial; N/D pending |
| Application import | installation suite | yes | yes | yes | P partial; N/D pending |
| Source management | installation suite | yes | yes | yes | P partial; N/D pending |
| App ID and certificate management | installation + authentication suites | yes | yes | yes | P partial; N/D pending |
| Individual app refresh | `tests/refresh/*`, preservation projections | yes | yes | yes | D: a refresh gave new expiry dates (2026-12-27), by the owner's report; one app or all was not said |
| Refresh All (per-app results) | `tests/refresh/*` | yes | yes | yes | D: Refresh All gave new expiry dates with `fcc42d1` (2026-12-28), by the owner's report. One with a failing app was not tried |
| Host self-refresh | `tests/refresh/test_refresh_scheduler.py` | yes | yes | yes | P partial; N/D pending |
| Non-host app refresh | `tests/refresh/*`, `tests/installation/test_v3_provisioning_extension_identity.py` | yes | yes | yes | P partial; N/D pending |
| Guest app signing | installation suite + SideSign native suite | yes | yes | yes | N/D pending |
| Background refresh | `tests/refresh/test_refresh_scheduler.py`, `tests/refresh/test_automatic_refresh.py` | yes | yes | yes | P: the whole scheduler with doubles for iOS. D: turned on with `fcc42d1` (2026-12-28); no refresh at night reported yet |
| Expiration monitoring | maintenance/health contracts | yes | yes | yes | P partial; N/D pending |
| Notifications | presentation suite | yes | yes | yes | P partial; N/D pending |
| Recovery after interruption | `tests/ci/native/test_refresh_truth_receipt.py`, refresh suite | yes | yes | yes | P partial; N/D pending |
| LiveContainer2/3 creation | `tests/test_clone_dependency_closure.py` (static closure) | yes | yes | yes | P passes; N/D pending |
| Clone installation and launch | none | no | yes | yes | D: LC3 (`c2c95ec`) and LC2 (2026-12-27, and again with `fcc42d1` on 2026-12-28) opened, by the owner's reports |
| Update existing installation | preservation suites | yes | yes | yes | D: `fcc42d1` installed over an earlier version with iLoader (2026-12-28), by the owner's report. The step from v6.0.1 itself was not tried on its own |
| Data and settings preservation | preservation suites (`tests/ci/native/test_preservation_*`) | yes | yes | yes | P partial; N/D pending |

No physical device, simulator or Xcode is available in this environment, so no
row can be marked `DEVICE_VERIFIED` here.

## Known issues

| Issue | Root cause evidence | Regression evidence | Device validation |
|---|---|---|---|
| #84 unexpectedProfileKeys | Source diff v6.0.0/v6.0.1 → candidate (`replacingOccurrences` → `rebase`) | preservation successor + extension identity projections | YouTube, Spotify: pending |
| #85 automatic VPN readiness | Background ownership limitation documented | cold-VPN projections pass | On Demand activation, RSD readiness: pending |
| #86 unconfirmed refresh lock | Journal reserve/dispatch/settle + reconciliation audit | refresh/recovery/truth projections pass | Interrupted install, host replacement: pending |
| #88 clone missing framework | Validator REJECT at pin, PASS at fixed commit | 21 controls pass; packaged IPA closure passes and rejects an extra support-framework removal | LC3 (`c2c95ec`) and LC2 (2026-12-27) opened, by the owner's reports |

## Mandatory device scenarios (owner testing)

Status categories are separate and must be recorded individually:
`REGISTER_PASS`, `SCHEDULE_PASS`, actual `TRIGGER`, `OPERATION_START`, verified
`COMPLETE`.

1. Fresh setup (pairing, sign-in, first manual refresh).
2. Upgrade v6.0.0 → v6.0.1 → candidate without deleting account/app/pairing data.
3. Host self-refresh and non-host refresh (YouTube with extensions).
4. Spotify preservation refresh (PR #83 cases), with the existing installation checked before/after.
5. Refresh All with one deliberately failing app: partial result must be shown per app.
6. Background refresh with LocalDevVPN connected.
7. Background refresh from disconnected VPN with explicit peer override (where supported).
8. Recovery from an unconfirmed refresh: acknowledge the exact attempt, verify no auto-retry, then recover.
9. LiveContainer2 launch and LiveContainer3 launch (both installation routes).
10. Expiration actually advances on the installed profile after a verified refresh. Reported by the
    owner on 2026-12-27 for an earlier version, most likely `4ead90c`.
11. Wi-Fi loss, wrong VPN interface, changed subnet, unreachable peer, activation timeout, background expiry.
12. Diagnostic export preview and redaction check.

Capture the IPA SHA-256, LocalDevVPN version, device model, iOS version and
whether each category (`REGISTER_PASS` … `COMPLETE`) was actually reached.
Never attach pairing records, credentials or private logs.
