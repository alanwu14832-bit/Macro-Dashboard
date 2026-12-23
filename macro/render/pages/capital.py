"""台灣資本市場頁：誰發了可轉債、哪些快到賣回日或到期日、誰在排隊上市櫃。

站上其他頁講利率與景氣，這一頁講交易。寫法有三條界線（2026-12-23 定的）：

- **只列官方檔案寫了的日期與金額。** 可轉債檔沒有現行轉換價與市價，看不出持有人會不會換股，
  所以月曆不是還款壓力表；頁面不推論誰會還款、誰會再籌資、誰可能被併購。
- **階段與百分位是本站判定**，在頁面上就要說清楚；其餘是機構事實。
- **五個資料集都要標示**提供機關、年份與名稱，沒標示視為自始沒有取得授權。
"""
from __future__ import annotations

from datetime import date

from ...compute.capital import kind, swing
from ...sources import capital as source
from ..html import accordion, callout, esc, fmt, section, stat, table, zh_date
from . import semi
from .semi_directory import DIRECTORY

LEDE = ("誰剛發了可轉債、哪些快到賣回日或到期日、誰在排隊上市櫃。資料取自櫃買中心與證交所的"
        "開放資料，只列日期與金額，不推論誰會還款、誰會再籌資。")
SHOWN = 15            # 最近發行與最近掛牌先列幾筆，其餘收合
NA = '<span class="muted">—</span>'
KINDS = {"tib": "創新板", "moved": "上櫃轉上市", "holding": "轉為投控"}


def _yi(amount: float | None, digits: int = 1) -> str:
    """元 → 億元。太小的寫「不到 0.1」，免得看起來像零。"""
    if amount is None:
        return NA
    if digits == 1 and 0 < amount < 5e6:
        return "不到 0.1"
    return fmt(amount / 1e8, digits)


def _tight(text: str) -> str:
    """短標籤不要被折成一個字一行。空的是破折號。"""
    return f'<span class="cap-nw">{esc(text)}</span>' if text else NA


def _day(day: date | None) -> str:
    return NA if day is None else esc(day.isoformat())


def _segment(code: str) -> str:
    """站上半導體供應鏈名單裡的公司，名字後面帶它的環節頁連結。"""
    if code not in DIRECTORY:
        return ""
    key = DIRECTORY[code][2]
    return f' <a class="cap-seg" href="/semi/seg/{esc(key)}/">{esc(semi.SEGMENTS[key]["name"])}</a>'


def _named(name: str, code: str) -> str:
    """名稱加代號，手機上不要被折成一個字一行。"""
    tail = f" <code>{esc(code)}</code>" if code else ""
    return f'<span class="cap-nw"><b>{esc(name)}</b>{tail}</span>'


def _company(name: str, code: str) -> str:
    return _named(name, code) + _segment(code)


def _bond(r: dict) -> str:
    private = ' <span class="muted cap-nw">私募</span>' if r["private"] else ""
    return _named(r["name"], r["code"]) + private + _segment(r["issuer"])


# ------------------------------------------------------------------ 概況 ----

def _summary(d: dict) -> str:
    cb, ipo, tiles = d.get("cb"), d.get("ipo"), []
    if cb:
        k, end = cb["calendar"], zh_date(cb["calendar"]["months"][-1]["start"])
        tiles += [
            stat("流通中的可轉債", f'{cb["count"]} 檔', delta=f'餘額 {_yi(cb["outstanding"], 0)} 億元',
                 asof=f'{zh_date(cb["date"], freq="d")}　{cb["issuers"]} 家發行公司'),
            stat(f"{end} 底以前到賣回日", f'{k["put_n"]} 檔', delta=f'餘額 {_yi(k["put_amount"], 0)} 億元',
                 asof=(f'最多的一個月：{zh_date(k["peak"]["start"])}，{k["peak"]["put_n"]} 檔、'
                       f'{_yi(k["peak"]["put_amount"], 0)} 億元') if k["peak"] else ""),
        ]
    if ipo:
        ready = ipo["stages"][0]
        year = ipo["yearly"][0]
        tiles += [
            stat("排隊上市櫃", f'{len(ipo["queue"])} 家',
                 delta=f'{ready["twse"] + ready["tpex"]} 家契約已完成、還沒掛牌',
                 asof="階段由本站依日期欄推得"),
            stat(f'{year["year"]} 年掛牌', f'{year["total"]} 家',
                 delta=f'去年到同一天 {ipo["last_year_to_date"]} 家',
                 asof=f'上市 {year["twse"]}、上櫃 {year["tpex"]}'),
        ]
    gaps = "".join(callout(f'<strong>缺：</strong>{esc(g)}。', key=True) for g in d.get("gaps") or [])
    return section("summary", "概況", gaps + (f'<div class="grid grid-4">{"".join(tiles)}</div>' if tiles else ""))


