"""期貨隱含的升降息機率——CME FedWatch 的同一套算法，自己算。

原理只有一條：30 天聯邦基金期貨的價格 = 100 − 該合約月的平均 EFFR。
會議落在月中時，當月平均是「會前利率 × 會前天數 + 會後利率 × 會後天數」
的加權；會前利率已知（今天的 EFFR，或上一場會議反推出的會後利率），
反解就得到市場對會後利率的預期。會後減會前，除以 25 bp，就是「動一碼」
的機率——FedWatch 同樣假設每次會議只在相鄰兩個 25 bp 檔位之間分配機率。

會議落在月底（10/28、1/27 這種）時，當月合約幾乎全是會前天數，反解會把
雜訊放大幾十倍；FedWatch 的做法是改用下個月（沒有會議）的合約，它的
月平均就是會後利率本身。這裡照做。

報價要夠新才算（2026-12-23）。公開行情源對成交清淡的月份常常只給得出幾週前的最後
一筆，而且請求是成功的、不會標成存檔。1/27 那場會議因此用 10/23 的報價算出「84% 不動」，
那是 12/9 升息以前的價格，方向跟市場相反。現在每一個用到的合約都要過 `quote_problem()`：
早於最近一次決議、或超過 MAX_QUOTE_DAYS 天的不用，頁面寫缺、講明停在哪一天。

聲明的公布時間一到就改算下一場會。以前等美東換日才換，台北凌晨三點到下午一點還在算
剛開完的那一場：2026-12-10 早上頭條是「聯準會升息 1 碼」，市場欄寫「12/9 降息機率 82%」。
剛開完的決議本站還沒讀到時，不知道從哪個利率算起，寫缺（`unread_decision()`）。
"""
from __future__ import annotations

import calendar
from datetime import date, datetime, time, timedelta

from .. import clock, fomc
from ..data import Bundle
from ..sources import fedfunds as source

STEP_BP = 25
MIN_POST_DAYS = 10       # 會後天數少於這個，就改用下月合約
HORIZON_MONTHS = 12
MAX_QUOTE_DAYS = 5       # 日曆天：週五的報價過完連假到下週三還算新


def last_decision(bundle: Bundle, now: datetime) -> datetime | None:
    """最近一次政策利率可能改變的時刻（美東）。

    行事曆上已經開完的會議；臨時會議不在行事曆上，用目標區間最後一次變動的生效日補。
    例會的生效日是隔天，那一種照舊算會議當天。
    """
    moments = [datetime.combine(m, fomc.ANNOUNCE_AT, tzinfo=clock.NEW_YORK) for m in fomc.MEETINGS]
    target = bundle["DFEDTARU"]
    for i in range(len(target) - 1, 0, -1):
        if abs(target.values[i] - target.values[i - 1]) > 1e-9:
            effective = target.dates[i]
            if not any(0 <= (effective - m).days <= 3 for m in fomc.MEETINGS):
                moments.append(datetime.combine(effective, time(0, 0), tzinfo=clock.NEW_YORK))
            break
    return max((m for m in moments if m <= now), default=None)


def unread_decision(bundle: Bundle, now: datetime) -> date | None:
    """已經到了公布時間、起點卻還沒反映決議的那一場例會；沒有就回 None。

    決議隔天生效。EFFR 有生效日之後的值，或目標區間已經補到生效日（依聲明或 FRED），
    才知道會後從哪個利率算起。不知道還硬算，剛宣布的那一碼會掛到下一場會頭上。
    """
    held = next((m for m in reversed(fomc.MEETINGS) if fomc.announcement(m) <= now), None)
    if held is None:
        return None
    effective = held + timedelta(days=1)
    known = any(series.last_date and series.last_date >= effective
                for series in (bundle["DFF"], bundle["DFEDTARL"]))
    return None if known else held


