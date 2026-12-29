# 常見問題 (Q&A)

<!-- FAQ language selector -->
[English](FAQ.md) · [简体中文](FAQ.zh-CN.md) · [繁體中文](FAQ.zh-TW.md) · [Русский](FAQ.ru.md) · [עברית](FAQ.he.md)
<!-- /FAQ language selector -->

適用於 **LiveContainer** + SideStore 6.0.2 的常見解答。完整安裝與設定步驟請參閱[主頁](README.zh-TW.md)。

## 目錄

- [登入](#signing-in)
- [VPN 與連線](#vpn-and-connection)
- [重新整理與重新簽署](#refreshing)
- [安裝與管理 App](#installing-and-managing-apps)
- [LiveContainer2 與 LiveContainer3](#livecontainer2-and-livecontainer3)
- [更新與舊版本](#updating-and-older-versions)
- [回報問題](#reporting-a-problem)

<a id="signing-in"></a>
## 登入

### 登入停在「準備登入」，顯示「身分驗證無法取得有效的 Anisette 資料。」（`T55`、`-45061`，或 6.0.1 中的 `SS-AUTH-C11-S02-T13-A06`）

請在 6.0.2 中重設 Remote Mac 身分，然後重新登入。重新整理或安裝時也可能因相同原因出現包含 `T55` 的錯誤 ID。

你的 iPhone 仍在使用以前儲存的登入資料，而伺服器已不再接受這份資料。無論重試多少次都會失敗，這與密碼無關。在 6.0.2 中，登入會停在第 1 步（**準備登入**），錯誤 ID 包含 `T55`（例如 `SS-AUTH-C11-S02-T55-A06`），透過 **複製診斷資訊** 複製的文字中會顯示 `-45061`。在 6.0.1 中，同一問題顯示為 `SS-AUTH-C11-S02-T13-A06`，且 6.0.1 沒有重設按鈕，請先覆蓋安裝更新到 6.0.2；請參閱[安全更新](README.zh-TW.md#updating-without-losing-your-setup)。

1. 如果目前仍處於登入狀態，請先開啟 **設定**，進入 **帳號與簽署**，點一下 **登出**。
2. 開啟 **設定**，在 **服務** 下點一下 **Anisette 伺服器**。
3. 點一下 **重設 Remote Mac 身分**，再點一下 **重設身分** 確認。
4. 重新登入並保持 App 開啟，最長五分鐘。Apple 目前會拒絕大多數新的登入，App 會自動繼續嘗試。

你的憑證、配對檔案、App 及其資料都會保留。此方法已在一部裝有 6.0.2 的 iPhone 實機上確認有效。

什麼時候不要重設：登入和重新簽署正常時不要重設；錯誤代碼是 `-29004` 或 `-20970` 時也不要重設。出現這兩個代碼時，是 Apple 拒絕了登入本身，重設沒有幫助，還會丟掉 Apple 原本可能已經接受的資料。

### 密碼正確，但 Apple 仍以 `-29004` 或 `-20970` 拒絕登入

如果還在使用舊版本，請先更新到 6.0.2，然後登入並保持 App 開啟，最長五分鐘。

自 2026 年 12 月下旬起，Apple 在檢查密碼之前就會拒絕大多數新的登入資料。6.0.1 及更舊版本會因未傳送 Apple 現在要求的內容而回報 `-20970`。6.0.2 會傳送所需資料，並在五分鐘內自動重試，最多 200 次。

不要變更密碼、改用其他帳號、撤銷憑證、刪除 App 或重設 Remote Mac 身分。這些做法對 `-29004` 或 `-20970` 都沒有幫助。

如果 Windows 電腦上的 iLoader 仍能登入，可以用 `copy_iloader_sign_in.py` 透過 USB 將 iLoader 的登入資料複製到 iPhone。不要在 iLoader 中使用 **重設 Anisette 狀態**；如果使用 iLoader 2.4.6，請先在其設定中選擇 **Jkcoxson**。詳細步驟見[疑難排解](README.zh-TW.md#troubleshooting)。

### 登入出現 `-22410`，或需要開啟 **裝置端 Anisette** 嗎？

請使用一般方式登入，不要使用裝置端 Anisette。Apple 目前會拒絕裝置端 Anisette，問題不在密碼。

在 **進階診斷** 中選擇 On-Device 時會出現 `-22410`。一般登入使用 Remote Mac（`mac-ani.jkcoxson.com`），之後的每次重新簽署也是如此，無論 **裝置端 Anisette** 是開還是關。

如果一般登入兩次都以 `-22410` 結束：

1. 開啟 **設定**，在 **服務** 下點一下 **Anisette 伺服器**。
2. 點一下 **重設 Remote Mac 身分**，再點一下 **重設身分** 確認。
3. 再登入一次，並保持 App 開啟，最長五分鐘。

<a id="vpn-and-connection"></a>
## VPN 與連線

### 為什麼需要獨立的 VPN App？本 App 能自己開啟它嗎？

Apple 不允許以免費 Apple Account 簽署的 App 使用 VPN 功能，因此無法把 VPN 內建到 **LiveContainer** 中。本 App 無法在背景開啟或關閉 VPN。

當你手動點一下 **全部重新整理** 或安裝 App 而 LocalDevVPN 未開啟時，6.0.2 會打開 LocalDevVPN，並在你返回後繼續執行。但在背景自動重新簽署時，iOS 不允許一個 App 控制另一個 App 的 VPN，因此 LocalDevVPN 必須保持連線。

WireGuard 提供了針對 **Wi-Fi** 的 **On-Demand Activation** 選項，可以自動開啟通道，但 WireGuard 尚未在裝有本合併 App 的實機上獲得確認。請參閱[設定 VPN](README.zh-TW.md#vpn)。

### VPN 已連線，但重新簽署或安裝失敗（`underlying_code=16`、「unreachable」或 `.lockdown UDID not found`）

請檢查兩個 VPN 位址是否屬於目前正在使用的 Wi-Fi 網路，並關閉所有其他 VPN。

LocalDevVPN 顯示綠色「Connected」只表示通道已啟動。自 iOS 26.4 起，兩個 VPN 位址必須是目前 Wi-Fi 同一子網路內兩個不同且未使用的 `/32` 位址（例如遮罩為 `255.255.255.0` 的 `192.168.1.x` 網路可使用 `192.168.1.240/32` 和 `192.168.1.241/32`）。LocalDevVPN 和 WireGuard 預設內建的 `10.7.x.x` 位址在 iOS 26.4 及更新版本上無法使用。

1. 關閉裝置上的所有其他 VPN。
2. 在 LocalDevVPN 中將目前 Wi-Fi 網路中兩個未使用的 `/32` 位址分別填入 **Tunnel IP** 和 **Device IP**。首次設定時 LocalDevVPN 會顯示警告並把兩項改回 `10.7.x.x`，請檢查並重新填入你選擇的位址。
3. 開啟 **Allow Intermediate Addresses**，依序點選 **Done** 和 **Save & Apply**，然後中斷連線並重新連線。
4. 切換到不同的 Wi-Fi 網路後，重新簽署前請先更新這兩個位址。

如果在 iOS 26.4 或更新版本上使用 WireGuard，同樣需要修改兩個位址，確認在 **設定** → **安裝與簽署選項** 中已開啟 **WireGuard EMP**，然後完全關閉並重新開啟 **LiveContainer**。

6.0.2 會顯示清楚的連線訊息（**沒有 Wi-Fi**、**需要 VPN App**、**LocalDevVPN 未開啟**、**VPN 已開啟，但無法正常運作**、**SideStore 尚未就緒**、**配對檔案未載入**、**配對檔案未被接受**）。舊版本在多種連線問題下都會顯示 `.lockdown UDID not found` 或 `underlying_code=16`；除非 App 明確顯示 **配對檔案未載入** 或 **配對檔案未被接受**，否則不要反覆重新產生配對檔案。請參閱 [LocalDevVPN](README.zh-TW.md#localdevvpn) 和 [WireGuard](README.zh-TW.md#wireguard)。

### App Store 下載不到 LocalDevVPN，可以用 WireGuard 嗎？

可以，如果無法取得 LocalDevVPN，請改用 WireGuard——但 WireGuard 尚未在裝有本合併 App 的實機上獲得確認。

Apple 已於 2026 年 12 月將 LocalDevVPN 從 App Store 下架：

- 如果已經安裝 LocalDevVPN，請保留它，並在 iOS 的 App Store 設定中關閉 **Offload Unused Apps**。
- 如果以前下載過，可以在 App Store 的購買記錄中重新下載。
- 如果無法取得，請使用 `SideStore.conf` 設定 WireGuard，在 iOS 26.4 或更新版本上將兩個位址改為目前 Wi-Fi 子網路，並在 **設定** → **安裝與簽署選項** 中開啟 **WireGuard EMP**。WireGuard 是免費的，但並非所有國家或地區都提供。

詳細步驟見[設定 VPN](README.zh-TW.md#vpn) 和 [WireGuard](README.zh-TW.md#wireguard)。

### 可以只用行動網路、不連 Wi-Fi 重新簽署 App 嗎？

不可以。不支援僅透過行動網路重新簽署。

重新簽署和安裝都必須同時連接 Wi-Fi 和 VPN App。

<a id="refreshing"></a>
## 重新整理與重新簽署

### 自動重新簽署沒有執行，它需要符合哪些條件？

整夜自動重新簽署尚未在實機上獲得確認。何時開始重新簽署由 iOS 決定，通常在夜間，且屆時必須同時符合以下所有條件。

- 在 iOS「設定」中允許 **LiveContainer** 使用「背景 App 重新整理」，且低耗電模式已關閉。
- Wi-Fi 已開啟，VPN App 已連線（本 App 無法在背景開啟 VPN）。
- 裝置正在充電且無人使用。一旦有人使用裝置，iOS 就會停止重新簽署。
- 你在 **LiveContainer** 中最後開啟的是它自己的畫面，且沒有在 App 切換器中將其滑掉。當 **LiveContainer** 中開啟了其他 App 時，無法開始重新簽署；LiveContainer2 中的 App 不會造成影響。
- 如果使用 LiveContainer2 或 LiveContainer3，需已在 **設定** → **多個LiveContainer** 中以 6.0.2 重新安裝。舊版本的副本可能會干擾自動重新簽署。

開啟 **主頁** 並點一下 **開啟「重新整理管理器」**，即可查看自動重新整理正在做什麼以及在等待什麼。如果出現問題，請在該頁面點一下 **複製重新整理診斷資訊** 並附在回報中。請參閱[疑難排解](README.zh-TW.md#troubleshooting)。

### 重新整理停止，顯示「重新整理已停止，因為觀察到的描述檔限制不明確或互相衝突。已安裝的 App 維持不變。」（`SS-SIGN-C11-S13-F21`）

目前尚未確定原因，也沒有已確認的解決方法。

不要刪除 App、撤銷憑證或重設資料。請點一下 **複製診斷資訊**，將複製的文字連同你的 iPhone 型號和 iOS 版本提交到 [issue #84](https://github.com/NRG-Wardog/sidestore-auto-refresh/issues/84)。

### 重新整理 YouTube 或其他帶延伸功能的 App 失敗（`SS-CMD-C11-S35`）

請覆蓋安裝更新到 6.0.2 後再試一次。

在 6.0.1 中，檢查邏輯為 YouTube 等 App 中的延伸功能算出了錯誤名稱，導致回報 `SS-CMD-C11-S35` 停止。6.0.2 包含已通過自動測試的修復，但尚未有人在實機上確認。請在 [issue #84](https://github.com/NRG-Wardog/sidestore-auto-refresh/issues/84) 回報是否有效；如果仍停止，請貼上 **複製診斷資訊** 中的文字。

### 重新整理一直卡在 `SS-REFRESH-UNKNOWN`（「上一次安裝可能已經完成，但結果尚未確認」）

請覆蓋安裝更新到 6.0.2，確認你已檢查過 App，再重新執行 **全部重新整理**。

在 6.0.1 中，關閉一次提示後，`SS-REFRESH-UNKNOWN` 會一直阻擋後續重新整理。6.0.2 提供了恢復方式：

1. 點一下 **全部重新整理**。如果上一次嘗試仍在阻擋，App 會彈出詢問。
2. 檢查裝置上的 App 及其到期時間。
3. 點一下 **我已檢查 App 及其到期時間**，然後再次點一下 **全部重新整理**。

此修復已通過自動測試，但尚未在實機上獲得確認。如果之後 **全部重新整理** 仍回報 `SS-REFRESH-UNKNOWN`，請建立新的 issue 並貼上 **複製診斷資訊** 中的文字。

### **重新載入狀態** 和 **全部重新整理** 有什麼差別？

**重新載入狀態** 只會重新讀取畫面上顯示的連線與帳號狀態，不會重新簽署 App，也不會延長到期時間。

要在到期前續簽 App，請點一下 **全部重新整理**。

<a id="installing-and-managing-apps"></a>
## 安裝與管理 App

### 如何將 IPA 安裝為一般 iOS App，而不是裝在 **LiveContainer** 裡？

開啟 **應用程式**，點一下 `+`，然後選擇 **使用 SideStore 安裝**。

- **使用 SideStore 安裝** 會對 IPA 簽署，並將其作為一般 iOS App 安裝到主畫面。
- **新增到 LiveContainer** 會把 IPA 作為客體 App 匯入，在 **LiveContainer** 內部執行。

### **從資料庫中移除** 和 **從裝置中刪除** 有什麼差別？

**從資料庫中移除** 會把 App 從 SideStore 資料庫中移除並清除其備份。在 6.0.2 中，無需登入或連線即可執行此操作。

**從裝置中刪除** 會從裝置上刪除該使用中的 App 及其資料與備份。

### App ID 用完了，安裝時如何移除 App 延伸功能？已使用的 App ID 何時到期？

安裝前請先開啟 **詢問應用程式延伸功能**；已經佔用的 App ID 需要等待 7 天到期。

移除延伸功能不會立即釋放已經註冊的 App ID 名額，每個 App ID 會在註冊 7 天後到期。要查看已使用的 App ID 及各自剩餘到期時間，請開啟 **設定**，進入 **帳號與簽署**，點一下 **開發者服務**。

1. 開啟 **設定**，點一下 **安裝與簽署選項**。
2. 開啟 **詢問應用程式延伸功能**。
3. 安裝帶延伸功能的 IPA 時，可以點一下 **全部移除**，選取個別延伸功能後點一下 **移除所選項**，或嘗試 **全部保留（實驗性 ReuseMain）** / **全部保留（使用主描述檔）**，在相容時共用主 App 的描述檔（並非所有延伸功能都支援）。

### 如何新增來源並更新從來源安裝的 App？

開啟 **來源**，點一下 **新增來源** 即可輸入來源網址；如果不想新增，可以直接取消。

當來源中有已安裝 App 的新版本時，**應用程式** 和 **來源** 中的該 App 上會出現 **更新** 按鈕。

### 可以切換 App 語言嗎？

可以。開啟 **設定**，在 **語言** 下選擇即可。

6.0.2 支援英語、簡體中文、繁體中文、俄語和希伯來語。

<a id="livecontainer2-and-livecontainer3"></a>
## LiveContainer2 與 LiveContainer3

### LiveContainer2 或 LiveContainer3 一打開就閃退，或者裡面沒有 App

如果一打開就閃退，請把 **LiveContainer** 更新到 6.0.2，再重新安裝 LiveContainer2 或 LiveContainer3。如果能打開但沒有 App，請先分享要在其中使用的 App。

更新 **LiveContainer** 不會更新 LiveContainer2 或 LiveContainer3，因為它們是獨立的副本。啟動閃退是 6.0.1 的問題，已在 6.0.2 中修復。

更新後重新安裝 LiveContainer2 或 LiveContainer3：

1. 將 **LiveContainer** 覆蓋安裝更新到 6.0.2。
2. 開啟 **設定**，點一下 **多個LiveContainer**，重新安裝 LiveContainer2 或 LiveContainer3。

讓 App 顯示在 LiveContainer2 中：

1. 在 **LiveContainer** 中開啟 **應用程式**。在 **LiveContainer 客體應用程式** 下長按該 App，點一下 **設定**。
2. 點一下 **轉換為共享應用程式**，再點一下 **移動**。該 App 也會保留在 **LiveContainer** 中，資料不變。
3. 開啟 LiveContainer2，在 **應用程式** 下查看。如果仍看不到，請完全關閉 LiveContainer2 後重新開啟。

登入、安裝和重新簽署始終在主 **LiveContainer** 中進行。請參閱[疑難排解](README.zh-TW.md#troubleshooting)。

<a id="updating-and-older-versions"></a>
## 更新與舊版本

### 我使用的是舊版本（3.x、6.0.0 或 6.0.1），如何更新到 6.0.2 而不遺失 App 和資料？

下載 6.0.2，使用相同的安裝工具和相同的 Apple Account 覆蓋安裝到現有 App 上。不要先刪除舊 App。

刪除舊 App 會同時刪除裡面的 App 及其資料。更新到 6.0.2 可以修復多項舊版本問題，包括 `-20970` 登入失敗、啟動逾時（`SS-READY-C04-L19`）、客體 App 切背景關閉，以及 LiveContainer2/3 啟動閃退。

1. 先備份重要的客體 App 資料。
2. 使用相同的安裝工具（例如 iLoader）和相同的 Apple Account，將 `LiveContainer-SideStore-v6.0.2.ipa` 覆蓋安裝到現有 **LiveContainer** App 上。保留所有必要的延伸功能，包括 **LiveProcess**。不要用獨立 SideStore IPA 覆蓋合併版 App。
3. 如果使用 LiveContainer2 或 LiveContainer3，請在 **設定** → **多個LiveContainer** 中重新安裝。

請參閱[安全更新](README.zh-TW.md#updating-without-losing-your-setup)。

### 更新後啟動停止，顯示發現衝突或原有的 SideStore 資料位置

請保留 App，不要自行刪除、重新命名或合併任何資料。6.0.2 目前尚未包含此問題的自動修復。

你可能會看到 **需要檢查資料庫配置**、**需要檢查原有資料位置**，或「發現已儲存資料的位置存在衝突，SideStore 已停止啟動。」請在 [GitHub Issues](https://github.com/NRG-Wardog/sidestore-auto-refresh/issues) 建立新的 issue，並提供：

1. **複製診斷資訊** 中的文字。
2. 更新到 6.0 之前使用的版本。
3. 中間是否曾降回舊版本。

### 為什麼 App 裡仍然顯示版本 `3.8.11`？

`3.8.11` 是內建 LiveContainer 的版本號，6.0.1 和 6.0.2 中都沒有變動。

要查看具體建置版本，請開啟 **設定**，在 **候選建置版本** 下點一下 **複製建置診斷資訊**（或查看錯誤診斷文字）。6.0.2 對應的提交是 `dda108728df2719d4f1bd4217d324724d555f14b`。

<a id="reporting-a-problem"></a>
## 回報問題

### 如何回報問題？哪些資訊絕對不能公開？

請在 [GitHub Issues](https://github.com/NRG-Wardog/sidestore-auto-refresh/issues) 建立新的 issue，不要在已關閉的 issue 下回覆，以免遺漏。如需回報裝置相容性或整夜自動重新簽署結果，請使用「Device verification」表單或 [issue #1](https://github.com/NRG-Wardog/sidestore-auto-refresh/issues/1)。

請提供：

1. 具體建置版本（IPA 檔名，或 **設定** → **候選建置版本** → **複製建置診斷資訊** 中的文字）。
2. iPhone 或 iPad 型號以及 iOS 版本。
3. 你執行的操作，以及 **複製診斷資訊** 中的文字（自動重新簽署問題請提供 **主頁** → **開啟「重新整理管理器」** → **複製重新整理診斷資訊**）。

切勿分享配對檔案、Apple Account 密碼、驗證碼、私密金鑰或未移除私人資料的裝置記錄。不要為了嘗試排除錯誤而刪除 App、撤銷憑證、變更密碼或重設任何內容，除非本頁明確要求這樣做。
