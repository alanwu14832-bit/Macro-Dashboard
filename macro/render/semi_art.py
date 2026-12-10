"""半導體頁的圖：等角的機台（墨線＋紙色）與平面的晶圓剖面（材料上色）。

全部是原生 SVG 字串，沒有圖檔、沒有函式庫。兩條規矩：

- **機台用等角、剖面用平面**（2026-12-10 使用者看過兩種示意後選的混合）。機台回答「機器長什麼
  樣、晶圓在裡面怎麼動」，剖面回答「晶圓表面被改變了什麼」。
- **顏色只給材料與能量**（矽、氧化層、光阻、光、電漿…，`semi.css` 的 `--m-*`）。機台本體一律
  紙色加墨線：站上的紅、藍、黃、綠各有固定語意，不借來畫圖。

元素上的 `data-a`／`data-z` 是「第幾步出現／第幾步消失（不含）」，由 `semi.js` 依目前步驟
加上 `.on`；沒有 JS 時伺服器端已經把最後一步的樣子標成 `.on`。
"""
from __future__ import annotations

import math

from .html import esc

KX, KY = 0.9, 0.42                     # 等角投影：x 往右下、y 往左下、z 往上
RX, RY = KX * math.sqrt(2), KY * math.sqrt(2)   # 地面上的圓投影成橢圓的兩個半徑
OX, OY = 130, 150                      # 世界原點落在畫面上的位置（viewBox 260×230）
VIEW = "0 0 260 230"


def P(x: float, y: float, z: float = 0.0) -> tuple[float, float]:
    return (round(OX + (x - y) * KX, 1), round(OY + (x + y) * KY - z, 1))


def _pts(points) -> str:
    return " ".join(f"{a},{b}" for a, b in points)


def _attrs(a: int | None = None, z: int | None = None) -> str:
    """data-a／data-z，以及沒有 JS 時的預設狀態（最後一步）。"""
    if a is None and z is None:
        return ""
    out = ""
    if a is not None:
        out += f' data-a="{a}"'
    if z is not None:
        out += f' data-z="{z}"'
    return out


def _on(a: int | None, z: int | None, final: int) -> str:
    start = 0 if a is None else a
    return " on" if start <= final and (z is None or final < z) else ""


def poly(points, cls: str, extra: str = "") -> str:
    return f'<polygon class="{cls}" points="{_pts(points)}"{extra}/>'


def box(x, y, z, w, d, h, cls: str = "k", extra: str = "") -> str:
    top = [P(x, y, z + h), P(x + w, y, z + h), P(x + w, y + d, z + h), P(x, y + d, z + h)]
    left = [P(x, y + d, z + h), P(x + w, y + d, z + h), P(x + w, y + d, z), P(x, y + d, z)]
    right = [P(x + w, y, z + h), P(x + w, y + d, z + h), P(x + w, y + d, z), P(x + w, y, z)]
    return (f'<g class="{cls}"{extra}>' + poly(left, "f-l") + poly(right, "f-r")
            + poly(top, "f-t") + "</g>")


def disc(x, y, z, r, cls: str, extra: str = "") -> str:
    cx, cy = P(x, y, z)
    return (f'<ellipse class="{cls}" cx="{cx}" cy="{cy}" rx="{r * RX:.1f}" '
            f'ry="{r * RY:.1f}"{extra}/>')


def cyl(x, y, z, r, h, cls: str = "k", extra: str = "") -> str:
    cx, cy0 = P(x, y, z)
    _, cy1 = P(x, y, z + h)
    rx, ry = r * RX, r * RY
    body = (f'<path class="f-l" d="M{cx - rx:.1f},{cy1} L{cx - rx:.1f},{cy0} '
            f'A{rx:.1f},{ry:.1f} 0 0 0 {cx + rx:.1f},{cy0} L{cx + rx:.1f},{cy1} Z"/>')
    top = f'<ellipse class="f-t" cx="{cx}" cy="{cy1}" rx="{rx:.1f}" ry="{ry:.1f}"/>'
    return f'<g class="{cls}"{extra}>{body}{top}</g>'


