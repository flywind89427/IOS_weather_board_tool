# iPhone 鎖定畫面天氣小工具

在 iPhone 鎖定畫面顯示天氣，用 Scriptable 執行。不需要 API 金鑰，也不需要自己的伺服器。

repo 裡有兩條路，差別在天氣資料從哪來、以及由誰決定地點。

**方法 B（建議）** — 小工具自己定位、自己打 Open-Meteo。資料是當下的，地點跟著人走。
需要定位權限。見〈方法 B〉一節。

```
Open-Meteo API
      ▲
      │  小工具直接請求（約 1.1 秒）
iPhone（定位 → 反查地名 → 抓天氣 → 排版）
```

**方法 A** — GitHub Actions 定時抓一個固定座標，寫成 `weather.json` 推回 repo，
小工具讀那份 JSON。不需要定位權限，手機端也不必跑對照表，但資料有多新取決於
GitHub 的排程。見〈設定步驟〉。

```
Open-Meteo API
      │  GitHub Actions（cron）
      ▼
weather.json ──► raw.githubusercontent.com ──► Scriptable 小工具
（commit 回 repo）
```

原本只有方法 A。實測 GitHub 的 `schedule` **一天只觸發三次**，最長曾連續 13.4 小時
沒有執行，而且把 cron 從每小時改成每 15 分鐘完全沒有差別（時段變 4 倍、觸發次數不變）。
鎖定畫面上的資料因此會落後數小時，所以補上方法 B 並改列為建議。
完整數字與對照實驗見〈已知限制〉。

兩支腳本可以並存：方法 B 當主力，方法 A 當不給定位權限時的備援。

## 檔案結構

```
.
├── .github/workflows/update-weather.yml   排程、抓取、commit & push
├── scripts/fetch_weather.py               呼叫 API、整理成 weather.json
├── widget/weather-widget.js               方法 A 的小工具程式（貼進 Scriptable）
├── weather.json                           方法 A 的資料，Actions 產生，不需手改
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

## 方法 B — 跟著目前位置

方法 A 的小工具顯示的是 workflow `env` 裡寫死的那個座標，人在高雄也還是看台北市中山區，
而且資料新不新要看 GitHub 的排程臉色。方法 B 把這兩件事一起解決：手機自己定位、
自己打 Open-Meteo，不經過 Actions 也不經過這個 repo。

兩者的差別：

| | 方法 A | 方法 B |
| --- | --- | --- |
| 地點 | workflow `env` 的固定座標 | 裝置目前位置 |
| 需要這個 repo | 需要（讀 `weather.json`） | 不需要，腳本自給自足 |
| 需要 GitHub Actions | 需要 | 不需要 |
| 需要定位權限 | 不需要 | 需要 |
| 天氣代碼對照表 | 在 `fetch_weather.py`，push 就生效 | 在腳本內，要改得回手機編輯 |
| 無網路時 | 顯示上次成功的結果 | 顯示上次成功的結果 |
| 無法定位時 | 不受影響 | 退回上次的座標，標示「上次位置」 |
| 資料新鮮度 | 排程遲到 + iOS 重繪節流（兩層）| 只有 iOS 重繪節流（一層）|
| 實測更新頻率 | 一天 3 次，最長 13.4 小時不動 | 每次開啟小工具都是當下 |
| 單次取得耗時 | 約 180ms（Fastly 亞洲節點）| 約 1.1 秒（Open-Meteo 在德國，RTT 234ms）|

兩支腳本可以同時存在，在 Scriptable 裡取不同的 Name（例如 `Weather` 與 `WeatherHere`），
鎖定畫面上放哪一支由小工具的 Script 欄位決定。

### 定位的實際行為

這幾點我沒有裝置可以驗證，依 iOS 與 Scriptable 的行為描述，實際以你測試為準：

- **第一次執行會跳權限對話框。** 請在 Scriptable App 裡按 ▶ 先跑一次，
  權限給完再放上鎖定畫面。小工具沒有前景可以彈對話框，沒授權就只會顯示失敗。
- **權限請選「使用 App 期間」以上。** 小工具的刷新算不算「使用期間」由系統認定，
  不穩的話改成「永遠」。
- **位置更新得沒有那麼勤。** 小工具只在 iOS 決定重繪時才執行，所以剛下飛機不會立刻變。
- 腳本用 `setAccuracyToHundredMeters()` 而不是最高精度，省電而且對天氣來說足夠。

座標取到小數第 2 位（約 1 公里）後才送出，一方面天氣資料本來就是網格內插，
再精細沒有意義，一方面可以讓反查地名的結果在同一區內重複使用，少打一次網路。

### 腳本

新增一支 script 貼進去，Name 設成 `WeatherHere`。不需要改任何一行——
沒有網址要填，這是方法 B 跟方法 A 最明顯的差別。

```javascript
// Variables used by Scriptable.
// These must be at the very top of the file. Comments below are OK.
// icon-color: teal; icon-glyph: location-arrow;

