"""聯準會與利率頁：政策立場、完整殖利率曲線、長端拆解、信用。"""
from __future__ import annotations

from ...sources import credit as credit_source
from ..common import (checks_block, curve_chart, legend_note, line_chart,
                      signals_block)
from ..html import (accordion, callout, delta_span, esc, fmt, kv, pct, section,
                    stat, table, zh_date)

def _mark_words(sentence: str, words: list[dict], side: str) -> str:
    """把改動的字詞在句子裡標色。side="before" 標刪除、"after" 標新增。"""
    out = esc(sentence)
    for w in words:
        piece = w.get(side) or ""
        if not piece:
            continue
        marked = (f'<span class="fd-{"del" if side == "before" else "add"}">'
                  f'{esc(piece)}</span>')
        out = out.replace(esc(piece), marked, 1)
    return out


def _decision_callout(states) -> str:
    """決議本身用中文講在最上面。英文逐句比對是給想看措辭的人，不是給想知道升降息的人。"""
    if isinstance(states, dict):
        states = [states]
    return "".join(_one_decision(state) for state in states or [])


def _one_decision(decision: dict) -> str:
    if decision.get("state") == "announced":
        vote = f'，表決 {esc(decision["vote"])}' if decision.get("vote") else ""
        effective = ("" if decision.get("action") == "hold"
                     else f'，{esc(decision["effective"])} 生效')
        return callout(f'<strong>{esc(decision["headline"])}</strong>　'
                       f'{esc(decision["date"])} 決議{effective}{vote}。', key=True)
    if decision.get("state") == "missing":
        return callout(f'<strong>{esc(decision["meeting"])} 的 FOMC 決議本站沒有取得</strong>：'
                       f'{esc(decision["reason"])}。政策利率可能仍是舊值，請以聯準會官網為準。',
                       key=True)
    if decision.get("state") == "pending" and decision.get("overdue"):
        return callout(f'<strong>{esc(decision["meeting"])} 的 FOMC 聲明應已公布，本站尚未取得</strong>'
                       f'，請先看聯準會官網。', key=True)
    return ""


def _statement_block(st: dict, decision: dict | None = None) -> str:
    """FOMC 聲明文本分析。看的是「哪一句改了」，不是重讀整份聲明。"""
    if not st:
        return section("statement", "上次會議聲明",
                       _decision_callout(decision)
                       + '<div class="card"><p class="muted">'
                       '目前取不到聯準會的聲明全文。</p></div>')

    from ...sources.fomc_text import describe_vote_change
    vote_note = describe_vote_change(st["vote"], st["vote_prev"],
                                     st.get("dissent"), st.get("dissent_prev"))
    tiles = "".join([
        stat("聲明日期", esc(st["date"]), asof=f'對照 {esc(st["prev_date"])}'),
        stat("表決", esc(st["vote"] or "—"),
             delta=(f'上次 {esc(st["vote_prev"])}' if st["vote_prev"] else ""),
             direction=None,          # 異議變多變少不是升降息方向，不上色
             asof="第二個數字是異議票"),
        stat("句子改動", f'{len(st["changed"])} 句改寫',
             delta=f'新增 {len(st["added"])}　刪除 {len(st["removed"])}',
             direction=None, asof=f'全文共 {st["sentences"]} 句'),
    ])

    parts = [_decision_callout(decision), f'<div class="grid grid-3">{tiles}</div>']

    if vote_note:
        parts.append(callout(
            f'<strong>表決變了</strong>：{esc(st["prev_date"])} 是 '
            f'{esc(st["vote_prev"])}，這次是 {esc(st["vote"])}。{esc(vote_note)}', key=True))

    if st["same"]:
        parts.append('<p class="muted">這次聲明與上次逐句相同。'
                     '完全不改字本身就是訊號：委員會認為情勢沒有變化。</p>')

    if st["changed"]:
        rows = []
        for c in st["changed"]:
            rows.append(
                f'<div class="fd-pair">'
                f'<div class="fd-old">{_mark_words(c["before"], c["words"], "before")}</div>'
                f'<div class="fd-new">{_mark_words(c["after"], c["words"], "after")}</div>'
                f'</div>')
        parts.append('<h3 class="fd-h">改寫的句子</h3>'
                     f'<div class="fd-list">{"".join(rows)}</div>')

    for key, label, cls in [("added", "新增的句子", "fd-add-row"),
                            ("removed", "刪除的句子", "fd-del-row")]:
        if st.get(key):
            items = "".join(f'<div class="{cls}">{esc(s)}</div>' for s in st[key])
            parts.append(f'<h3 class="fd-h">{label}</h3><div class="fd-list">{items}</div>')

    # 措辭光譜：只報次數，不做評分
    def term_row(now: dict, prev: dict, label: str) -> str:
        keys = sorted(set(now) | set(prev))
        if not keys:
            return ""
        cells = "".join(
            f'<div class="gl-row"><span>{esc(k)}</span><span class="gl-v">'
            f'{prev.get(k, 0)} → {now.get(k, 0)}</span></div>' for k in keys)
        return f'<div class="gl-col"><div class="gl-head">{esc(label)}</div>{cells}</div>'

    spectrum = (term_row(st["hawkish_now"], st["hawkish_prev"], "偏緊措辭")
                + term_row(st["dovish_now"], st["dovish_prev"], "偏鬆措辭"))
    if spectrum:
        parts.append(f'<h3 class="fd-h">措辭次數（上次 → 這次）</h3>'
                     f'<div class="glance">{spectrum}</div>')

    parts.append(accordion("聲明全文（英文原文）",
                           f'<p class="fd-full">{esc(st["text"])}</p>'))
    parts.append(
        f'<p class="muted" style="margin-top:10px">'
        f'原文：<a href="{esc(st["url"])}" target="_blank" rel="noopener noreferrer">'
        f'{esc(st["date"])} 聲明</a>　·　'
        f'<a href="{esc(st["prev_url"])}" target="_blank" rel="noopener noreferrer">'
        f'{esc(st["prev_date"])} 聲明</a></p>')

    return section(
        "statement", "上次會議聲明：跟前一次比，改了什麼",
        "".join(parts),
        note="逐句比對，不做語意評分——同一份聲明永遠得到同一個結果")


