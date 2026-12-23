"""訊號規則引擎。

每條規則是一個純函式：吃各模組的計算結果，回傳 None 或一個訊號 dict。
門檻全部寫死在規則裡，不隨資料自適應 — 同一份資料每次執行結果一致，
也才能拿去跟上期比對。

訊號欄位：
  key        穩定識別碼，用於與上期做 diff
  headline   一句話結論
  why        為什麼這件事重要
  evidence   支撐的數字
  direction  hawkish（利升息）/ dovish（利降息）/ neutral
  severity   high / medium / low
  module     來源模組
"""
from __future__ import annotations

from typing import Callable

from . import taiwan as taiwan_mod

RULES: list[Callable] = []


def rule(fn):
    RULES.append(fn)
    return fn


def _signal(key, headline, why, evidence, direction, severity, module):
    return {"key": key, "headline": headline, "why": why, "evidence": evidence,
            "direction": direction, "severity": severity, "module": module}


# ============================================================ 就業規則 =======

@rule
def payrolls_below_breakeven(ctx):
    labor = ctx["labor"]
    avg3 = labor["payrolls"]["avg3"]
    breakeven = labor["breakeven"].get("value")
    if avg3 is None or breakeven is None or avg3 >= breakeven:
        return None
    severity = "high" if avg3 < breakeven * 0.5 else "medium"
    return _signal(
        "payrolls_below_breakeven",
        "三月均非農低於損益兩平，撐不住現有失業率",
        "就業增速低於勞動力成長時，失業率會自己往上飄，不需要裁員潮",
        f"三月均 {avg3 / 10:+.1f} 萬人，損益兩平約 {breakeven / 10:.1f} 萬人",
        "dovish", severity, "就業")


@rule
def systematic_downward_revisions(ctx):
    revisions = ctx["labor"]["revisions"]
    share = revisions.get("negative_share")
    avg = revisions.get("avg")
    if share is None or avg is None or share < 0.6 or avg >= 0:
        return None
    severity = "high" if share >= 0.75 and avg < -20 else "medium"
    return _signal(
        "systematic_downward_revisions",
        "初值近一年呈系統性下修，實質動能弱於初值",
        "初值持續高估時，當月公布的數字應該打折看待",
        f"近 {revisions['n']} 個月有 {share * 100:.0f}% 遭下修，平均修正 {avg / 10:+.1f} 萬人",
        "dovish", severity, "就業")


@rule
def unemployment_off_lows(ctx):
    gap = ctx["labor"]["unemployment"].get("gap_from_low")
    if gap is None or gap < 0.3:
        return None
    severity = "high" if gap >= 0.5 else "medium"
    return _signal(
        "unemployment_off_lows",
        "失業率明顯離開一年低點",
        "Sahm 法則以三月均失業率高出一年低點 0.5 個百分點為衰退訊號",
        f"距一年低點 +{gap:.1f} 個百分點",
        "dovish", severity, "就業")


@rule
def narrow_job_growth(ctx):
    sectors = ctx["labor"]["sectors"]
    diffusion = sectors.get("diffusion")
    if diffusion is None or diffusion > 45:
        return None
    return _signal(
        "narrow_job_growth",
        "就業成長集中在少數行業，擴散度偏低",
        "擴散度低代表成長不是全面性的，一旦領頭行業轉弱就沒有替補",
        f"{sectors['n']} 個行業中僅 {diffusion:.0f}% 增加就業",
        "dovish", "medium", "就業")


