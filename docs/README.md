# Architecture

LiveContainer hosts the interface and guest apps. Embedded SideStore handles
accounts, provisioning, installation and refresh through a bounded service bridge.
Normal use stays in Home, Apps, Sources, Refresh and Settings.

## Components

- **LiveContainer:** host navigation, guest containers and guest lifecycle.
- **SideStore:** app database, account and installation/refresh operations.
- **SideSign / AnisetteKit:** signing, authentication and anisette integration.
- **minimuxer / idevice / jktcp:** device transport and native interfaces.

The supported same-device refresh route is LocalDevVPN, Lockdown,
CoreDeviceProxy, CDTunnel and RSD. Wi-Fi and device-specific pairing are required;
a VPN connection alone does not establish that refresh succeeded.

Manual foreground refresh can hand off to LocalDevVPN through its supported URL
scheme and recheck connectivity on return. Background refresh cannot launch a
separate app or modify a VPN profile owned by its provider. The
[LocalDevVPN source](https://github.com/jkcoxson/LocalDevVPN/blob/ea9a6f496fd2708f2b7924a890ad0fddf20c6de7/LocalDevVPN/ContentView.swift#L305-L313)
installs On Demand rules separate from its launch-time auto-connect setting.
The current cold readiness path scans only the explicitly configured SideStore
peer override. With no override, it has no destination when no tunnel is
available. Apple's [On Demand matching documentation](https://developer.apple.com/documentation/networkextension/neevaluateconnectionrule/matchdomains)
does not establish that a numeric socket probe will activate the App Store
provider. A host preflight admission log alone is not proof of CoreDevice
readiness or a verified refresh.

<a id="85-device-qualification"></a>
### #85 device qualification

1. Record the candidate IPA SHA-256, LocalDevVPN version, device and iOS version.
   First verify an ordinary scheduled run with the VPN connected and PC/USB
   disconnected.
2. Configure the same Device IP as SideStore's explicit peer override and use
   a provider profile with On Demand enabled. Start disconnected on the same
   Wi-Fi and wait for an actual iOS background run without opening either app.
   Correlate the trigger, readiness probe, provider connection, owned
   CoreDevice readiness and independently confirmed expiration advance.
3. Check no override, disabled or mismatched rule, missing Wi-Fi, a changed
   subnet with invalid peer, an unrelated VPN interface, unreachable peer,
   and iOS expiry before readiness. Require safe stop before mutation when
   readiness cannot be established. If iOS does not launch the task, record
   it as not exercised, not an activation failure.
4. Verify the foreground handoff still rechecks connectivity. Keep evidence
   redacted; never capture pairing data, credentials or exact addresses in a
   public report. No automatic VPN teardown is promised.

## Repository responsibilities

Application source lives in the component repositories. This repository contains
build and packaging tools, regression tests and source/artifact validation.
Current integration contracts and validation inputs live under `ci/`.

See [installation and updates](../README.md), [build entry points](../ci/README.md)
and [contributing](../CONTRIBUTING.md). Each release records its exact source and
artifact identity; tests for one source graph do not qualify a different build.