def plane(x, y, z, inner: str, extra: str = "") -> str:
    """把內容畫在高度 z 的水平面上：內容用平面座標寫，轉動、縮放都在平面裡做。"""
    cx, cy = P(x, y, z)
    return (f'<g transform="matrix({KX} {KY} {-KX} {KY} {cx} {cy})"{extra}>{inner}</g>')


def E(r: float, z: float, side: str = "R", x: float = 0, y: float = 0) -> tuple[float, float]:
    """以 (x, y) 為軸、半徑 r 的圓柱在高度 z 的左緣或右緣——零件名的引線要指在輪廓上。"""
    cx, cy = P(x, y, z)
    return (round(cx + (r * RX if side == "R" else -r * RX), 1), cy)


def label(text: str, at: tuple[float, float], to: tuple[float, float],
          anchor: str = "") -> str:
    """機台上的零件名：一條細引線加字。手機上圖太小，這些字會收掉（零件名寫在說明裡）。

    物件在字的右邊時字靠右對齊，引線才不會從字中間穿過去。
    """
    tx, ty = to
    anchor = anchor or ("end" if at[0] > tx else "start")
    gap = 3 if anchor == "start" else -3
    return (f'<g class="lb"><line x1="{at[0]}" y1="{at[1]}" x2="{tx}" y2="{ty - 3.5}"/>'
            f'<circle cx="{at[0]}" cy="{at[1]}" r="1.4"/>'
            f'<text x="{tx + gap}" y="{ty}" text-anchor="{anchor}">{esc(text)}</text></g>')


def _svg(inner: str, title: str, cls: str = "") -> str:
    return (f'<svg class="sx-svg {cls}" viewBox="{VIEW}" role="img" '
            f'aria-label="{esc(title)}">{inner}</svg>')


# ------------------------------------------------------------------ 機台 ----

def _wafer(z: float, r: float = 36) -> str:
    return cyl(0, 0, z, r, 2, "wf")


def scene_wafer() -> str:
    grid = "".join(f'<line x1="{u}" y1="-60" x2="{u}" y2="60"/><line x1="-60" y1="{u}" x2="60" y2="{u}"/>'
                   for u in range(-52, 53, 13))
    art = (cyl(0, 0, 0, 62, 3, "wf")
           + '<clipPath id="sx-wfc"><circle r="61"/></clipPath>'
           + plane(0, 0, 3, f'<g class="dies" clip-path="url(#sx-wfc)">{grid}</g>'))
    a, b = P(-62, 62, 0), P(62, -62, 0)
    dim = (f'<g class="dim"><line x1="{a[0]}" y1="{a[1] + 46}" x2="{b[0]}" y2="{b[1] + 46}"/>'
           f'<line x1="{a[0]}" y1="{a[1] + 41}" x2="{a[0]}" y2="{a[1] + 51}"/>'
           f'<line x1="{b[0]}" y1="{b[1] + 41}" x2="{b[0]}" y2="{b[1] + 51}"/>'
           f'<text x="{OX}" y="{a[1] + 62}" text-anchor="middle">直徑 300 毫米（12 吋）</text></g>')
    return art + dim + label("每一格是一顆晶片", P(26, -26, 3), (188, 78))


def scene_furnace() -> str:
    boat = "".join(disc(0, 0, 38 + i * 8, 18, "wf-s") for i in range(9))
    bands = ""
    for z in (48, 68, 88, 108):
        cx, cy = P(0, 0, z)
        rx, ry = 29 * RX, 29 * RY
        bands += (f'<path class="heat" d="M{cx - rx:.1f},{cy} A{rx:.1f},{ry:.1f} 0 0 0 '
                  f'{cx + rx:.1f},{cy}"/>')
    top = P(0, 0, 124)
    gas = (f'<g class="gasline"><line x1="{top[0]}" y1="{top[1] - 20}" x2="{top[0]}" y2="{top[1] - 3}"/>'
           f'<path d="M{top[0] - 4},{top[1] - 8} L{top[0]},{top[1] - 2} L{top[0] + 4},{top[1] - 8}"/></g>')
    return (box(-45, -45, 0, 90, 90, 26)
            + cyl(0, 0, 26, 20, 6)
            + f'<g class="boat">{boat}</g>'
            + cyl(0, 0, 30, 27, 94, "glass")
            + bands + gas
            + label("氧氣", (top[0], top[1] - 18), (150, 14))
            + label("石英管", E(27, 104), (192, 52))
            + label("加熱線圈", E(29, 68), (192, 100))
            + label("晶舟", E(18, 62, "L"), (72, 58)))


