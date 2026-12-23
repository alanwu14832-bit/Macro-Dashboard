"""資料新鮮度：每個指標多新、下次什麼時候更新。

這一頁存在的理由：使用者問「怎麼即時更新」，但總經資料本身沒有即時可言——
非農月頻、GDP 季頻、JOLTS 還延遲一個月。真正的需求是「我現在看到的數字是
不是最新的、下一個什麼時候來」。這個模組把那件事變成可見的。

FRED 的 series/release 端點給出序列屬於哪個發布，release/dates 給出未來的
發布日程，兩者合起來就是一份倒數計時表。
"""
from __future__ import annotations

import json
import os
from datetime import date, datetime, timedelta

from .. import catalogue, clock, paths
from ..data import Bundle
from ..http import build_url, get_json
from ..sources import fred
from .events import DEFAULT_RELEASE, RELEASE_TIMES

# 上一輪建置看到的每檔序列資料日期。build.py 每輪寫回。
STATE_FILE = os.path.join(paths.DATA_DIR, "series_dates.json")

# 值得放上檯面的發布。順序＝呈現順序。
TRACKED = [
    ("PAYEMS", "非農就業", "勞動市場", 50),
    ("UNRATE", "失業率", "勞動市場", 50),
    ("ICSA", "初領失業金", "勞動市場", 180),
    ("JTSJOL", "JOLTS 職缺", "勞動市場", 192),
    ("CPIAUCSL", "CPI", "通膨", 10),
    ("PPIFIS", "PPI", "通膨", 46),
    ("PCEPILFE", "核心 PCE", "通膨", 54),
    ("GDPC1", "實質 GDP", "成長", 53),
    ("RSAFS", "零售銷售", "成長", 9),
    ("INDPRO", "工業生產", "成長", 13),
    ("HOUST", "新屋開工", "成長", 27),
    ("DGS10", "公債殖利率", "利率", 18),
    ("DRTSCILM", "放款標準調查", "信用", 191),
]

# 非 FRED 來源沒有發布行事曆，只能報告資料本身的日期。
EXTERNAL = [
    ("OECD SDMX", "各國 CPI", "每月，各國時程不一"),
    ("ECB Data Portal", "歐元區失業率、核心 HICP", "每月"),
    ("行政院主計總處", "台灣 CPI", "每月 5 日前後"),
    ("LBMA", "白銀定盤價（2026-09-30 起擋程式存取，停更）", "每個交易日"),
    ("FinMind", "黃金現貨價（接在 LBMA 金價之後）", "每個交易日"),
    ("證交所 mis.twse.com.tw", "台股個股與 ETF 報價", "交易日 09:00–13:30 盤中更新"),
    ("Fincept Terminal", "美股、新興市場指數與個股報價", "各市場交易時段"),
]


# 發布日往回多看幾天：公布時間過了、資料還沒跟上的那幾檔要靠它認出來（compute/due.py）。
# PPI 的一檔曾經晚一天才登上 FRED；只看「今天以後」的話，隔天它就不在行事曆上了。
CALENDAR_LOOKBACK_DAYS = 3

# 這一輪不准讀快取的追蹤序列（build.py 依 compute/due.py 設定）。FRED 的 last_updated
# 也要跟著重抓：頭版「今天」靠它寫「已公布」，推播靠它判斷「這一輪才公布」。
REFRESH: set[str] = set()


def _release_dates(release_id: int, *, limit: int = 8) -> list[str] | None:
    """前幾天到之後的發布日（舊到新）。抓不到回 None——跟「沒有排定日期」（空清單）
    要分開，否則限流的那一天，總覽會說「今天沒有重大數據」。"""
    since = clock.us_today() - timedelta(days=CALENDAR_LOOKBACK_DAYS)
    params = {
        "release_id": release_id, "api_key": fred.api_key(), "file_type": "json",
        "sort_order": "asc", "include_release_dates_with_no_data": "true",
        "realtime_start": since.isoformat(), "limit": limit,
    }
    try:
        payload = get_json(build_url("https://api.stlouisfed.org/fred/release/dates", params),
                           ttl=12 * 3600, namespace="fred")
    except Exception:
        return None
    return [row["date"] for row in payload.get("release_dates", [])]


def _parse_updated(raw: str) -> datetime | None:
    """FRED 的 last_updated 形如 '2026-08-07 07:31:03-05'。"""
    if not raw:
        return None
    text = raw.strip()
    try:
        # 時區偏移只有小時，補足分鐘讓 fromisoformat 吃得下
        if len(text) > 6 and text[-3] in "+-":
            text = text + ":00"
        return datetime.fromisoformat(text.replace(" ", "T"))
    except Exception:
        return None