# -------------------------------------------------------------- 籌資環境 ----

def _folded(head: list[str], rows: list[list[str]], unit: str, *, text_cols: tuple[int, ...] = ()) -> str:
    """先列前幾筆，其餘收合。只多一兩筆就全部列出，不值得多按一下。"""
    if len(rows) <= SHOWN + 2:
        return table(head, rows, text_cols=text_cols)
    return (table(head, rows[:SHOWN], text_cols=text_cols)
            + accordion(f"其餘 {len(rows) - SHOWN} {unit}", table(head, rows[SHOWN:], text_cols=text_cols)))


def _pct(reading: dict) -> str:
    return f'十年第 {reading["pct"]:.0f} 百分位'


def _financing(d: dict, ctx: dict) -> str:
    """銀行家讀法：現在的數字，加上為什麼看它。數字都在別頁，這裡只引用並連回去。"""
    c, cb, ipo = d.get("cost") or {}, d.get("cb"), d.get("ipo")
    money = (ctx.get("taiwan") or {}).get("money") or {}
    s = swing((((ctx.get("equities") or {}).get("tw") or {}).get("trend") or {}).get("index"))

    dollar = []
    if c.get("base"):
        dollar.append(f'美國 10 年期公債 <b>{fmt(c["base"]["value"], 2)}%</b>'
                      f'（{zh_date(c["base"]["date"], freq="d")}，{_pct(c["base"])}）')
    if c.get("spread"):
        extra = (f'；扣掉違約風險後的溢酬在第 {c["premium"]["pct"]:.0f} 百分位' if c.get("premium") else "")
        dollar.append(f'<a href="/fed/#credit">公司債利差</a> <b>{fmt(c["spread"]["value"], 2)} 個百分點</b>'
                      f'（{zh_date(c["spread"]["date"])}，{_pct(c["spread"])}）{extra}')

    local = []
    if money.get("loan_rate") is not None:
        stale = (money.get("policy_date") and money["loan_rate_date"] < money["policy_date"])
        local.append(f'<a href="/taiwan/#money">五大銀行新承做放款利率</a> <b>{fmt(money["loan_rate"], 2)}%</b>'
                     f'（{zh_date(money["loan_rate_date"])}' + ("，還沒反映央行最近一次調整）" if stale else "）"))
    if money.get("policy") is not None:
        local.append(f'央行重貼現率 <b>{fmt(money["policy"], 3)}%</b>'
                     f'（{zh_date(money["policy_date"], freq="d")} 起）')

    options = []
    if s:
        options.append(f'加權指數最近 20 個交易日的波動換算成一年是 <b>{fmt(s["vol"], 0)}%</b>，'
                       f'之前 60 個交易日是 {fmt(s["vol_before"], 0)}%')
    if cb:
        options.append(f'最近 90 天發行 {cb["recent_n"]} 檔、{_yi(cb["recent_amount"], 0)} 億元')

    stock = []
    if s:
        stock.append(f'<a href="/tw/">加權指數</a> <b>{fmt(s["last"], 0)}</b>（{zh_date(s["date"], freq="d")}），'
                     f'比 {zh_date(s["high_date"], freq="d")} 的高點低 {fmt(-s["from_high"], 1)}%'
                     if s["from_high"] < 0 else
                     f'<a href="/tw/">加權指數</a> <b>{fmt(s["last"], 0)}</b>（{zh_date(s["date"], freq="d")}），'
                     f'是 {zh_date(s["since"])} 以來的高點')
    if ipo:
        stock.append(f'今年掛牌 {ipo["yearly"][0]["total"]} 家，去年到同一天 {ipo["last_year_to_date"]} 家')

    blocks = [
        ("借美元：公司債、聯貸、併購融資", dollar,
         "公司債的利率大致是公債殖利率加信用利差，兩個都要看；聯貸與併購融資多半是浮動利率，跟著短期利率走。"),
        ("借新臺幣：聯貸、公司債", local,
         "銀行放款利率跟著央行的政策利率走，但反映得慢。"),
        ("可轉債", options,
         "換股的權利在股價波動大的時候比較值錢，票面利率可以壓得更低；但股價剛跌過，"
         "用現在的價格訂轉換價等於便宜賣股票，公司不一定願意發。"),
        ("上市、增資、換股併購", stock,
         "承銷價在掛牌前就訂好，市場波動大時投資人會要求更多折價，案子也常往後延；"
         "用股票付款的併購，股價低就要多發股票。"),
    ]
    rows = "".join(
        f'<div class="cap-way"><h3>{esc(name)}</h3><p>{"；".join(now)}。</p><p>{esc(why)}</p></div>'
        for name, now, why in blocks if now)
    if not rows:
        return ""
    verdict = (callout(f'{esc(c["verdict"])}。', key=True) if c.get("verdict")
               else callout("<strong>缺：</strong>公債殖利率或公司債利差這一輪沒有取得，不下判定。"))
    return section(
        "financing", "現在籌資的條件", verdict + rows,
        note="第一句是本站判定：兩個十年百分位各以 60 為界。只描述現在的位置，不是該不該發行的建議")


