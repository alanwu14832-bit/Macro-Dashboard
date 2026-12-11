"""半導體｜公司總表：官方產業別「半導體業」的上市櫃公司全部列出，加上電路板與零組件（被動元件、連接器與線材、散熱）產業鏈，每家歸到一個環節。

名單、環節、一句話說明都在 `semi_directory.py`（手寫，對照各公司官網）。
這一頁只負責排版：依總覽頁的大類分段，每段裡再依環節分組；有 JS 時可以篩選與搜尋，
沒有 JS 時整張表照樣全部讀得到。
"""
from __future__ import annotations

from ..html import esc, section
from . import semi
from .semi_data import REGISTER_DATE, yahoo_url
from .semi_directory import CHECKED, DIRECTORY, NOT_OFFICIAL

LEDE = ("證交所與櫃買中心把「半導體業」的上市櫃公司列在同一類，不再往下分；電路板與零組件的公司多半歸在「電子零組件業」。"
        "這張表把這幾條供應鏈的公司放進各自的環節，每家用一句話說它做什麼。")

MARKET = {"L": "上市", "O": "上櫃"}


def by_segment() -> dict[str, list[str]]:
    out: dict[str, list[str]] = {key: [] for key in semi.SEGMENTS}
    for code, (_name, _market, seg, _desc) in sorted(DIRECTORY.items()):
        out[seg].append(code)
    return out


def _row(code: str) -> str:
    name, market, _seg, desc = DIRECTORY[code]
    flag = ('<small class="cx-flag" title="官方產業別不是半導體業">非半導體業</small>'
            if code in NOT_OFFICIAL else "")
    return (f'<tr data-m="{market}" data-q="{esc(code)} {esc(name)} {esc(desc)}">'
            f'<th scope="row"><a class="co" href="{yahoo_url(code)}" target="_blank" rel="noopener">'
            f'{esc(name)}<i>{code}</i></a>{flag}</th>'
            f'<td class="cx-m">{MARKET[market]}</td><td>{esc(desc)}</td></tr>')


def _group_table(keys: tuple[str, ...], groups: dict[str, list[str]]) -> str:
    bodies = ""
    for key in keys:
        codes = groups[key]
        if not codes:
            continue
        seg = semi.SEGMENTS[key]
        bodies += (f'<tbody data-seg="{key}" id="cx-{key}"><tr class="cx-h"><th colspan="3">'
                   f'<a href="/semi/seg/{key}/">{esc(seg["name"])}</a>'
                   f'<span class="cx-n">{len(codes)} 家</span></th></tr>'
                   + "".join(_row(c) for c in codes) + "</tbody>")
    return ('<div class="table-wrap"><table class="sm-table cx"><thead><tr><th>公司</th>'
            f'<th class="cx-m">市場</th><th>做什麼</th></tr></thead>{bodies}</table></div>')


def _filters(groups: dict[str, list[str]]) -> str:
    opts = "".join(
        f'<optgroup label="{esc(gname)}">'
        + "".join(f'<option value="{k}">{esc(semi.SEGMENTS[k]["name"])}（{len(groups[k])}）</option>'
                  for k in keys if groups[k])
        + "</optgroup>"
        for _a, gname, keys in semi.GROUPS)
    return ('<form class="cx-f" hidden role="search" onsubmit="return false">'
            '<label><span>找公司</span><input type="search" name="q" placeholder="代號、簡稱或產品" '
            'autocomplete="off"></label>'
            f'<label><span>環節</span><select name="seg"><option value="">全部</option>{opts}</select></label>'
            '<label><span>市場</span><select name="m"><option value="">全部</option>'
            '<option value="L">上市</option><option value="O">上櫃</option></select></label>'
            '<output class="cx-c" aria-live="polite"></output></form>')


def render(ctx: dict | None = None) -> str:
    groups = by_segment()
    total = len(DIRECTORY)
    official = total - len(NOT_OFFICIAL)
    listed = sum(1 for v in DIRECTORY.values() if v[1] == "L")
    body = [section(
        "how", "怎麼讀這張表",
        '<div class="sm-prose">'
        f'<p>共 {total} 家：官方產業別是半導體業的上市櫃公司 {official} 家全部列入，'
        f'另外 {len(NOT_OFFICIAL)} 家官方歸在別的產業：電路板、銅箔基板、被動元件、連接器、線材與散熱多在電子零組件業，'
        '也有電子通路、化學等。它們做的是半導體、電路板或零組件供應鏈的一段，也放進來，名字旁標「非半導體業」。'
        f'上市 {listed} 家、上櫃 {total - listed} 家；興櫃公司沒有列入。</p>'
        '<p>每家只放在營收最主要的一個環節，實際上很多公司橫跨好幾段。'
        '點公司名稱會開 Yahoo 奇摩股市的個股頁。</p>'
        '</div>' + _filters(groups))]
    for anchor, gname, keys in semi.GROUPS:
        n = sum(len(groups[k]) for k in keys)
        body.append(section(f"cx-{anchor}", gname, _group_table(keys, groups), note=f"{n} 家。"))
    body.append(section(
        "notes", "資料與分類說明",
        '<ul class="sm-notes">'
        f'<li><b>名單。</b>代號、簡稱、上市櫃別取自證交所與櫃買中心的公司基本資料（{esc(REGISTER_DATE)}）。'
        '之後新上市、下市或改名的公司要手動更新。</li>'
        f'<li><b>「做什麼」。</b>依各公司官網的產品介紹改寫（{esc(CHECKED)} 查核），只描述產品與用途，'
        '不評價公司，也不代表推薦。</li>'
        '<li><b>環節是本站的分類。</b>官方只分到「半導體業」「電子零組件業」這一層，再往下沒有官方分類；'
        '哪家放哪一段是本站依主要業務所做的判斷。</li>'
        '<li><b>不是投資建議。</b>這張表說明公司在供應鏈的位置，不涉及股價或前景。</li>'
        '</ul>'))
    return "".join(body)


__all__ = ["LEDE", "by_segment", "render"]