def _chamber(kind: str) -> str:
    """沉積與蝕刻長得像：下面是放晶圓的座，上面是噴氣盤（或上電極），中間是氣體或電漿。"""
    lower = box(-50, -50, 0, 100, 100, 32) + cyl(0, 0, 32, 40, 6) + _wafer(38, 34)
    if kind == "cvd":
        dots = ""
        for i, (dx, dy) in enumerate([(-20, -8), (-6, 14), (10, -16), (22, 6), (-12, -22),
                                      (2, 0), (16, 20), (-24, 12), (6, -6)]):
            cx, cy = P(dx, dy, 86)
            dots += f'<circle class="gas" cx="{cx}" cy="{cy}" r="1.8" style="--d:{i * 0.17:.2f}s"/>'
        middle = (disc(0, 0, 40.5, 34, "film m-poly sx-el", ' data-a="2" data-z="3"')
                  + disc(0, 0, 40.5, 34, "film m-ild sx-el", ' data-a="9" data-z="10"')
                  + dots)
        top_name, mid_name, low_name = "噴氣盤", "反應氣體", "晶圓座"
    else:
        middle = "".join(disc(0, 0, z, 34 - i * 2, "plasma", f' style="--d:{i * 0.3:.1f}s"')
                         for i, z in enumerate((50, 62, 74)))
        ions = ""
        for i, (dx, dy) in enumerate([(-18, -6), (0, 10), (16, -10), (-6, -18), (10, 18)]):
            a, b = P(dx, dy, 60), P(dx, dy, 44)
            ions += (f'<line class="ion" x1="{a[0]}" y1="{a[1]}" x2="{b[0]}" y2="{b[1]}" '
                     f'style="--d:{i * 0.22:.2f}s"/>')
        middle += ions
        top_name, mid_name, low_name = "上電極", "電漿", "下電極"
    upper = cyl(0, 0, 88, 40, 8) + cyl(0, 0, 96, 5, 22)
    wall = cyl(0, 0, 38, 47, 50, "glass thin")
    return (lower + middle + wall + upper
            + label(top_name, E(40, 92), (204, 40))
            + label(mid_name, (164, 84), (208, 92))
            + label(low_name, E(40, 35, "L"), (62, 62)))


def scene_cvd() -> str:
    return _chamber("cvd")


def scene_etch() -> str:
    return _chamber("etch")


def scene_spin() -> str:
    swirl = ('<g class="spin"><path class="swirl" d="M-30,0 A30,30 0 0 1 0,-30"/>'
             '<path class="swirl" d="M30,0 A30,30 0 0 1 0,30"/>'
             '<circle class="fluid f-pr sx-el" r="38" data-a="3" data-z="4"/>'
             '<circle class="fluid f-dev sx-el" r="38" data-a="5" data-z="6"/></g>')
    tip = P(0, 0, 62)
    drop = (f'<ellipse class="drop d-pr sx-el" data-a="3" data-z="4" cx="{tip[0]}" cy="{tip[1]}" rx="2" ry="3"/>'
            f'<ellipse class="drop d-dev sx-el" data-a="5" data-z="6" cx="{tip[0]}" cy="{tip[1]}" rx="2" ry="3"/>')
    return (cyl(0, 0, 0, 56, 28)
            + disc(0, 0, 28, 50, "f-in")
            + cyl(0, 0, 22, 9, 14)
            + _wafer(36, 40)
            + plane(0, 0, 38.5, swirl)
            + box(-78, -8, 0, 8, 8, 84)
            + box(-78, -4, 78, 82, 6, 5)
            + cyl(0, 0, 66, 3, 12)
            + drop
            + label("噴嘴", P(0, 0, 72), (170, 34))
            + label("晶圓：高速旋轉", E(40, 38), (204, 94))
            + label("防濺杯", E(56, 14, "L"), (52, 198)))