@rule
def unemployment_falling_for_wrong_reason(ctx):
    """失業率下降，但同一段期間就業人口比與勞參率也在下降。

    三個條件看的是同一個 12 個月，而且全部用「率」：失業率下降、勞參率下降、
    就業人口比沒有上升。用率不用人數，是因為家庭調查每年 1 月換人口基準，
    跨 1 月的人數水準不能直接相減。

    2026-10-10 以前這條規則的標題是「失業率下降來自勞動力萎縮，不是就業改善」、
    嚴重度是嚴重，條件卻是「近 12 個月平均每月勞動力減少」加上「一年失業率變動
    不超過 +0.1」——失業率上升 0.1 也會觸發，而且標題下的是因果。總量資料看不出
    是誰離開了勞動力，所以現在只陳述三個率同時發生的事，不說原因。
    """
    labor = ctx["labor"]
    participation = labor["participation"]
    rows = (labor.get("decomposition") or {}).get("rows") or []
    year = next((r for r in rows if r["window"] == "一年"), None)
    rate_change = participation.get("rate_change")           # 勞參率 12 個月
    epop_change = participation.get("emratio_change")        # 就業人口比 12 個月
    if year is None or rate_change is None or epop_change is None:
        return None
    if not (year["total"] < 0 and rate_change < 0 and epop_change <= 0):
        return None

    evidence = (f"近 12 個月失業率 {year['total']:+.1f}、勞參率 {rate_change:+.1f}、"
                f"就業人口比 {epop_change:+.1f} 個百分點")
    recent_rate = participation.get("rate_change_3m")
    recent_epop = participation.get("emratio_change_3m")
    if recent_rate is not None and recent_epop is not None:
        evidence += f"；近 3 個月勞參率 {recent_rate:+.1f}、就業人口比 {recent_epop:+.1f}"

    return _signal(
        "unemployment_falling_for_wrong_reason",
        "失業率下降，但就業人口比與勞參率也在下降",
        "失業率下降的同時有工作的人口比例沒有增加，這種下降不能直接讀成勞動市場轉強。"
        "總量資料看不出是誰離開了勞動力，所以這裡只陳述現象，不說原因",
        evidence,
        "dovish", "medium", "就業")


@rule
def labor_market_tight(ctx):
    jolts = ctx["labor"]["jolts"]
    ratio = jolts.get("vu_ratio")
    wages = ctx["labor"]["wages"].get("yoy")
    if ratio is None or ratio < 1.2 or wages is None or wages < 4.0:
        return None
    return _signal(
        "labor_market_tight",
        "職缺仍遠多於求職者，且薪資增速偏高",
        "勞動市場過緊會透過服務業成本持續推升通膨",
        f"職缺對失業比 {ratio:.2f}，時薪年增 {wages:.1f}%",
        "hawkish", "medium", "就業")


@rule
def claims_rising(ctx):
    claims = ctx["labor"]["claims"]
    series = claims.get("ma_series")
    if not series or len(series) < 60:
        return None
    low = min(series.last_years(1).values)
    if not low or series.last is None:
        return None
    ratio = series.last / low
    if ratio < 1.15:
        return None
    severity = "high" if ratio > 1.25 else "medium"
    return _signal(
        "claims_rising",
        "初領失業金四週均明顯高於一年低點",
        "初領件數是最即時的裁員訊號，領先失業率數月",
        f"{series.last / 10000:.1f} 萬人，較一年低點高 {(ratio - 1) * 100:.0f}%",
        "dovish", severity, "就業")


@rule
def quits_collapsed(ctx):
    quits = ctx["labor"]["jolts"].get("quits")
    if quits is None or quits > 2.0:
        return None
    return _signal(
        "quits_collapsed",
        "主動離職率降到低檔，勞工議價力下降",
        "離職率是薪資增速的領先指標，走低意味未來薪資壓力降溫",
        f"主動離職率 {quits:.1f}%",
        "dovish", "medium", "就業")


# ============================================================ 物價規則 =======

@rule
def core_pce_above_target(ctx):
    core_pce = ctx["inflation"]["headline"].get("core_pce")
    target = ctx["inflation"]["target"]
    if core_pce is None or core_pce <= target + 0.3:
        return None
    gap = core_pce - target
    severity = "high" if gap > 1.0 else "medium"
    return _signal(
        "core_pce_above_target",
        "核心 PCE 顯著高於目標",
        "聯準會的 2% 目標指整體 PCE，核心 PCE 是它判讀趨勢最常引用的指標；"
        "離目標越遠，維持利率的理由越多",
        f"核心 PCE {core_pce:.1f}%，距 2% 目標 {gap:+.1f} 個百分點",
        "hawkish", severity, "物價")