def quote_problem(quoted_at: str | None, now: datetime, decided: datetime | None) -> str | None:
    """這一筆報價為什麼不能用；能用就回 None。報價日寫台北日期，跟頁面上的報價時間一致。"""
    try:
        quoted = datetime.fromisoformat(quoted_at or "")
    except ValueError:
        return "沒有附報價時間"
    if quoted.tzinfo is None:
        quoted = quoted.replace(tzinfo=clock.TAIPEI)
    local = quoted.astimezone(clock.TAIPEI)
    if decided is not None and quoted < decided:
        if local.date() > decided.date():
            # 決議在台北是隔天凌晨。同一晚的報價只寫日期，會變成「停在 12/10，早於 12/9 的決議」
            return (f"報價停在 {local.month}/{local.day} {local:%H:%M}，"
                    f"早於 {decided.astimezone(clock.TAIPEI):%H:%M} 公布的決議")
        return (f"報價停在 {local.month}/{local.day}，"
                f"早於 {decided.month}/{decided.day} 的決議")
    if (now - quoted).days > MAX_QUOTE_DAYS:
        return f"報價停在 {local.month}/{local.day}，已經 {(now - quoted).days} 天沒有更新"
    return None


def contract_for(meeting: date) -> str:
    """這場會議要看哪個月的合約：月中看當月，月底看下個月。"""
    ym = f"{meeting.year}-{meeting.month:02d}"
    days = calendar.monthrange(meeting.year, meeting.month)[1]
    return ym if days - meeting.day >= MIN_POST_DAYS else _next_month(ym)


def implied_rates(prices: dict[str, float]) -> dict[str, float]:
    return {ym: round(100.0 - p, 4) for ym, p in prices.items() if p is not None}


def _next_month(ym: str) -> str:
    year, month = int(ym[:4]), int(ym[5:7])
    month += 1
    if month > 12:
        month, year = 1, year + 1
    return f"{year}-{month:02d}"


def split_probability(change_bp: float) -> dict[str, float]:
    """把預期變動拆成相鄰兩個檔位的機率。

    +15 bp → 一碼 60%、不變 40%；−37.5 bp → 一碼 50%、兩碼 50%。
    超過兩碼的都歸入 50 那格——遠月合約本來就只能當方向看。
    """
    probs = {"hike50": 0.0, "hike25": 0.0, "hold": 0.0, "cut25": 0.0, "cut50": 0.0}
    side = "hike" if change_bp > 0 else "cut"
    steps = abs(change_bp) / STEP_BP
    whole = int(steps)
    frac = steps - whole

    def put(n: int, p: float) -> None:
        if p <= 0:
            return
        key = "hold" if n == 0 else f"{side}25" if n == 1 else f"{side}50"
        probs[key] += p

    put(whole, 1 - frac)
    put(whole + 1, frac)
    return {k: round(v, 4) for k, v in probs.items()}


def implied_path(prices: dict[str, float], effr: float,
                 meetings: list[date], today: date) -> list[dict]:
    """逐場會議反推會後利率與機率。合約不夠就停在那裡，不外插。"""
    implied = implied_rates(prices)
    r_before = effr
    rows = []
    for when in meetings:
        if when < today:
            continue
        ym = f"{when.year}-{when.month:02d}"
        days_in_month = calendar.monthrange(when.year, when.month)[1]
        # 決策日當天仍是舊利率，新利率隔天生效
        post_days = days_in_month - when.day
        basis = contract_for(when)
        if basis not in implied:
            break
        r_after = ((implied[ym] * days_in_month - r_before * when.day) / post_days
                   if basis == ym else implied[basis])
        change_bp = (r_after - r_before) * 100
        probs = split_probability(change_bp)
        p_hike = probs["hike25"] + probs["hike50"]
        p_cut = probs["cut25"] + probs["cut50"]
        rows.append({
            "date": when, "label": f"{when.month}/{when.day}",
            "before": round(r_before, 4), "after": round(r_after, 4),
            "change_bp": round(change_bp, 1),
            "cumulative_bp": round((r_after - effr) * 100, 1),
            "probs": probs,
            "p_hike": round(p_hike, 4), "p_hold": probs["hold"], "p_cut": round(p_cut, 4),
            "headline": (f"升息機率 {p_hike:.0%}" if p_hike >= p_cut
                         else f"降息機率 {p_cut:.0%}"),
            "basis": basis,
        })
        r_before = r_after
    return rows