// 方法 B：在手機上直接抓天氣，跟著目前位置
//
// 不需要 GitHub Actions、不需要 weather.json、不需要這個 repo。
// 整支腳本自己完成定位 → 反查地名 → 呼叫 Open-Meteo → 排版。
//
// 代價是天氣代碼對照表必須放在這裡（方法 A 是在伺服器端解析好），
// 想改圖示就得回到手機編輯這支腳本。

const API = "https://api.open-meteo.com/v1/forecast";
const CACHE_FILE = "weather-b-cache.json";

const NET_TIMEOUT = 10;       // 秒，網路請求
const LOCATION_TIMEOUT = 6;   // 秒，定位。小工具的執行時間有限，不能無限等
const COORD_DECIMALS = 2;     // 約 1 公里。避免走幾步就重新反查地名

const fm = FileManager.local();
const cachePath = fm.joinPath(fm.cacheDirectory(), CACHE_FILE);

// WMO weather code → SF Symbol 與中文說明
// 代碼 0–2 分日夜，值是 [白天, 夜間]
const DAY_NIGHT = {
  0: [["sun.max.fill", "moon.stars.fill"], "晴"],
  1: [["sun.max.fill", "moon.stars.fill"], "大致晴朗"],
  2: [["cloud.sun.fill", "cloud.moon.fill"], "局部多雲"],
};

const CODES = {
  3: ["cloud.fill", "陰"],
  45: ["cloud.fog.fill", "有霧"],
  48: ["cloud.fog.fill", "霧淞"],
  51: ["cloud.drizzle.fill", "毛毛雨"],
  53: ["cloud.drizzle.fill", "毛毛雨"],
  55: ["cloud.drizzle.fill", "密毛毛雨"],
  56: ["cloud.sleet.fill", "凍毛雨"],
  57: ["cloud.sleet.fill", "凍毛雨"],
  61: ["cloud.rain.fill", "小雨"],
  63: ["cloud.rain.fill", "中雨"],
  65: ["cloud.heavyrain.fill", "大雨"],
  66: ["cloud.sleet.fill", "凍雨"],
  67: ["cloud.sleet.fill", "凍雨"],
  71: ["cloud.snow.fill", "小雪"],
  73: ["cloud.snow.fill", "中雪"],
  75: ["cloud.snow.fill", "大雪"],
  77: ["cloud.snow.fill", "雪珠"],
  80: ["cloud.rain.fill", "陣雨"],
  81: ["cloud.rain.fill", "陣雨"],
  82: ["cloud.heavyrain.fill", "強陣雨"],
  85: ["cloud.snow.fill", "陣雪"],
  86: ["cloud.snow.fill", "強陣雪"],
  95: ["cloud.bolt.rain.fill", "雷雨"],
  96: ["cloud.bolt.rain.fill", "雷雨帶冰雹"],
  99: ["cloud.bolt.rain.fill", "強雷雨帶冰雹"],
};

function describe(code, isDay) {
  if (code in DAY_NIGHT) {
    const [[day, night], label] = DAY_NIGHT[code];
    return [isDay ? day : night, label];
  }
  if (code in CODES) return CODES[code];
  return ["questionmark.circle", `未知天氣（${code}）`];
}

/** Location.current() 沒有逾時參數，小工具又不能無限等，所以自己賽跑 */
function withTimeout(promise, seconds, message) {
  return Promise.race([
    promise,
    new Promise((_, reject) =>
      Timer.schedule(seconds * 1000, false, () => reject(new Error(message)))
    ),
  ]);
}

function readCache() {
  if (!fm.fileExists(cachePath)) return null;
  try {
    return JSON.parse(fm.readString(cachePath));
  } catch (_) {
    return null;
  }
}

