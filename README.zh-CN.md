# LiveContainer + SideStore Auto-Refresh

<!-- README language selector -->
[English](README.md) · [简体中文](README.zh-CN.md) · [繁體中文](README.zh-TW.md) · [Русский](README.ru.md) · [עברית](README.he.md)
<!-- /README language selector -->


独立的 LiveContainer + SideStore 构建，在统一界面中管理客体应用、签名、安装和设备端续签。

日常操作使用 **Home / Apps / Sources / Refresh / Settings**。首次安装和配对需要电脑。续签需要 **Wi-Fi 和一个小型 VPN 应用**（请参阅[设置 VPN](#vpn)），不承诺仅使用蜂窝网络即可续签。

这不是 [LiveContainer](https://github.com/LiveContainer/LiveContainer) 或 [SideStore](https://github.com/SideStore/SideStore) 的官方发行版。

**常见错误与解答：[Q&A](FAQ.zh-CN.md)**

<a id="verification-status"></a>
## 下载

**[下载 v6.0.2 IPA](https://github.com/NRG-Wardog/sidestore-auto-refresh/releases/download/v6.0.2/LiveContainer-SideStore-v6.0.2.ipa)** · [发行说明与限制](https://github.com/NRG-Wardog/sidestore-auto-refresh/releases/tag/v6.0.2)

文件：`LiveContainer-SideStore-v6.0.2.ipa`

SHA-256：`77b713097ea6d3194e8421b589cf825a4096f567fbd1056130324e83d9d79435`

GitHub 源码压缩包不是可安装的 IPA。请核对文件名和校验值，不要只看应用内显示的版本。具体构建的验证范围和已知限制见发行说明；构建成功不代表所有真机流程均已通过验证。

<a id="installation"></a>
## 安装

需要受支持的 iPhone 或 iPad、电脑、用于签名的 Apple Account、当前设备的配对数据，以及 [iLoader 2.3.1 或更新版本](https://github.com/nab138/iloader/releases/latest)或兼容的 IPA 安装工具。

1. 下载上方 IPA。通过 USB 连接设备，解锁并信任电脑。Windows 用户如有需要，请安装 Apple 设备驱动。
2. 在 iLoader 中选择设备，登录用于签名的 Apple Account，然后选择 **Installers → Import IPA**。选择本项目的 IPA，不要使用安装工具自带的原版 SideStore 或 LiveContainer 包。
3. 保留必需的扩展，包括 **LiveProcess**。安装完成前保持设备连接并解锁。
4. 如有提示，在 iOS **设置 → 通用 → VPN 与设备管理**中信任开发者。开启**隐私与安全性 → 开发者模式**，重启后确认。
5. 在 iLoader 中打开 **Management → Manage Pairing File**，必要时重新扫描已安装应用，然后对刚安装的应用选择 **Place**。配对数据必须属于这台设备。

**配对文件包含私密的设备访问凭据。不要将其放入问题报告、公开日志或截图。**

<a id="vpn"></a>
### 设置 VPN

SideStore 通过设备上的一个小型 VPN 应用连接本机。没有这个应用，或没有 Wi-Fi，就无法安装或续签应用。同一时间只能开启一个 VPN，请关闭所有其他 VPN。

**Apple 已于 2026 年 12 月将 LocalDevVPN 从 App Store 下架**（[项目页面](https://github.com/jkcoxson/LocalDevVPN#download)）。

- **已经安装：** 请保留它。不要删除，并在 iOS 的 App Store 设置中关闭自动卸载未使用应用的功能（**Offload Unused Apps**）。
- **以前下载过：** 在 App Store 中轻点你的照片，然后打开 **App 和购买记录 → 你的 App → 不在此 iPhone 上**，重新下载。
- **新用户，或无法获取：** 请使用 [WireGuard](#wireguard)。自行为 LocalDevVPN 签名需要付费的 Apple Developer 账户。

<a id="localdevvpn"></a>
#### LocalDevVPN

官方应用由 **Coxson Engineering LLC** 开发。此方式不需要额外的 IKEv2/IPsec VPN。

1. 在 iOS **设置 → Wi-Fi → ⓘ** 中查看当前 **IP 地址**和**子网掩码**。
2. 选择**当前 Wi-Fi 同一子网内两个不同且未使用的 IPv4 地址**。不要使用手机、路由器、电脑或其他设备的地址。请查看路由器的 DHCP 租约或客户端列表；ping 无响应不能单独证明地址空闲。
3. 在 **LocalDevVPN → Settings → Network Configuration** 中填写 **Tunnel IP** 和 **Device IP**，两者都使用 **`/32`**。首次设置时，LocalDevVPN 会显示警告，并把这两项改回它自带的地址（`10.7.x.x`）。请检查并重新填写你选择的地址。
4. 开启 **Allow Intermediate Addresses**，点击 **Done**，再点击 **Save & Apply**。
5. 连接 LocalDevVPN，在 **Session Details** 中确认地址已保存。

示例仅适用于掩码为 `255.255.255.0` 的 `192.168.1.x` 网络：如果地址空闲，可以使用 `192.168.1.240/32` 和 `192.168.1.241/32`。请先核对自己的网络，不要直接照抄。

**切换到不同的 Wi-Fi 子网后，请先更新两个地址，再续签。**

<a id="wireguard"></a>
#### 无法获取 LocalDevVPN 时使用 WireGuard

SideStore 支持这种方式，但**尚未在装有本合并应用的真机上测试**。

1. 从 App Store 安装 [WireGuard](https://apps.apple.com/app/wireguard/id1441195209)。它是免费的，但并非所有国家或地区都提供。中国大陆的 App Store 没有它；如果你也从未下载过 LocalDevVPN，本指南目前没有适合你的方法。
2. 在设备上下载 [SideStore.conf](https://github.com/SideStore/SideStore/releases/download/0.3.1/SideStore.conf)，这是 SideStore 提供的隧道文件。在 WireGuard 中轻点 **+ → 导入配置或压缩包**，选择该文件，并允许添加 VPN 配置。
3. 在 WireGuard 中打开该隧道并轻点**编辑（Edit）**。在**按需启动**下开启 **Wi-Fi**，然后保存。之后，只要设备连接 Wi-Fi，隧道就会自动开启，安装或续签前无需再打开 WireGuard。
4. 在 iOS 26.4 或更新版本上，还需要修改地址。按照 [LocalDevVPN](#localdevvpn) 的第 1 步和第 2 步选择两个空闲地址。在 WireGuard 中打开该隧道并轻点**编辑（Edit）**。在**接口 → 局域网 IP 地址**中填写第一个地址，在**节点 → 路由的 IP 地址（段）** 中填写第二个地址，两者都使用 **`/32`**。不要更改其他内容，然后保存。
5. 在本应用中打开**设置 → 安装与签名选项（Settings → Installation and Signing Options）**，开启 **WireGuard EMP**。
6. 在 WireGuard 中开启一次该隧道。然后完全关闭本应用，再重新打开。

该隧道只传输 SideStore 在本机内部的连接，不传输你的互联网流量。同一时间只能开启一个 VPN：使用其他 VPN 之前，请先在 WireGuard 中关闭该隧道，用完后再重新开启。

如果长时间未使用后连接失效，请完全关闭本应用，再重新打开。这是 [SideStore 的已知问题](https://github.com/SideStore/SideStore/issues/1839)。

#### 应用无法连接时

6.0.2 及更新的版本会显示这些信息。使用更旧的版本时，请从上到下逐行检查。

| 应用显示 | 处理方法 |
| --- | --- |
| **没有 Wi-Fi** | 将设备连接到 Wi-Fi。仅有蜂窝网络不够。 |
| **需要 VPN 应用** | 按上文设置 LocalDevVPN 或 WireGuard。如果已设置过 WireGuard，请打开它并开启其中的隧道。 |
| **LocalDevVPN 未开启** | 打开 LocalDevVPN，轻点 **Connect**。 |
| **VPN 已开启，但无法正常工作** | 关闭所有其他 VPN。将两个地址与上述步骤进行比对。在 LocalDevVPN 中，以及在 iOS 26.4 或更新版本的 WireGuard 中，两个地址必须属于当前使用的 Wi-Fi、以 `/32` 结尾、互不相同且空闲。在 LocalDevVPN 中开启 **Allow Intermediate Addresses**，点击 **Save & Apply**，然后断开并重新连接。使用 WireGuard 时，请确认已开启 **WireGuard EMP**，然后完全关闭本应用，再重新打开。 |
| **SideStore 尚未就绪** | 完全关闭本应用，重新打开，然后再次开始安装或续签。 |
| **配对文件未加载**、**配对文件未被接受** | 按照[安装](#installation)第 5 步，重新放置此设备的配对文件。 |

### 登录并续签

认证使用外部 Mac anisette 服务 `mac-ani.jkcoxson.com`，并在 Keychain 中保留其身份信息。这涉及对第三方的网络与隐私信任，并非完全本地认证。登录前请评估这项依赖，不要公开服务提供方的身份数据。

1. 连接 Wi-Fi 和 VPN 后，在应用中打开 **Settings → Account and Signing → Sign In / Authenticate**。
2. 打开 **Refresh**，先执行一次手动续签。
3. 在续签历史和验证结果中确认最终成功。任务开始或控制权交接并不代表续签成功。
4. 手动续签成功后，再在 **Refresh** 中开启自动续签，选择可用的每六小时、每天或每周计划。
5. 在 iOS 中开启后台 App 刷新；如需续签和到期提醒，请允许通知。

完成首次设置后，受支持的续签方式通常无需保持电脑连接。**后台执行尽力而为，不保证准时运行**：实际运行时间由 iOS 决定。请在签名到期前检查最近一次已验证的续签结果，设定时间不是精确闹钟。

<a id="updating-without-losing-your-setup"></a>
## 安全升级

- 先备份重要的客体应用数据，并阅读[升级说明](https://github.com/NRG-Wardog/sidestore-auto-refresh/releases/tag/v6.0.2)。
- 使用**相同的签名身份（Apple Account / Personal Team）和匹配的标识符**，覆盖安装到对应的现有 **LiveContainer** 应用。
- 保留必需扩展，包括 **LiveProcess**。不要把卸载旧应用作为常规升级步骤。
- 独立 SideStore IPA 不能代替合并版 LiveContainer IPA。
- 不要为了尝试修复问题而盲目重置账户、应用或配对数据。

<a id="troubleshooting"></a>
## 故障排查

修改数据前，请先检查：

- 准确的 IPA 和构建版本、开发者信任、开发者模式及必需扩展。
- Wi-Fi 和 VPN 已开启。官方 LocalDevVPN 需要使用同一子网内两个空闲的 `/32` 地址，并开启 **Allow Intermediate Addresses**、执行 **Save & Apply**。请参阅[设置 VPN](#vpn)。
- 配对数据属于当前设备，且 **Account and Signing** 已完成登录认证。
- 报错所指的阶段：网络/VPN、CoreDevice/RSD、配对、认证、签名或安装。
- 自动续签未运行时，先测试手动续签，并检查 iOS 后台 App 刷新设置。

在 [Issues](https://github.com/NRG-Wardog/sidestore-auto-refresh/issues) 中提供构建版本、设备型号与 iOS 版本、失败操作及已脱敏的简短错误。不要包含配对记录、凭据、私钥或未脱敏的设备日志。

### Apple 在检查密码之前就拒绝登录

自 2026 年 12 月下旬起，无论由哪个应用生成，Apple 都会拒绝大多数新的登录数据。应用会显示 `-29004`，并在五分钟内自动尝试新的数据，最多 200 次。在此期间请保持应用打开。更换密码、换用其他账户或重置都没有帮助。

如果 Windows 电脑上的 iLoader 仍能登录，本应用可以使用它的登录数据：

1. 不要在 iLoader 中使用**重置 Anisette 状态**，否则会删除 Apple 接受的数据。iLoader 2.4.6 默认改用另一台服务器，可能会替换这些数据。使用该版本登录之前，请先在其设置中选择 **Jkcoxson**。
2. 用 USB 连接 iPhone 并解锁，然后使用 [Python](https://www.python.org/downloads/) 3.9 或更高版本运行 [copy_iloader_sign_in.py](scripts/copy_iloader_sign_in.py)：`py copy_iloader_sign_in.py`
3. 打开应用并照常登录。登录表单会显示来自电脑的数据已就绪。

该程序只把这些数据复制到你的 iPhone，不包含 Apple Account、密码或证书，也不会通过互联网发送任何内容。请勿与他人分享这些数据。

如果代码是 `-22410`，说明 Apple 没有接受应用使用的登录数据，问题不在密码。在**高级诊断**中选择 On-Device 时会出现这种情况。请改用常规方式登录：它使用 Remote Mac，之后的每次续签也是如此，无论**设备端 Anisette** 是否开启。如果常规登录两次都以 `-22410` 结束，请打开**设置 → Anisette 服务器**，轻点**重置 Remote Mac 身份**，然后再登录一次。

### LiveContainer2 中没有应用

LiveContainer2 只打开你共享给它的应用。这样可以同时打开两个应用：一个在 LiveContainer 中，另一个在 LiveContainer2 中。

1. 在 LiveContainer 中打开**应用**。在 **LiveContainer 客体应用**下长按该应用，然后轻点**设置**。
2. 轻点**转换为共享App**，然后轻点**移动**。该应用也会保留在 LiveContainer 中，数据不变。
3. 打开 LiveContainer2。该应用位于其中的**应用**下。如果没有看到，请完全关闭 LiveContainer2，然后重新打开。

登录、安装和续签仍在你最先安装的 LiveContainer 中进行。更新应用后，请在**设置 → 多LiveContainer** 中重新安装 LiveContainer2。

### 自动续签没有运行

何时开始续签由 iOS 决定，通常在夜间。届时需要同时满足以下条件：

- 在 iOS“设置”中允许 LiveContainer 使用“后台 App 刷新”，并且低电量模式已关闭。
- Wi-Fi 已打开，VPN 应用已连接。
- 设备正在充电且无人使用。一旦有人使用设备，iOS 就会停止续签。
- 你在 LiveContainer 中最后打开的是它自己的界面，并且没有在 App 切换器中关闭它。当 LiveContainer 中打开了其他应用时，无法开始续签。LiveContainer2 中的应用不会造成影响。

在 6.0.2 及更新的版本中，**主页 → 打开“刷新管理器”**会显示自动刷新正在做什么以及在等待什么。如果出现问题，请在该页面轻点**复制刷新诊断信息**，并将文本附在报告中。

<a id="build-it-yourself"></a>
## 开发

本仓库维护合并应用及其依赖所需的构建脚本、补丁和测试。

- [文档](docs/README.md)
- [构建与测试指南](ci/README.md)
- [贡献指南](CONTRIBUTING.md) · [安全](SECURITY.md)

具体检查及其前提条件见[贡献指南](CONTRIBUTING.md)，并运行 `git diff --check`。完整验证需要外部源码检出和原生工具链；原生 iOS 构建使用构建指南中说明的 macOS/Xcode 工作流程。

## 许可证

除另有说明外，仓库原创内容采用 [MIT](LICENSE) 许可证。上游组件保留各自的许可证，参见[第三方声明](THIRD_PARTY_NOTICES.md)。
