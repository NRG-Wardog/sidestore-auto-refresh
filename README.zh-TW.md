# LiveContainer + SideStore Auto-Refresh

<!-- README language selector -->
[English](README.md) · [简体中文](README.zh-CN.md) · [繁體中文](README.zh-TW.md) · [Русский](README.ru.md) · [עברית](README.he.md)
<!-- /README language selector -->


獨立的 LiveContainer + SideStore 建置版本，在統一介面中管理客體 App、簽署、安裝和裝置端重新簽署。

日常操作使用 **Home / Apps / Sources / Refresh / Settings**。首次安裝和配對需要電腦。重新簽署需要 **Wi-Fi 和一個小型 VPN App**（請參閱[設定 VPN](#vpn)），不承諾只透過行動網路即可重新簽署。

這不是 [LiveContainer](https://github.com/LiveContainer/LiveContainer) 或 [SideStore](https://github.com/SideStore/SideStore) 的官方版本。

**常見錯誤與解答：[Q&A](FAQ.zh-TW.md)**

<a id="verification-status"></a>
## 下載

**[下載 v6.0.2 IPA](https://github.com/NRG-Wardog/sidestore-auto-refresh/releases/download/v6.0.2/LiveContainer-SideStore-v6.0.2.ipa)** · [版本說明與限制](https://github.com/NRG-Wardog/sidestore-auto-refresh/releases/tag/v6.0.2)

檔案：`LiveContainer-SideStore-v6.0.2.ipa`

SHA-256：`77b713097ea6d3194e8421b589cf825a4096f567fbd1056130324e83d9d79435`

GitHub 原始碼壓縮檔不是可安裝的 IPA。請核對檔名和校驗值，不要只看 App 內顯示的版本。特定建置版本的驗證範圍和已知限制請見版本說明；建置成功不代表所有實機流程均已通過驗證。

<a id="installation"></a>
## 安裝

需要受支援的 iPhone 或 iPad、電腦、用於簽署的 Apple Account、目前裝置的配對資料，以及 [iLoader 2.3.1 或更新版本](https://github.com/nab138/iloader/releases/latest)或相容的 IPA 安裝工具。

1. 下載上方 IPA。透過 USB 連接裝置，解鎖並信任電腦。Windows 使用者如有需要，請安裝 Apple 裝置驅動程式。
2. 在 iLoader 中選擇裝置，登入用於簽署的 Apple Account，然後選擇 **Installers → Import IPA**。選擇本專案的 IPA，不要使用安裝工具內建的原版 SideStore 或 LiveContainer 套件。
3. 保留必要的延伸功能，包括 **LiveProcess**。安裝完成前保持裝置連接並解鎖。
4. 如有提示，在 iOS **設定 → 一般 → VPN 與裝置管理**中信任開發者。開啟**隱私權與安全性 → 開發者模式**，重新啟動後確認。
5. 在 iLoader 中開啟 **Management → Manage Pairing File**，必要時重新掃描已安裝 App，然後對剛安裝的 App 選擇 **Place**。配對資料必須屬於這台裝置。

**配對檔案包含私密的裝置存取憑證。請勿將其放入問題回報、公開記錄或截圖。**

<a id="vpn"></a>
### 設定 VPN

SideStore 透過裝置上的一個小型 VPN App 連接本機。沒有這個 App，或沒有 Wi-Fi，就無法安裝或重新簽署 App。同一時間只能開啟一個 VPN，請關閉所有其他 VPN。

**Apple 已於 2026 年 12 月將 LocalDevVPN 從 App Store 下架**（[專案頁面](https://github.com/jkcoxson/LocalDevVPN#download)）。

- **已經安裝：** 請保留它。不要刪除，並在 iOS 的 App Store 設定中關閉自動卸載未使用 App 的功能（**Offload Unused Apps**）。
- **以前下載過：** 在 App Store 中點一下你的照片，然後打開 **App 與購買記錄 → 你的 App → 不在此 iPhone 上**，重新下載。
- **新使用者，或無法取得：** 請使用 [WireGuard](#wireguard)。自行簽署 LocalDevVPN 需要付費的 Apple Developer 帳號。

<a id="localdevvpn"></a>
#### LocalDevVPN

官方 App 由 **Coxson Engineering LLC** 開發。此方式不需要額外的 IKEv2/IPsec VPN。

1. 在 iOS **設定 → Wi-Fi → ⓘ** 中查看目前的 **IP 位址**和**子網路遮罩**。
2. 選擇**目前 Wi-Fi 同一子網路內兩個不同且未使用的 IPv4 位址**。不要使用手機、路由器、電腦或其他裝置的位址。請查看路由器的 DHCP 租約或用戶端清單；ping 沒有回應不能單獨證明位址未被使用。
3. 在 **LocalDevVPN → Settings → Network Configuration** 中填入 **Tunnel IP** 和 **Device IP**，兩者都使用 **`/32`**。首次設定時，LocalDevVPN 會顯示警告，並把這兩項改回它內建的位址（`10.7.x.x`）。請檢查並重新填入你選擇的位址。
4. 開啟 **Allow Intermediate Addresses**，點選 **Done**，再點選 **Save & Apply**。
5. 連接 LocalDevVPN，在 **Session Details** 中確認位址已儲存。

範例僅適用於遮罩為 `255.255.255.0` 的 `192.168.1.x` 網路：如果位址未被使用，可以使用 `192.168.1.240/32` 和 `192.168.1.241/32`。請先核對自己的網路，不要直接照抄。

**切換到不同的 Wi-Fi 子網路後，請先更新兩個位址，再重新簽署。**

<a id="wireguard"></a>
#### 無法取得 LocalDevVPN 時使用 WireGuard

SideStore 支援這種方式，但**尚未在裝有本合併 App 的實機上測試**。

1. 從 App Store 安裝 [WireGuard](https://apps.apple.com/app/wireguard/id1441195209)。它是免費的，但並非所有國家或地區都提供。
2. 在裝置上下載 [SideStore.conf](https://github.com/SideStore/SideStore/releases/download/0.3.1/SideStore.conf)，這是 SideStore 提供的通道檔案。在 WireGuard 中點一下 **+ → 從檔案或是壓縮檔中建立**，選擇該檔案，並允許加入 VPN 設定。
3. 在 WireGuard 中打開該通道並點一下**編輯（Edit）**。在 **On-Demand Activation** 下開啟 **Wi-Fi**，然後儲存。之後，只要裝置連上 Wi-Fi，通道就會自動開啟，安裝或重新簽署前不必再打開 WireGuard。
4. 在 iOS 26.4 或更新版本上，還需要修改位址。依照 [LocalDevVPN](#localdevvpn) 的第 1 步和第 2 步選擇兩個未使用的位址。在 WireGuard 中打開該通道並點一下**編輯（Edit）**。在**介面 → Addresses** 中填入第一個位址，在 **Peer → Allowed IPs** 中填入第二個位址，兩者都使用 **`/32`**。不要更改其他內容，然後儲存。
5. 在本 App 中打開**設定 → 安裝與簽署選項（Settings → Installation and Signing Options）**，開啟 **WireGuard EMP**。
6. 在 WireGuard 中開啟一次該通道。然後完全關閉本 App，再重新打開。

該通道只傳輸 SideStore 在本機內部的連線，不傳輸你的網際網路流量。同一時間只能開啟一個 VPN：使用其他 VPN 之前，請先在 WireGuard 中關閉該通道，用完後再重新開啟。

如果長時間未使用後連線失效，請完全關閉本 App，再重新打開。這是 [SideStore 的已知問題](https://github.com/SideStore/SideStore/issues/1839)。

#### App 無法連線時

6.0.2 及更新的版本會顯示這些訊息。使用更舊的版本時，請從上到下逐列檢查。

| App 顯示 | 處理方法 |
| --- | --- |
| **沒有 Wi-Fi** | 將裝置連接到 Wi-Fi。只有行動網路並不足夠。 |
| **需要 VPN App** | 依照上文設定 LocalDevVPN 或 WireGuard。如果已設定過 WireGuard，請打開它並開啟其中的通道。 |
| **LocalDevVPN 未開啟** | 打開 LocalDevVPN，點選**連線（Connect）**。 |
| **VPN 已開啟，但無法正常運作** | 關閉所有其他 VPN。將兩個位址與上述步驟進行比對。在 LocalDevVPN 中，以及在 iOS 26.4 或更新版本的 WireGuard 中，兩個位址必須屬於目前使用的 Wi-Fi、以 `/32` 結尾、互不相同且未被使用。在 LocalDevVPN 中開啟 **Allow Intermediate Addresses**，點選 **Save & Apply**，然後中斷連線並重新連線。使用 WireGuard 時，請確認已開啟 **WireGuard EMP**，然後完全關閉本 App，再重新打開。 |
| **SideStore 尚未就緒** | 完全關閉本 App，重新打開，然後再次開始安裝或重新簽署。 |
| **配對檔案未載入**、**配對檔案未被接受** | 依照[安裝](#installation)第 5 步，重新放置此裝置的配對檔案。 |

### 登入並重新簽署

驗證使用外部 Mac anisette 服務 `mac-ani.jkcoxson.com`，並在 Keychain 中保留其身分資訊。這涉及對第三方的網路與隱私信任，並非完全本機驗證。登入前請評估這項相依性，不要公開服務提供者的身分資料。

1. 連接 Wi-Fi 和 VPN 後，在 App 中開啟 **Settings → Account and Signing → Sign In / Authenticate**。
2. 開啟 **Refresh**，先執行一次手動重新簽署。
3. 在重新簽署歷史和驗證結果中確認最終成功。工作開始或控制權交接並不代表重新簽署成功。
4. 手動重新簽署成功後，再在 **Refresh** 中啟用自動重新簽署，選擇可用的每六小時、每天或每週排程。
5. 在 iOS 中開啟背景 App 重新整理；如需重新簽署和到期提醒，請允許通知。

完成首次設定後，支援的重新簽署方式通常不需要保持電腦連接。**背景執行會盡力完成，但不保證準時**：實際執行時間由 iOS 決定。請在簽章到期前檢查最近一次已驗證的重新簽署結果，設定時間不是精確鬧鐘。

<a id="updating-without-losing-your-setup"></a>
## 安全更新

- 先備份重要的客體 App 資料，並閱讀[升級說明](https://github.com/NRG-Wardog/sidestore-auto-refresh/releases/tag/v6.0.2)。
- 使用**相同的簽署身分（Apple Account / Personal Team）和相符的識別碼**，覆蓋安裝到對應的現有 **LiveContainer** App。
- 保留必要的延伸功能，包括 **LiveProcess**。不要把刪除舊 App 當成一般更新步驟。
- 獨立 SideStore IPA 不能代替合併版 LiveContainer IPA。
- 不要為了嘗試修復問題而盲目重設帳號、App 或配對資料。

<a id="troubleshooting"></a>
## 疑難排解

修改資料前，請先檢查：

- 正確的 IPA 和建置版本、開發者信任、開發者模式及必要的延伸功能。
- Wi-Fi 和 VPN 已開啟。官方 LocalDevVPN 需要使用同一子網路內兩個未使用的 `/32` 位址，並開啟 **Allow Intermediate Addresses**、執行 **Save & Apply**。請參閱[設定 VPN](#vpn)。
- 配對資料屬於目前裝置，且 **Account and Signing** 已完成登入驗證。
- 錯誤所指的階段：網路/VPN、CoreDevice/RSD、配對、驗證、簽署或安裝。
- 自動重新簽署未執行時，先測試手動重新簽署，並檢查 iOS 背景 App 重新整理設定。

在 [Issues](https://github.com/NRG-Wardog/sidestore-auto-refresh/issues) 中提供建置版本、裝置型號與 iOS 版本、失敗操作及已移除私人資料的簡短錯誤。不要包含配對記錄、憑證、私密金鑰或未移除私人資料的裝置記錄。

### Apple 在檢查密碼之前就拒絕登入

自 2026 年 12 月下旬起，無論由哪個 App 產生，Apple 都會拒絕大多數新的登入資料。App 會顯示 `-29004`，並在五分鐘內自動嘗試新的資料，最多 200 次。在此期間請保持 App 開啟。更換密碼、改用其他帳號或重設都沒有幫助。

如果 Windows 電腦上的 iLoader 仍能登入，本 App 可以使用它的登入資料：

1. 不要在 iLoader 中使用**重設 Anisette 狀態**，否則會刪除 Apple 接受的資料。iLoader 2.4.6 預設改用另一台伺服器，可能會取代這些資料。使用該版本登入之前，請先在其設定中選擇 **Jkcoxson**。
2. 用 USB 連接 iPhone 並解鎖，然後使用 [Python](https://www.python.org/downloads/) 3.9 或以上版本執行 [copy_iloader_sign_in.py](scripts/copy_iloader_sign_in.py)：`py copy_iloader_sign_in.py`
3. 開啟 App 並照常登入。登入表單會顯示來自電腦的資料已就緒。

此程式只會把這些資料複製到你的 iPhone，不包含 Apple Account、密碼或憑證，也不會透過網際網路傳送任何內容。請勿與他人分享這些資料。

如果代碼是 `-22410`，表示 Apple 沒有接受 App 使用的登入資料，問題不在密碼。在**進階診斷**中選擇 On-Device 時會出現這種情況。請改用一般方式登入：它使用 Remote Mac，之後的每次重新簽署也是如此，無論**裝置端 Anisette** 是否開啟。如果一般登入兩次都以 `-22410` 結束，請開啟**設定 → Anisette 伺服器**，點一下**重設 Remote Mac 身分**，然後再登入一次。

### LiveContainer2 中沒有 App

LiveContainer2 只會開啟你分享給它的 App。這樣可以同時開啟兩個 App：一個在 LiveContainer 中，另一個在 LiveContainer2 中。

1. 在 LiveContainer 中開啟**應用程式**。在 **LiveContainer 客體應用程式**下長按該 App，然後點一下**設定**。
2. 點一下**轉換為共享應用程式**，然後點一下**移動**。該 App 也會保留在 LiveContainer 中，資料不變。
3. 開啟 LiveContainer2。該 App 位於其中的**應用程式**下。如果沒有看到，請完全關閉 LiveContainer2，然後重新開啟。

登入、安裝和重新簽署仍在你最先安裝的 LiveContainer 中進行。更新 App 後，請在**設定 → 多個LiveContainer** 中重新安裝 LiveContainer2。

### 自動重新簽署沒有執行

何時開始重新簽署由 iOS 決定，通常在夜間。屆時需要同時符合以下條件：

- 在 iOS「設定」中允許 LiveContainer 使用「背景 App 重新整理」，且低耗電模式已關閉。
- Wi-Fi 已開啟，VPN App 已連線。
- 裝置正在充電且無人使用。一旦有人使用裝置，iOS 就會停止重新簽署。
- 你在 LiveContainer 中最後開啟的是它自己的畫面，並且沒有在 App 切換器中關閉它。當 LiveContainer 中開啟了其他 App 時，無法開始重新簽署。LiveContainer2 中的 App 不會造成影響。

在 6.0.2 及更新的版本中，**主頁 → 開啟「重新整理管理器」**會顯示自動重新整理正在做什麼以及在等待什麼。如果出現問題，請在該頁面點一下**複製重新整理診斷資訊**，並將文字附在回報中。

<a id="build-it-yourself"></a>
## 開發

本儲存庫維護合併 App 及其相依元件所需的建置指令碼、修補程式和測試。

- [文件](docs/README.md)
- [建置與測試指南](ci/README.md)
- [貢獻指南](CONTRIBUTING.md) · [安全](SECURITY.md)

各項檢查及其先決條件請見[貢獻指南](CONTRIBUTING.md)，並執行 `git diff --check`。完整驗證需要外部原始碼和原生工具鏈；原生 iOS 建置使用建置指南中說明的 macOS/Xcode 工作流程。

## 授權條款

除另有說明外，儲存庫原創內容採用 [MIT](LICENSE) 授權。上游元件保留各自的授權條款，請見[第三方聲明](THIRD_PARTY_NOTICES.md)。
