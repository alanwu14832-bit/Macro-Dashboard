"""台灣資本市場：可轉債的賣回與到期月曆、排隊上市櫃的公司、最近發生了什麼。

只整理官方檔案寫了什麼，不判斷誰會還款、誰會再籌資。三件事檔案本來就給不了：

- 可轉債是否在價內（沒有現行轉換價與市價），所以月曆不是「還款壓力表」；
- 過去的發行量（只留還在流通的債），所以不做承銷商排名、也不做歷年發行圖；
- 創新板的申請案（申請檔沒有收）。

兩塊各自抓、各自失敗：一份檔案抓不到，另一塊照常，頁面寫明缺哪一塊。
"""
from __future__ import annotations

import math
from datetime import date, timedelta
from statistics import median, stdev

from .. import clock
from ..data import Bundle
from ..series import Series
from ..sources import capital as source
from .rates import rank_word

NEAR_DAYS = 90        # 逐檔列出的範圍
EVENT_DAYS = 14       # 「最近兩週」
QUEUE_DAYS = 730      # 申請超過兩年還沒下文的不算在排隊（檔案裡有 2006 年的舊列）
YEARS = 5             # 歷年掛牌家數列幾年
PACE_DAYS = 365       # 「送件到掛牌要多久」只看最近一年掛牌的
OLD_BONDS = 5         # 可轉債檔每個交易日換；資料日比今天早超過這個天數就要講
OLD_LISTINGS = 21     # 申請檔沒有資料日，只能看最新一筆的日期；農曆年前後可以安靜兩週


def month_starts(day: date, count: int) -> list[date]:
    """這個月起連續 count 個月的 1 號。"""
    out, year, month = [], day.year, day.month
    for _ in range(count):
        out.append(date(year, month, 1))
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    return out


def calendar(rows: list[dict], today: date) -> dict:
    """可轉債從今天到明年同一個月底（13 列）的賣回日與到期日。

    賣回日跟到期日同一天的（幾檔）只算到期：那一天本來就要還，不是提早。
    """
    starts = month_starts(today, 14)
    end = starts[13]                                    # 不含
    events = [{"date": r[what], "what": what, "bond": r}
              for r in rows for what in ("put", "maturity")
              if r[what] is not None and today <= r[what] < end
              and not (what == "put" and r["put"] >= r["maturity"])]
    events.sort(key=lambda e: (e["date"], e["what"], e["bond"]["key"]))
    months = []
    for start in starts[:13]:
        inside = [e for e in events if (e["date"].year, e["date"].month) == (start.year, start.month)]
        month = {"start": start}
        for what in ("put", "maturity"):
            hit = [e["bond"]["outstanding"] for e in inside if e["what"] == what]
            month[f"{what}_n"], month[f"{what}_amount"] = len(hit), sum(hit)
        months.append(month)
    return {
        "months": months, "events": events,
        "near": [e for e in events if e["date"] <= today + timedelta(days=NEAR_DAYS)],
        "later": [e for e in events if e["date"] > today + timedelta(days=NEAR_DAYS)],
        "peak": max(months, key=lambda m: m["put_amount"]) if any(m["put_n"] for m in months) else None,
        **{f"{what}_{k}": sum(m[f"{what}_{k}"] for m in months)
           for what in ("put", "maturity") for k in ("n", "amount")},
    }


def convertibles(today: date) -> dict:
    found = source.convertibles()
    known = [r for r in found["rows"] if r["maturity"] >= today]
    # 檔案會先列已定案、還沒到發行日的債：發行表照列（標「預定」），不算流通中、也不算已發行
    rows = [r for r in known if r["issue"] <= today]
    recent = sorted((r for r in known if r["issue"] > today - timedelta(days=NEAR_DAYS)),
                    key=lambda r: (r["issue"], r["key"]), reverse=True)
    return {
        "date": found["date"], "rows": rows, "count": len(rows),
        "issuers": len({r["issuer_name"] for r in rows}),
        "outstanding": sum(r["outstanding"] for r in rows),
        "private_n": sum(1 for r in rows if r["private"]),
        "put_blank": sum(1 for r in rows if r["put"] is None),
        "put_past": sum(1 for r in rows if r["put"] is not None and r["put"] < today),
        "calendar": calendar(rows, today),
        "recent": recent, "recent_n": sum(r["issue"] <= today for r in recent),
        "recent_amount": sum(r["amount"] or 0 for r in recent if r["issue"] <= today),
    }


