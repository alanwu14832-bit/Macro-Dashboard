"""利率、殖利率曲線與信用。

比參考站多做的：完整 11 個期限的曲線快照與三個月前對照、長端拆解成
實質利率＋通膨補償（另列 10 年期減政策利率，但不把它當期限溢酬）、
曲線形態自動分類（牛陡／熊平…）、以及金融情勢的百分位定位。
"""
from __future__ import annotations

from ..data import Bundle
from ..sources import fomc_text
from ..series import Series

CURVE = [
    ("DGS1MO", "1M", 1 / 12), ("DGS3MO", "3M", 0.25), ("DGS6MO", "6M", 0.5),
    ("DGS1", "1Y", 1), ("DGS2", "2Y", 2), ("DGS3", "3Y", 3), ("DGS5", "5Y", 5),
    ("DGS7", "7Y", 7), ("DGS10", "10Y", 10), ("DGS20", "20Y", 20), ("DGS30", "30Y", 30),
]

# 公司債利差：聯準會自己的檔案，月資料（sources/credit.py 有為什麼不用 ICE 的說明）
CREDIT = [("GZ_SPREAD", "公司債利差"), ("EBP", "超額債券溢酬")]


def yield_curve(bundle: Bundle) -> dict:
    """目前曲線、一個月前、三個月前、一年前，以及各點變動。"""
    rows = []
    for series_id, name, tenor in CURVE:
        s = bundle[series_id]
        if not s:
            continue
        now = s.last
        # 交易日序列：用日曆回推再取當日或之前最近一筆
        month_ago = _lookback(s, 21)
        quarter_ago = _lookback(s, 63)
        year_ago = _lookback(s, 252)
        rows.append({
            "id": series_id, "name": name, "tenor": tenor, "value": now,
            "m1": month_ago, "m3": quarter_ago, "y1": year_ago,
            "chg_1m": (now - month_ago) if (now is not None and month_ago is not None) else None,
            "chg_3m": (now - quarter_ago) if (now is not None and quarter_ago is not None) else None,
            "chg_1y": (now - year_ago) if (now is not None and year_ago is not None) else None,
        })
    return {"rows": rows, "as_of": bundle["DGS10"].last_date}


def _lookback(s: Series, periods: int):
    return s.at(-1 - periods)


def curve_shape(bundle: Bundle) -> dict:
    """曲線形態分類：斜率的方向 × 水準的方向。"""
    two, ten, thirty = bundle["DGS2"], bundle["DGS10"], bundle["DGS30"]
    if not (two and ten):
        return {}

    slope = (ten.last or 0) - (two.last or 0)
    slope_3m_ago = ((_lookback(ten, 63) or 0) - (_lookback(two, 63) or 0))
    slope_change = slope - slope_3m_ago
    level_change = (ten.last or 0) - (_lookback(ten, 63) or 0)

    if slope_change > 0.10:
        steepness = "陡化"
    elif slope_change < -0.10:
        steepness = "平坦化"
    else:
        steepness = "形態大致不變"

    if level_change > 0.10:
        direction = "熊"
    elif level_change < -0.10:
        direction = "牛"
    else:
        direction = ""

    label = f"{direction}{steepness}" if direction and steepness != "形態大致不變" else steepness

    return {
        "slope_10_2": slope,
        "slope_10_3m": bundle["T10Y3M"].last,
        "slope_30_10": ((thirty.last or 0) - (ten.last or 0)) if thirty else None,
        "slope_change_3m": slope_change,
        "level_change_3m": level_change,
        "label": label,
        "inverted": slope < 0,
        "slope_series": bundle["T10Y2Y"],
        "slope_3m_series": bundle["T10Y3M"],
    }


