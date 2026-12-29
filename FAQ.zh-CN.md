# 常见问题 (Q&A)

<!-- FAQ language selector -->
[English](FAQ.md) · [简体中文](FAQ.zh-CN.md) · [繁體中文](FAQ.zh-TW.md) · [Русский](FAQ.ru.md) · [עברית](FAQ.he.md)
<!-- /FAQ language selector -->

适用于 **LiveContainer** + SideStore 6.0.2 的常见解答。完整安装与设置步骤请参阅[主页](README.zh-CN.md)。

## 目录

- [登录](#signing-in)
- [VPN 与连接](#vpn-and-connection)
- [续签与刷新](#refreshing)
- [安装与管理应用](#installing-and-managing-apps)
- [LiveContainer2 与 LiveContainer3](#livecontainer2-and-livecontainer3)
- [升级与旧版本](#updating-and-older-versions)
- [报告问题](#reporting-a-problem)

<a id="signing-in"></a>
## 登录

### 登录停在“准备登录”，提示“身份验证无法获取有效的 Anisette 数据。”（`T55`、`-45061`，或 6.0.1 中的 `SS-AUTH-C11-S02-T13-A06`）

请在 6.0.2 中重置 Remote Mac 身份，然后重新登录。续签或安装时也可能因为同样原因出现包含 `T55` 的错误 ID。

你的 iPhone 仍在使用以前保存的登录数据，而服务器已不再接受这份数据。无论重试多少次都会失败，这与密码无关。在 6.0.2 中，登录会停在第 1 步（**准备登录**），错误 ID 包含 `T55`（例如 `SS-AUTH-C11-S02-T55-A06`），通过 **复制诊断信息** 复制的内容中会显示 `-45061`。在 6.0.1 中，同一问题显示为 `SS-AUTH-C11-S02-T13-A06`，且 6.0.1 没有重置按钮，请先覆盖安装升级到 6.0.2；请参阅[安全升级](README.zh-CN.md#updating-without-losing-your-setup)。

1. 如果当前仍处于登录状态，请先打开 **设置**，进入 **账户与签名**，轻点 **退出登录**。
2. 打开 **设置**，在 **服务** 下轻点 **Anisette 服务器**。
3. 轻点 **重置 Remote Mac 身份**，然后轻点 **重置身份** 确认。
4. 重新登录并保持应用打开，最长五分钟。Apple 目前会拒绝大多数新的登录，应用会自动继续尝试。

你的证书、配对文件、应用及其数据都会保留。此方法已在一台装有 6.0.2 的 iPhone 真机上确认有效。

什么时候不要重置：登录和续签正常时不要重置；错误代码是 `-29004` 或 `-20970` 时也不要重置。出现这两个代码时，是 Apple 拒绝了登录本身，重置没有帮助，还会丢掉 Apple 原本可能已经接受的数据。

### 密码正确，但 Apple 仍以 `-29004` 或 `-20970` 拒绝登录

如果还在用旧版本，请先升级到 6.0.2，然后登录并保持应用打开，最长五分钟。

自 2026 年 12 月下旬起，Apple 在检查密码之前就会拒绝大多数新的登录数据。6.0.1 及更旧版本会因未发送 Apple 现在要求的内容而报 `-20970`。6.0.2 会发送所需数据，并在五分钟内自动重试，最多 200 次。

不要修改密码、更换账户、撤销证书、卸载应用或重置 Remote Mac 身份。这些操作对 `-29004` 或 `-20970` 都没有帮助。

如果 Windows 电脑上的 iLoader 仍能登录，可以用 `copy_iloader_sign_in.py` 通过 USB 将 iLoader 的登录数据复制到 iPhone。不要在 iLoader 中点击 **重置 Anisette 状态**；如果使用 iLoader 2.4.6，请先在其设置中选择 **Jkcoxson**。详细步骤见[故障排查](README.zh-CN.md#troubleshooting)。

### 登录报 `-22410`，或需要开启 **设备端 Anisette** 吗？

请使用常规方式登录，不要使用设备端 Anisette。Apple 目前会拒绝设备端 Anisette，问题不在密码。

在 **高级诊断** 中选择 On-Device 时会出现 `-22410`。常规登录使用 Remote Mac（`mac-ani.jkcoxson.com`），之后的每次续签也是如此，无论 **设备端 Anisette** 是开还是关。

如果常规登录两次都以 `-22410` 结束：

1. 打开 **设置**，在 **服务** 下轻点 **Anisette 服务器**。
2. 轻点 **重置 Remote Mac 身份**，然后轻点 **重置身份** 确认。
3. 再登录一次，并保持应用打开，最长五分钟。

<a id="vpn-and-connection"></a>
## VPN 与连接

### 为什么需要单独的 VPN 应用？本应用能自己开启它吗？

Apple 不允许用免费 Apple Account 签名的应用使用 VPN 功能，因此无法把 VPN 内置到 **LiveContainer** 中。本应用无法在后台开启或关闭 VPN。

当你手动轻点 **全部刷新** 或安装应用而 LocalDevVPN 未开启时，6.0.2 会打开 LocalDevVPN，并在你返回后继续执行。但在后台自动续签时，iOS 不允许一个应用控制另一个应用的 VPN，因此 LocalDevVPN 必须保持连接。

WireGuard 提供了面向 **Wi-Fi** 的 **按需启动** 选项，可以自动开启隧道，但 WireGuard 尚未在装有本合并应用的真机上得到确认。请参阅[设置 VPN](README.zh-CN.md#vpn)。

### VPN 已连接，但续签或安装失败（`underlying_code=16`、“unreachable”或 `.lockdown UDID not found`）

请检查两个 VPN 地址是否属于当前正在使用的 Wi-Fi 网络，并关闭所有其他 VPN。

LocalDevVPN 显示绿色“Connected”只说明隧道已启动。自 iOS 26.4 起，两个 VPN 地址必须是当前 Wi-Fi 同一子网内两个不同且空闲的 `/32` 地址（例如掩码为 `255.255.255.0` 的 `192.168.1.x` 网络可使用 `192.168.1.240/32` 和 `192.168.1.241/32`）。LocalDevVPN 和 WireGuard 默认自带的 `10.7.x.x` 地址在 iOS 26.4 及更新版本上无法使用。

1. 关闭设备上的所有其他 VPN。
2. 在 LocalDevVPN 中将当前 Wi-Fi 网络中两个空闲的 `/32` 地址分别填为 **Tunnel IP** 和 **Device IP**。首次设置时 LocalDevVPN 会弹出警告并把两项改回 `10.7.x.x`，请检查并重新填写你选择的地址。
3. 开启 **Allow Intermediate Addresses**，依次轻点 **Done** 和 **Save & Apply**，然后断开并重新连接。
4. 切换到不同的 Wi-Fi 网络后，续签前请先更新这两个地址。

如果在 iOS 26.4 或更新版本上使用 WireGuard，同样需要修改两个地址，确认在 **设置** → **安装与签名选项** 中开启了 **WireGuard EMP**，然后完全关闭并重新打开 **LiveContainer**。

6.0.2 会显示明确的连接提示（**没有 Wi-Fi**、**需要 VPN 应用**、**LocalDevVPN 未开启**、**VPN 已开启，但无法正常工作**、**SideStore 尚未就绪**、**配对文件未加载**、**配对文件未被接受**）。旧版本在多种连接问题下都会显示 `.lockdown UDID not found` 或 `underlying_code=16`；除非应用明确提示 **配对文件未加载** 或 **配对文件未被接受**，否则不要反复重新生成配对文件。请参阅 [LocalDevVPN](README.zh-CN.md#localdevvpn) 和 [WireGuard](README.zh-CN.md#wireguard)。

### App Store 下载不到 LocalDevVPN，可以用 WireGuard 吗？

可以，如果无法获取 LocalDevVPN，请改用 WireGuard——但 WireGuard 尚未在装有本合并应用的真机上得到确认。

Apple 已于 2026 年 12 月将 LocalDevVPN 从 App Store 下架：

- 如果已经安装 LocalDevVPN，请保留它，并在 iOS 的 App Store 设置中关闭 **Offload Unused Apps**。
- 如果以前下载过，可以在 App Store 的购买记录中重新下载。
- 如果无法获取，请使用 `SideStore.conf` 配置 WireGuard，在 iOS 26.4 或更新版本上将两个地址改为当前 Wi-Fi 网段，并在 **设置** → **安装与签名选项** 中开启 **WireGuard EMP**。WireGuard 免费，但并非所有国家或地区都提供（中国大陆的 App Store 没有它；如果你也从未下载过 LocalDevVPN，本指南目前没有适合你的方法）。

详细步骤见[设置 VPN](README.zh-CN.md#vpn) 和 [WireGuard](README.zh-CN.md#wireguard)。

### 可以只用蜂窝移动网络、不连 Wi-Fi 续签应用吗？

不可以。不支持仅使用蜂窝移动网络续签。

续签和安装都必须同时连接 Wi-Fi 和 VPN 应用。

<a id="refreshing"></a>
## 续签与刷新

### 自动续签没有运行，它需要满足哪些条件？

整夜自动续签尚未在真机上得到确认。何时开始续签由 iOS 决定，通常在夜间，且届时必须同时满足以下全部条件。

- 在 iOS“设置”中允许 **LiveContainer** 使用“后台 App 刷新”，且关闭低电量模式。
- Wi-Fi 已连接，VPN 应用已开启（本应用无法在后台开启 VPN）。
- 设备正在充电且无人使用。一旦有人使用设备，iOS 就会停止续签。
- 你在 **LiveContainer** 中最后停留的是它自己的界面，且没有在 App 切换器中将其划掉。当 **LiveContainer** 中打开了其他应用时，无法开始续签；LiveContainer2 中的应用不会造成影响。
- 如果使用 LiveContainer2 或 LiveContainer3，需已在 **设置** → **多LiveContainer** 中用 6.0.2 重新安装。旧版本的副本可能会干扰自动续签。

打开 **主页** 并轻点 **打开“刷新管理器”**，可以查看自动刷新正在做什么以及在等待什么。如果出现问题，请在该页面轻点 **复制刷新诊断信息** 并附在报告中。请参阅[故障排查](README.zh-CN.md#troubleshooting)。

### 刷新停止，提示“刷新已停止，因为观察到的描述文件限制不明确或相互冲突。已安装的应用保持不变。”（`SS-SIGN-C11-S13-F21`）

目前尚未确定原因，也没有已确认的解决方法。

不要卸载应用、撤销证书或重置数据。请轻点 **复制诊断信息**，将复制的文本连同你的 iPhone 型号和 iOS 版本提交到 [issue #84](https://github.com/NRG-Wardog/sidestore-auto-refresh/issues/84)。

### 刷新 YouTube 或其他带扩展的应用失败（`SS-CMD-C11-S35`）

请覆盖安装升级到 6.0.2 后重试。

在 6.0.1 中，检查逻辑为 YouTube 等应用中的扩展计算了错误名称，导致报 `SS-CMD-C11-S35` 停止。6.0.2 包含已通过自动测试的修复，但尚未有人在真机上确认。请在 [issue #84](https://github.com/NRG-Wardog/sidestore-auto-refresh/issues/84) 中反馈是否有效；如果仍停止，请粘贴 **复制诊断信息** 中的文本。

### 刷新一直卡在 `SS-REFRESH-UNKNOWN`（“上一次安装可能已经完成，但结果尚未确认”）

请覆盖安装升级到 6.0.2，确认你已检查过应用，再重新运行 **全部刷新**。

在 6.0.1 中，关闭一次提示后，`SS-REFRESH-UNKNOWN` 会一直阻止后续刷新。6.0.2 提供了恢复步骤：

1. 轻点 **全部刷新**。如果上一次尝试仍在阻挡，应用会弹出询问。
2. 检查设备上的应用及其到期时间。
3. 轻点 **我已检查应用及其到期时间**，然后再次轻点 **全部刷新**。

此修复已通过自动测试，但尚未在真机上得到确认。如果之后 **全部刷新** 仍报 `SS-REFRESH-UNKNOWN`，请新建 issue 并粘贴 **复制诊断信息** 中的文本。

### **重新加载状态** 和 **全部刷新** 有什么区别？

**重新加载状态** 只会重新读取屏幕上显示的连接和账户状态，不会重新签名应用，也不会延长到期时间。

要在到期前续期应用，请轻点 **全部刷新**。

<a id="installing-and-managing-apps"></a>
## 安装与管理应用

### 如何把 IPA 安装成普通 iOS 应用，而不是装进 **LiveContainer**？

打开 **应用**，轻点 `+`，然后选择 **使用 SideStore 安装**。

- **使用 SideStore 安装** 会对 IPA 签名，并将其作为普通 iOS 应用安装到主屏幕。
- **添加到 LiveContainer** 会把 IPA 作为客体应用导入，在 **LiveContainer** 内部运行。

### **从资料库中移除** 和 **从设备中删除** 有什么区别？

**从资料库中移除** 会把应用从 SideStore 资料库中移除并清除其备份。在 6.0.2 中，无需登录或联网即可执行此操作。

**从设备中删除** 会从设备上删除该已启用应用及其数据和备份。

### App ID 用完了，安装时如何移除应用扩展？已使用的 App ID 什么时候过期？

安装前请先开启 **询问应用扩展**；已经占用的 App ID 需要等待 7 天过期。

移除扩展不会立即释放已经注册的 App ID 名额，每个 App ID 会在注册 7 天后过期。要查看已使用的 App ID 及各自剩余到期时间，请打开 **设置**，进入 **账户与签名**，轻点 **开发者服务**。

1. 打开 **设置**，轻点 **安装与签名选项**。
2. 开启 **询问应用扩展**。
3. 安装带扩展的 IPA 时，可以轻点 **全部移除**，勾选单个扩展后轻点 **移除所选项**，或尝试 **全部保留（实验性 ReuseMain）** / **全部保留（使用主描述文件）**，在兼容时共用主应用的描述文件（并非所有扩展都支持）。

### 如何添加源并更新从源安装的应用？

打开 **源**，轻点 **添加源** 即可输入源地址；如果不想添加，可以直接取消。

当源中有已安装应用的新版本时，**应用** 和 **源** 中的该应用上会出现 **更新** 按钮。

### 可以切换应用语言吗？

可以。打开 **设置**，在 **语言** 下选择即可。

6.0.2 支持英语、简体中文、繁体中文、俄语和希伯来语。

<a id="livecontainer2-and-livecontainer3"></a>
## LiveContainer2 与 LiveContainer3

### LiveContainer2 或 LiveContainer3 一打开就闪退，或者里面没有应用

如果一打开就闪退，请把 **LiveContainer** 升级到 6.0.2，再重新安装 LiveContainer2 或 LiveContainer3。如果能打开但没有应用，请先共享要在其中使用的应用。

升级 **LiveContainer** 不会更新 LiveContainer2 或 LiveContainer3，因为它们是独立的副本。打开闪退是 6.0.1 的问题，已在 6.0.2 中修复。

升级后重新安装 LiveContainer2 或 LiveContainer3：

1. 将 **LiveContainer** 覆盖安装升级到 6.0.2。
2. 打开 **设置**，轻点 **多LiveContainer**，重新安装 LiveContainer2 或 LiveContainer3。

让应用显示在 LiveContainer2 中：

1. 在 **LiveContainer** 中打开 **应用**。在 **LiveContainer 客体应用** 下长按该应用，轻点 **设置**。
2. 轻点 **转换为共享App**，再轻点 **移动**。该应用也会保留在 **LiveContainer** 中，数据不变。
3. 打开 LiveContainer2，在 **应用** 下查看。如果仍看不到，请完全关闭 LiveContainer2 后重新打开。

登录、安装和续签始终在主 **LiveContainer** 中进行。请参阅[故障排查](README.zh-CN.md#troubleshooting)。

<a id="updating-and-older-versions"></a>
## 升级与旧版本

### 我用的是旧版本（3.x、6.0.0 或 6.0.1），如何升级到 6.0.2 而不丢失应用和数据？

下载 6.0.2，用相同的安装工具和相同的 Apple Account 覆盖安装到现有应用上。不要先卸载旧应用。

卸载旧应用会同时删除里面的应用及其数据。升级到 6.0.2 可以修复多个旧版本问题，包括 `-20970` 登录失败、启动超时（`SS-READY-C04-L19`）、客体应用切后台退出，以及 LiveContainer2/3 启动闪退。

1. 先备份重要的客体应用数据。
2. 使用相同的安装工具（例如 iLoader）和相同的 Apple Account，将 `LiveContainer-SideStore-v6.0.2.ipa` 覆盖安装到现有 **LiveContainer** 应用上。保留所有必需扩展，包括 **LiveProcess**。不要用独立 SideStore IPA 覆盖合并版应用。
3. 如果使用 LiveContainer2 或 LiveContainer3，请在 **设置** → **多LiveContainer** 中重新安装。

请参阅[安全升级](README.zh-CN.md#updating-without-losing-your-setup)。

### 升级后启动停止，提示发现冲突或原有的 SideStore 数据位置

请保留应用，不要自行删除、重命名或合并任何数据。6.0.2 目前尚未包含此问题的自动修复。

你可能会看到 **需要检查数据库布局**、**需要检查原有数据位置**，或“发现保存数据的位置存在冲突，SideStore 已停止启动。”请在 [GitHub Issues](https://github.com/NRG-Wardog/sidestore-auto-refresh/issues) 新建 issue，并提供：

1. **复制诊断信息** 中的文本。
2. 升级到 6.0 之前使用的版本。
3. 中间是否曾回退到旧版本。

### 为什么应用里仍然显示版本 `3.8.11`？

`3.8.11` 是内置 LiveContainer 的版本号，6.0.1 和 6.0.2 中都没有变化。

要查看具体构建版本，请打开 **设置**，在 **候选构建版本** 下轻点 **复制构建诊断信息**（或查看错误诊断文本）。6.0.2 对应的提交是 `dda108728df2719d4f1bd4217d324724d555f14b`。

<a id="reporting-a-problem"></a>
## 报告问题

### 如何报告问题？哪些信息绝对不能公开？

请在 [GitHub Issues](https://github.com/NRG-Wardog/sidestore-auto-refresh/issues) 中新建 issue，不要在已关闭的 issue 下回复，以免遗漏。如需反馈设备兼容性或整夜自动续签结果，请使用“Device verification”表单或 [issue #1](https://github.com/NRG-Wardog/sidestore-auto-refresh/issues/1)。

请提供：

1. 具体构建版本（IPA 文件名，或 **设置** → **候选构建版本** → **复制构建诊断信息** 中的文本）。
2. iPhone 或 iPad 型号以及 iOS 版本。
3. 你执行的操作，以及 **复制诊断信息** 中的文本（自动续签问题请提供 **主页** → **打开“刷新管理器”** → **复制刷新诊断信息**）。

切勿分享配对文件、Apple Account 密码、验证码、私钥或未脱敏的设备日志。不要为了尝试排除错误而卸载应用、撤销证书、修改密码或重置任何内容，除非本页明确要求这样做。