# ---------------------------------------------------------------- 兩週內 ----

def _event_detail(e: dict) -> str:
    if "bond" in e:
        r = e["bond"]
        parts = [r["name"], f'{r["amount"] / 1e8:,.1f} 億元' if r["amount"] else "",
                 f'{r["maturity"].isoformat()} 到期', "私募" if r["private"] else "",
                 f'承銷商 {r["broker"]}' if r["broker"] else ""]
    else:
        r = e["row"]
        parts = [e["market"], r["note"],
                 f'承銷價 {r["price"]:g} 元' if e["step"] == "listed" and r["price"] else "",
                 f'承銷商 {r["broker"]}' if r["broker"] else ""]
    return f'<span class="cap-wide">{"｜".join(esc(p) for p in parts if p)}</span>'


def _events(d: dict) -> str:
    events = d.get("events") or []
    if not events:
        body = '<p class="muted">最近兩週官方檔案裡沒有新的發行、送件或掛牌。</p>'
    else:
        head = ["日期", "發生什麼", "公司", "細節"]
        rows = [[_day(e["date"]), _tight(e["what"]), _company(e["name"], e["code"]), _event_detail(e)]
                for e in events]
        body = _folded(head, rows, "件", text_cols=(2,))
    return section("recent", "最近兩週", body,
                   note="由官方檔案的日期欄整理；掛牌與發行是當天的事，審議與契約是檔案登記的日期")


# ------------------------------------------------------------ 可轉債月曆 ----

def _bars(k: dict, today: date) -> str:
    """一個月一列，兩欄共用一把尺。橫條只是輔助，數字都寫在旁邊。"""
    top = max((m[f"{w}_amount"] for m in k["months"] for w in ("put", "maturity")), default=0) or 1

    def cell(m: dict, what: str) -> str:
        n, amount = m[f"{what}_n"], m[f"{what}_amount"]
        if not n:
            return f'<td class="txt"><div class="cap-bar"><b>{NA}</b></div></td>'
        return (f'<td class="txt"><div class="cap-bar"><b>{_yi(amount)}</b><small>{n} 檔</small>'
                f'<i style="--w:{amount / top * 100:.1f}" aria-hidden="true"></i></div></td>')

    rows = "".join(
        f'<tr><td>{esc(zh_date(m["start"]))}'
        + (' <small class="muted">今天起</small>' if i == 0 and today.day > 1 else "")
        + f'</td>{cell(m, "put")}{cell(m, "maturity")}</tr>'
        for i, m in enumerate(k["months"]))
    return ('<div class="table-wrap"><table class="cap-cal"><thead><tr><th>月份</th>'
            '<th class="txt">到賣回日（億元）</th><th class="txt">到期（億元）</th></tr></thead>'
            f'<tbody>{rows}</tbody><tfoot><tr><td colspan="3">合計：到賣回日 {k["put_n"]} 檔、'
            f'{_yi(k["put_amount"], 0)} 億元；到期 {k["maturity_n"]} 檔、{_yi(k["maturity_amount"], 0)} 億元。'
            '同一檔債可能先到賣回日、之後才到期，兩欄不能相加。</td></tr></tfoot></table></div>')


def _due_rows(events: list[dict]) -> list[list[str]]:
    out = []
    for e in events:
        r = e["bond"]
        put = e["what"] == "put"
        left = r["outstanding"] / r["amount"] * 100 if r["amount"] else None
        out.append([_day(e["date"]), _tight("賣回" if put else "到期"), _bond(r), _yi(r["outstanding"]),
                    NA if left is None else fmt(left, 0, suffix="%"),
                    fmt(r["put_price"], 2) if put and r["put_price"] else NA,
                    fmt(r["price"], 1) if r["price"] else NA, _tight(r["broker"])])
    return out


