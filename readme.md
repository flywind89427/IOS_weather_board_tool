# iPhone 鎖定畫面天氣小工具

GitHub Actions 每小時抓一次 Open-Meteo，把結果寫成 `weather.json` 推回這個 repo；
iPhone 上的 Scriptable 小工具讀那份 JSON 顯示在鎖定畫面。

全程不需要 API 金鑰，也不需要自己的伺服器——Actions 當排程器、repo 當資料儲存、
GitHub Raw 當 CDN。

```
Open-Meteo API
      │  每小時（cron）
      ▼
GitHub Actions ──► weather.json ──► raw.githubusercontent.com
                     （commit 回 repo）              │
                                                     ▼
                                          Scriptable 小工具（鎖定畫面）
```

## 檔案結構

```
.
├── .github/workflows/update-weather.yml   排程、抓取、commit & push
├── scripts/fetch_weather.py               呼叫 API、整理成 weather.json
├── widget/weather-widget.js               貼進 Scriptable 的程式
├── weather.json                           Actions 產生，不需手改
└── readme.md
```

## 資料來源

[Open-Meteo](https://open-meteo.com/) 的 forecast 端點，免金鑰、免註冊。
取用的欄位（實測回應確認）：

| JSON 欄位 | 來源 | 說明 |
| --- | --- | --- |
| `temp` / `feelsLike` | `current.temperature_2m` / `apparent_temperature` | 攝氏，四捨五入到整數 |
| `tempMax` / `tempMin` | `daily.temperature_2m_max` / `_min` | 今日高低溫 |
| `precipProb` | `hourly.precipitation_probability` 的當前小時 | `current` 沒有降雨機率欄位，只有 `precipitation`（毫米） |
| `precipProbMax` | `daily.precipitation_probability_max` | 今日最大值，與當前小時常差很多（實測 68% vs 97%） |
| `code` / `symbol` / `label` | `current.weather_code` | WMO 代碼，對照表在 `fetch_weather.py` |
| `isDay` | `current.is_day` | 代碼 0–2 據此切換太陽／月亮圖示 |
| `observedAt` | `current.time` | 氣象資料本身的時間，已是 `Asia/Taipei` |
| `updatedAt` | 腳本執行當下 | 抓取時間，與觀測時間是兩回事 |

地點用環境變數覆寫，不必改程式碼。預設是台北市中山區
（`WEATHER_LAT` `WEATHER_LON` `WEATHER_CITY` `WEATHER_TZ`，設定在 workflow 的 `env`）。

SF Symbol 名稱與中文說明在 `fetch_weather.py` 就解析好寫進 JSON，不留給手機端對照。
圖示對照表改動頻繁，放 repo 裡 push 完就生效；放手機端每次都要重開 Scriptable 編輯。

### 改用中央氣象署（CWA）API 的話

CWA 需要授權碼。不要寫進程式碼，流程是：

1. repo 的 Settings → Secrets and variables → Actions → New repository secret，
   名稱 `CWA_API_KEY`
2. workflow 的那個 step 加上 `env: CWA_API_KEY: ${{ secrets.CWA_API_KEY }}`
3. 腳本用 `os.environ["CWA_API_KEY"]` 讀

Secret 不會出現在 log 裡（GitHub 會自動遮蔽），但**fork 這個 repo 的 PR 讀不到 secret**，
所以排程以外的觸發方式要留意。

## 設定步驟

### 1. Repo 與權限

這個 repo 必須是 **public**，否則 `raw.githubusercontent.com` 需要帶 token 才讀得到，
Scriptable 那端就得存放憑證。

Actions 要能 push 回 repo，兩個地方都要對：

- workflow 裡的 `permissions: contents: write`（已經寫好）
- Settings → Actions → General → Workflow permissions 選 **Read and write permissions**

少了任一個，push 會以 403 失敗。

### 2. 第一次執行

Actions 分頁 → Update weather → **Run workflow** 手動跑一次。
成功後 repo 根目錄會出現 `weather.json`，確認內容正常再進下一步。

排程不必等——`workflow_dispatch` 就是為了這個。

### 3. Scriptable

1. App Store 安裝 [Scriptable](https://apps.apple.com/app/scriptable/id1405459188)
2. 右上角 **+** 新增 script，把下面整段貼進去
3. 左下角的設定（扳手圖示）把 Name 改成 `Weather`
4. 點右上角 **▶** 執行一次，會跳出鎖定畫面尺寸的預覽，確認讀得到資料

`WEATHER_URL` 已經填好這個 repo 的網址。換成別的 repo 才需要改那一行，
格式是 `https://raw.githubusercontent.com/<帳號>/<repo>/<分支>/weather.json`。

<!-- BEGIN widget/weather-widget.js -->
```javascript
// Variables used by Scriptable.
// These must be at the very top of the file. Comments below are OK.
// icon-color: light-blue; icon-glyph: cloud-sun-rain;

// iPhone 鎖定畫面天氣小工具（Accessory Rectangular）
//
// 資料來自同一個 repo 裡由 GitHub Actions 每小時更新的 weather.json。
// 圖示名稱與天氣說明已經在 scripts/fetch_weather.py 解析好寫進 JSON，
// 這裡只負責排版，不做天氣代碼對照——對照表改了只要 push，不必動手機。

// ⬇⬇⬇ 只有這一行要換成你自己的 GitHub Raw 網址 ⬇⬇⬇
const WEATHER_URL =
  "https://raw.githubusercontent.com/flywind89427/IOS_weather_board_tool/main/weather.json";
// ⬆⬆⬆ 格式：https://raw.githubusercontent.com/<帳號>/<repo>/<分支>/weather.json ⬆⬆⬆

// raw.githubusercontent.com 回的是 Cache-Control: max-age=300（實測），
// 不加這個參數的話即使 Actions 已經推了新資料，最多還是會讀到 5 分鐘前的版本。
const CACHE_FILE = "weather-cache.json";
const REQUEST_TIMEOUT = 10;

const fm = FileManager.local();
const cachePath = fm.joinPath(fm.cacheDirectory(), CACHE_FILE);

/** 讀遠端；失敗時退回上一次成功的結果，讓離線時不是一片空白 */
async function loadWeather() {
  try {
    const request = new Request(`${WEATHER_URL}?t=${Date.now()}`);
    request.timeoutInterval = REQUEST_TIMEOUT;
    const data = await request.loadJSON();
    if (!data || typeof data.temp !== "number") throw new Error("格式不符");

    fm.writeString(cachePath, JSON.stringify(data));
    return { data, stale: false };
  } catch (error) {
    if (fm.fileExists(cachePath)) {
      try {
        return { data: JSON.parse(fm.readString(cachePath)), stale: true };
      } catch (_) {
        // 快取自己壞掉就當作沒有
      }
    }
    return { data: null, stale: false, error };
  }
}

/** SFSymbol.named() 對未知名稱會回 null，所以一定要有退路 */
function symbolImage(name, size) {
  const symbol = SFSymbol.named(name) || SFSymbol.named("thermometer.medium");
  symbol.applyFont(Font.systemFont(size));
  return symbol.image;
}

function buildWidget({ data, stale, error }) {
  const widget = new ListWidget();
  // 鎖定畫面的 accessory 小工具由系統統一上色，這裡設背景或顏色多半不會生效，
  // 所以版面只靠字級與間距區分層次。
  widget.setPadding(2, 4, 2, 4);

  if (!data) {
    const title = widget.addText("天氣讀取失敗");
    title.font = Font.boldSystemFont(13);
    const hint = widget.addText(error ? "檢查網路或 Raw 網址" : "尚無資料");
    hint.font = Font.systemFont(10);
    hint.textOpacity = 0.7;
    return widget;
  }

  // 第一行：圖示 + 現在溫度 + 天氣說明
  const top = widget.addStack();
  top.centerAlignContent();
  top.addImage(symbolImage(data.symbol, 14)).imageSize = new Size(16, 16);
  top.addSpacer(4);

  const temp = top.addText(`${data.temp}°`);
  temp.font = Font.boldSystemFont(17);

  top.addSpacer(5);
  const label = top.addText(data.label || "");
  label.font = Font.systemFont(11);
  label.lineLimit = 1;
  top.addSpacer();

  widget.addSpacer(2);

  // 第二行：降雨機率 + 今日高低溫
  const mid = widget.addText(
    `降雨 ${data.precipProb}%　${data.tempMin}–${data.tempMax}°`
  );
  mid.font = Font.systemFont(11);
  mid.lineLimit = 1;

  widget.addSpacer(1);

  // 第三行：觀測時間。用 observedAt 而不是 updatedAt——
  // 前者是氣象資料本身的時間，後者只是我們抓取的時間，對使用者沒意義。
  const observed = (data.observedAt || "").slice(11, 16);
  const footer = widget.addText(
    stale ? `${observed} 離線快取` : `${observed} 更新`
  );
  footer.font = Font.systemFont(9);
  footer.textOpacity = 0.6;
  footer.lineLimit = 1;

  return widget;
}

const result = await loadWeather();
const widget = buildWidget(result);

if (config.runsInWidget) {
  Script.setWidget(widget);
} else {
  // 在 Scriptable App 裡直接執行時預覽鎖定畫面的尺寸
  await widget.presentAccessoryRectangular();
}

Script.complete();
```
<!-- END widget/weather-widget.js -->

以上與 `widget/weather-widget.js` 是同一份內容，CI 會比對兩者是否一致
（見 workflow 的「檢查 readme 的程式碼與檔案一致」步驟）。改動時兩邊都要更新。

### 4. 加到鎖定畫面

1. 長按鎖定畫面 → 自訂 → 點鎖定畫面（時間下方那一區）
2. 加入小工具 → 找到 Scriptable → 選**矩形**（Accessory Rectangular）
3. 點該小工具 → Script 選 `Weather`、When Interacting 選 Run Script

## 已知限制

這幾項都是架構本身的性質，不是設定錯誤。

**排程不準時。** GitHub Actions 的 `schedule` 是「不早於」而非「準時」，尖峰時段
延遲十幾分鐘很常見，高載時整次跳過也可能發生。workflow 排在每小時第 5 分鐘
而不是整點，就是為了避開最壅塞的時段。要準時只能自己架排程器。

**Public repo 連續 60 天沒有活動，排程會被自動停用。** GitHub 的節省資源機制，
會寄信通知，要去 Actions 分頁手動重新啟用。每小時的 commit 本身就算活動，
所以只要 workflow 還在跑就不會觸發。

**Raw 有 5 分鐘 CDN 快取。** 實測 `raw.githubusercontent.com` 回
`Cache-Control: max-age=300`，所以小工具的網址帶了 `?t=<timestamp>` 繞過。

**小工具的更新頻率由 iOS 決定。** Scriptable 無法強制刷新，鎖定畫面小工具
通常十幾分鐘到數小時才重繪一次，而且系統會依電量與使用習慣節流。
資料是新的不代表畫面是新的。

**每小時一個 commit。** 一年約八千多筆，歷史會很吵。`weather.json` 只有幾百位元組，
git 壓縮後體積可忽略，但如果介意，可以把資料推到 orphan branch
（`git checkout --orphan data`）跟程式碼歷史分開。

**鎖定畫面的小工具是系統統一上色的。** 設背景色或文字色多半不會生效，
所以版面只用字級與間距分層次，不靠顏色。