def _prob_cell(p25: float, p50: float, word: str) -> str:
    bits = []
    if p25 >= 0.005:
        bits.append(f"{word} 25 bp {p25:.0%}")
    if p50 >= 0.005:
        bits.append(f"{word} 50 bp+ {p50:.0%}")
    return "、".join(bits) or "—"


def _futures_block(ff: dict) -> str:
    """每次 FOMC 的升降息機率——FedWatch 的算法，原料是公開的期貨報價。"""
    if not ff.get("available"):
        quotes = [[esc(m["ym"]), f'<code>{esc(m["symbol"])}</code>', fmt(m["price"], 3),
                   esc((m.get("quoted_at") or "—")[:10]), esc(m.get("problem") or "可用")]
                  for m in ff.get("monthly") or []]
        return section(
            "futures", "期貨隱含升降息機率",
            callout(f'<strong>缺：</strong>{esc(ff.get("reason") or "這一輪拿不到聯邦基金期貨報價")}。'
                    f'舊報價算出來的機率方向可能相反，所以不登。'
                    f'上方「2 年期 vs 政策利率」每天更新，可以讀一到兩年的方向。')
            + (accordion("各月合約最後一筆報價停在哪一天",
                         table(["合約月", "代號", "價格", "報價日", "能不能用"], quotes))
               if quotes else ""),
            terms=["fed_funds_futures"])

    rows = []
    for r in ff["rows"]:
        p = r["probs"]
        hike = _prob_cell(p["hike25"], p["hike50"], "升")
        hold = f'{r["p_hold"]:.0%}'
        cut = _prob_cell(p["cut25"], p["cut50"], "降")
        top = max(("hike", r["p_hike"]), ("hold", r["p_hold"]), ("cut", r["p_cut"]),
                  key=lambda t: t[1])[0]
        cells = {"hike": hike, "hold": hold, "cut": cut}
        cells[top] = f"<strong>{cells[top]}</strong>"
        rows.append([esc(r["label"]), pct(r["after"], 2),
                     fmt(r["cumulative_bp"], 0, suffix=" bp", signed=True),
                     cells["hike"], cells["hold"], cells["cut"]])

    monthly = [[esc(m["ym"]), f'<code>{esc(m["symbol"])}</code>', fmt(m["price"], 3),
                pct(m["implied"], 3),
                esc((m.get("quoted_at") or "—")[:16].replace("T", " "))
                + (f'（沒有採用：{esc(m["problem"])}）' if m.get("problem") else "")]
               for m in ff["monthly"]]

    stale_note = ("　報價取自存檔，這一輪沒抓到新價。" if ff.get("stale") else "")
    body = (
        callout(f'<strong>{esc(ff["summary"])}</strong>；起點是 EFFR '
                f'{pct(ff["effr"], 2)}（{zh_date(ff.get("effr_date"), freq="d")}）。'
                f'{stale_note}'
                + (f'<br>{esc(ff["effr_note"])}' if ff.get("effr_note") else ""), key=True)
        + table(["會議", "會後隱含利率", "相對今日", "升息", "不變", "降息"], rows,
                foot="每列是「這次會議」的邊際機率，隱含利率是累計路徑。粗體是該次最可能的結果。")
        + accordion("各月合約報價與隱含平均利率",
                    table(["合約月", "代號", "價格", "隱含平均 EFFR", "報價時間"], monthly))
        + '<p class="muted" style="margin-top:10px">CME FedWatch 的頁面禁止程式抓取，'
          '這裡用同一批 30 天聯邦基金期貨（ZQ）的公開報價、同一套算法自己算，'
          '差異通常在幾個百分點內。遠月合約成交量薄，一年以外的數字當方向看。</p>'
    )
    return section("futures", "期貨隱含升降息機率", body,
                   note="來源：CME 30 天聯邦基金期貨公開報價；會議日期取聯準會行事曆",
                   terms=["fed_funds_futures"])