def scene_scanner() -> str:
    dies = "".join(
        f'<rect class="die" x="{u}" y="{v}" width="12" height="12" style="--d:{i * 0.9:.1f}s"/>'
        for i, (u, v) in enumerate([(-19, -6), (-6, -6), (7, -6)]))
    stage = (box(-44, -44, 14, 88, 88, 6) + _wafer(20, 36)
             + plane(0, 0, 22.5, f'<g class="dies-x">{dies}</g>'))
    lens_b, wafer_c = P(0, 0, 58), P(0, 0, 22)
    cone = poly([(lens_b[0] - 20, lens_b[1]), (lens_b[0] + 20, lens_b[1]),
                 (wafer_c[0] + 7, wafer_c[1]), (wafer_c[0] - 7, wafer_c[1])], "uv")
    ret, lens_t = P(0, 0, 113), P(0, 0, 104)
    beam = poly([(ret[0] - 16, ret[1]), (ret[0] + 16, ret[1]),
                 (lens_t[0] + 20, lens_t[1]), (lens_t[0] - 20, lens_t[1])], "uv soft")
    pattern = plane(0, 0, 116.2, '<rect class="chrome" x="-14" y="-14" width="10" height="28"/>'
                                 '<rect class="chrome" x="2" y="-14" width="12" height="12"/>'
                                 '<rect class="chrome" x="2" y="4" width="12" height="10"/>')
    return (box(-58, -58, 0, 116, 116, 14)
            + f'<g class="stage">{stage}</g>'
            + cone
            + cyl(0, 0, 58, 20, 46)
            + beam
            + box(-24, -24, 113, 48, 48, 3, "glass")
            + pattern
            + label("光罩", P(24, -24, 116), (198, 26))
            + label("投影鏡組", E(20, 84), (198, 70))
            + label("載台：一格一格移動", P(-44, 44, 20), (30, 214), "start"))


def scene_implant() -> str:
    a, b, c = P(34, -64, 18), P(34, 14, 18), P(-50, 14, 18)
    beam = f'<polyline class="ion-beam" points="{_pts([a, b, c])}"/>'
    cx, cy = P(-52, 14, 22)
    wafer = (f'<g class="target" transform="matrix({-KX} {KY} 0 -1 {cx} {cy})">'
             '<circle class="wf-face" r="26"/><circle class="hit" r="5"/></g>')
    return (box(20, -78, 0, 28, 28, 36)
            + box(30, -50, 14, 8, 50, 8)
            + box(-58, 4, 0, 8, 20, 4)
            + wafer
            + box(-40, 10, 14, 54, 8, 8)
            + box(14, -6, 0, 40, 40, 36)
            + beam
            + label("離子源", P(48, -78, 36), (196, 44))
            + label("分析磁鐵：挑出要的離子", P(34, 34, 36), (96, 214))
            + label("晶圓", (cx - 8, cy - 22), (20, 60)))


def scene_cmp() -> str:
    marks = ('<g class="spin slow"><path class="groove" d="M-40,0 A40,40 0 0 1 0,-40"/>'
             '<path class="groove" d="M40,0 A40,40 0 0 1 0,40"/>'
             '<circle class="groove" r="24"/></g>')
    nz = P(-34, -30, 60)
    drops = "".join(f'<circle class="drop d-slurry" cx="{nz[0] + 2}" cy="{nz[1] + 6}" r="1.8" '
                    f'style="--d:{i * 0.4:.1f}s"/>' for i in range(3))
    return (box(-60, -60, 0, 120, 120, 12)
            + cyl(-4, -4, 12, 48, 8, "pad")
            + plane(-4, -4, 20.5, marks)
            + f'<line class="pipe" x1="{nz[0] - 26}" y1="{nz[1] - 16}" x2="{nz[0]}" y2="{nz[1]}"/>'
            + drops
            + f'<g class="head">{cyl(14, 14, 21, 19, 2, "wf")}{cyl(14, 14, 23, 21, 16)}'
              f'{cyl(14, 14, 39, 5, 44)}</g>'
            + box(-2, 10, 83, 70, 8, 6)
            + label("研磨液", (nz[0] - 26, nz[1] - 16), (86, 40))
            + label("研磨頭", E(21, 31, "R", 14, 14), (202, 122))
            + label("研磨墊（轉盤）", E(48, 20, "L", -4, -4), (30, 208), "start"))