DUE_HEAD = ["日期", "哪一種", "可轉債", "餘額（億元）", "剩餘比例", "賣回價", "發行時轉換價", "承銷商"]


def _calendar(cb: dict, today: date) -> str:
    k = cb["calendar"]
    chain = [r for r in cb["rows"] if r["issuer"] in DIRECTORY]
    share = sum(r["outstanding"] for r in chain) / cb["outstanding"] * 100 if cb["outstanding"] else 0
    intro = callout(
        f'站上<a href="/semi/companies/">半導體供應鏈名單</a>裡有 '
        f'<strong>{len({r["issuer"] for r in chain})} 家公司</strong>、{len(chain)} 檔可轉債還在流通，'
        f'餘額 {_yi(sum(r["outstanding"] for r in chain), 0)} 億元，占全市場 {share:.0f}%。') if chain else ""
    end = zh_date(k["months"][-1]["start"])
    later = (accordion(f'再往後到 {end} 底：{len(k["later"])} 筆',
                       table(DUE_HEAD, _due_rows(k["later"]), text_cols=(2,))) if k["later"] else "")
    return section(
        "calendar", "可轉債月曆", intro + _bars(k, today),
        note=f'今天到 {end} 底。餘額是 {cb["date"].isoformat()} 的數字，不是預計要還的錢：'
             f'持有人不一定行使賣回權，換成股票的部分也不用還',
        terms=["convertible_bond", "cb_put", "cb_conversion_price"],
    ) + section(
        "due", "90 天內賣回或到期",
        (table(DUE_HEAD, _due_rows(k["near"]), text_cols=(2,)) if k["near"]
         else '<p class="muted">90 天內沒有可轉債到賣回日或到期日。</p>') + later,
        note="剩餘比例是餘額除以發行額，越低代表越多已經換股、買回或賣回。"
             "發行時轉換價沒有隨除權息調整，不能拿來跟股價比")


def _issued(cb: dict, today: date) -> str:
    rows = [[_day(r["issue"]) + ("（預定）" if r["issue"] > today else ""), _bond(r), _yi(r["amount"]),
             _day(r["maturity"]), _day(r["put"]) if r["put"] else "檔案未載",
             fmt(r["price"], 1) if r["price"] else NA, _tight(r["broker"])]
            for r in cb["recent"]]
    head = ["發行日", "可轉債", "發行額（億元）", "到期日", "賣回日", "發行時轉換價", "承銷商"]
    body = (_folded(head, rows, "檔", text_cols=(1,)) if rows
            else '<p class="muted">最近 90 天沒有新發行。</p>')
    return section(
        "issued", "最近 90 天發行", body,
        note=f'可轉債 {cb["recent_n"]} 檔、{_yi(cb["recent_amount"], 0)} 億元'
             + (f'，另有 {len(rows) - cb["recent_n"]} 檔排定了發行日、還沒發行' if len(rows) > cb["recent_n"] else "")
             + '。檔案只留還在流通的債，'
             f'越早的發行漏得越多，所以本站不畫歷年發行量、不排承銷商名次')


# ---------------------------------------------------------------- 上市櫃 ----

def _queue(ipo: dict) -> str:
    head = ["公司", "市場", "等什麼", "送件", "審議委員會", "董事會", "契約", "承銷商"]

    def rows(waiting: bool) -> list[list[str]]:
        return [[_company(r["name"], r["code"])
                 + (f' <span class="muted cap-nw">{esc(r["note"])}</span>' if r["note"] else ""),
                 _tight(r["market"]), _tight(source.STAGES[r["stage"]]),
                 *[_day(r[s]) for s in ("applied", "reviewed", "approved", "signed")],
                 _tight(r["broker"])]
                for r in ipo["queue"] if (r["stage"] == 0) == waiting]
    moving, waiting = rows(False), rows(True)
    counts = "；".join(
        f'{source.STAGES[s["stage"]]} {s["twse"] + s["tpex"]} 家（上市 {s["twse"]}、上櫃 {s["tpex"]}）'
        for s in ipo["stages"] if s["twse"] + s["tpex"])
    pace = "；".join(f'{market} {p["median"]} 天（{p["n"]} 家，最短 {p["min"]}、最長 {p["max"]}）'
                    for market, p in ipo["pace"].items())
    dropped = "、".join(f'{r["name"]}（{r["note"]}）' for r in ipo["dropped"])
    return section(
        "queue", "排隊上市櫃",
        callout(esc(counts) + "。" + (f'<br>從送件到掛牌的中位數：{esc(pace)}。只算近一年掛牌、'
                                     f'不含創新板與上櫃轉上市。' if pace else ""))
        + (table(head, moving) if moving else "")
        + (accordion(f"剛送件、還沒審議的 {len(waiting)} 家", table(head, waiting)) if waiting else "")
        + (f'<p class="chg-scope">近一年撤件或退件，不列入：{esc(dropped)}。</p>' if dropped else ""),
        note="「等什麼」由本站依日期欄推得，不是官方欄位；申請檔看不到創新板的案子",
        terms=["tw_listing_steps"])


