"""半導體頁的圖｜IC 設計流程。

設計沒有機台可畫，所以兩張圖換成：
- 左邊「現在在哪一層」：六塊等角疊起來的板子，由上到下是規格、架構、RTL 程式碼、邏輯閘、
  實體佈局、光罩圖檔——越往下越接近實體。目前這一步所在的那一層塗黑。
- 右邊「這一層長什麼樣」：平面圖，畫設計師在那一層實際看到、寫下的東西。

設計圖不是材料，所以只用紙色與墨線；唯一的例外是佈局裡的金屬線用銅色（它真的是銅）。

步驟編號（0–8）跟 `pages/semi_design.STEPS` 的索引同一套：
0 規格、1 架構、2 寫 RTL、3 驗證、4 邏輯合成、5 擺放、6 繞線、7 簽核、8 投片。
"""
from __future__ import annotations

from .html import esc
from .semi_art import P, _attrs, _on, _svg, box, plane

# ------------------------------------------------------------ 左：抽象層 ----

LEVELS = [
    ("規格", (0,)),
    ("架構", (1,)),
    ("RTL 程式碼", (2, 3)),
    ("邏輯閘", (4,)),
    ("實體佈局", (5, 6, 7)),
    ("光罩圖檔", (8,)),
]
_GAP = 21          # 板子之間的高度
_HALF = 30         # 板子半寬


def _plate_pattern(k: int) -> str:
    """每一層板子表面的小圖樣：讓人一眼看出那一層是什麼。"""
    if k == 0:   # 規格：幾行字
        return "".join(f'<line x1="-20" y1="{v}" x2="{14 if v % 2 else 20}" y2="{v}"/>' for v in range(-18, 20, 7))
    if k == 1:   # 架構：方塊
        return ('<rect x="-22" y="-22" width="20" height="18"/><rect x="2" y="-22" width="20" height="18"/>'
                '<rect x="-22" y="2" width="44" height="18"/>')
    if k == 2:   # 程式碼：縮排的短線
        return "".join(f'<line x1="{-22 + (6 if i % 3 else 0)}" y1="{-20 + i * 7}" x2="{4 + (i * 7) % 16}" y2="{-20 + i * 7}"/>'
                       for i in range(6))
    if k == 3:   # 邏輯閘：小圓點與連線
        return ('<path d="M-20,-14 L-4,-14 L-4,10 L18,10 M-20,6 L-10,6 L-10,-2 L18,-2 M2,-20 L2,18"/>'
                + "".join(f'<circle cx="{u}" cy="{v}" r="2.6"/>' for u, v in ((-4, -14), (-10, 6), (2, 10), (2, -2))))
    if k == 4:   # 佈局：一排排標準元件
        return "".join(f'<rect x="{-22 + (i * 9) % 40}" y="{-22 + (i // 4) * 9}" width="{6 + i % 3 * 2}" height="6"/>'
                       for i in range(20))
    return ('<rect class="ink" x="-22" y="-22" width="12" height="30"/><rect class="ink" x="-4" y="-22" width="26" height="10"/>'
            '<rect class="ink" x="-4" y="-6" width="10" height="28"/><rect class="ink" x="10" y="4" width="12" height="18"/>')


def ladder(final: int) -> str:
    n = len(LEVELS)
    out = ""
    for k, (name, steps) in enumerate(LEVELS):
        z = (n - 1 - k) * _GAP
        a, zz = steps[0], steps[-1] + 1
        plate = (box(-_HALF, -_HALF, z, 2 * _HALF, 2 * _HALF, 3)
                 + plane(0, 0, z + 3.2, f'<g class="lv-p">{_plate_pattern(k)}</g>'))
        hl = (f'<g class="sx-el lv-on{_on(a, zz, final)}"{_attrs(a, zz)}>'
              + box(-_HALF, -_HALF, z, 2 * _HALF, 2 * _HALF, 3, "hl")
              + plane(0, 0, z + 3.2, f'<g class="lv-p lv-p-on">{_plate_pattern(k)}</g>') + "</g>")
        tx, ty = P(_HALF, -_HALF, z + 1.5)
        lab = (f'<text class="lv-t" x="{tx + 8}" y="{ty + 4}">{esc(name)}</text>'
               f'<text class="lv-t lv-t-on sx-el{_on(a, zz, final)}"{_attrs(a, zz)} x="{tx + 8}" y="{ty + 4}">'
               f'{esc(name)}</text>')
        out += f'<g class="lv">{plate}{hl}{lab}</g>'
    top, bottom = P(-_HALF, _HALF, (n - 1) * _GAP + 3), P(-_HALF, _HALF, 0)
    axis = (f'<g class="lv-axis"><line x1="{top[0] - 14}" y1="{top[1] - 4}" x2="{bottom[0] - 14}" y2="{bottom[1]}"/>'
            f'<path d="M{bottom[0] - 17},{bottom[1] - 6} L{bottom[0] - 14},{bottom[1]} L{bottom[0] - 11},{bottom[1] - 6}"/>'
            f'<text x="{top[0] - 18}" y="{top[1] - 8}" text-anchor="end">抽象</text>'
            f'<text x="{bottom[0] - 18}" y="{bottom[1] + 12}" text-anchor="end">實體</text></g>')
    return _svg(f'<g transform="translate(-22 14)">{out}{axis}</g>', "設計所在的抽象層", "sx-ladder")