@rule
def momentum_cooling(ctx):
    momentum = ctx["inflation"]["momentum"]
    headline = ctx["inflation"]["headline"]
    ann3 = momentum.get("core_cpi_3m")
    yoy = headline.get("core_cpi")
    if ann3 is None or yoy is None:
        return None
    diff = ann3 - yoy
    if diff > -0.4:
        return None
    severity = "medium" if diff > -0.8 else "high"
    return _signal(
        "momentum_cooling",
        "核心 CPI 近三月年化明顯低於年增率",
        "近月動能領先年增率，是通膨降溫最早的證據",
        f"近三月年化 {ann3:.1f}%，年增 {yoy:.1f}%，低 {abs(diff):.1f} 個百分點",
        "dovish", severity, "物價")


@rule
def momentum_reaccelerating(ctx):
    momentum = ctx["inflation"]["momentum"]
    headline = ctx["inflation"]["headline"]
    ann3 = momentum.get("core_cpi_3m")
    yoy = headline.get("core_cpi")
    if ann3 is None or yoy is None or ann3 - yoy < 0.4:
        return None
    return _signal(
        "momentum_reaccelerating",
        "核心 CPI 近三月年化高於年增率，通膨在再加速",
        "近月動能轉強會先於年增率反彈出現",
        f"近三月年化 {ann3:.1f}%，年增 {yoy:.1f}%",
        "hawkish", "high", "物價")


@rule
def supercore_sticky(ctx):
    supercore = ctx["inflation"]["supercore"]
    yoy = supercore.get("yoy")
    months = supercore.get("months_above", 0)
    if yoy is None or yoy < 2.5 or months < 6:
        return None
    severity = "high" if yoy > 3.5 else "medium"
    return _signal(
        "supercore_sticky",
        "核心服務除住房卡在目標之上",
        "這一段最貼近薪資，也是聯準會最在意的黏性來源",
        f"年增 {yoy:.1f}%，已連 {months} 個月高於 2.5%",
        "hawkish", severity, "物價")


@rule
def shelter_still_dragging(ctx):
    shelter = ctx["inflation"]["shelter"]
    drag = shelter.get("drag")
    if drag is None or drag >= -0.15:
        return None
    return _signal(
        "shelter_still_dragging",
        "住房落後項仍在推升表面讀數，實際通膨比表面低",
        "住房項落後市場租金約 9 至 12 個月，收斂後會自動壓低整體讀數",
        f"住房年增 {shelter['yoy']:.1f}%、近三月年化 {shelter['ann3']:.1f}%，"
        f"收斂後對整體 CPI 約 {drag:+.2f} 個百分點",
        "dovish", "medium", "物價")


@rule
def inflation_narrow(ctx):
    breadth = ctx["inflation"]["breadth"]
    spread = breadth.get("spread")
    if spread is None or spread < 0.3:
        return None
    return _signal(
        "inflation_narrow",
        "剔除極端值後通膨明顯較低，漲勢集中",
        "集中式的漲價比全面性漲價更容易自行消退",
        f"核心 {breadth['core']:.1f}%，剔除極端值均值 {breadth['average']:.1f}%",
        "dovish", "low", "物價")


@rule
def inflation_broad(ctx):
    breadth = ctx["inflation"]["breadth"]
    spread = breadth.get("spread")
    if spread is None or spread > -0.3:
        return None
    return _signal(
        "inflation_broad",
        "剔除極端值後通膨不比核心低，漲勢是全面性的",
        "全面性的漲價需要更緊的政策才壓得下來",
        f"核心 {breadth['core']:.1f}%，剔除極端值均值 {breadth['average']:.1f}%",
        "hawkish", "medium", "物價")


