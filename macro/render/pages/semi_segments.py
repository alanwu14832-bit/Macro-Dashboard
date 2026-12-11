"""半導體｜環節頁：每個環節各一頁，網址 /semi/seg/<鍵>/。

內容來源：五個回答在 `semi.SEGMENTS`（總覽卡片同一份），概況、成長動能、景氣循環、名詞、上下游
在 `semi_seg_text.SEG_TEXT`，公司在 `semi_directory.DIRECTORY`。這一頁只負責排版。
"""
from __future__ import annotations

from ..html import esc, section
from . import semi
from .semi_data import sources_list, src, yahoo_url
from .semi_directory import DIRECTORY, NOT_OFFICIAL
from .semi_seg_text import SEG_TEXT

CHAPTER_NAMES = {href: name for href, name, _w, _ok in semi.CHAPTERS}


def order() -> list[str]:
    """環節的順序跟總覽頁的分組一樣：設計、製造、封測、設備與材料、通路與模組、電路板與材料、被動元件、連接器與線材、散熱。"""
    return [key for _a, _n, keys in semi.GROUPS for key in keys]


def path(key: str) -> str:
    return f"/semi/seg/{key}/"


def title(key: str) -> str:
    return f'{semi.SEGMENTS[key]["name"]}：做什麼、怎麼收錢、景氣怎麼走'


def lede(key: str) -> str:
    return semi.SEGMENTS[key]["does"]


def group_of(key: str) -> str:
    return next(name for _a, name, keys in semi.GROUPS if key in keys)


def _node(item: str) -> str:
    if item in semi.SEGMENTS:
        return f'<a class="fl-n" href="{path(item)}">{esc(semi.SEGMENTS[item]["name"])}</a>'
    return f'<span class="fl-n fl-x">{esc(item)}</span>'


def flow(key: str) -> str:
    t = SEG_TEXT[key]
    return ('<div class="fl" role="group" aria-label="上下游">'
            f'<div class="fl-c"><p class="fl-l">向誰買</p>{"".join(_node(i) for i in t["buy"])}</div>'
            '<span class="fl-a" aria-hidden="true">→</span>'
            f'<div class="fl-c fl-me"><p class="fl-l">這一段</p><b class="fl-n">{esc(semi.SEGMENTS[key]["name"])}</b></div>'
            '<span class="fl-a" aria-hidden="true">→</span>'
            f'<div class="fl-c"><p class="fl-l">賣給誰</p>{"".join(_node(i) for i in t["sell"])}</div>'
            '</div>'
            '<p class="sm-how">有底線的是本站另一個環節，點進去看那一段；灰字是不在這幾頁範圍內的對象。</p>')


def _answers(key: str) -> str:
    seg = semi.SEGMENTS[key]
    world = esc(seg["world"])
    if seg.get("world_src"):
        world += f' {src(seg["world_src"])}'
    return ('<dl class="sg-dl">'
            f'<dt>做什麼</dt><dd>{esc(seg["does"])}</dd>'
            f'<dt>怎麼收錢</dt><dd>{esc(seg["money"])}</dd>'
            f'<dt>進入門檻</dt><dd>{esc(seg["moat"])}</dd>'
            f'<dt>全球主要廠商</dt><dd>{world}</dd></dl>')


def _companies(key: str) -> str:
    codes = sorted(c for c, v in DIRECTORY.items() if v[2] == key)
    if not codes:
        return '<p class="sm-none">沒有主要的上市櫃公司。</p>'
    rows = ""
    for code in codes:
        name, market, _seg, desc = DIRECTORY[code]
        flag = '<small class="cx-flag">非半導體業</small>' if code in NOT_OFFICIAL else ""
        rows += (f'<tr><th scope="row"><a class="co" href="{yahoo_url(code)}" target="_blank" rel="noopener">'
                 f'{esc(name)}<i>{code}</i></a>{flag}</th>'
                 f'<td class="cx-m">{"上市" if market == "L" else "上櫃"}</td><td>{esc(desc)}</td></tr>')
    return ('<div class="table-wrap"><table class="sm-table cx"><thead><tr><th>公司</th>'
            f'<th class="cx-m">市場</th><th>做什麼</th></tr></thead><tbody>{rows}</tbody></table></div>')


def _pager(key: str) -> str:
    keys = order()
    i = keys.index(key)
    prev_k = keys[i - 1] if i > 0 else None
    next_k = keys[i + 1] if i < len(keys) - 1 else None
    prev_html = (f'<a class="sgp-p" href="{path(prev_k)}"><small>上一段</small>{esc(semi.SEGMENTS[prev_k]["name"])}</a>'
                 if prev_k else "<span></span>")
    next_html = (f'<a class="sgp-n" href="{path(next_k)}"><small>下一段</small>{esc(semi.SEGMENTS[next_k]["name"])}</a>'
                 if next_k else "<span></span>")
    return f'<nav class="sgp" aria-label="其他環節">{prev_html}<a class="sgp-h" href="/semi/#map">回供應鏈地圖</a>{next_html}</nav>'


def render(key: str, ctx: dict | None = None) -> str:
    t = SEG_TEXT[key]
    n = sum(1 for v in DIRECTORY.values() if v[2] == key)
    more = ""
    if t.get("chapter"):
        more = (f'<p class="sx-more"><a href="{t["chapter"]}">看「{esc(CHAPTER_NAMES[t["chapter"]])}」的圖解 →</a></p>')
    body = [
        section("what", "這一段在做什麼", _answers(key) + more,
                note=f"屬於{group_of(key)}。"),
        section("overview", "產業概況",
                '<div class="sm-prose">' + "".join(f"<p>{esc(p)}</p>" for p in t["overview"]) + "</div>"),
        section("drivers", "成長動能",
                '<dl class="sg-dl sg-drv">' + "".join(f"<dt>{esc(a)}</dt><dd>{esc(b)}</dd>" for a, b in t["drivers"])
                + "</dl>",
                note="說明需求從哪裡來；不預測，也不判斷現在走到哪裡。"),
        section("cycle", "景氣怎麼循環",
                '<div class="sm-prose">' + "".join(f"<p>{esc(p)}</p>" for p in t["cycle"]) + "</div>"),
        section("flow", "上下游：誰買誰的", flow(key)),
        section("terms", "常見名詞",
                '<dl class="sg-dl sg-terms">' + "".join(f"<dt>{esc(a)}</dt><dd>{esc(b)}</dd>" for a, b in t["terms"])
                + "</dl>"),
        section("companies", "台股公司", _companies(key),
                note=f"{n} 家。依主要業務歸類，一家公司可能也做別的環節。" if n else ""),
        section(
            "notes", "說明",
            '<ul class="sm-notes">'
            '<li><b>分類是本站的。</b>哪家公司放在這一段，是依主要業務所做的判斷，不是官方分類。'
            '完整名單見<a href="/semi/companies/">公司總表</a>。</li>'
            '<li><b>成長動能與景氣循環</b>是描述這個行業一般怎麼運作，不是對任何公司或現在景氣的判斷。</li>'
            '<li><b>不是投資建議。</b>列出公司只是說明它在供應鏈的位置。</li>'
            '</ul>'
            + (f'<h3 class="sm-h">出處</h3>{sources_list()}' if semi.SEGMENTS[key].get("world_src") else "")
            + _pager(key)),
    ]
    return "".join(body)


__all__ = ["order", "path", "title", "lede", "render", "flow"]