def long_end_decomposition(bundle: Bundle) -> dict:
    """長端利率＝實質利率＋通膨補償。另外算出 10 年期減政策利率，只當曲線的描述用。"""
    ten = bundle["DGS10"]
    real10 = bundle["DFII10"]
    breakeven = bundle["T10YIE"]
    thirty = bundle["DGS30"]
    real30 = bundle["DFII30"]
    policy = bundle["DFEDTARU"]

    nominal = ten.last
    real = real10.last
    inflation_comp = breakeven.last

    # 10 年期殖利率減政策利率上緣。
    # 2026-10-10 以前這個數字叫「期限溢酬（近似）」，算法寫成「10 年實質利率減
    # （政策利率減通膨補償）」——化簡後就是名目殖利率減政策利率。它同時包含市場對
    # 未來短率的預期與期限溢酬，本站拆不開，所以不能叫期限溢酬，也不能拿它推論
    # 供給或財政壓力。真正的期限溢酬要靠模型（紐約聯準銀行的 ACM），本站沒有接。
    ten_minus_policy = None
    if nominal is not None and policy and policy.last is not None:
        ten_minus_policy = nominal - policy.last

    return {
        "nominal": nominal, "real": real, "inflation_comp": inflation_comp,
        "ten_minus_policy": ten_minus_policy,
        "nominal_30": thirty.last, "real_30": real30.last,
        "policy": policy.last if policy else None,
        "real_series": real10, "breakeven_series": breakeven,
        "nominal_series": ten,
        "chg_1m": (nominal - _lookback(ten, 21)) if (nominal is not None and _lookback(ten, 21) is not None) else None,
        "chg_3m": (nominal - _lookback(ten, 63)) if (nominal is not None and _lookback(ten, 63) is not None) else None,
        "real_chg_3m": (real - _lookback(real10, 63)) if (real is not None and _lookback(real10, 63) is not None) else None,
        "be_chg_3m": (inflation_comp - _lookback(breakeven, 63))
                     if (inflation_comp is not None and _lookback(breakeven, 63) is not None) else None,
    }


def credit(bundle: Bundle) -> dict:
    """公司債利差與它在十年裡的位置。月資料，「近幾個月」照日曆找，不往回數筆數。"""
    rows = []
    for series_id, name in CREDIT:
        s = bundle[series_id]
        if not s:
            continue

        def change(months: int, s=s):
            before = s.months_ago(months)
            return s.last - before if before is not None else None

        rows.append({
            "id": series_id, "name": name, "value": s.last,
            "chg_1m": change(1), "chg_3m": change(3),
            "pct10y": s.percentile_rank(10), "z10y": s.zscore(10),
            "series": s,
        })
    return {
        "rows": rows,
        "as_of": max((r["series"].last_date for r in rows), default=None),
        "spread_series": bundle["GZ_SPREAD"],
        "ebp_series": bundle["EBP"],
        "verdict": _credit_verdict(rows),
    }


def rank_word(rank: float) -> str:
    """百分位的說法。五段，全站的利率與利差都用這一套。"""
    return ("處在十年低檔" if rank < 20 else "偏低" if rank < 40
            else "在十年中位附近" if rank < 60 else "偏高" if rank < 80 else "處在十年高檔")


def _credit_verdict(rows: list[dict]) -> str:
    """兩個數字各講各的，不取平均：利差可以偏低、同時扣掉違約風險後的溢酬偏高。"""
    ranks = {r["id"]: r["pct10y"] for r in rows if r["pct10y"] is not None}
    if "GZ_SPREAD" not in ranks:
        return "資料不足"
    text = f'公司債利差{rank_word(ranks["GZ_SPREAD"])}（十年第 {ranks["GZ_SPREAD"]:.0f} 百分位）'
    if "EBP" in ranks:
        text += (f'；扣掉預期違約之後的超額溢酬{rank_word(ranks["EBP"])}'
                 f'（第 {ranks["EBP"]:.0f} 百分位）')
    return text


def financial_conditions(bundle: Bundle) -> dict:
    nfci = bundle["NFCI"]
    anfci = bundle["ANFCI"]
    stlfsi = bundle["STLFSI4"]
    return {
        "nfci": nfci.last, "anfci": anfci.last, "stlfsi": stlfsi.last,
        "nfci_pct": nfci.percentile_rank(10),
        "nfci_series": nfci,
        "verdict": ("金融情勢偏寬鬆" if nfci.last is not None and nfci.last < 0
                    else "金融情勢偏緊" if nfci.last is not None else "資料不足"),
    }


def policy_stance(bundle: Bundle) -> dict:
    """政策利率相對通膨的實質水準，以及市場定價的方向。"""
    policy = bundle["DFEDTARU"]
    core_pce = bundle["PCEPILFE"].yoy()
    two = bundle["DGS2"]

    real_policy = None
    if policy and policy.last is not None and core_pce and core_pce.last is not None:
        real_policy = policy.last - core_pce.last

    # 2 年期低於政策利率＝市場定價未來降息；高於＝定價升息
    market_gap = None
    if two and two.last is not None and policy and policy.last is not None:
        market_gap = two.last - policy.last

    return {
        "policy": policy.last if policy else None,
        "policy_lower": bundle["DFEDTARL"].last,
        # FRED 還沒補上時由 FOMC 聲明校正（macro/fomc.py reconcile_policy），頁面要講明
        "policy_source": (policy.meta or {}).get("patched_from") if policy else None,
        "effective": bundle["DFF"].last,
        "sofr": bundle["SOFR"].last,
        "real_policy": real_policy,
        "market_gap": market_gap,
        "market_implies": ("市場定價未來一至二年降息" if market_gap is not None and market_gap < -0.15
                           else "市場定價未來一至二年升息" if market_gap is not None and market_gap > 0.15
                           else "市場定價政策大致不動"),
        "policy_series": policy,
        "two_series": two,
        "balance_sheet": bundle["WALCL"].last,
        "balance_sheet_series": bundle["WALCL"],
        "balance_chg_1y": bundle["WALCL"].change_over(52) if bundle["WALCL"] else None,
        "rrp": bundle["RRPONTSYD"].last,
        "tga": bundle["WTREGEN"].last,
    }