# --------------------------------------------------------- 右：這一層長什麼樣 ----

def _g(inner: str, a: int, z: int | None, f: int, cls: str = "") -> str:
    return f'<g class="sx-el {cls}{_on(a, z, f)}"{_attrs(a, z)}>{inner}</g>'


def _spec() -> str:
    rows = [("用途", "手機處理器"), ("運算", "8 個處理器核心"), ("繪圖、AI", "各一組加速器"),
            ("記憶體", "接 LPDDR 記憶體"), ("耗電", "日常使用幾瓦以內"), ("面積", "約 100 平方毫米"),
            ("製程", "3 奈米級")]
    out = ('<rect class="d-sheet" x="34" y="18" width="192" height="196"/>'
           '<text class="d-h" x="46" y="40">規格書</text><text class="d-s" x="214" y="40" text-anchor="end">示意</text>'
           '<line class="rule" x1="46" y1="48" x2="214" y2="48"/>')
    for i, (k, v) in enumerate(rows):
        y = 70 + i * 21
        out += (f'<text class="d-s" x="46" y="{y}">{esc(k)}</text><text class="d-t" x="110" y="{y}">{esc(v)}</text>'
                f'<line class="rule thin" x1="46" y1="{y + 8}" x2="214" y2="{y + 8}"/>')
    return out


def _arch() -> str:
    def blk(x, y, w, h, text, ip=False):
        cls = "blk-d ip" if ip else "blk-d"
        tag = (f'<text class="d-s" x="{x + w - 4}" y="{y + 11}" text-anchor="end">外購</text>' if ip else "")
        return (f'<rect class="{cls}" x="{x}" y="{y}" width="{w}" height="{h}"/>'
                f'<text class="d-t" x="{x + w / 2}" y="{y + h / 2 + 4}" text-anchor="middle">{esc(text)}</text>{tag}')
    cores = "".join(f'<rect class="blk-d" x="{30 + (i % 2) * 40}" y="{44 + (i // 2) * 28}" width="34" height="22"/>'
                    for i in range(4))
    out = ('<rect class="blk-d ip" x="24" y="22" width="88" height="96"/>'
           '<text class="d-t" x="68" y="36" text-anchor="middle">處理器核心</text>'
           '<text class="d-s" x="108" y="114" text-anchor="end">外購</text>' + cores
           + blk(124, 22, 112, 96, "繪圖")
           + blk(24, 132, 64, 40, "AI")
           + blk(98, 132, 64, 40, "影像")
           + blk(172, 132, 64, 40, "介面", ip=True)
           + blk(24, 190, 212, 26, "記憶體控制器", ip=True)
           + '<rect class="bus" x="18" y="178" width="224" height="6"/>'
           + "".join(f'<line class="wire-d" x1="{x}" y1="172" x2="{x}" y2="178"/>' for x in (56, 130, 204))
           + "".join(f'<line class="wire-d" x1="{x}" y1="118" x2="{x}" y2="132"/>' for x in (68, 180)))
    return out


def _rtl() -> str:
    lines = ["module counter(", "  input clk, reset,", "  output reg [7:0] count);",
             "always @(posedge clk)", "  if (reset) count <= 0;", "  else count <= count + 1;", "endmodule"]
    out = ('<rect class="d-sheet" x="14" y="26" width="232" height="164"/>'
           '<rect class="d-bar" x="14" y="26" width="232" height="14"/>'
           '<text class="d-s on-bar" x="22" y="36">counter.v</text>')
    for i, t in enumerate(lines):
        y = 60 + i * 18
        out += (f'<text class="code d-ln" x="32" y="{y}" text-anchor="end">{i + 1}</text>'
                f'<text class="code" x="40" y="{y}" xml:space="preserve">{esc(t)}</text>')
    out += '<text class="d-s" x="130" y="210" text-anchor="middle">一個每一拍加 1 的計數器</text>'
    return out