@rule
def energy_upside(ctx):
    energy = ctx["inflation"]["energy"]
    wti_1m = energy.get("wti_1m")
    if wti_1m is None or wti_1m < 8:
        return None
    severity = "medium" if wti_1m < 18 else "high"
    return _signal(
        "energy_upside",
        "油價上行，未來一至兩月推升總體 CPI",
        "油價傳導到汽油約二至四週，再傳到 CPI 能源項",
        f"WTI 近一月 {wti_1m:+.1f}%，能源佔 CPI 約 {energy['weight']:.1f}%",
        "hawkish", severity, "物價")


@rule
def energy_downside(ctx):
    energy = ctx["inflation"]["energy"]
    wti_1m = energy.get("wti_1m")
    if wti_1m is None or wti_1m > -8:
        return None
    return _signal(
        "energy_downside",
        "油價下行，未來一至兩月壓低總體 CPI",
        "能源是總體與核心背離的主因，方向會先反映在總體讀數",
        f"WTI 近一月 {wti_1m:+.1f}%",
        "dovish", "medium", "物價")


@rule
def expectations_unanchored(ctx):
    expectations = ctx["inflation"]["expectations"]
    t5y5y = expectations.get("t5y5y")
    if t5y5y is None or t5y5y < 2.55:
        return None
    return _signal(
        "expectations_unanchored",
        "長期通膨預期開始鬆動",
        "預期一旦脫錨，壓通膨的成本會大幅上升，聯準會會優先處理",
        f"5年後5年期通膨預期 {t5y5y:.2f}%",
        "hawkish", "high", "物價")


@rule
def wages_above_compatible(ctx):
    wages = ctx["inflation"]["wages"]
    gap = wages.get("gap")
    if gap is None or gap < 0.5:
        return None
    return _signal(
        "wages_above_compatible",
        "薪資增速高於生產力所能吸收的水準",
        "薪資減生產力就是單位勞動成本，那是服務業通膨的底線",
        f"時薪年增 {wages['wages']:.1f}%，與 2% 相容水準約 {wages['compatible']:.1f}%",
        "hawkish", "medium", "物價")


# ========================================================== 利率與債務 ======

@rule
def curve_inverted(ctx):
    slope = ctx["rates"]["shape"].get("slope_10_3m")
    if slope is None or slope >= 0:
        return None
    return _signal(
        "curve_inverted",
        "殖利率曲線 10年減3個月倒掛",
        "這條利差是歷史上最可靠的衰退領先指標之一，領先期約 6 至 18 個月",
        f"10年減3個月 {slope:+.2f} 個百分點",
        "dovish", "high", "利率")


@rule
def real_rate_restrictive(ctx):
    real = ctx["rates"]["decomposition"].get("real")
    if real is None or real < 2.0:
        return None
    return _signal(
        "real_rate_restrictive",
        "10年實質利率處於限制性水準",
        "實質利率才是真正的緊縮程度，也是股債估值的分母",
        f"10年實質利率 {real:.2f}%",
        "dovish", "medium", "利率")


# 2026-10-10 拿掉 term_premium_elevated（「期限溢酬偏高，來自供給與財政疑慮」）。
# 它用的數字其實是 10 年期殖利率減政策利率，分不出短率預期與期限溢酬，
# 撐不起「供給與財政」這個原因。沒有可靠的期限溢酬估計之前，不重新加回來。


@rule
def credit_complacent(ctx):
    rows = ctx["rates"]["credit"]["rows"]
    spread = next((r for r in rows if r["id"] == "GZ_SPREAD"), None)
    if not spread or spread.get("pct10y") is None or spread["pct10y"] > 20:
        return None
    return _signal(
        "credit_complacent",
        "公司債利差處在十年低檔",
        "利差低檔時，任何壞消息的重定價空間都特別大",
        f"公司債利差 {spread['value']:.2f}%，十年百分位 {spread['pct10y']:.0f}%",
        "neutral", "low", "利率")