function writeCache(data) {
  try {
    fm.writeString(cachePath, JSON.stringify(data));
  } catch (_) {
    // 寫不進去不影響這次顯示
  }
}

/** 取定位；拿不到就退回快取裡上一次的座標 */
async function getCoords(cache) {
  try {
    Location.setAccuracyToHundredMeters();
    const loc = await withTimeout(Location.current(), LOCATION_TIMEOUT, "定位逾時");
    return {
      lat: Number(loc.latitude.toFixed(COORD_DECIMALS)),
      lon: Number(loc.longitude.toFixed(COORD_DECIMALS)),
      fromCache: false,
    };
  } catch (error) {
    if (cache && cache.lat != null) {
      return { lat: cache.lat, lon: cache.lon, fromCache: true };
    }
    throw error;
  }
}

/** 反查地名。這是額外一次網路請求，所以同座標就沿用快取的結果 */
async function getPlaceName(lat, lon, cache) {
  if (cache && cache.lat === lat && cache.lon === lon && cache.city) {
    return cache.city;
  }
  try {
    const places = await withTimeout(
      Location.reverseGeocode(lat, lon, "zh-TW"),
      NET_TIMEOUT,
      "反查地名逾時"
    );
    const place = places && places[0];
    if (!place) return `${lat}, ${lon}`;
    const area = place.subLocality || place.locality || place.administrativeArea;
    const city = place.locality && place.subLocality ? place.locality : "";
    return `${city}${area || ""}` || `${lat}, ${lon}`;
  } catch (_) {
    return (cache && cache.city) || `${lat}, ${lon}`;
  }
}

async function fetchWeather(lat, lon) {
  const params = [
    `latitude=${lat}`,
    `longitude=${lon}`,
    "current=temperature_2m,apparent_temperature,relative_humidity_2m,weather_code,is_day",
    "hourly=precipitation_probability",
    "daily=temperature_2m_max,temperature_2m_min,precipitation_probability_max",
    "timezone=auto",
    "forecast_days=1",
  ].join("&");

  const request = new Request(`${API}?${params}`);
  request.timeoutInterval = NET_TIMEOUT;
  const data = await request.loadJSON();
  if (!data || !data.current) throw new Error("回應格式不符");

  // current 沒有降雨機率欄位（只有 precipitation 的毫米數），
  // 所以從 hourly 取當前小時。current.time 可能是 16:15 這種 15 分鐘刻度，
  // 截到小時才對得上 hourly 的鍵。
  const hourKey = `${data.current.time.slice(0, 13)}:00`;
  const index = data.hourly.time.indexOf(hourKey);
  const hourly = index >= 0 ? data.hourly.precipitation_probability[index] : null;
  const dailyMax = data.daily.precipitation_probability_max[0];

  const isDay = data.current.is_day === 1;
  const code = data.current.weather_code;
  const [symbol, label] = describe(code, isDay);

  return {
    temp: Math.round(data.current.temperature_2m),
    tempMax: Math.round(data.daily.temperature_2m_max[0]),
    tempMin: Math.round(data.daily.temperature_2m_min[0]),
    precipProb: hourly != null ? hourly : dailyMax,
    symbol,
    label,
    observedAt: data.current.time,
  };
}

function symbolImage(name, size) {
  const symbol = SFSymbol.named(name) || SFSymbol.named("thermometer.medium");
  symbol.applyFont(Font.systemFont(size));
  return symbol.image;
}

function buildWidget(weather, city, notes) {
  const widget = new ListWidget();
  // 鎖定畫面的 accessory 小工具由系統統一上色，設顏色多半不生效，
  // 版面只靠字級與間距分層次
  widget.setPadding(2, 4, 2, 4);

  if (!weather) {
    const title = widget.addText("天氣讀取失敗");
    title.font = Font.boldSystemFont(13);
    const hint = widget.addText(notes || "檢查網路與定位權限");
    hint.font = Font.systemFont(10);
    hint.textOpacity = 0.7;
    hint.lineLimit = 2;
    return widget;
  }

  const top = widget.addStack();
  top.centerAlignContent();
  top.addImage(symbolImage(weather.symbol, 14)).imageSize = new Size(16, 16);
  top.addSpacer(4);
  const temp = top.addText(`${weather.temp}°`);
  temp.font = Font.boldSystemFont(17);
  top.addSpacer(5);
  const place = top.addText(city);
  place.font = Font.systemFont(11);
  place.lineLimit = 1;
  top.addSpacer();

  widget.addSpacer(2);

  const mid = widget.addText(
    `${weather.label}　降雨 ${weather.precipProb}%　${weather.tempMin}–${weather.tempMax}°`
  );
  mid.font = Font.systemFont(11);
  mid.lineLimit = 1;

  widget.addSpacer(1);

  const observed = (weather.observedAt || "").slice(11, 16);
  const footer = widget.addText(notes ? `${observed}・${notes}` : `${observed} 更新`);
  footer.font = Font.systemFont(9);
  footer.textOpacity = 0.6;
  footer.lineLimit = 1;

  return widget;
}