def _wave() -> str:
    x0, w = 74, 24
    clk = f"M{x0},70 " + "".join(f"L{x0 + i * w},70 L{x0 + i * w},50 L{x0 + i * w + w / 2},50 L{x0 + i * w + w / 2},70 "
                                 for i in range(7))
    rst = f"M{x0},96 L{x0 + w * 1.2},96 L{x0 + w * 1.2},116 L{x0 + 7 * w},116"
    bus = ""
    vals = ["?", "0", "1", "2", "3", "4"]
    for i, v in enumerate(vals):
        a = x0 if i == 0 else x0 + w * 1.2 + (i - 1) * w
        b = x0 + w * 1.2 + i * w if i < len(vals) - 1 else x0 + 7 * w
        bus += (f'<path class="wave" d="M{a + 3},138 L{a},148 L{a + 3},158 L{b - 3},158 L{b},148 L{b - 3},138 Z"/>'
                f'<text class="code" x="{(a + b) / 2}" y="152" text-anchor="middle">{v}</text>')
    return ('<rect class="d-sheet" x="14" y="26" width="232" height="176"/>'
            '<text class="code d-ln" x="64" y="64" text-anchor="end">clk</text>'
            '<text class="code d-ln" x="64" y="110" text-anchor="end">reset</text>'
            '<text class="code d-ln" x="64" y="152" text-anchor="end">count</text>'
            f'<path class="wave draw" d="{clk}"/><path class="wave draw" d="{rst}"/>{bus}'
            '<line class="rule thin" x1="24" y1="172" x2="236" y2="172"/>'
            '<text class="d-t" x="30" y="190">預期：0、1、2、3、4</text>'
            '<text class="d-t ck" x="230" y="190" text-anchor="end">一致 ✓</text>')


def _gates() -> str:
    def and_g(x, y):
        return f'<path class="gate" d="M{x},{y} L{x + 12},{y} A12,12 0 0 1 {x + 12},{y + 24} L{x},{y + 24} Z"/>'

    def xor_g(x, y):
        return (f'<path class="gate" d="M{x},{y} Q{x + 22},{y} {x + 28},{y + 12} Q{x + 22},{y + 24} {x},{y + 24} '
                f'Q{x + 8},{y + 12} {x},{y} Z"/><path class="gate-x" d="M{x - 5},{y} Q{x + 3},{y + 12} {x - 5},{y + 24}"/>')

    def dff(x, y):
        return (f'<rect class="blk-d" x="{x}" y="{y}" width="34" height="34"/>'
                f'<text class="code" x="{x + 5}" y="{y + 14}">D</text><text class="code" x="{x + 22}" y="{y + 14}">Q</text>'
                f'<path class="gate-x" d="M{x},{y + 24} L{x + 6},{y + 28} L{x},{y + 32}"/>')
    out = '<rect class="d-sheet" x="14" y="18" width="232" height="196"/>'
    rows = (34, 94, 154)
    for i, y in enumerate(rows):
        out += xor_g(60, y) + dff(170, y - 4)
        out += (f'<path class="wire-d" d="M88,{y + 12} L170,{y + 6}"/>'
                f'<path class="wire-d" d="M204,{y + 6} L230,{y + 6}"/>'
                f'<path class="wire-d" d="M34,{y + 6} L60,{y + 6} M34,{y + 18} L60,{y + 18}"/>')
        if i < len(rows) - 1:
            out += (and_g(110, y + 28)
                    + f'<path class="wire-d" d="M98,{y + 34} L110,{y + 34} M98,{y + 46} L110,{y + 46}"/>'
                    f'<circle class="dot-d" cx="98" cy="{y + 34}" r="1.6"/><circle class="dot-d" cx="98" cy="{y + 46}" r="1.6"/>'
                    f'<path class="wire-d" d="M134,{y + 40} L146,{y + 40} L146,{y + 56} L46,{y + 56} L46,{y + 78} L60,{y + 78}"/>')
    out += ('<line class="wire-d d-dash" x1="160" y1="206" x2="160" y2="40"/>'
            '<text class="code d-ln" x="156" y="206" text-anchor="end">clk</text>')
    return out


def _cells(seed: int = 7):
    """擺放好的標準元件：固定亂數，每次建置畫出來都一樣。"""
    rows, x_state = [], seed
    for r in range(15):
        y = 30 + r * 11
        x = 112 if r < 11 else 34
        while x < 222:
            x_state = (x_state * 1103515245 + 12345) % 2 ** 31
            w = 5 + x_state % 9
            if x + w > 224:
                break
            rows.append((x, y, w))
            x += w + 1
    return rows