def summarise(rows: list[dict]) -> str:
    if not rows:
        return ""
    last = rows[-1]
    cum = last["cumulative_bp"]
    label = f"{last['date'].year}/{last['date'].month}"
    if abs(cum) < STEP_BP / 2:
        return f"期貨定價到 {label} 政策利率大致不動（累計 {cum:+.0f} bp）"
    word = "升息" if cum > 0 else "降息"
    return f"期貨定價到 {label} 累計{word} {abs(cum):.0f} bp（約 {abs(cum) / STEP_BP:.1f} 碼）"


def start_rate(bundle: Bundle) -> tuple[float | None, str | None]:
    """期貨路徑的起點。

    決議剛公布時 DFEDTARL 已依聲明校正，DFF（EFFR）要再晚兩天才有決議後的值。
    用舊 EFFR 當起點，會把剛宣布的那一碼重複算成「市場定價下次升息」。
    所以起點依目標區間平移：EFFR − 當時的下緣 + 最新的下緣。
    """
    dff, lower = bundle["DFF"], bundle["DFEDTARL"]
    effr = dff.last
    if (effr is None or not dff.last_date or not lower.last_date
            or lower.last_date <= dff.last_date):
        return effr, None
    before = lower.value_on(dff.last_date)
    if before is None or abs(lower.last - before) < 1e-9:
        return effr, None
    shifted = effr - before + lower.last
    return shifted, (f"EFFR（{dff.last_date.isoformat()}）尚未反映最新決議，"
                     f"起點依目標區間平移為 {shifted:.2f}%")


def compute(bundle: Bundle) -> dict:
    effr, effr_note = start_rate(bundle)
    today = clock.us_today()
    if effr is None:
        return {"available": False, "reason": "沒有有效聯邦資金利率（DFF）可當起點",
                "rows": [], "monthly": []}

    now = clock.us_now()
    decided = last_decision(bundle, now)
    months = source.contract_months(today, HORIZON_MONTHS)
    found = source.fetch([symbol for _, symbol in months])
    monthly = []
    for ym, symbol in months:
        row = found.get(symbol)
        if not row:
            continue
        monthly.append({"ym": ym, "symbol": symbol, "price": row["price"],
                        "implied": round(100.0 - row["price"], 3),
                        "stale": row["stale"], "quoted_at": row.get("quoted_at"),
                        "source": row.get("source"),
                        "problem": quote_problem(row.get("quoted_at"), now, decided)})
    prices = {m["ym"]: m["price"] for m in monthly if not m["problem"]}
    coming = fomc.upcoming(now)
    unread = unread_decision(bundle, now)
    rows = [] if unread else implied_path(prices, effr, coming, today)
    if not rows:
        meeting = coming[0] if coming else None
        needed = next((m for m in monthly if meeting and m["ym"] == contract_for(meeting)), None)
        if unread:
            gap = f"{unread.month}/{unread.day} 的決議本站還沒取得"
        else:
            gap = ((needed["problem"] if needed else "沒有拿到對應的合約") if monthly
                   else "這一輪拿不到聯邦基金期貨報價")
        return {"available": False,
                "meeting": f"{meeting.month}/{meeting.day}" if meeting else None,
                "gap": gap,
                "reason": (f"{meeting.month}/{meeting.day} 會議的機率這一輪不算：{gap}"
                           if meeting else "行事曆上沒有下一次會議"),
                "rows": [], "monthly": monthly, "effr": effr}

    return {
        "available": True,
        "effr": effr,
        "effr_date": bundle["DFF"].last_date,
        "effr_note": effr_note,
        "rows": rows,
        "monthly": monthly,
        "stale": all(m["stale"] for m in monthly),
        "quoted_at": max((m["quoted_at"] for m in monthly if not m["problem"]), default=None),
        "summary": summarise(rows),
        "next": rows[0],
    }