def load_state() -> dict:
    try:
        with open(STATE_FILE, encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return {}


def _next_release(series_id: str, calendar: list[str], updated: datetime | None) -> dict:
    """行事曆上下一次公布。

      next_release  美東日期——事件清單用它加上公布時刻換算（events.us_data_events）
      next_taipei   同一次公布在台北是哪一天，給讀者看的
      days_away     離台北的今天幾天，跟 next_taipei 是同一套日曆

    FRED 已經登出的那一次不算「下一次」：公布當晚數字都進站了，不能還寫「下一次公布：今天」。
    """
    at = RELEASE_TIMES.get(series_id, DEFAULT_RELEASE)
    for candidate in calendar:
        when = date.fromisoformat(candidate)
        days = clock.days_until(when, at)
        posted = (updated is not None and updated.tzinfo is not None
                  and updated >= datetime.combine(when, at, tzinfo=clock.NEW_YORK))
        if days >= 0 and not posted:
            return {"next_release": when, "next_taipei": clock.taipei_day(when, at),
                    "days_away": days}
    return {"next_release": None, "next_taipei": None, "days_away": None}


def observed_updates(bundle: Bundle, state: dict, today: date) -> tuple[list[dict], dict]:
    """哪些序列的資料日期比上一輪建置往前推了。

    FRED 的 last_updated 要逐檔多打一次 API，全站 199 檔每小時做一次太浪費；
    資料日期本身就在手上——跟上一輪記下的比，推進了就是這一輪才到的新數據。
    第一次看到的日期一起記下來，同一天內每小時建置都會持續標示，而不是
    只亮一個小時。沒有上一輪（第一次建置）時全部都「新」沒有意義，不標。
    """
    stamp = today.isoformat()
    updates: list[dict] = []
    new_state: dict = {}
    for series_id, series in bundle.series.items():
        if not series or series.last_date is None:
            continue
        last = series.last_date.isoformat()
        prev = state.get(series_id)
        if prev is None:
            # 第一次建置，或這檔序列是剛加進目錄的：沒有上一輪可比，不知道它的資料
            # 是哪天到的。2026-10-10 加了招聘數與 GDPNow，頭版就把兩個月前的數字
            # 列進「今天更新的序列」還上了黃色。
            seen = None
        elif prev.get("date") != last:
            seen = stamp
        else:
            seen = prev.get("seen")
        new_state[series_id] = {"date": last, "seen": seen}
        if seen != stamp or series_id in catalogue.MODEL_SERIES:
            continue
        before = series.at(-2)
        updates.append({
            "id": series_id, "name": series.label or series_id,
            "unit": series.unit, "frequency": series.frequency,
            "date": series.last_date, "value": series.last, "prev": before,
            "change": (series.last - before) if before is not None else None,
        })
    updates.sort(key=lambda u: u["name"])
    return updates, new_state


def compute(bundle: Bundle) -> dict:
    # 資料齡與 FRED 的更新日都是美東日期，拿美東的今天比（見 clock.us_today）；
    # 下一次公布還有幾天是給讀者看的，照台北算（_next_release）
    today = clock.us_today()
    rows = []
    calendar_failed: list[str] = []
    for series_id, label, module, release_id in TRACKED:
        series = bundle[series_id]
        if not series:
            continue
        # 一般載入為了省 API 呼叫略過 metadata，這裡只為這十幾檔補抓，
        # 因為「FRED 什麼時候更新的」正是這張表要回答的問題。
        # TTL 壓在每小時建置的間隔以下，「新」徽章才不會晚好幾小時出現。
        meta = series.meta or {}
        if not meta.get("updated"):
            try:
                meta = fred.metadata(series_id, ttl=0 if series_id in REFRESH else 3000)
                meta = {"updated": meta.get("last_updated", "")}
            except Exception:
                meta = {}
                calendar_failed.append(label)
        updated = _parse_updated(meta.get("updated", ""))
        upcoming = _release_dates(release_id)
        if upcoming is None:
            if label not in calendar_failed:
                calendar_failed.append(label)
            upcoming = []

        rows.append({
            "id": series_id, "name": label, "module": module,
            "data_date": series.last_date,
            "data_age": (today - series.last_date).days if series.last_date else None,
            "updated": updated,
            "updated_days": (today - updated.date()).days if updated else None,
            **_next_release(series_id, upcoming, updated),
            "frequency": series.frequency,
        })

    rows.sort(key=lambda r: (r["days_away"] is None, r["days_away"]))
    imminent = [r for r in rows if r["days_away"] is not None and r["days_away"] <= 7]

    # 剛公布的數據：FRED 在今天或昨天更新過的序列。使用者打開網站時
    # 不會記得每個發布日，這個集合讓渲染層能在對應讀數旁掛「新」徽章。
    # 日頻排除——殖利率每個交易日都更新，天天掛「新」會把月度發布
    # 這種真正的事件淹沒。
    fresh = {r["id"]: {"name": r["name"],
                       "date": r["updated"].date().isoformat()}
             for r in rows
             if r["updated_days"] is not None and r["updated_days"] <= 1
             and r["frequency"] != "d"}

    # 台北日期：使用者在台灣看，「今天」就該是台灣的今天；雲端建置跑在 UTC。
    today_taipei = clock.today()
    updates, series_state = observed_updates(bundle, load_state(), today_taipei)

    return {
        "rows": rows,
        "calendar_failed": calendar_failed,
        "imminent": imminent,
        "fresh": fresh,
        "today": {
            "date": today_taipei,
            "periodic": [u for u in updates if u["frequency"] != "d"],
            "daily": [u for u in updates if u["frequency"] == "d"],
        },
        "series_state": series_state,
        "external": EXTERNAL,
        "generated": clock.now(),
        "next_up": rows[0] if rows else None,
    }