def kind(row: dict) -> str:
    """掛牌那一列屬於哪一種，只看備註欄。"""
    if "櫃轉市" in row["note"]:
        return "moved"
    if "投控" in row["note"]:
        return "holding"
    return "tib" if "創新板" in row["note"] and "轉上櫃" not in row["note"] else "plain"


def yearly(listed: list[dict], today: date) -> list[dict]:
    """歷年掛牌家數，新的在前；今年只到今天，另附去年同一天為止的家數。"""
    out = []
    for year in range(today.year, today.year - YEARS, -1):
        rows = [r for r in listed if r["listed"].year == year and r["listed"] <= today]
        twse = [r for r in rows if r["market"] == "上市"]
        out.append({"year": year, "twse": len(twse), "tpex": len(rows) - len(twse),
                    "total": len(rows),
                    **{k: sum(1 for r in twse if kind(r) == k) for k in ("tib", "moved", "holding")}})
    return out


def pace(listed: list[dict], today: date) -> dict[str, dict]:
    """近一年掛牌的公司，從送件到掛牌走了幾天。

    創新板、上櫃轉上市與投控轉換的程序不同，不混進來。
    """
    out = {}
    for market in ("上市", "上櫃"):
        days = [(r["listed"] - r["applied"]).days for r in listed
                if r["market"] == market and r["applied"] and kind(r) == "plain"
                and 0 <= (today - r["listed"]).days < PACE_DAYS]
        if days:
            out[market] = {"n": len(days), "median": round(median(days)),
                           "min": min(days), "max": max(days)}
    return out


def listings(today: date) -> dict:
    found = source.listings()
    queue = [r for r in found["queue"]
             if not r["dropped"] and r["applied"] and (today - r["applied"]).days <= QUEUE_DAYS]
    # 最接近掛牌的在前；同一階段裡，最近才走到這一步的在前
    queue.sort(key=lambda r: (r["stage"], max(r[s] for s in source.STEPS if r[s])), reverse=True)
    listed = [r for r in found["listed"] if r["listed"] <= today]
    try:
        same_day = today.replace(year=today.year - 1)
    except ValueError:                                  # 2/29
        same_day = date(today.year - 1, 2, 28)
    return {
        "latest": max((r[s] for r in found["queue"] + found["listed"] for s in source.STEPS
                       if r[s] and r[s] <= today), default=None),
        "queue": queue,
        "stages": [{"stage": i, "twse": sum(1 for r in queue if r["stage"] == i and r["market"] == "上市"),
                    "tpex": sum(1 for r in queue if r["stage"] == i and r["market"] == "上櫃")}
                   for i in range(len(source.STAGES) - 2, -1, -1)],
        "recent": sorted((r for r in listed if r["listed"] > today - timedelta(days=NEAR_DAYS)),
                         key=lambda r: (r["listed"], r["code"]), reverse=True),
        "yearly": yearly(listed, today),
        "pace": pace(listed, today),
        "last_year_to_date": sum(1 for r in listed if r["listed"].year == same_day.year
                                 and r["listed"] <= same_day),
        "dropped": sorted((r for r in found["queue"] if r["dropped"] and r["applied"]
                           and (today - r["applied"]).days <= 365),
                          key=lambda r: r["applied"], reverse=True),
        "all": found,
    }


STEP_WORDS = {"applied": "送件申請", "reviewed": "審議委員會審議", "approved": "交易所董事會通過",
              "signed": "契約完成", "listed": "掛牌"}