def scene_loop() -> str:
    nodes = [("沉積", 130, 44), ("微影", 206, 115), ("蝕刻", 130, 186), ("研磨", 54, 115)]
    out = '<circle class="loop-ring" cx="130" cy="115" r="71"/>'
    out += '<g class="loop-dot"><circle cx="130" cy="44" r="5"/></g>'
    for name, x, y in nodes:
        out += (f'<g class="loop-node"><rect x="{x - 24}" y="{y - 14}" width="48" height="28"/>'
                f'<text x="{x}" y="{y + 4.5}" text-anchor="middle">{name}</text></g>')
    out += ('<text class="loop-mid" x="130" y="111" text-anchor="middle">同一個循環</text>'
            '<text class="loop-mid" x="130" y="128" text-anchor="middle">重複數十次</text>')
    return out


SCENES = {
    "wafer": ("一片 12 吋矽晶圓", scene_wafer),
    "furnace": ("直立式爐管", scene_furnace),
    "cvd": ("薄膜沉積腔", scene_cvd),
    "spin": ("塗佈顯影機", scene_spin),
    "scanner": ("曝光機", scene_scanner),
    "etch": ("電漿蝕刻腔", scene_etch),
    "implant": ("離子佈植機", scene_implant),
    "cmp": ("化學機械研磨機", scene_cmp),
    "loop": ("沉積、微影、蝕刻、研磨的循環", scene_loop),
}


def machine_view(steps: list[dict], final: int, title: str = "機台視角") -> str:
    """所有機台疊在同一個畫框裡，目前這一步用到的那一台才顯示。"""
    used: dict[str, list[int]] = {}
    for i, step in enumerate(steps):
        used.setdefault(step["scene"], []).append(i)
    layers = ""
    for name, indexes in used.items():
        title, draw = SCENES[name]
        on = " on" if final in indexes else ""
        layers += (f'<g class="sx-scene sc-{name}{on}" data-steps="{",".join(map(str, indexes))}" '
                   f'data-name="{esc(title)}">{draw()}</g>')
    return _svg(layers, title, "sx-machine")


# ------------------------------------------------------------------ 剖面 ----

X0, X1 = 16, 244            # 剖面的左右邊界
GX0, GX1 = 108, 152         # 閘極的左右邊界


def _rect(cls, x, y, w, h, a=None, z=None, final=0, grow=True) -> str:
    kind = " grow" if grow else ""
    return (f'<rect class="sx-el{kind} {cls}{_on(a, z, final)}" x="{x}" y="{y}" width="{w}" '
            f'height="{h}"{_attrs(a, z)}/>')


def _both_sides(cls, y, h, a, z, final, grow=True) -> str:
    return (_rect(cls, X0, y, GX0 - X0, h, a, z, final, grow)
            + _rect(cls, GX1, y, X1 - GX1, h, a, z, final, grow))


def _arrows(cls, xs, y0, y1, a, z, final) -> str:
    lines = "".join(
        f'<line x1="{x}" y1="{y0}" x2="{x}" y2="{y1}" style="--d:{i * 0.13:.2f}s"/>'
        for i, x in enumerate(xs))
    return f'<g class="sx-el {cls}{_on(a, z, final)}"{_attrs(a, z)}>{lines}</g>'


def _text(text, x, y, a, final, cls="") -> str:
    return (f'<text class="sx-el sx-t {cls}{_on(a, None, final)}" x="{x}" y="{y}" '
            f'text-anchor="middle"{_attrs(a)}>{esc(text)}</text>')


