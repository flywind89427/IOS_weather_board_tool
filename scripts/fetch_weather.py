#!/usr/bin/env python3
"""從 Open-Meteo 抓天氣，輸出給 Scriptable 小工具用的 weather.json。

只用標準函式庫，GitHub Actions 的 ubuntu-latest 不需要額外安裝任何東西。

設計上把 SF Symbol 名稱與中文說明在這裡就解析好寫進 JSON，而不是留給
Scriptable 端對照。理由是圖示對照表改起來很頻繁（換圖、加狀態），
放在 repo 裡改完 push 就生效；放在手機端每次都要重開 Scriptable 編輯。
手機端只負責「JSON 給什麼就顯示什麼」，並在 SFSymbol.named() 回 null 時退回預設圖示。
"""

import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

API = "https://api.open-meteo.com/v1/forecast"
TIMEOUT = 20
TAIPEI = timezone(timedelta(hours=8))

# 可用環境變數覆寫，不必改程式
LATITUDE = os.environ.get("WEATHER_LAT", "25.0637")
LONGITUDE = os.environ.get("WEATHER_LON", "121.5264")
CITY = os.environ.get("WEATHER_CITY", "台北市中山區")
TIMEZONE_NAME = os.environ.get("WEATHER_TZ", "Asia/Taipei")
OUTPUT = os.environ.get("WEATHER_OUT", "weather.json")

# WMO weather code → (SF Symbol, 中文說明)
# 代碼定義見 https://open-meteo.com/en/docs
# 0–2 有日夜之分，值是 (白天 symbol, 夜間 symbol)
WMO_DAY_NIGHT = {
    0: (("sun.max.fill", "moon.stars.fill"), "晴"),
    1: (("sun.max.fill", "moon.stars.fill"), "大致晴朗"),
    2: (("cloud.sun.fill", "cloud.moon.fill"), "局部多雲"),
}

WMO = {
    3: ("cloud.fill", "陰"),
    45: ("cloud.fog.fill", "有霧"),
    48: ("cloud.fog.fill", "霧淞"),
    51: ("cloud.drizzle.fill", "毛毛雨"),
    53: ("cloud.drizzle.fill", "毛毛雨"),
    55: ("cloud.drizzle.fill", "密毛毛雨"),
    56: ("cloud.sleet.fill", "凍毛雨"),
    57: ("cloud.sleet.fill", "凍毛雨"),
    61: ("cloud.rain.fill", "小雨"),
    63: ("cloud.rain.fill", "中雨"),
    65: ("cloud.heavyrain.fill", "大雨"),
    66: ("cloud.sleet.fill", "凍雨"),
    67: ("cloud.sleet.fill", "凍雨"),
    71: ("cloud.snow.fill", "小雪"),
    73: ("cloud.snow.fill", "中雪"),
    75: ("cloud.snow.fill", "大雪"),
    77: ("cloud.snow.fill", "雪珠"),
    80: ("cloud.rain.fill", "陣雨"),
    81: ("cloud.rain.fill", "陣雨"),
    82: ("cloud.heavyrain.fill", "強陣雨"),
    85: ("cloud.snow.fill", "陣雪"),
    86: ("cloud.snow.fill", "強陣雪"),
    95: ("cloud.bolt.rain.fill", "雷雨"),
    96: ("cloud.bolt.rain.fill", "雷雨帶冰雹"),
    99: ("cloud.bolt.rain.fill", "強雷雨帶冰雹"),
}


def describe(code, is_day):
    """回傳 (symbol, label)。未知代碼不要讓整支程式失敗，給一個中性圖示。"""
    if code in WMO_DAY_NIGHT:
        (day_sym, night_sym), label = WMO_DAY_NIGHT[code]
        return (day_sym if is_day else night_sym), label
    if code in WMO:
        return WMO[code]
    return "questionmark.circle", f"未知天氣（代碼 {code}）"


def fetch():
    params = {
        "latitude": LATITUDE,
        "longitude": LONGITUDE,
        "current": "temperature_2m,apparent_temperature,relative_humidity_2m,weather_code,is_day",
        "hourly": "precipitation_probability",
        "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max",
        "timezone": TIMEZONE_NAME,
        "forecast_days": "1",
    }
    url = f"{API}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={"User-Agent": "lockscreen-weather-widget/1.0"})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
        if resp.status != 200:
            raise RuntimeError(f"Open-Meteo 回傳 HTTP {resp.status}")
        return json.load(resp)


def precip_now(data):
    """current 沒有降雨機率欄位（只有 precipitation 的毫米數），
    所以從 hourly 取「當前小時」那一筆。current.time 可能是 16:15 這種
    15 分鐘刻度，截到小時才對得上 hourly 的鍵。"""
    hourly = data.get("hourly") or {}
    times = hourly.get("time") or []
    probs = hourly.get("precipitation_probability") or []
    key = f"{data['current']['time'][:13]}:00"
    if key in times:
        index = times.index(key)
        if index < len(probs) and probs[index] is not None:
            return int(probs[index])
    return None


def build(data):
    current = data["current"]
    daily = data["daily"]
    is_day = bool(current.get("is_day", 1))
    code = int(current["weather_code"])
    symbol, label = describe(code, is_day)

    now_prob = precip_now(data)
    max_prob = daily["precipitation_probability_max"][0]

    return {
        "city": CITY,
        "temp": round(current["temperature_2m"]),
        "feelsLike": round(current["apparent_temperature"]),
        "tempMax": round(daily["temperature_2m_max"][0]),
        "tempMin": round(daily["temperature_2m_min"][0]),
        "humidity": round(current["relative_humidity_2m"]),
        # 當前小時與今日最大分開給，兩者常差很多（實測 68% vs 97%）
        "precipProb": now_prob if now_prob is not None else max_prob,
        "precipProbMax": max_prob,
        "code": code,
        "isDay": is_day,
        "symbol": symbol,
        "label": label,
        # 觀測時間由 API 給（已是當地時間），抓取時間是我們自己記的，兩者不同
        "observedAt": current["time"],
        "updatedAt": datetime.now(TAIPEI).strftime("%Y-%m-%d %H:%M"),
        "source": "Open-Meteo",
    }


def main():
    try:
        payload = build(fetch())
    except urllib.error.URLError as exc:
        print(f"連線 Open-Meteo 失敗：{exc}", file=sys.stderr)
        sys.exit(1)
    except (KeyError, IndexError, ValueError) as exc:
        print(f"回應格式與預期不符：{exc!r}", file=sys.stderr)
        sys.exit(1)

    with open(OUTPUT, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2)
        handle.write("\n")

    print(f"{OUTPUT} 已更新：{payload['temp']}°C {payload['label']} "
          f"降雨 {payload['precipProb']}% （{payload['updatedAt']}）")


if __name__ == "__main__":
    main()