def events(cb: dict | None, ipo: dict | None, today: date) -> list[dict]:
    """最近兩週官方檔案裡有日期的事：可轉債發行、上市櫃每走一步。新的在前。"""
    since = today - timedelta(days=EVENT_DAYS)
    out = []
    for r in (cb or {}).get("rows") or []:
        if since < r["issue"] <= today:
            out.append({"date": r["issue"], "what": "發行可轉債", "name": r["issuer_name"],
                        "code": r["issuer"], "bond": r})
    seen = set()
    found = (ipo or {}).get("all") or {}
    for r in (found.get("queue") or []) + (found.get("listed") or []):
        for step in source.STEPS:
            day = r[step]
            if day and since < day <= today and (r["market"], r["code"], step) not in seen:
                seen.add((r["market"], r["code"], step))
                out.append({"date": day, "what": STEP_WORDS[step], "name": r["name"],
                            "code": r["code"], "market": r["market"], "row": r, "step": step})
    out.sort(key=lambda e: (e["date"], e["what"] == "掛牌", e["code"]), reverse=True)
    return out


def swing(index: Series | None) -> dict | None:
    """加權指數：離這段資料的高點多遠，以及最近 20 個交易日的波動率。

    波動率＝每日對數報酬的標準差乘上根號 252（換算成一年）。對照組是更早的 60 個交易日。
    """
    if index is None or len(index.values) < 82:
        return None
    values = index.values
    moves = [math.log(b / a) for a, b in zip(values, values[1:])]
    high = max(range(len(values)), key=values.__getitem__)

    def yearly_vol(part: list[float]) -> float:
        return stdev(part) * math.sqrt(252) * 100
    return {"last": values[-1], "date": index.dates[-1], "since": index.dates[0],
            "high": values[high], "high_date": index.dates[high],
            "from_high": (values[-1] / values[high] - 1) * 100,
            "vol": yearly_vol(moves[-20:]), "vol_before": yearly_vol(moves[-80:-20])}


def cost(bundle: Bundle | None) -> dict:
    """美國公司借錢貴在哪一邊：基準利率，還是信用加價。

    兩個百分位各自落在哪一段，用跟 /fed/ 同一套說法；高低的界線是 60（rank_word 的「偏高」）。
    只講現在的位置，不推論發行窗口開或關——沒有找到站得住腳的門檻。
    """
    def reading(series_id: str) -> dict | None:
        series = bundle[series_id] if bundle else None
        if not series or series.percentile_rank(10) is None:
            return None
        return {"value": series.last, "date": series.dates[-1], "pct": series.percentile_rank(10)}
    out = {"base": reading("DGS10"), "spread": reading("GZ_SPREAD"),
           "premium": reading("EBP"), "verdict": None}
    if out["base"] and out["spread"]:
        base, spread = out["base"]["pct"], out["spread"]["pct"]
        tail = {(True, False): "現在貴在基準利率，不在信用加價",
                (False, True): "現在貴在信用加價，不在基準利率",
                (True, True): "兩邊都貴", (False, False): "兩邊都不算貴"}[(base >= 60, spread >= 60)]
        out["verdict"] = (f"美國公司發債，基準利率（10 年期公債）{rank_word(base)}，"
                          f"信用加價（公司債利差）{rank_word(spread)}：{tail}")
    return out


def compute(bundle: Bundle | None = None) -> dict:
    today = clock.today()
    out: dict = {"today": today, "cb": None, "ipo": None, "gaps": [], "cost": cost(bundle)}
    for key, name, load in (("cb", "可轉債檔", convertibles), ("ipo", "上市櫃申請檔", listings)):
        try:
            out[key] = load(today)
        except Exception as exc:
            out["gaps"].append(f"{name}這一輪沒有取得（{exc}）")
    # 抓不到時會沿用上一次的快取，不講的話讀者看不出來
    if out["cb"] and (today - out["cb"]["date"]).days > OLD_BONDS:
        out["gaps"].append(f'可轉債檔停在 {out["cb"]["date"].isoformat()}，沒有拿到更新的一份')
    if out["ipo"] and not out["ipo"]["latest"]:
        out["gaps"].append("上市櫃申請檔裡讀不到任何日期，沒辦法確認是不是最新的一份")
    elif out["ipo"] and (today - out["ipo"]["latest"]).days > OLD_LISTINGS:
        out["gaps"].append(f'上市櫃申請檔最新的一筆停在 {out["ipo"]["latest"]}，可能是舊檔')
    out["events"] = events(out["cb"], out["ipo"], today)
    return out