def health_checks(bundle: Bundle, shape: dict, decomp: dict,
                  credit_data: dict, fci: dict, stance: dict) -> list[dict]:
    checks = []

    def add(name, state, reading, note=""):
        checks.append({"name": name, "state": state, "reading": reading, "note": note})

    if shape.get("slope_10_2") is not None:
        slope = shape["slope_10_2"]
        state = "alert" if slope < 0 else "watch" if slope < 0.3 else "normal"
        add("10年減2年利差", state, f"{slope:+.2f}%",
            "曲線倒掛" if slope < 0 else "曲線正斜率")

    if shape.get("slope_10_3m") is not None:
        slope = shape["slope_10_3m"]
        state = "alert" if slope < 0 else "watch" if slope < 0.5 else "normal"
        add("10年減3個月利差", state, f"{slope:+.2f}%",
            "最可靠的衰退領先指標之一" if slope < 0 else "未發出衰退訊號")

    if decomp.get("real") is not None:
        real = decomp["real"]
        state = "alert" if real > 2.5 else "watch" if real > 1.8 else "normal"
        add("10年實質利率", state, f"{real:.2f}%",
            "實質利率偏高，對估值構成壓力" if real > 1.8 else "實質利率溫和")

    if decomp.get("ten_minus_policy") is not None:
        # 只列出來，不判定：這個差距分不出是市場預期短率走高，還是期限溢酬
        add("10 年期減政策利率", "normal", f'{decomp["ten_minus_policy"]:+.2f} pp',
            "含未來短率預期與期限溢酬，本站拆不開")

    spread = next((r for r in credit_data["rows"] if r["id"] == "GZ_SPREAD"), None)
    if spread and spread["pct10y"] is not None:
        rank = spread["pct10y"]
        state = "alert" if rank >= 90 else "watch" if rank >= 75 else "normal"
        add("公司債利差", state, f"{spread['value']:.2f}%",
            f"十年第 {rank:.0f} 百分位（{credit_data['as_of'].month} 月，聯準會月資料）")

    if fci.get("nfci") is not None:
        state = "alert" if fci["nfci"] > 0.5 else "watch" if fci["nfci"] > 0 else "normal"
        add("金融情勢指數", state, f"{fci['nfci']:+.2f}", fci["verdict"])

    if stance.get("real_policy") is not None:
        real = stance["real_policy"]
        state = "watch" if real < 0.5 else "normal" if real < 2.5 else "alert"
        # 離 1% 的分類門檻不到 0.1 就不判定——那個差距在資料誤差裡
        add("實質政策利率", state, f"{real:+.2f}%",
            "貼著本站 1% 的分類門檻，不判定" if abs(real - 1.0) < 0.10
            else "高於本站 1% 的分類門檻" if real > 1.0 else "低於本站 1% 的分類門檻")

    if stance.get("market_gap") is not None:
        add("2年期 vs 政策利率", "normal", f"{stance['market_gap']:+.2f}%",
            stance["market_implies"])

    return checks


def compute(bundle: Bundle) -> dict:
    curve = yield_curve(bundle)
    shape = curve_shape(bundle)
    decomp = long_end_decomposition(bundle)
    credit_data = credit(bundle)
    fci = financial_conditions(bundle)
    stance = policy_stance(bundle)
    return {
        "as_of": bundle["DGS10"].last_date,
        "curve": curve,
        "shape": shape,
        "decomposition": decomp,
        "credit": credit_data,
        "conditions": fci,
        "stance": stance,
        "statement": fomc_text.compare(),
        "mortgage": bundle["MORTGAGE30US"].last,
        "mortgage_series": bundle["MORTGAGE30US"],
        "checks": health_checks(bundle, shape, decomp, credit_data, fci, stance),
    }