// ---- 主流程 ----
const cache = readCache();
let weather = null;
let city = "";
let notes = "";

try {
  const coords = await getCoords(cache);
  if (coords.fromCache) notes = "上次位置";

  city = await getPlaceName(coords.lat, coords.lon, cache);
  weather = await fetchWeather(coords.lat, coords.lon);

  writeCache({ ...coords, city, weather, savedAt: Date.now() });
} catch (error) {
  if (cache && cache.weather) {
    weather = cache.weather;
    city = cache.city || "";
    notes = "離線快取";
  } else {
    notes = String(error.message || error).slice(0, 40);
  }
}

const widget = buildWidget(weather, city, notes);

if (config.runsInWidget) {
  Script.setWidget(widget);
} else {
  await widget.presentAccessoryRectangular();
}

Script.complete();
```

這一段刻意只放在 readme，沒有對應的 `.js` 檔，所以也不在 CI 的一致性檢查裡。
只有一份就不會有兩份不同步的問題。

### 定位逾時為什麼要自己做

`Location.current()` 沒有逾時參數，拿不到定位時它會一直等。小工具的執行時間由系統限制，
等到被系統中止的話畫面是空的，連錯誤訊息都沒有。所以腳本用 `Promise.race()`
把它跟一個 `Timer.schedule` 的計時器賽跑，6 秒拿不到就走快取座標那條路。

## 已知限制

這幾項都是架構本身的性質，不是設定錯誤。

**排程大多不會被執行。** 這是方法 A 最大的問題，而且比「延遲」嚴重得多。
2026-12-30 實測（workflow 上線後 24.4 小時，cron 當時是每小時第 5 分）：

| 項目 | 實測值 |
| --- | --- |
| 應觸發時段 | 24 次 |
| 實際觸發 | 3 次 |
| 命中率 | 12% |
| 平均實際間隔 | 488 分鐘 |
| 有觸發時的遲到 | 14 - 55 分鐘 |

三次執行全部 `success`，cron 運算式與時區解讀也都正確（三次都對得上 `:05` 時段），
所以不是設定問題。免費 public repo 的 `schedule` 在 GitHub 的排程佇列裡優先級最低，
負載高就丟棄，不補跑，也沒有 SLA。

**調 cron 密度無效，已實驗證實。** 2026-12-30 到 12-31 把 cron 從每小時改成
`*/15` 跑了一天，對照如下：

| cron | 時段數 | 實際觸發 | 間隔中位 |
| --- | --- | --- | --- |
| `5 * * * *` | 10 | 3 次 | 309 分 |
| `*/15 * * * *` | 40 | 3 次 | 307 分 |

時段變 4 倍，觸發次數一次都沒多，間隔中位數只差 2 分鐘。所以 GitHub 的丟棄方式是
**每個 repo 給固定配額**，不是每個時段各自算機率——每時段命中率從 20% 掉到 5%，
純粹是分母變四倍、分子不動。cron 已改回 `5 * * * *`，免得設定檔說謊。

**實際更新頻率是一天三次。** 33.9 小時內共觸發 6 次（平均每天 3.5 次），
而且時間點固定落在三個窗口：

```
02-03:xx UTC （台灣 10-11:xx）
16:xx    UTC （台灣 00:xx）
22:xx    UTC （台灣 06:xx）
```

六次全部落在這三個窗口，偏差不到 25 分鐘，比較像 GitHub 幫這個 repo 固定排了
每天三個執行窗，而不是隨機丟棄。最長一次連續 **13.4 小時**沒有執行
（12-30 03:18 → 16:40 UTC）。

要真正準時只有兩條路：外部排程器打 `workflow_dispatch`（但 PAT 得放到第三方服務），
或者改用方法 B 直接繞過排程。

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