def cross_section(final: int) -> str:
    """一顆平面電晶體的剖面，十二個狀態（第 0 步到第 11 步）。

    步驟：0 裸晶圓、1 氧化、2 沉積多晶矽、3 塗光阻、4 曝光、5 顯影、6 蝕刻、7 去光阻、
    8 離子佈植、9 沉積介電層、10 研磨、11 接觸與金屬。
    """
    f = final
    full = X1 - X0
    out = ""
    # 矽基板與摻雜區
    out += f'<rect class="m-si" x="{X0}" y="150" width="{full}" height="64"/>'
    out += _rect("m-dope", 52, 150, GX0 - 52, 20, 8, None, f, grow=False)
    out += _rect("m-dope", GX1, 150, 208 - GX1, 20, 8, None, f, grow=False)
    # 介電層（先畫，閘極疊在它上面）
    out += _rect("m-ild", X0, 84, full, 66, 9, None, f)
    bump = (f'M{X0},84 L{GX0 - 14},84 Q{GX0 - 8},84 {GX0 - 6},74 L{GX0 - 4},60 Q{GX0 - 2},54 {GX0 + 6},54 '
            f'L{GX1 - 6},54 Q{GX1 + 2},54 {GX1 + 4},60 L{GX1 + 6},74 Q{GX1 + 8},84 {GX1 + 14},84 '
            f'L{X1},84 L{X1},70 L{X0},70 Z')
    out += f'<path class="sx-el m-ild{_on(9, 10, f)}" d="{bump}"{_attrs(9, 10)}/>'
    out += (f'<rect class="sx-el m-ild{_on(9, 10, f)}" x="{X0}" y="70" width="{full}" height="14"'
            f'{_attrs(9, 10)}/>')
    # 閘極氧化層、多晶矽、光阻：閘極底下的留到最後，兩側的在蝕刻時消失
    out += _rect("m-ox", GX0, 145, GX1 - GX0, 5, 1, None, f)
    out += _both_sides("m-ox", 145, 5, 1, 6, f)
    out += _rect("m-poly", GX0, 119, GX1 - GX0, 26, 2, None, f)
    out += _both_sides("m-poly", 119, 26, 2, 6, f)
    out += _rect("m-pr", GX0, 103, GX1 - GX0, 16, 3, 7, f)
    out += _both_sides("m-pr", 103, 16, 3, 5, f)
    out += _both_sides("m-prx", 103, 16, 4, 5, f, grow=False)
    # 光罩與光（只在曝光那一步）
    out += (f'<g class="sx-el{_on(4, 5, f)}"{_attrs(4, 5)}>'
            f'<rect class="uv soft" x="{X0}" y="12" width="{full}" height="24"/>'
            f'<rect class="glass" x="{X0}" y="36" width="{full}" height="6"/>'
            f'<rect class="chrome" x="{GX0}" y="42" width="{GX1 - GX0}" height="7"/>'
            f'<rect class="uv" x="{X0}" y="42" width="{GX0 - X0}" height="61"/>'
            f'<rect class="uv" x="{GX1}" y="42" width="{X1 - GX1}" height="61"/>'
            f'<text class="sx-t" x="{X1 - 4}" y="31" text-anchor="end">光罩</text></g>')
    # 顯影液、電漿、離子
    out += _arrows("rain dev", range(28, 240, 24), 62, 98, 5, 6, f)
    out += _arrows("rain plasma-x", range(28, 240, 24), 50, 96, 6, 8, f)
    out += _arrows("rain ion-x", range(28, 240, 16), 44, 140, 8, 9, f)
    # 研磨頭的墊子（只在研磨那一步）
    out += (f'<g class="sx-el polish{_on(10, 11, f)}"{_attrs(10, 11)}>'
            f'<rect class="pad-x" x="{X0}" y="62" width="{full}" height="20"/>'
            f'<text class="sx-t" x="130" y="76" text-anchor="middle">研磨墊</text></g>')
    # 接觸孔（鎢）與第一層金屬（銅）
    for x, bottom in ((72, 150), (123, 119), (174, 150)):
        out += _rect("m-w", x, 84, 14, bottom - 84, 11, None, f)
    for x, w in ((56, 46), (112, 36), (158, 46)):
        out += _rect("m-cu", x, 68, w, 16, 11, None, f)
    # 名稱
    out += _text("矽基板", 130, 198, None, f)
    out += _text("源極", 80, 164, 8, f)
    out += _text("汲極", 180, 164, 8, f)
    out += _text("閘極", 130, 136, 7, f)
    scale = (f'<g class="dim sx-el{_on(7, None, f)}" data-a="7"><line x1="{GX0}" y1="222" x2="{GX1}" y2="222"/>'
             f'<line x1="{GX0}" y1="219" x2="{GX0}" y2="225"/><line x1="{GX1}" y1="219" x2="{GX1}" y2="225"/>'
             f'<text x="{GX1 + 6}" y="226">閘極寬度：數十奈米</text></g>')
    return _svg(out + scale, "晶圓剖面視角", "sx-section")