@rule
def debt_dynamics_adverse(ctx):
    dynamics = ctx["debt"]["dynamics"]
    r_minus_g = dynamics.get("r_minus_g")
    if r_minus_g is None or r_minus_g <= 0.5:
        return None
    return _signal(
        "debt_dynamics_adverse",
        "實質利率高於實質成長，債務比會自動累積",
        "r 大於 g 時就算基本收支平衡，債務佔 GDP 仍會上升，長端供給只增不減",
        f"r−g 為 {r_minus_g:+.1f} 個百分點，債務佔 GDP {dynamics['debt_gdp']:.0f}%",
        "hawkish", "medium", "債務")


@rule
def interest_burden_rising(ctx):
    fiscal = ctx["debt"]["fiscal"]
    yoy = fiscal.get("interest_yoy")
    if yoy is None or yoy < 10:
        return None
    return _signal(
        "interest_burden_rising",
        "利息支出快速上升，排擠其他財政空間",
        "舊債以更高利率換新債，利息會在高利率環境下持續累積",
        f"聯邦利息支出年增 {yoy:+.0f}%，佔 GDP {fiscal['interest_gdp']:.1f}%"
        if fiscal.get("interest_gdp") is not None else f"聯邦利息支出年增 {yoy:+.0f}%",
        "hawkish", "medium", "債務")


# ============================================================ 成長信用 ======

@rule
def credit_standards_tightening(ctx):
    standards = ctx["growth"]["credit"].get("standards")
    if standards is None or standards < 15:
        return None
    return _signal(
        "credit_standards_tightening",
        "銀行明顯收緊放款標準",
        "信用供給收縮領先就業惡化約二至四個季度",
        f"淨收緊比例 {standards:+.0f}%",
        "dovish", "medium", "成長")


@rule
def consumption_contracting(ctx):
    retail = ctx["growth"]["activity"].get("retail_yoy")
    if retail is None or retail > -0.5:
        return None
    return _signal(
        "consumption_contracting",
        "實質零售銷售年增轉負",
        "消費佔美國 GDP 近七成，實質消費萎縮通常先於衰退",
        f"實質零售銷售年增 {retail:+.1f}%",
        "dovish", "high", "成長")


@rule
def recession_gauge_elevated(ctx):
    gauge = ctx["growth"]["gauge"]
    value = gauge.get("value")
    if value is None or value < 60:
        return None
    severity = "high" if value > 75 else "medium"
    return _signal(
        "recession_gauge_elevated",
        "衰退風險刻度高於常態",
        "多個領先指標同時偏向風險端時，單一指標的雜訊被抵消",
        f"風險刻度 {value:.0f}/100（相對十年常態為「{gauge['level']}」）",
        "dovish", severity, "成長")


# ============================================================== 市場 ========

@rule
def stock_bond_correlation_positive(ctx):
    sb = ctx["market"].get("stock_bond") or {}
    latest = sb.get("latest")
    if latest is None or latest >= -0.15:
        return None
    return _signal(
        "stock_bond_correlation_positive",
        "股債同向，債券對股票的對沖效果變差",
        "近一年殖利率上升的日子股票多半下跌。常見的解釋是通膨或利率預期在主導行情，"
        "但相關係數分不出原因；它只說明這段期間債券沒有發揮對沖",
        f"標普報酬與10年殖利率變動相關 {latest:+.2f}（近一年）",
        "neutral", "medium", "市場")


@rule
def volatility_complacent(ctx):
    vol = ctx["market"]["volatility"]
    vix = vol.get("vix")
    # 連續五個交易日在門檻同一側才換邊（market.persistent_side）；只看最新一天會天天翻面
    if vix is None or not vol.get("vix_low"):
        return None
    return _signal(
        "volatility_complacent",
        "VIX 連續一週在 15 以下，隱含波動處於低檔",
        "這只說明選擇權隱含的波動低；它便不便宜要跟實際波動比，本站沒有這項比較。"
        "低波動時期遇到意外，重新定價的幅度通常比較大",
        f"VIX {vix:.1f}（連續 5 個交易日在 15 以下才成立，連續 5 日回到 15 以上才解除）",
        "neutral", "low", "市場")