def render(ctx: dict, signals: list[dict]) -> str:
    d = ctx["rates"]
    stance = d["stance"]
    shape = d["shape"]
    decomposition = d["decomposition"]
    body = []

    body.append(section("signals", "本期關鍵訊號",
                        signals_block(signals, module="利率") + legend_note(),
                        terms=["signal_engine", "hawkish_dovish"]))

    tiles = [
        stat("政策利率上緣", pct(stance["policy"], 2),
             delta=f'有效聯邦資金 {pct(stance["effective"], 2)}',
             asof=(f'依 {esc(stance["policy_source"]["statement"])} 聯準會聲明，FRED 尚未更新'
                   if stance.get("policy_source")
                   else f'{zh_date(d["as_of"], freq="d")} 資料')),
        stat("實質政策利率", pct(stance["real_policy"], 2),
             delta="政策利率減核心 PCE", asof="回顧值；本站以 1% 為分類門檻"),
        stat("10 年期公債", pct(decomposition["nominal"], 2),
             delta=f'近三月 {fmt(decomposition["chg_3m"], 2, suffix=" pp", signed=True)}',
             spark=[(dt.isoformat(), v) for dt, v in
                    decomposition["nominal_series"].tail(180).pairs()]),
        stat("2 年期 vs 政策利率", fmt(stance["market_gap"], 2, suffix=" pp", signed=True),
             delta=esc(stance["market_implies"])),
    ]
    body.append(section("numbers", "政策立場",
                        f'<div class="grid grid-4">{"".join(tiles)}</div>',
                        terms=["fed_funds", "real_policy_rate"]))

    body.append(_futures_block(ctx.get("fedfunds") or {}))

    body.append(_statement_block(d.get("statement") or {}, ctx.get("fomc")))

    # ---- 曲線 ----
    curve_rows = d["curve"]["rows"]
    if curve_rows:
        rows = [[esc(r["name"]), pct(r["value"], 2), pct(r["m3"], 2),
                 delta_span(r["chg_1m"], 2, suffix=" pp", good_is_up=False),
                 delta_span(r["chg_3m"], 2, suffix=" pp", good_is_up=False),
                 delta_span(r["chg_1y"], 2, suffix=" pp", good_is_up=False)]
                for r in curve_rows]
        body.append(section(
            "curve", "殖利率曲線",
            curve_chart("現在 vs 三個月前", curve_rows,
                        sub="灰點是三個月前，藍點是現在；線段長度就是這段時間的變動")
            + f'<div style="margin-top:14px">' + kv([
                ("曲線形態", esc(shape.get("label", "—"))),
                ("10 年減 2 年", fmt(shape.get("slope_10_2"), 2, suffix=" pp", signed=True)),
                ("10 年減 3 個月", fmt(shape.get("slope_10_3m"), 2, suffix=" pp", signed=True)),
                ("30 年減 10 年", fmt(shape.get("slope_30_10"), 2, suffix=" pp", signed=True)),
                ("斜率近三月變動", fmt(shape.get("slope_change_3m"), 2, suffix=" pp", signed=True)),
                ("水準近三月變動", fmt(shape.get("level_change_3m"), 2, suffix=" pp", signed=True)),
            ]) + "</div>"
            + accordion("展開 11 個期限的完整數字",
                        table(["期限", "現在", "三個月前", "近一月", "近三月", "近一年"], rows)),
        terms=["yield_curve"]))

    body.append(section("slope", "曲線斜率走勢", line_chart(
        "10年減2年 與 10年減3個月",
        [(shape.get("slope_series"), "10Y − 2Y", "series-1"),
         (shape.get("slope_3m_series"), "10Y − 3M", "series-2")],
        years=20, default_years=10, suffix="%", digits=2, target=0,
        sub="兩條都跌破零線時，衰退訊號最強"),
                        terms=["curve_inversion"]))

    # ---- 長端拆解 ----
    body.append(section("decomposition", "長端利率拆解", f'<div class="card">' + kv([
        ("10 年名目", pct(decomposition["nominal"], 2)),
        ("　實質利率（TIPS）", pct(decomposition["real"], 2)),
        ("　通膨補償", pct(decomposition["inflation_comp"], 2)),
        ("10 年期減政策利率", fmt(decomposition["ten_minus_policy"], 2, suffix=" pp", signed=True)),
        ("30 年名目", pct(decomposition["nominal_30"], 2)),
        ("30 年實質", pct(decomposition["real_30"], 2)),
        ("實質利率近三月變動", fmt(decomposition["real_chg_3m"], 2, suffix=" pp", signed=True)),
        ("通膨補償近三月變動", fmt(decomposition["be_chg_3m"], 2, suffix=" pp", signed=True)),
    ]) + callout(
        "長端上行如果來自通膨補償，那是通膨預期問題；如果來自實質利率，"
        "那是成長預期或供給問題。兩者對股債的意義完全不同。")
        + '<p class="muted" style="font-size:.82rem">'
          '「10 年期減政策利率」同時包含市場對未來短率的預期與期限溢酬，本站拆不開，'
          '所以它不是期限溢酬，也不能用來判斷供給或財政壓力。期限溢酬要靠模型估計'
          '（例如紐約聯準銀行的 ACM），本站沒有接這個來源。</p></div>',
                        terms=["real_rate", "breakeven_inflation", "term_premium"]))

    body.append(section("real", "實質利率與通膨補償", line_chart(
        "10 年實質利率 vs 通膨補償",
        [(decomposition["real_series"], "10 年實質利率", "series-1"),
         (decomposition["breakeven_series"], "10 年通膨補償", "series-2")],
        years=20, default_years=10, suffix="%", digits=2,
        sub="兩者相加約等於名目殖利率"),
                        terms=["real_rate", "breakeven_inflation"]))

    # ---- 信用 ----
    credit = d["credit"]
    if credit.get("rows"):
        rows = [[esc(r["name"]), pct(r["value"], 2, signed=r["id"] == "EBP"),
                 delta_span(r["chg_1m"], 2, suffix=" pp", good_is_up=False),
                 delta_span(r["chg_3m"], 2, suffix=" pp", good_is_up=False),
                 fmt(r["pct10y"], 0, suffix="%"),
                 fmt(r["z10y"], 2, signed=True)]
                for r in credit["rows"]]
        body.append(section(
            "credit", "公司債利差：在十年裡的什麼位置",
            callout(f'判定：<strong>{esc(credit["verdict"])}</strong>', key=True)
            + table(["", f'{credit["as_of"].month} 月', "近一月", "近三月", "十年百分位", "z 分數"], rows,
                    foot="公司債利差是一大批美國非金融公司無擔保債的平均利差（Gilchrist–Zakrajšek），"
                         "不是高收益債專屬；超額溢酬是其中扣掉預期違約之後剩下的部分，負值代表低於長期平均。")
            + line_chart("公司債利差與超額溢酬",
                         [(credit.get("spread_series"), "公司債利差", "series-1"),
                          (credit.get("ebp_series"), "超額溢酬", "series-2")],
                         years=30, default_years=10, suffix="%", digits=2, freq="m",
                         sub="2020 年與 2008 年的高點可以拉長區間看")
            + f'<p class="muted">來源：<a href="{credit_source.EBP_PAGE}" target="_blank" '
              f'rel="noopener noreferrer">聯準會</a>，每次更新會重估整段歷史。'
              f'<strong>更正：</strong>2026-12-23 以前這裡用 ICE 的高收益利差，寫成「十年高檔」；'
              f'那份資料在 FRED 只剩三年，放回十年裡利差其實偏低。</p>',
            note="月資料，每月第四個工作日更新",
            terms=["credit_spread", "percentile_rank", "zscore"]))

    # ---- 金融情勢與資產負債表 ----
    conditions = d["conditions"]
    tiles = [
        stat("芝加哥聯準金融情勢", fmt(conditions["nfci"], 2, signed=True),
             delta=esc(conditions["verdict"]),
             asof=f'十年百分位 {fmt(conditions["nfci_pct"], 0, suffix="%")}'),
        stat("調整後金融情勢", fmt(conditions["anfci"], 2, signed=True),
             delta="剔除經濟循環後的金融鬆緊"),
        stat("聯準會總資產", fmt((stance["balance_sheet"] or 0) / 1_000_000, 2, suffix=" 兆美元"),
             delta=f'近一年 {fmt((stance["balance_chg_1y"] or 0) / 1_000_000, 2, suffix=" 兆", signed=True)}'),
        stat("30 年房貸利率", pct(d["mortgage"], 2),
             delta="政策傳導到家戶的實際成本"),
    ]
    body.append(section("conditions", "金融情勢",
                        f'<div class="grid grid-4">{"".join(tiles)}</div>',
                        terms=["nfci", "balance_sheet"]))

    body.append(section("checks", "關鍵指標檢核", checks_block(d["checks"]),
                        terms=["check_lights"]))

    return "".join(body)
