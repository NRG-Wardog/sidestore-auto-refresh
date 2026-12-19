# SSA Architecture

Current source: `fix/ssa-84-85-86` @ `52112cb` (sidestore-auto-refresh repository).
Production source definition: [ci/build/candidate-graph.json](ci/build/candidate-graph.json).

## Product shape

SSA ships as one combined iOS application: **LiveContainer hosts the interface
and guest apps**, and an **embedded SideStore** provides accounts, provisioning,
installation and refresh through a bounded service bridge
(`SideStoreSupport.framework`). Normal use stays in Home / Apps / Sources /
Refresh / Settings.

```
┌──────────────────────────── iPhone / iPad ────────────────────────────┐
│ LiveContainer.app                                                    │
│  ├─ LiveContainer (host executable, LCBootstrap)                     │
│  ├─ LiveContainerShared.framework                                    │
│  ├─ LiveContainerSwiftUI.framework  ── UI shell, scheduler, preflight │
│  ├─ SideStoreSupport.framework     ── bounded SideStore service bridge│
│  ├─ SideStoreApp.framework         ── embedded SideStore app payload  │
│  ├─ SideStore.framework           ── embedded SideStore components    │
│  ├─ LiveProcess.appex / LaunchAppExtension / ShareExtension           │
│  └─ guest app containers (LiveContainer data)                         │
│                                                                       │
│ Refresh transport: LocalDevVPN → Lockdown → CoreDeviceProxy →        │
│                    CDTunnel → RSD → minimuxer/idevice                 │
└───────────────────────────────────────────────────────────────────────┘
```

## Pinned components

| Component | Repository | Commit |
|---|---|---|
| LiveContainer | NRG-Wardog/LiveContainer | `a555d707d21244efabd7badcc39312900edd096d` |
| SideStore | NRG-Wardog/SideStore | `c5ee3b0c7dd1d6ce59da983f8ee15875651b6439` |
| SideSign | NRG-Wardog/SideSign | `3036cfb7803844842d604d17d9697ddbbbc4d50f` |
| minimuxer | NRG-Wardog/minimuxer | `254097c229ccbe7b37c8b64c055ecfb68243ab4f` |
| AnisetteKit | NRG-Wardog/AnisetteKit | `25fc5b5d634c74280ee714c1ed090e3358cde454` |
| idevice | NRG-Wardog/idevice | `72c0044c62b4b28e813fb6670dfd4651622bf20a` |
| jktcp | NRG-Wardog/jktcp | `a46594f6af56b66b6d9342ed9f5ee6d1b7fb9cc9` |
| RemotePairingKit | mahee96/RemotePairingKit | `e3f70d16c0c551540a533a39d540e78e5b0a60a8` |
| OpenSSL (LiveContainer) | krzyzanowskim/OpenSSL | `623c84da314e85363236507ca38a4bde65df21c3` |
| litehook (LiveContainer) | LiveContainerMirror/litehook | `a7e9f599d7f0b3d77008ad62bf10cb10dab6eca9` |
| plist_ffi (idevice) | jkcoxson/plist_ffi | `66e6e6362b58bc361725c3e1b0a34af498aa2b3a` |
| LocalDevVPN (runtime, App Store) | jkcoxson/LocalDevVPN | `ea9a6f496fd2708f2b7924a890ad0fddf20c6de7` documented |

LocalDevVPN is a separately installed runtime dependency, not part of the IPA.

## Execution flows and ownership

| Flow | UI entry | Service implementation | State owner | Persistence |
|---|---|---|---|---|
| Setup / pairing | Setup Assistant (`V3SetupAssistantIntent`, `V3UnifiedShell`) | SideStore `SignInOperation`, minimuxer pairing | `V3SetupSnapshotOutcome` | App Group, keychain, pairing record |
| Apple/anisette auth | Settings → Account and Signing | `AuthManager`, AnisetteKit, SideSign `Authentication` | `V3DiagnosticProviderSequence` | Keychain identity |
| VPN readiness | Refresh / background task | `LiveContainerNetworkPreflight`, `LiveContainerVPNActivationWaiter`, minimuxer `DeviceConnectionManager`/`NetworkObserverService` | preflight admission | none (bounded, per-run) |
| Individual / Refresh All | Refresh | `PipelineExecutor` → `FetchProvisioningProfilesOperation` → `ResignAppOperation` → `InstallAppOperation` | `RefreshGroup`, operation contexts | Core Data, recovery journal |
| Host self-refresh | Refresh | Same pipeline with host identity rules | SideStore service | Core Data |
| Background refresh | BGTask scheduler | `LiveContainerAutoRefreshScheduler` → `BackgroundRefreshAppsOperation` | refresh admission / recovery journal | `operation-recovery.plist` |
| Expiration monitoring | Home/Refresh badges, notifications | `MaintenanceManager`, refresh history | InstalledApp expiration | Core Data + notifications |
| Clone creation (LC2/LC3) | Settings → Multi-LiveContainer | `archiveIPAWithBundleName` in `LCUtils.m` | clone Info.plist identity | generated IPA |
| Diagnostics | Settings → Diagnostics | `V3DiagnosticProviderSequence`, diagnostic export | bounded history | local export only |

## Refresh state machine

Named states used by the audit (implementation vocabulary varies by layer):

```
Idle → Scheduled → Preflight → WaitingForNetwork / WaitingForVPN
     → Authenticating → PreparingProfiles → Signing → Installing → Verifying
     → Success | PartialSuccess | Failed | Cancelled
     → Unconfirmed → RecoveryRequired
```

Guards and invariants (from the pinned sources and contracts):

- A run holds an admission record (`refreshAdmission*`) before any mutation.
  A second request cannot bypass an active hold.
- The recovery journal records reserve → dispatch → settle. An unknown
  acknowledgment leaves an `uncertain` record; it is never auto-retried and is
  only reconciled after a device check or authoritative readback.
- `Unconfirmed` is not success. Success requires post-installation
  verification, and per-app results are tracked independently so one app's
  success cannot mask another app's failure.
- The host self-refresh is subject to the same admission rules as guest apps;
  host replacement has its own staged-reinstall reconciliation.
- Background execution is best-effort: iOS decides whether a scheduled task
  runs, and a VPN profile owned by another provider cannot be modified from
  the background.

## Evidence boundaries

- Static source projections (Python) can run on any OS with owner sources.
- Swift/clang native suites need macOS + Xcode.
- Simulator rendering, IPA packaging and physical-device refresh need their own
  documented prerequisites.
- No artifact from a different source graph qualifies this candidate.
