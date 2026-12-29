# Questions and answers (Q&A)

<!-- FAQ language selector -->
[English](FAQ.md) · [简体中文](FAQ.zh-CN.md) · [繁體中文](FAQ.zh-TW.md) · [Русский](FAQ.ru.md) · [עברית](FAQ.he.md)
<!-- /FAQ language selector -->

Answers for **LiveContainer** + SideStore 6.0.2. For full setup steps, see the [main page](README.md).

## Contents

- [Signing in](#signing-in)
- [VPN and connection](#vpn-and-connection)
- [Refreshing](#refreshing)
- [Installing and managing apps](#installing-and-managing-apps)
- [LiveContainer2 and LiveContainer3](#livecontainer2-and-livecontainer3)
- [Updating and older versions](#updating-and-older-versions)
- [Reporting a problem](#reporting-a-problem)

<a id="signing-in"></a>
## Signing in

### Sign-in stops at "Prepare the sign-in" with "Authentication could not obtain valid Anisette data." (`T55`, `-45061`, or `SS-AUTH-C11-S02-T13-A06` in 6.0.1)

Reset the Remote Mac identity in 6.0.2, then sign in again. A refresh or an install can show an error ID with `T55` for the same reason.

Your iPhone still uses sign-in data saved earlier, and the server no longer accepts it. Trying again fails every time. Your password is not the problem. In 6.0.2 this stops at step 1 (**Prepare the sign-in**) with an error ID containing `T55` (such as `SS-AUTH-C11-S02-T55-A06`), and the text from **Copy Diagnostics** shows `-45061`. In 6.0.1 the same problem showed `SS-AUTH-C11-S02-T13-A06`, and 6.0.1 has no reset button, so update to 6.0.2 over the old version first; see [Update safely](README.md#updating-without-losing-your-setup).

1. If you are still signed in, open **Settings**, go to **Account and Signing**, and tap **Sign Out** first.
2. Open **Settings**. Under **Services**, tap **Anisette Servers**.
3. Tap **Reset Remote Mac Identity**, then confirm with **Reset Identity**.
4. Sign in again and keep the app open for up to five minutes. Apple refuses most new sign-ins at the moment, so the app keeps trying by itself.

Your certificates, pairing file, apps, and app data are kept. This has been confirmed on a real iPhone with 6.0.2.

When not to do this reset: do not reset when signing in and refreshing work, and do not reset when the error code is `-29004` or `-20970`. For those codes, Apple refuses the sign-in itself; a reset does not help and throws away data that Apple may already accept.

### Apple refuses sign-in with `-29004` or `-20970` even with the right password

Update to 6.0.2 if you are on an older version, then sign in and keep the app open for up to five minutes.

Since late December 2026, Apple refuses most new sign-in data before checking your password. Version 6.0.1 and older fail with `-20970` because they do not send what Apple expects now. Version 6.0.2 sends the expected data and tries again by itself up to 200 times within five minutes.

Do not change your password, switch accounts, revoke certificates, delete the app, or reset the Remote Mac identity. None of those help for `-29004` or `-20970`.

If iLoader still signs in on your Windows PC, you can copy iLoader's sign-in data to your iPhone over USB with `copy_iloader_sign_in.py`. Do not use **Reset Anisette State** in iLoader, and in iLoader 2.4.6 choose **Jkcoxson** in its settings first. See [Troubleshooting](README.md#troubleshooting) for the exact steps.

### Sign-in fails with `-22410`, or should I turn on **On-Device Anisette**?

Use the normal sign-in instead of On-Device Anisette. Apple refuses On-Device Anisette at the moment, and your password is not the problem.

The code `-22410` appears when On-Device was chosen under **Advanced diagnostics**. Normal sign-in uses Remote Mac (`mac-ani.jkcoxson.com`), and every refresh after it uses Remote Mac too, whether **On-Device Anisette** is on or off.

If normal sign-in ends with `-22410` twice:

1. Open **Settings**. Under **Services**, tap **Anisette Servers**.
2. Tap **Reset Remote Mac Identity**, then confirm with **Reset Identity**.
3. Sign in once more and keep the app open for up to five minutes.

<a id="vpn-and-connection"></a>
## VPN and connection

### Why do I need a separate VPN app, and can this app turn it on by itself?

Apple does not allow VPN features in an app that is signed with a free Apple Account, so the VPN cannot be built into **LiveContainer**. The app cannot turn a VPN on or off in the background.

When you tap **Refresh All** or install an app yourself while LocalDevVPN is off, 6.0.2 opens LocalDevVPN and continues when you come back. For automatic refresh in the background, iOS does not let one app control another app's VPN, so LocalDevVPN must stay connected.

WireGuard has an **On-Demand Activation** option for **Wi-Fi** that can turn its tunnel on automatically, but WireGuard has not been confirmed on a real iPhone with this combined app yet. See [Set up the VPN](README.md#vpn).

### The VPN is connected, but refresh or install fails (`underlying_code=16`, "unreachable", or `.lockdown UDID not found`)

Check that both VPN addresses belong to the Wi-Fi network you use right now, and turn off every other VPN.

A green "Connected" status in LocalDevVPN only means the tunnel started. Since iOS 26.4, both VPN addresses must be two different unused `/32` addresses on your current Wi-Fi network (for example, `192.168.1.240/32` and `192.168.1.241/32` on a `192.168.1.x` network with mask `255.255.255.0`). The `10.7.x.x` addresses that LocalDevVPN and WireGuard start with do not work on iOS 26.4 or newer.

1. Turn off every other VPN on the device.
2. In LocalDevVPN, enter two unused `/32` addresses from your current Wi-Fi network as **Tunnel IP** and **Device IP**. The first time, LocalDevVPN shows a warning and puts `10.7.x.x` back, so check both fields and enter yours again.
3. Turn on **Allow Intermediate Addresses**, tap **Done**, then **Save & Apply**, and disconnect and connect again.
4. When you switch to a different Wi-Fi network, update both addresses before refreshing.

With WireGuard on iOS 26.4 or newer, also update the two addresses, make sure **WireGuard EMP** is on under **Settings** → **Installation and Signing Options**, and close and reopen **LiveContainer**.

Version 6.0.2 shows plain connection messages (**No Wi-Fi**, **VPN app needed**, **LocalDevVPN is off**, **The VPN is on, but it does not work**, **SideStore is not ready**, **Pairing file not loaded**, **Pairing file not accepted**). Older versions showed `.lockdown UDID not found` or `underlying_code=16` for several connection problems; do not keep recreating the pairing file unless the app specifically says **Pairing file not loaded** or **Pairing file not accepted**. See [LocalDevVPN](README.md#localdevvpn) and [WireGuard](README.md#wireguard).

### I cannot get LocalDevVPN from the App Store — can I use WireGuard?

Yes, if you cannot get LocalDevVPN, use WireGuard — but WireGuard has not been confirmed on a real iPhone with this combined app yet.

Apple removed LocalDevVPN from the App Store in December 2026:

- If you still have LocalDevVPN installed, keep it and turn off **Offload Unused Apps** in iOS App Store settings.
- If you downloaded it before, re-download it from your App Store purchase history.
- If you cannot get it, set up WireGuard with `SideStore.conf`, change both addresses to your Wi-Fi network on iOS 26.4 or newer, and turn on **WireGuard EMP** in **Settings** → **Installation and Signing Options**. WireGuard is free, but not offered in every country.

See [Set up the VPN](README.md#vpn) and [WireGuard](README.md#wireguard) for step-by-step instructions.

### Can I refresh apps on mobile data without Wi-Fi?

No. Mobile data without Wi-Fi is not supported.

Refreshing and installing need both Wi-Fi and your VPN app connected.

<a id="refreshing"></a>
## Refreshing

### Automatic refresh did not run — what does it need?

Automatic refresh during a whole night has not been confirmed on a real iPhone yet. iOS decides when to run it, usually at night, and all of the conditions below must be met at the same time.

- Background App Refresh is on for **LiveContainer** in iOS Settings, and Low Power Mode is off.
- Wi-Fi is on, and your VPN app is connected (this app cannot turn on a VPN in the background).
- The device is charging and nobody is using it. As soon as you use the device, iOS stops the refresh.
- The last screen open inside **LiveContainer** was its own screen, and you did not swipe it closed in the app switcher. While another app is open inside **LiveContainer**, no refresh can start. Apps in LiveContainer2 do not block it.
- If you use LiveContainer2 or LiveContainer3, they were reinstalled from 6.0.2 under **Settings** → **Multiple LiveContainers**. An older copy can disturb automatic refresh.

Open **Home** and tap **Open Refresh Manager** to see what automatic refresh is doing and what it is waiting for. If something goes wrong, tap **Copy Refresh Diagnostics** there and include the text in your report. See [Troubleshooting](README.md#troubleshooting).

### Refresh stops with "Refresh stopped because observed profile constraints are ambiguous or conflicting" (`SS-SIGN-C11-S13-F21`)

The cause is not known for certain, and no workaround is confirmed yet.

Do not delete the app, revoke certificates, or reset your data. Tap **Copy Diagnostics** and add the text, along with your iPhone model and iOS version, to [issue #84](https://github.com/NRG-Wardog/sidestore-auto-refresh/issues/84).

### Refresh fails for YouTube or another app with extensions (`SS-CMD-C11-S35`)

Update to 6.0.2 over your current version and try again.

In 6.0.1, a check worked out the wrong name for an extension inside apps such as YouTube and stopped with `SS-CMD-C11-S35`. Version 6.0.2 includes a repair that passed automatic tests, but nobody has confirmed it on a real iPhone yet. Please report in [issue #84](https://github.com/NRG-Wardog/sidestore-auto-refresh/issues/84) whether it works for you, or paste the text from **Copy Diagnostics** if it still stops.

### Refresh is stuck on `SS-REFRESH-UNKNOWN` ("A previous installation may already have completed, but its result is unconfirmed")

Update to 6.0.2 over your current version, confirm that you checked the app, and run **Refresh All** again.

In 6.0.1, `SS-REFRESH-UNKNOWN` kept blocking every refresh after you dismissed the prompt once. Version 6.0.2 adds a way out:

1. Tap **Refresh All**. If the previous attempt is still in the way, the app asks about it.
2. Check the app on your device and its expiration date.
3. Tap **I checked the app and its expiration**, then tap **Refresh All** again.

This repair passed automatic tests, but has not been confirmed on a real device yet. If **Refresh All** still stops with `SS-REFRESH-UNKNOWN` afterwards, open a new issue and paste the text from **Copy Diagnostics**.

### What is the difference between **Reload Status** and **Refresh All**?

**Reload Status** only reloads the connection and account information shown on screen. It does not re-sign apps or extend their expiration dates.

To renew your apps before they expire, tap **Refresh All**.

<a id="installing-and-managing-apps"></a>
## Installing and managing apps

### How do I install an IPA as a normal iOS app instead of inside **LiveContainer**?

Open **Apps**, tap `+`, and choose **Install with SideStore**.

- **Install with SideStore** signs and installs the IPA as a normal iOS app on your Home Screen.
- **Add to LiveContainer** imports the IPA as a guest app that runs inside **LiveContainer**.

### What is the difference between **Remove from Library** and **Delete from Device**?

**Remove from Library** removes the app from SideStore's library and erases its backups. In 6.0.2, this works without signing in and without a connection.

**Delete from Device** deletes the active app along with its data and backups from your device.

### I am out of App IDs — how do I remove app extensions when installing, and when do used App IDs expire?

Turn on **Ask About App Extensions** before installing, and wait 7 days for already-used App IDs to expire.

Removing extensions does not free App ID slots that are already registered; each App ID expires 7 days after it was registered. To see your used App IDs and the remaining time until each one expires, open **Settings**, go to **Account and Signing**, and tap **Developer Services**.

1. Open **Settings** and tap **Installation and Signing Options**.
2. Turn on **Ask About App Extensions**.
3. When you install an IPA that has extensions, tap **Remove All**, pick individual extensions and tap **Remove Selected**, or try **Keep All (Experimental ReuseMain)** / **Keep All (Use Main Profile)** to share the main app's profile where compatible (not every extension can do this).

### How do I add a source and update apps installed from it?

Open **Sources** and tap **Add Source** to add a source URL. You can cancel without adding anything.

When a source has a newer version of an app you installed, an **Update** button appears on that app in **Apps** and in **Sources**.

### Can I change the language of the app?

Yes. Open **Settings** and choose a language under **Language**.

Version 6.0.2 supports English, Simplified Chinese, Traditional Chinese, Russian, and Hebrew.

<a id="livecontainer2-and-livecontainer3"></a>
## LiveContainer2 and LiveContainer3

### LiveContainer2 or LiveContainer3 crashes when opened, or shows no apps

If it crashes at launch, update **LiveContainer** to 6.0.2 and install LiveContainer2 or LiveContainer3 again. If it opens with no apps, share the apps you want to use in it.

Updating **LiveContainer** does not update LiveContainer2 or LiveContainer3 because they are separate copies. The launch crash was a fault in 6.0.1 and is repaired in 6.0.2.

To reinstall LiveContainer2 or LiveContainer3 after updating:

1. Update **LiveContainer** to 6.0.2 over the old version.
2. Open **Settings** and tap **Multiple LiveContainers** to install LiveContainer2 or LiveContainer3 again.

To make an app appear in LiveContainer2:

1. In **LiveContainer**, open **Apps**. Under **LiveContainer Guests**, press and hold the app and tap **Settings**.
2. Tap **Convert to Shared App**, then **Move**. The app stays in **LiveContainer** too and keeps its data.
3. Open LiveContainer2 and look under **Apps**. If it is still missing, close LiveContainer2 completely and open it again.

Signing in, installing, and refreshing always stay in the main **LiveContainer**. See [Troubleshooting](README.md#troubleshooting).

<a id="updating-and-older-versions"></a>
## Updating and older versions

### I have an older version (3.x, 6.0.0, or 6.0.1) — how do I update to 6.0.2 without losing my apps and data?

Download 6.0.2 and install it over your existing app using the same installer and the same Apple Account. Do not delete the old app first.

Deleting the old app also deletes the apps inside it and their data. Updating to 6.0.2 repairs many older-version faults, including `-20970` sign-in errors, startup timeouts (`SS-READY-C04-L19`), guest apps closing in the background, and LiveContainer2/3 launch crashes.

1. Back up important guest app data first.
2. Install `LiveContainer-SideStore-v6.0.2.ipa` over your existing **LiveContainer** app with the same installer (such as iLoader) and the same Apple Account. Keep all required extensions, including **LiveProcess**. Do not install a standalone SideStore IPA over the combined app.
3. If you use LiveContainer2 or LiveContainer3, install them again under **Settings** → **Multiple LiveContainers**.

See [Update safely](README.md#updating-without-losing-your-setup).

### After updating, startup stops with a message about conflicting or previous SideStore data locations

Keep the app and do not delete, rename, or merge any data. Version 6.0.2 does not have an automatic repair for this yet.

You may see **Database layout needs review**, **Previous data location needs review**, or "SideStore stopped startup because conflicting saved data locations were found." Open a new issue on [GitHub Issues](https://github.com/NRG-Wardog/sidestore-auto-refresh/issues) and include:

1. The text from **Copy Diagnostics**.
2. Which version you had before 6.0.
3. Whether you went back to an older version in between.

### Why does the app still show version `3.8.11`?

`3.8.11` is the internal LiveContainer version and did not change between 6.0.1 and 6.0.2.

To check which exact build you have, open **Settings**, look under **Build Candidate**, and tap **Copy Build Diagnostics** (or check the copied error diagnostics). Version 6.0.2 has the commit `dda108728df2719d4f1bd4217d324724d555f14b`.

<a id="reporting-a-problem"></a>
## Reporting a problem

### How do I report a problem, and what should I never share?

Open a new issue on [GitHub Issues](https://github.com/NRG-Wardog/sidestore-auto-refresh/issues). Do not reply on a closed issue, because it may be missed. For device compatibility and overnight automatic refresh reports, use the "Device verification" form or [issue #1](https://github.com/NRG-Wardog/sidestore-auto-refresh/issues/1).

Include:

1. Your exact build (IPA filename or text from **Settings** → **Build Candidate** → **Copy Build Diagnostics**).
2. Your iPhone or iPad model and iOS version.
3. What you tried to do and the text from **Copy Diagnostics** (or **Home** → **Open Refresh Manager** → **Copy Refresh Diagnostics** for automatic refresh).

Never share pairing files, Apple Account passwords, verification codes, private keys, or unredacted device logs. Do not delete the app, revoke certificates, change your password, or reset anything just to try fixing an error, unless this page tells you to.