def _place() -> str:
    pads = "".join(f'<rect class="pad-d" x="{x}" y="16" width="8" height="6"/><rect class="pad-d" x="{x}" y="208" width="8" height="6"/>'
                   for x in range(36, 226, 18))
    pads += "".join(f'<rect class="pad-d" x="20" y="{y}" width="6" height="8"/><rect class="pad-d" x="234" y="{y}" width="6" height="8"/>'
                    for y in range(32, 206, 18))
    macros = ('<rect class="macro" x="34" y="30" width="70" height="56"/><rect class="macro" x="34" y="92" width="70" height="56"/>'
              '<text class="d-s on-macro" x="69" y="62" text-anchor="middle">記憶體</text>'
              '<text class="d-s on-macro" x="69" y="124" text-anchor="middle">記憶體</text>')
    cells = "".join(f'<rect class="d-cell" x="{x}" y="{y}" width="{w}" height="8" style="--d:{(i % 40) * 0.02:.2f}s"/>'
                    for i, (x, y, w) in enumerate(_cells()))
    return ('<rect class="die-o" x="26" y="22" width="208" height="186"/>' + pads + macros
            + f'<g class="cells">{cells}</g>')


def _route() -> str:
    out = ""
    for i, y in enumerate(range(39, 200, 11)):
        x0 = 112 if y < 150 else 34
        out += f'<line class="metal" x1="{x0}" y1="{y}" x2="{224 - (i * 13) % 30}" y2="{y}" style="--d:{i * 0.06:.2f}s"/>'
    for i, x in enumerate(range(118, 224, 9)):
        y0 = 30 + (i * 23) % 40
        out += f'<line class="metal v" x1="{x}" y1="{y0}" x2="{x}" y2="{150 + (i * 17) % 50}" style="--d:{0.4 + i * 0.05:.2f}s"/>'
    for i, x in enumerate(range(44, 104, 12)):
        out += f'<line class="metal v" x1="{x}" y1="150" x2="{x}" y2="200" style="--d:{0.8 + i * 0.05:.2f}s"/>'
    vias = "".join(f'<rect class="via" x="{x - 1.5}" y="{y - 1.5}" width="3" height="3"/>'
                   for x, y in ((118, 61), (145, 83), (172, 105), (199, 50), (127, 127), (208, 138), (56, 171), (92, 182)))
    return out + vias


def _crit() -> str:
    path = "M118,39 L118,61 L145,61 L145,83 L172,83 L172,105 L199,105 L199,138 L208,138"
    return (f'<path class="crit" d="{path}"/><circle class="crit-end" cx="118" cy="39" r="3"/>'
            '<circle class="crit-end" cx="208" cy="138" r="3"/>'
            '<rect class="note-box" x="118" y="160" width="112" height="44"/>'
            '<text class="d-t" x="124" y="176">最慢的一條路</text>'
            '<text class="d-s" x="124" y="194">要在一拍之內跑完</text>')


def _tapeout() -> str:
    names = ["主動區", "閘極", "接觸孔", "第一層金屬"]
    pats = [
        '<rect x="12" y="12" width="40" height="18"/><rect x="70" y="12" width="40" height="18"/><rect x="12" y="38" width="98" height="10"/>',
        '<rect x="28" y="6" width="8" height="46"/><rect x="86" y="6" width="8" height="46"/><rect x="56" y="6" width="8" height="46"/>',
        "".join(f'<rect x="{x}" y="{y}" width="6" height="6"/>' for x in (16, 44, 74, 102) for y in (18, 40)),
        '<rect x="10" y="14" width="104" height="8"/><rect x="10" y="36" width="60" height="8"/><rect x="80" y="36" width="34" height="8"/>',
    ]
    out = ""
    for i, (name, pat) in enumerate(zip(names, pats)):
        x, y = 14 + i * 12, 22 + i * 40
        out += (f'<g class="layer" style="--d:{i * 0.15:.2f}s"><rect class="d-sheet" x="{x}" y="{y}" width="124" height="58"/>'
                f'<g class="chrome-d" transform="translate({x} {y})">{pat}</g>'
                f'<text class="d-s" x="{x + 132}" y="{y + 34}">{esc(name)}</text></g>')
    out += ('<text class="d-t" x="22" y="210">一層一個圖形，整套存成一個檔案</text>'
            '<text class="d-s" x="22" y="224">交給光罩廠與晶圓廠</text>')
    return out


def view(final: int) -> str:
    f = final
    out = (_g(_spec(), 0, 1, f) + _g(_arch(), 1, 2, f) + _g(_rtl(), 2, 3, f) + _g(_wave(), 3, 4, f)
           + _g(_gates(), 4, 5, f)
           + _g(_place(), 5, 8, f, "placed") + _g(_route(), 6, 8, f, "routed") + _g(_crit(), 7, 8, f, "timing")
           + _g(_tapeout(), 8, None, f, "tapeout"))
    return _svg(out, "這一層的設計長什麼樣", "sx-design")