LEGEND = [
    ("m-si", "矽", 0, None), ("m-ox", "氧化層", 1, None), ("m-poly", "多晶矽", 2, None),
    ("m-pr", "光阻", 3, 7), ("m-prx", "曝光後的光阻", 4, 5), ("m-dope", "摻雜區", 8, None),
    ("m-ild", "介電層", 9, None), ("m-w", "鎢", 11, None), ("m-cu", "銅", 11, None),
]


def legend(final: int) -> str:
    items = "".join(
        f'<li class="sx-el{_on(a, z, final)}"{_attrs(a, z)}><i class="{cls}"></i>{esc(name)}</li>'
        for cls, name, a, z in LEGEND)
    return f'<ul class="sx-legend" aria-label="材料圖例">{items}</ul>'


# ------------------------------------------------------- 三種電晶體結構 ----

def transistor_types() -> str:
    """平面、鰭式、環繞閘極：順著電流方向看過去的剖面。粗線是閘極控制得到的通道表面。"""
    def panel(k: int, title: str, sub: str, inner: str) -> str:
        return (f'<g transform="translate({10 + k * 200} 0)">'
                '<rect class="m-si" x="10" y="120" width="160" height="40"/>'
                f'{inner}'
                f'<text class="tt-h" x="90" y="178" text-anchor="middle">{esc(title)}</text>'
                f'<text class="tt-s" x="90" y="193" text-anchor="middle">{esc(sub)}</text></g>')

    sti = ('<rect class="m-ox" x="10" y="104" width="70" height="16"/>'
           '<rect class="m-ox" x="100" y="104" width="70" height="16"/>')
    planar = ('<rect class="m-ox" x="50" y="116" width="80" height="4"/>'
              '<rect class="m-poly" x="50" y="76" width="80" height="40"/>'
              '<path class="chan" d="M50,120 L130,120"/>'
              '<text class="sx-t" x="90" y="100" text-anchor="middle">閘極</text>')
    fin = (sti + '<rect class="m-poly" x="50" y="50" width="80" height="54"/>'
           '<rect class="m-si" x="80" y="70" width="20" height="50"/>'
           '<path class="chan" d="M80,104 L80,70 L100,70 L100,104"/>'
           '<text class="sx-t" x="90" y="64" text-anchor="middle">閘極</text>')
    sheets = "".join(f'<rect class="m-si chan-box" x="68" y="{y}" width="44" height="9"/>'
                     for y in (52, 70, 88))
    gaa = (sti + '<rect class="m-si" x="80" y="104" width="20" height="16"/>'
           '<rect class="m-poly" x="50" y="34" width="80" height="70"/>'
           + sheets + '<text class="sx-t" x="90" y="46" text-anchor="middle">閘極</text>')
    inner = (panel(0, "平面", "閘極管住通道的 1 面", planar)
             + panel(1, "鰭式（FinFET）", "閘極包住 3 面", fin)
             + panel(2, "環繞閘極（GAA）", "閘極包住 4 面", gaa))
    return ('<figure class="sm-fig"><svg class="tt-svg" viewBox="0 0 600 200" role="img" '
            'aria-label="平面、鰭式、環繞閘極三種電晶體的剖面比較">'
            f'{inner}</svg><figcaption>順著電流方向看過去的剖面。粗線是閘極控制得到的通道表面：'
            '包住的面越多，越關得住電流。</figcaption></figure>')


# ------------------------------------------------ 總覽頁：晶片在每一站的樣子 ----

def _blocks(blocks, cls: str = "blk") -> str:
    return "".join(
        f'<rect class="{c} {cls}" x="{x}" y="{y}" width="{w}" height="{h}" style="--d:{i * 0.14:.2f}s"/>'
        for i, (x, y, w, h, c) in enumerate(blocks))


FLOORPLAN = [(-40, -40, 34, 30, "m-prx"), (-2, -40, 42, 18, "m-dope"), (-2, -18, 18, 26, "m-poly"),
             (20, -18, 20, 26, "m-ox"), (-40, -6, 34, 46, "m-ox"), (-2, 12, 42, 28, "m-cu")]