# ============================================================ 台灣規則 =======
# 方向一律 neutral。鷹派／鴿派在這個站上專指「聯準會的政策方向」，台灣的
# 景氣循環不構成聯準會的理由，讓它去加減 tilt 會讓總覽的判斷被無關的
# 資訊推動。台灣的訊號要能出現在「今天變了什麼」，但不能改寫美國的判斷。

@rule
def tw_signal_light_extreme(ctx):
    cycle = (ctx.get("taiwan") or {}).get("cycle") or {}
    light, score = cycle.get("light"), cycle.get("score")
    if light not in ("紅", "藍") or score is None:
        return None
    streak = cycle.get("light_streak") or 0
    hot = light == "紅"
    return _signal(
        "tw_signal_light_extreme",
        f"台灣景氣對策信號亮{light}燈，{'熱絡' if hot else '低迷'}區間已 {streak} 個月",
        "紅燈與藍燈是國發會定義的兩個極端區間，歷史上停留越久，往中間"
        "回歸的幅度越大" if hot else
        "藍燈代表景氣低迷，歷史上常伴隨政策轉向寬鬆",
        f"綜合分數 {score:.0f} 分（紅燈 38–45、藍燈 9–16）",
        "neutral", "medium" if streak < 6 else "high", "台灣")


@rule
def tw_leading_falling(ctx):
    cycle = (ctx.get("taiwan") or {}).get("cycle") or {}
    if not cycle.get("leading_falling"):
        return None
    months = cycle.get("leading_down") or 0
    return _signal(
        "tw_leading_falling",
        f"台灣領先指標連續 {months} 個月下滑",
        "領先指標不含趨勢指數轉折通常早於同時指標，是台灣景氣由盛轉衰"
        "最早看得到的一組數字",
        f"不含趨勢指數 {cycle['leading']:.1f}（{months} 個月連降）",
        "neutral", "high" if months >= 5 else "medium", "台灣")


@rule
def tw_export_orders_contracting(ctx):
    block = (ctx.get("taiwan") or {}).get("external") or {}
    orders = block.get("orders")
    if orders is None or orders >= taiwan_mod.EXPORT_ORDERS_MID:
        return None
    return _signal(
        "tw_export_orders_contracting",
        "台灣外銷訂單動向指數低於 50，看減家數多於看增",
        "外銷訂單領先海關出口約一到三個月，是台股營收預期最直接的上游",
        f"動向指數 {orders:.1f}（50 為擴張與收縮分界）",
        "neutral", "medium", "台灣")


@rule
def tw_exports_contracting(ctx):
    block = (ctx.get("taiwan") or {}).get("external") or {}
    months = block.get("exports_negative_months") or 0
    if months < taiwan_mod.EXPORT_WEAK_MONTHS:
        return None
    return _signal(
        "tw_exports_contracting",
        f"台灣海關出口值連續 {months} 個月負成長",
        "出口佔台灣 GDP 六成以上，連續負成長會經由企業獲利傳導到台股與就業",
        f"最新年增率 {block['exports_yoy']:+.1f}%",
        "neutral", "high" if months >= 6 else "medium", "台灣")


@rule
def tw_unemployment_off_lows(ctx):
    block = (ctx.get("taiwan") or {}).get("labour") or {}
    gap = block.get("unemployment_gap")
    if gap is None or gap < taiwan_mod.UNEMPLOYMENT_RISE_PP:
        return None
    return _signal(
        "tw_unemployment_off_lows",
        "台灣失業率已離近一年低點超過 0.3 個百分點",
        "台灣失業率波動遠小於美國，離低點 0.3 個百分點在本地已是明顯轉弱",
        f"{block['unemployment']:.2f}%，近 12 個月低點 "
        f"{block['unemployment_low_12m']:.2f}%（+{gap:.2f}）",
        "neutral", "medium", "台灣")


