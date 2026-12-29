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
