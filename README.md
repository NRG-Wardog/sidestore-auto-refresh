# LiveContainer + SideStore Auto-Refresh

<!-- README language selector -->
[English](README.md) · [简体中文](README.zh-CN.md) · [繁體中文](README.zh-TW.md) · [Русский](README.ru.md) · [עברית](README.he.md)
<!-- /README language selector -->


An independent LiveContainer + SideStore build with a unified interface for guest apps, signing, installation, and on-device refresh.

Normal use stays in **Home / Apps / Sources / Refresh / Settings**. A computer is needed for initial installation and pairing. Refreshing needs **Wi-Fi and a small VPN app**, see [Set up the VPN](#vpn); cellular-only refresh is not a supported promise.

This is not an official [LiveContainer](https://github.com/LiveContainer/LiveContainer) or [SideStore](https://github.com/SideStore/SideStore) release.

<a id="verification-status"></a>
## Download

**[Download v6.0.1 IPA](https://github.com/NRG-Wardog/sidestore-auto-refresh/releases/download/v6.0.1/LiveContainer-SideStore-v6.0.1.ipa)** · [Release notes and limitations](https://github.com/NRG-Wardog/sidestore-auto-refresh/releases/tag/v6.0.1)

File: `LiveContainer-SideStore-v6.0.1.ipa`

SHA-256: `eaca3f28b32b4a14acc0b1bf16237348f528de18a6eed37552b80d65fb9f84d3`

GitHub source archives are not installable IPAs. Verify the filename and checksum, not just the displayed app version. Read the release notes for exact-build verification and known limitations; a successful build is not proof that every device flow works.

<a id="installation"></a>
## Install

You need a supported iPhone or iPad, a computer, an Apple Account for signing, device-specific pairing data, and [iLoader 2.3.1 or newer](https://github.com/nab138/iloader/releases/latest) or a compatible IPA installer.

1. Download the IPA above. Connect the device by USB, unlock it, and trust the computer. On Windows, install Apple's device drivers if needed.
2. In iLoader, select the device, sign in with the signing Apple Account, then choose **Installers → Import IPA**. Select this project's IPA, not iLoader's stock SideStore or LiveContainer package.
3. Keep the required extensions, including **LiveProcess**, and finish installation with the device connected and unlocked.
4. If prompted, trust the developer under iOS **Settings → General → VPN & Device Management**. Enable **Settings → Privacy & Security → Developer Mode** and confirm after restarting.
5. In iLoader, open **Management → Manage Pairing File**, rescan installed apps if needed, and use **Place** for the installed app. The pairing data must belong to this exact device.

**Pairing files contain private device credentials. Never attach them to an issue, public log, or screenshot.**

<a id="vpn"></a>
### Set up the VPN

SideStore reaches the device through a small VPN app on the device itself. Without that app, or without Wi-Fi, apps cannot be installed or refreshed. Only one VPN can be on at a time, so turn off every other VPN.

**Apple removed LocalDevVPN from the App Store in December 2026** ([developer's note](https://github.com/jkcoxson/LocalDevVPN#download)).

- **You have it:** keep it. Do not delete it, and turn off **Offload Unused Apps** in the App Store settings of iOS.
- **You downloaded it before:** in the App Store, tap your photo, then **Apps & Purchase History → Your Apps → Not on this iPhone**, and download it again.
- **You are new, or cannot get it:** use [WireGuard](#wireguard) instead. Signing LocalDevVPN yourself needs a paid Apple Developer account.

<a id="localdevvpn"></a>
#### LocalDevVPN

The official app is by **Coxson Engineering LLC**. This route does not require an additional IKEv2/IPsec VPN.

1. In iOS **Settings → Wi-Fi → ⓘ**, check the current **IP Address** and **Subnet Mask**.
2. Choose **two different unused IPv4 addresses in the same subnet as the current Wi-Fi connection**. Do not use the phone, router, computer, or another device's address. Check the router's lease/client list; a failed ping alone does not prove an address is unused.
3. In **LocalDevVPN → Settings → Network Configuration**, enter the selected **Tunnel IP** and **Device IP**, each with **`/32`**.
4. Enable **Allow Intermediate Addresses**, tap **Done**, then **Save & Apply**.
5. Connect LocalDevVPN and verify the saved addresses in **Session Details**.

For example, only on a `192.168.1.x` network with mask `255.255.255.0`, unused `192.168.1.240/32` and `192.168.1.241/32` could be used. Do not copy these addresses without checking your network.

**When the Wi-Fi subnet changes, update both addresses before refreshing.**

LocalDevVPN owns its VPN profile. SSA cannot start, edit, or stop it directly
from a background task. With Wi-Fi but no tunnel, SSA can run a bounded,
pre-mutation scan only when an explicit SideStore peer override is configured
to the same Device IP as LocalDevVPN. A peer learned from a live tunnel does
not establish cold-start eligibility. Apple's On Demand rule documentation
does not guarantee that a numeric TCP probe will activate that profile.
Until the exact versions and configuration pass the
[device checks](docs/README.md#85-device-qualification), leave LocalDevVPN
connected for scheduled refresh. A readiness scan is not verified refresh.

<a id="wireguard"></a>
#### WireGuard, if you cannot get LocalDevVPN

SideStore supports this way, but **it is not yet tested on a device with this combined app**. It does not work together with **Cellular Refresh**.

1. Install [WireGuard](https://apps.apple.com/app/wireguard/id1441195209) from the App Store. It is free, but not offered in every country.
2. On the device, download [SideStore.conf](https://github.com/SideStore/SideStore/releases/download/0.3.1/SideStore.conf), the tunnel file made by SideStore. In WireGuard, tap **+ → Create from file or archive**, choose the file, and allow the VPN configuration.
3. In WireGuard, open the tunnel and tap **Edit**. Under **On-Demand Activation**, turn on **Wi-Fi**, and save. The tunnel then turns on by itself whenever the device uses Wi-Fi, so you do not have to open WireGuard before an install or refresh.
4. On iOS 26.4 or newer, also change the addresses. Choose two unused addresses as in steps 1 and 2 of [LocalDevVPN](#localdevvpn). In WireGuard, open the tunnel, tap **Edit**, and enter the first address as **Interface → Addresses** and the second one as **Peer → Allowed IPs**, each with **`/32`**. Change nothing else, and save.
5. In this app, open **Settings → Installation and Signing Options** and turn on **WireGuard EMP**.
6. Turn on the tunnel in WireGuard once. Then close this app completely and open it again.

The tunnel only carries SideStore's own connection on this device, not your internet traffic. Only one VPN can be on at a time: turn the tunnel off in WireGuard before you use another VPN, and on again afterwards.

If the connection stops working after a long pause, close this app completely and open it again. This is a [known problem in SideStore](https://github.com/SideStore/SideStore/issues/1839).

#### If the app cannot connect

Versions after 6.0.1 show these messages. In 6.0.1, go through the rows from top to bottom.

| The app says | What to do |
| --- | --- |
| **No Wi-Fi** | Connect the device to Wi-Fi. Mobile data is not enough. |
| **VPN app needed** | Set up LocalDevVPN or WireGuard as described above. If WireGuard is set up already, open it and turn on its tunnel. |
| **LocalDevVPN is off** | Open LocalDevVPN and tap **Connect**. |
| **The VPN is on, but it does not work** | Turn off every other VPN. Compare the two addresses with the steps above. In LocalDevVPN, and in WireGuard on iOS 26.4 or newer, both must belong to the Wi-Fi you use now, end in `/32`, differ from each other, and be unused. In LocalDevVPN, turn on **Allow Intermediate Addresses**, tap **Save & Apply**, then disconnect and connect again. With WireGuard, check that **WireGuard EMP** is on, then close this app completely and open it again. |
| **SideStore is not ready** | Close this app completely, open it and start the install or refresh again. |
| **Pairing file not loaded**, **Pairing file not accepted** | Place the pairing file of this device again, as in step 5 of [Install](#installation). |

### Sign in and refresh

Authentication uses the external Mac anisette provider `mac-ani.jkcoxson.com` and retains its identity in Keychain. This is a third-party network/privacy trust boundary, not entirely local authentication. Review it before signing in; do not publish provider identity material.

1. With Wi-Fi and the VPN connected, open **Settings → Account and Signing → Sign In / Authenticate** in the installed app.
2. Open **Refresh** and run a manual refresh.
3. Check the final result in refresh history/verification. Starting a task or handing it off is not a successful refresh.
4. Only after a manual refresh succeeds, enable automatic refresh in **Refresh** and choose an available six-hour, daily, or weekly schedule.
5. Enable iOS Background App Refresh and allow notifications if you want refresh and expiration alerts.

After initial setup, the computer should not need to remain connected for the supported refresh path. **Background execution is best-effort:** iOS controls when tasks run, and it does not guarantee that a disconnected LocalDevVPN profile will activate for every scheduled run. Check the last verified refresh before signing expires; a preferred time is not an exact alarm.

<a id="updating-without-losing-your-setup"></a>
## Update safely

- Back up important guest data first and read the [release upgrade notes](https://github.com/NRG-Wardog/sidestore-auto-refresh/releases/tag/v6.0.1).
- Install over the matching existing **LiveContainer** app using the **same signing identity (Apple Account / Personal Team) and matching identifiers**.
- Keep required extensions, including **LiveProcess**. Do not delete the app first as a routine update step.
- A standalone SideStore IPA is not a replacement for the combined LiveContainer IPA.
- Do not reset account, app, or pairing data as speculative recovery.

<a id="troubleshooting"></a>
## Troubleshooting

Check these before changing data:

- Exact IPA/build, developer trust, Developer Mode, and required extensions.
- Wi-Fi and the VPN are on. The official LocalDevVPN needs two unused same-subnet `/32` addresses, **Allow Intermediate Addresses**, and **Save & Apply**. See [Set up the VPN](#vpn).
- Pairing belongs to the device and **Account and Signing** authentication is complete.
- The reported failing stage: network/VPN, CoreDevice/RSD, pairing, authentication, signing, or installation.
- If automation did not run, try a manual refresh and check iOS Background App Refresh.

Report the build, device/iOS version, failing action, and a minimal redacted error in [Issues](https://github.com/NRG-Wardog/sidestore-auto-refresh/issues). Never include pairing records, credentials, private keys, or unredacted device logs.

### Apple refuses the sign-in before checking your password

Since late December 2026, Apple refuses most new sign-in data, whichever app made it. The app reports this as `-29004` and tries new data by itself, up to 200 times within five minutes. Keep it open during that time. A new password, another account or a reset does not help.

If iLoader still signs in on your Windows PC, the app can use iLoader's sign-in data:

1. Do not use **Reset Anisette State** in iLoader. It deletes the data that Apple accepts. iLoader 2.4.6 starts with another server, where it can replace this data. Choose **Jkcoxson** in its settings before you sign in with that version.
2. Connect the iPhone by USB, unlock it, and run [copy_iloader_sign_in.py](scripts/copy_iloader_sign_in.py) with [Python](https://www.python.org/downloads/) 3.9 or newer: `py copy_iloader_sign_in.py`
3. Open the app and sign in as usual. The sign-in form says that the data from your computer is ready.

The program copies this data to your iPhone and nothing else: no Apple Account, password, or certificate. It sends nothing over the internet. Keep the data private.

If the code is `-22410`, Apple did not accept the sign-in data that the app used. Your password is not the problem. This happens when On-Device was chosen under **Advanced diagnostics**. Sign in the normal way instead: it uses Remote Mac, and so does every refresh after it, whether **On-Device Anisette** is on or off. If the normal sign-in ends with `-22410` twice, open **Settings → Anisette Servers**, tap **Reset Remote Mac Identity**, and sign in once more.

### LiveContainer2 shows no apps

LiveContainer2 opens only the apps that you share with it. This lets you keep two apps open at the same time: one in LiveContainer and one in LiveContainer2.

1. In LiveContainer, open **Apps**. Under **LiveContainer Guests**, hold the app and tap **Settings**.
2. Tap **Convert to Shared App**, then **Move**. The app stays in LiveContainer too and keeps its data.
3. Open LiveContainer2. The app is under **Apps** there. If it is missing, close LiveContainer2 completely and open it again.

Signing in, installing and refreshing stay in LiveContainer, the one you installed first. After you update the app, install LiveContainer2 again under **Settings → Multiple LiveContainers**.

### Automatic refresh did not run

iOS decides when it starts a refresh, usually at night. All of this has to be true then:

- Background App Refresh is allowed for LiveContainer in the iOS Settings, and Low Power Mode is off.
- Wi-Fi is on, and your VPN app is connected.
- The device is charging, and nobody uses it. As soon as somebody uses it, iOS stops the refresh.
- LiveContainer's own screen was the last thing you opened there, and you did not close it in the app switcher. While another app is open in LiveContainer, no refresh can start. Apps in LiveContainer2 are not in the way.

In versions after 6.0.1, **Home → Open Refresh Manager** says what automatic refresh is doing and what it is waiting for. If something goes wrong, tap **Copy Refresh Diagnostics** there and add the text to your report.

<a id="build-it-yourself"></a>
## Development

This repository maintains build scripts, patches, and tests for the combined app and its dependencies.

- [Documentation](docs/README.md)
- [Build and test guide](ci/README.md)
- [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md)

Follow [Contributing](CONTRIBUTING.md) for focused checks and their prerequisites, then run `git diff --check`. Full validation requires external source checkouts and native toolchains; native iOS builds use the supported macOS/Xcode workflow in the build guide.

## License

Repository-authored work is covered by [MIT](LICENSE) unless stated otherwise. Upstream components retain their own licenses; see [third-party notices](THIRD_PARTY_NOTICES.md).
