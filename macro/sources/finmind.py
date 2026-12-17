"""FinMind 的國際金價（GoldPrice），用來接上 LBMA 斷掉之後的金價。

2026-09-30 起 LBMA 的 JSON 端點回 403（Cloudflare 擋程式存取），快取停在 9/29，
金價、金銀比、銅金比從那天起凍結、頁面也沒標。依專案規矩不繞過 LBMA 的封鎖，
改接 FinMind 的公開 API（不帶金鑰也能讀，2026-12-17 實測）。

FinMind 給的是每 5 分鐘一筆的現貨價（時間是 UTC，從 CME 每天 22:00–23:00 的休市
空檔看得出來）。要接在 LBMA 定盤價後面，每天取「倫敦 15:00（UTC 15:00）以前的
最後一筆」——LBMA 下午定盤就在那個時間。9/18–9/28 重疊的七天兩者差 0.1%–0.7%，
所以頁面寫明哪天起換了來源，不假裝是同一條序列。

一天的報價要走過 UTC 15:00 才算數：還沒到的那一天先不收，免得把盤中價當成當天的價。
"""
from __future__ import annotations

from datetime import date, timedelta

from ..http import get_json

API = "https://api.finmindtrade.com/api/v4/data"
FIX_TIME = "15:00"
TTL = 3 * 3600


def _ok(body: str) -> bool:
    return '"status":200' in body.replace(" ", "")


def daily_fix(rows: list[dict]) -> list[tuple[date, float]]:
    """5 分鐘報價 → 每天 UTC 15:00 以前最後一筆。當天還沒走過 15:00 的不收。"""
    last: dict[str, tuple[str, float]] = {}
    latest: dict[str, str] = {}
    for row in rows:
        stamp, price = str(row.get("date") or ""), row.get("Price")
        if len(stamp) < 10 or price in (None, 0):
            continue
        day, clock = stamp[:10], (stamp[11:16] or "00:00")
        latest[day] = max(latest.get(day, ""), clock)
        if clock <= FIX_TIME and clock >= last.get(day, ("", 0))[0]:
            last[day] = (clock, float(price))
    return [(date.fromisoformat(day), last[day][1]) for day in sorted(last)
            if latest[day] >= FIX_TIME]


def gold_since(start: date, *, ttl: float = TTL) -> list[tuple[date, float]]:
    """start（含）以後每天的金價。抓不到回空陣列，不用舊值假裝。"""
    url = f"{API}?dataset=GoldPrice&start_date={start.isoformat()}"
    try:
        payload = get_json(url, ttl=ttl, namespace="finmind", timeout=60, validate=_ok)
    except Exception:
        return []
    return daily_fix((payload or {}).get("data") or [])


def splice_start(lbma_last: date | None, today: date) -> date:
    """從哪天開始向 FinMind 要：LBMA 最後一天的隔天；LBMA 整條沒有就回推 400 天。"""
    return (lbma_last + timedelta(days=1)) if lbma_last else today - timedelta(days=400)