def _listed(ipo: dict) -> str:
    rows = [[_day(r["listed"]), _company(r["name"], r["code"]), _tight(r["market"]),
             _tight(KINDS.get(kind(r), "一般")), f'{r["price"]:g}' if r["price"] else NA,
             _tight(r["broker"])] for r in ipo["recent"]]
    head = ["掛牌日", "公司", "市場", "種類", "承銷價（元）", "承銷商"]
    body = _folded(head, rows, "家") if rows else '<p class="muted">最近 90 天沒有公司掛牌。</p>'
    years = [[f'{y["year"]}' + ("（到今天）" if i == 0 else ""), str(y["twse"]), str(y["tib"]),
              str(y["moved"]), str(y["holding"]), str(y["tpex"]), f'<b>{y["total"]}</b>']
             for i, y in enumerate(ipo["yearly"])]
    return section(
        "listed", "最近 90 天掛牌", body
        + '<h3 class="cap-h">歷年掛牌家數</h3>'
        + table(["年", "上市", "其中創新板", "其中上櫃轉上市", "其中轉為投控", "上櫃", "合計"], years,
                foot="上市含創新板、上櫃轉上市與轉為投資控股公司，所以不等於全新掛牌的公司數。"
                     "只比家數，檔案沒有募資金額。"))


# ---------------------------------------------------------------- 說明 ----

def attribution(year: int) -> str:
    """授權條款要求的顯名聲明：提供機關、年份、資料集名稱。"""
    items = "".join(
        f'<li>{esc(source.AGENCY)}（{esc(maker)}）{year} 年「<a href="https://data.gov.tw/dataset/{number}" '
        f'target="_blank" rel="noopener noreferrer">{esc(name)}</a>」</li>'
        for name, maker, number in source.DATASETS)
    return (f'<ul class="cap-src">{items}</ul><p class="chg-scope">以上依'
            f'<a href="{source.LICENCE[1]}" target="_blank" rel="noopener noreferrer">{esc(source.LICENCE[0])}</a>'
            f'取自政府資料開放平臺登記的下載檔。整理、階段與分類由本站負責，提供機關沒有參與也沒有背書。</p>')


def _method(d: dict) -> str:
    cb, points = d.get("cb"), []
    if cb:
        points += [
            "可轉債檔沒有現行轉換價與市價，看不出是否在價內（換成股票划不划算），所以這一頁不是還款壓力表。",
            f'{cb["count"]} 檔裡有 {cb["put_blank"]} 檔的賣回日是空白，頁面寫「檔案未載」；空白不代表沒有賣回權。',
            f'{cb["put_past"]} 檔的賣回日已經過了但仍在流通，不再列入月曆的賣回欄。',
            f'含 {cb["private_n"]} 檔私募債；外幣計價的不收。']
    if d.get("ipo"):
        points += [
            f'上市櫃申請檔沒有附資料日期；這一份裡最新的一筆是 {d["ipo"]["latest"]}，剛發生的事可能晚幾天才出現。',
            "申請超過兩年還沒有下文的不列入排隊。"]
    return section("method", "資料與限制",
                   "<ul class=\"cap-src\">" + "".join(f"<li>{esc(p)}</li>" for p in points) + "</ul>"
                   + attribution(d["today"].year))


def render(ctx: dict) -> str:
    d = ctx.get("capital") or {}
    if not d:
        return section("unavailable", "台灣資本市場",
                       callout("<strong>缺：</strong>這一頁的模組這一輪沒有計算成功。", key=True))
    cb, ipo = d.get("cb"), d.get("ipo")
    body = [_summary(d), _financing(d, ctx), _events(d)]
    if cb:
        body += [_calendar(cb, d["today"]), _issued(cb, d["today"])]
    if ipo:
        body += [_queue(ipo), _listed(ipo)]
    body.append(_method(d))
    return "".join(body)