def scene_blueprint() -> str:
    return (box(-52, -52, 0, 104, 104, 2)
            + plane(0, 0, 2.3, _blocks(FLOORPLAN))
            + label("每一塊是一個功能區", P(20, -31, 2), (176, 62))
            + label("電路佈局（設計檔）", P(-52, 52, 2), (30, 214), "start"))


def scene_maskset() -> str:
    patterns = [
        [(-30, -30, 24, 60), (2, -30, 28, 22), (2, 2, 28, 28)],
        [(-30, -30, 60, 14), (-30, -8, 14, 38), (-8, 4, 38, 26)],
        [(-30, -30, 18, 18), (-4, -30, 34, 34), (-30, -4, 18, 34), (-4, 12, 34, 18)],
    ]
    out = ""
    for i, z in enumerate((4, 34, 64)):
        rects = "".join(f'<rect class="chrome" x="{x}" y="{y}" width="{w}" height="{h}"/>'
                        for x, y, w, h in patterns[i])
        out += (f'<g class="plate" style="--d:{i * 0.25:.2f}s">'
                + box(-40, -40, z, 80, 80, 3, "glass") + plane(0, 0, z + 3.3, rects) + "</g>")
    return (out
            + label("一層電路一張光罩", P(40, -40, 67), (170, 30))
            + label("石英玻璃板", P(-40, 40, 6), (30, 212), "start"))


def scene_die() -> str:
    grid = "".join(f'<line x1="{u}" y1="-54" x2="{u}" y2="54"/><line x1="-54" y1="{u}" x2="54" y2="{u}"/>'
                   for u in (-18, 18))
    small = [(x * 0.42, y * 0.42, w * 0.42, h * 0.42, c) for x, y, w, h, c in FLOORPLAN]
    a, b = P(-17, 17, 2), P(17, -17, 2)
    guides = (f'<line class="guide" x1="{a[0]}" y1="{a[1]}" x2="{a[0]}" y2="{a[1] - 30}"/>'
              f'<line class="guide" x1="{b[0]}" y1="{b[1]}" x2="{b[0]}" y2="{b[1] - 30}"/>')
    return (box(-54, -54, 0, 108, 108, 2, "wf")
            + plane(0, 0, 2.2, f'<g class="dies">{grid}</g><rect class="f-in" x="-17" y="-17" width="34" height="34"/>')
            + guides
            + f'<g class="lift">{box(-17, -17, 32, 34, 34, 3, "wf")}{plane(0, 0, 35.3, _blocks(small, ""))}</g>'
            + label("晶粒：一顆裸晶片", P(17, -17, 34), (168, 56))
            + label("切割道", P(-18, 54, 2), (30, 212), "start"))


def scene_package() -> str:
    return (box(-48, -48, 0, 96, 96, 5, "sub")
            + box(-20, -20, 5, 40, 40, 4, "wf")
            + f'<g class="cap">{box(-38, -38, 5, 76, 76, 13, "glass")}</g>'
            + label("封膠", P(38, -38, 18), (190, 66))
            + label("晶粒", P(20, -20, 9), (196, 104))
            + label("載板", P(-48, 48, 3), (30, 212), "start"))


def scene_board() -> str:
    traces = ('<path class="trace" d="M-22,-10 L-50,-10 M-22,6 L-44,6 L-44,36 M22,-6 L40,-6 L40,-22 '
              'M0,22 L0,48 M12,22 L12,36 L32,36 M-10,-22 L-10,-50"/>')
    return (box(-62, -62, 0, 124, 124, 4, "sub")
            + plane(0, 0, 4.2, traces)
            + box(34, -44, 4, 12, 22, 5)
            + box(-52, 30, 4, 20, 12, 4)
            + box(28, 30, 4, 10, 10, 7)
            + box(-22, -22, 4, 44, 44, 7, "chip")
            + label("封裝好的晶片", P(22, -22, 11), (176, 70))
            + label("電路板", P(-62, 62, 2), (30, 214), "start"))


SCENES.update({
    "blueprint": ("設計檔", scene_blueprint),
    "maskset": ("一套光罩", scene_maskset),
    "die": ("切下來的晶粒", scene_die),
    "package": ("封裝好的晶片", scene_package),
    "board": ("裝上電路板", scene_board),
})