@rule
def tw_m1b_stalling(ctx):
    block = (ctx.get("taiwan") or {}).get("money") or {}
    m1b = block.get("m1b_yoy")
    if m1b is None or m1b >= taiwan_mod.M1B_STALL_PCT:
        return None
    return _signal(
        "tw_m1b_stalling",
        f"台灣 M1B 年增率降至 {m1b:.1f}%，市場活水轉弱",
        "M1B 是活期存款加通貨，台股慣用它衡量可立即動用的資金；"
        "年增率走低代表資金從活存移往定存或流出",
        f"M1B 年增 {m1b:+.1f}%（本站門檻 {taiwan_mod.M1B_STALL_PCT:.0f}%）",
        "neutral", "medium", "台灣")


@rule
def tw_m1b_below_m2(ctx):
    block = (ctx.get("taiwan") or {}).get("money") or {}
    spread = block.get("m1b_m2_spread")
    if spread is None or spread >= 0:
        return None
    months = block.get("m1b_m2_negative_months") or 0
    return _signal(
        "tw_m1b_below_m2",
        f"台灣 M1B 年增率低於 M2（死亡交叉），已 {months} 個月",
        "M1B 是通貨加活期存款，M2 再加上定存與外匯存款。M1B 成長慢於 M2 "
        "代表資金從隨時可動用的活存移往定存，台股慣用它判斷市場資金動能轉弱",
        f"M1B 年增 {block['m1b_yoy']:.2f}%、M2 年增 {block['m2_yoy']:.2f}%"
        f"（差 {spread:+.2f} 個百分點）",
        "neutral", "medium" if (months >= 3 or spread <= -1.0) else "low", "台灣")


# ============================================================== 主入口 ======

SEVERITY_ORDER = {"high": 0, "medium": 1, "low": 2}


def evaluate(ctx: dict) -> list[dict]:
    """跑完所有規則，依嚴重度排序。"""
    out = []
    for fn in RULES:
        try:
            result = fn(ctx)
        except Exception:
            result = None      # 單條規則的資料缺漏不該讓整份報告掛掉
        if result:
            out.append(result)
    out.sort(key=lambda s: (SEVERITY_ORDER.get(s["severity"], 3), s["key"]))
    return out


def summarise(signals: list[dict]) -> dict:
    hawkish = [s for s in signals if s["direction"] == "hawkish"]
    dovish = [s for s in signals if s["direction"] == "dovish"]
    neutral = [s for s in signals if s["direction"] == "neutral"]
    weights = {"high": 3, "medium": 2, "low": 1}
    score = (sum(weights[s["severity"]] for s in hawkish)
             - sum(weights[s["severity"]] for s in dovish))
    return {
        "total": len(signals),
        "hawkish": len(hawkish), "dovish": len(dovish), "neutral": len(neutral),
        "score": score,
        "tilt": ("偏升息" if score >= 3 else "偏降息" if score <= -3 else "方向分歧"),
    }


def diff(current: list[dict], previous: list[dict] | None) -> dict:
    """與上期比對 — 存檔頁與總覽的『什麼變了』。"""
    if not previous:
        return {"added": [], "removed": [], "same": True, "first_run": True}
    now_keys = {s["key"] for s in current}
    old_keys = {s["key"] for s in previous}
    added = [s for s in current if s["key"] not in old_keys]
    gone = [s for s in previous if s["key"] not in now_keys]
    # 上一期有、這一期沒有的訊號有兩種：規則還在但條件不成立了（數據變了），
    # 或者規則本身被本站停用了（程式變了）。後者不能寫成「不再觸發」——
    # 那會讓讀者以為是資料在動。
    rule_keys = {fn.__name__ for fn in RULES}
    removed = [s for s in gone if s["key"] in rule_keys]
    retired = [s for s in gone if s["key"] not in rule_keys]
    return {"added": added, "removed": removed, "retired": retired,
            "same": not added and not removed and not retired, "first_run": False}
