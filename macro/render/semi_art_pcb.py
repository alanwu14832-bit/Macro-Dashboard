"""半導體頁的圖｜電路板：從玻纖布、銅箔基板到一片多層電路板。

畫法跟 `semi_art.py` 同一套（機台用等角、剖面用平面、顏色只給材料），工具函式也從那裡拿。

剖面的十二個狀態（第 0 步到第 11 步）跟 `pages/semi_pcb.STEPS` 的索引是同一套編號：
0 玻纖布、1 含浸成膠片、2 熱壓成銅箔基板、3 內層壓乾膜與曝光、4 顯影蝕刻去膜、5 壓合、
6 鑽孔、7 鍍銅、8 外層線路、9 防焊、10 表面處理、11 電測。
第 0–2 步在銅箔基板廠，第 3 步起在電路板廠。
"""
from __future__ import annotations

import math

from .html import esc
from .semi_art import (E, P, SCENES, _attrs, _on, _svg, box, cyl, disc, label, plane, poly)

# ------------------------------------------------------------------ 機台 ----


def _hull(points):
    """凸包（單調鏈）：把兩個端面的點包成一個側面。"""
    pts = sorted(set(points))
    if len(pts) < 3:
        return pts

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lower, upper = [], []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


def roll(x: float, y0: float, y1: float, z: float, r: float, cls: str = "k") -> str:
    """沿 y 軸躺著的圓筒（布捲、滾輪）：側面加靠近觀者那一端的端面。"""
    def ring(y):
        return [P(x + r * math.cos(t / 24 * math.tau), y, z + r * math.sin(t / 24 * math.tau))
                for t in range(24)]
    side = poly(_hull(ring(y0) + ring(y1)), "f-l")
    end = poly(ring(y1), "f-t")
    return f'<g class="{cls}">{side}{end}</g>'


def _weave(w: float = 44, step: float = 6) -> str:
    """玻纖布的織紋：經紗與緯紗交錯的細線。"""
    out = "".join(f'<line x1="{-w}" y1="{v}" x2="{w}" y2="{v}"/>' for v in _rng(-w, w, step))
    out += "".join(f'<line x1="{u}" y1="{-w}" x2="{u}" y2="{w}"/>' for u in _rng(-w, w, step))
    return f'<g class="weave">{out}</g>'


def _rng(a: float, b: float, step: float):
    v = a + step / 2
    while v < b:
        yield round(v, 1)
        v += step


def scene_cloth() -> str:
    sheet = box(-20, -46, 0, 84, 92, 1.5, "fiber")
    return (roll(-34, -50, 50, 14, 14, "fiber")
            + sheet
            + plane(22, 0, 1.6, _weave(40))
            + label("玻纖布：玻璃纖維紗織成的布", P(40, -30, 2), (176, 70))
            + label("布捲", P(-34, 50, 2), (26, 200), "start"))


def scene_treater() -> str:
    resin = plane(-35, 0, 22.2, '<rect class="resin-top" x="-23" y="-38" width="46" height="76"/>')
    heat = ""
    for z in (36, 56, 76):
        a, b = P(16, 40, z), P(56, 40, z)
        heat += f'<line class="heat" x1="{a[0]}" y1="{a[1]}" x2="{b[0]}" y2="{b[1]}"/>'
    s0, s1, s2, s3 = P(-70, 0, 34), P(-35, 0, 10), P(0, 0, 34), P(36, 0, 100)
    path = (f'<path class="web" d="M{s0[0]},{s0[1]} L{s1[0]},{s1[1]} L{s2[0]},{s2[1]} L{s3[0]},{s3[1]}"/>')
    return (box(-60, -40, 0, 50, 80, 22)
            + resin
            + path
            + box(16, -40, 0, 40, 80, 96, "k shell")
            + heat
            + label("樹脂槽：布從裡面穿過去", P(-60, 40, 20), (24, 196), "start")
            + label("烘箱：烘到半乾，成了膠片", P(56, -40, 90), (214, 30)))


def _stack(z0: float, n: int = 5) -> str:
    out = ""
    z = z0
    for i in range(n):
        cls, h = ("cu", 1.6) if i % 2 == 0 else ("resin", 3)
        out += box(-40, -40, z, 80, 80, h, cls)
        z += h
    return out


def scene_hotpress() -> str:
    heat = ""
    for z in (6, 54):
        a, b = P(-52, 52, z), P(52, 52, z)
        heat += f'<line class="heat" x1="{a[0]}" y1="{a[1]}" x2="{b[0]}" y2="{b[1]}"/>'
    return (box(-56, -56, 0, 112, 112, 12)
            + _stack(12)
            + f'<g class="press">{box(-56, -56, 46, 112, 112, 14)}</g>'
            + heat
            + label("上下熱板：加熱、加壓", P(56, -56, 56), (214, 28))
            + label("銅箔與膠片一層層疊好", P(-40, 40, 16), (24, 204), "start"))


def scene_exposer() -> str:
    rays = "".join(
        f'<line class="ray" x1="{P(u, v, 90)[0]}" y1="{P(u, v, 90)[1]}" x2="{P(u, v, 22)[0]}" y2="{P(u, v, 22)[1]}"/>'
        for u, v in ((-24, -24), (-24, 24), (24, -24), (24, 24), (0, 0)))
    art = ('<rect class="chrome" x="-34" y="-34" width="18" height="68"/>'
           '<rect class="chrome" x="6" y="-34" width="10" height="68"/>')
    return (box(-60, -60, 0, 120, 120, 12)
            + box(-44, -44, 12, 88, 88, 3, "cu")
            + box(-44, -44, 15, 88, 88, 1.5, "film")
            + box(-44, -44, 22, 88, 88, 2, "glass")
            + plane(0, 0, 24.2, art)
            + f'<g class="uvbeam">{rays}</g>'
            + box(-36, -36, 90, 72, 72, 16)
            + label("紫外燈", P(36, -36, 100), (214, 28))
            + label("底片", P(-34, 34, 24), (30, 128), "start")
            + label("壓好乾膜的銅板", P(-44, 44, 13), (24, 206), "start"))


def scene_wetline() -> str:
    rollers = "".join(roll(x, -34, 34, 10, 3, "k") for x in range(-60, 61, 15))
    spray = "".join(
        f'<ellipse class="drop d-dev" style="--d:{i * 0.17:.2f}s" cx="{P(x, 0, 40)[0]}" cy="{P(x, 0, 40)[1]}" rx="1.6" ry="2.4"/>'
        for i, x in enumerate((-50, -30, -10, 10, 30, 50)))
    hoods = "".join(box(x, -36, 34, 34, 72, 10) for x in (-64, -22, 20))
    return (box(-68, -40, 0, 136, 80, 8)
            + rollers
            + f'<g class="head">{box(-26, -30, 13, 52, 60, 1.8, "cu")}</g>'
            + spray
            + hoods
            + label("噴嘴：一段一段噴不同的藥水", P(54, -36, 44), (252, 22), "end")
            + label("滾輪把板子一路往前送", P(-60, 34, 10), (22, 204), "start"))


def scene_drill() -> str:
    holes = "".join(f'<circle class="hole-d" cx="{u}" cy="{v}" r="1.6"/>'
                    for u in range(-30, 31, 12) for v in range(-30, 31, 12) if (u + v) % 24)
    spindle = (cyl(6, -6, 40, 7, 30, "k") + cyl(6, -6, 24, 1.2, 16, "bit"))
    return (box(-64, -64, 0, 128, 128, 10)
            + "".join(box(-44, -44, 10 + i * 3.2, 88, 88, 3, "board") for i in range(3))
            + plane(0, 0, 19.8, holes)
            + f'<g class="head">{spindle}{box(-6, -18, 70, 24, 24, 14)}</g>'
            + label("主軸帶著鑽針高速旋轉", P(14, -6, 60), (252, 40), "end")
            + label("一疊板子一起鑽", P(-44, 44, 16), (24, 204), "start"))


def scene_plating() -> str:
    liquid = plane(0, 0, 54, '<rect class="bath" x="-46" y="-40" width="92" height="80"/>')
    board = box(-30, -2, 10, 60, 4, 54, "cu")
    anodes = box(-30, -32, 8, 60, 6, 46, "anode") + box(-30, 26, 8, 60, 6, 46, "anode")
    return (box(-50, -44, 0, 100, 88, 2)
            + anodes + board + liquid
            + box(-50, -44, 0, 100, 88, 58, "k tank")
            + box(-40, -4, 64, 80, 8, 6)
            + label("板子掛在架上，泡進電鍍液", P(30, 0, 66), (252, 30), "end")
            + label("陽極（銅）：銅從這裡溶出來", P(-30, 32, 30), (22, 190), "start"))


def scene_coater() -> str:
    mask = plane(0, 0, 16.2, '<rect class="mask-top" x="-44" y="-44" width="88" height="88"/>'
                 '<rect class="f-in" x="-12" y="-12" width="10" height="10"/>'
                 '<rect class="f-in" x="18" y="14" width="10" height="10"/>')
    frame = box(-50, -50, 28, 100, 100, 3, "glass thin")
    squeegee = box(-6, -46, 31, 6, 92, 14)
    return (box(-64, -64, 0, 128, 128, 12)
            + box(-44, -44, 12, 88, 88, 4, "board")
            + mask
            + frame
            + f'<g class="head">{squeegee}</g>'
            + label("網版", P(50, -50, 31), (214, 70))
            + label("刮刀把防焊油墨刮過網版", P(0, -46, 45), (252, 22), "end")
            + label("接點留著不蓋", P(23, 19, 16), (24, 204), "start"))


def scene_flyprobe() -> str:
    pads = "".join(f'<rect class="m-au" x="{u}" y="{v}" width="7" height="7"/>'
                   for u, v in ((-30, -20), (-6, 10), (20, -26), (24, 18), (-26, 22)))
    arms = ""
    for (u, v), k in (((-26, -16), "a"), ((27, 21), "b")):
        a, b = P(u, v, 70), P(u, v, 17)
        arms += (f'<g class="probe probe-{k}"><line class="needle" x1="{a[0]}" y1="{a[1]}" x2="{b[0]}" y2="{b[1]}"/>'
                 f'{cyl(u, v, 60, 4, 16, "k")}</g>')
    return (box(-64, -64, 0, 128, 128, 12)
            + box(-44, -44, 12, 88, 88, 4, "board mask")
            + plane(0, 0, 16.2, pads)
            + arms
            + label("兩根探針在接點之間移動", P(27, 21, 64), (252, 40), "end")
            + label("量每一條線通不通、有沒有短路", P(-44, 44, 14), (22, 206), "start"))


SCENES.update({
    "cloth": ("玻纖布", scene_cloth),
    "treater": ("含浸機", scene_treater),
    "hotpress": ("熱壓機", scene_hotpress),
    "exposer": ("曝光機", scene_exposer),
    "wetline": ("水平濕製程線", scene_wetline),
    "drill": ("鑽孔機", scene_drill),
    "plating": ("電鍍槽", scene_plating),
    "coater": ("防焊印刷機", scene_coater),
    "flyprobe": ("飛針測試機", scene_flyprobe),
})

# ------------------------------------------------------------------ 剖面 ----

X0, X1 = 16, 244
FIBERS = range(26, 244, 22)               # 玻纖紗的位置
INNER = ((34, 70), (96, 124), (150, 200))   # 內層留下來的線路
OUTER = ((26, 58), (96, 124), (160, 192), (210, 236))   # 外層線路；中間那塊是孔環
HOLE = (106, 114)                           # 鑽孔的左右邊界
OPEN = ((96, 124), (210, 236))              # 防焊開窗（露出來的接點）


def _r(cls: str, x, y, w, h, a, z, f, grow: bool = True) -> str:
    kind = " grow" if grow else ""
    return (f'<rect class="sx-el{kind} {cls}{_on(a, z, f)}" x="{x}" y="{y}" width="{w}" height="{h}"'
            f'{_attrs(a, z)}/>')


def _t(text: str, x, y, a, z, f, anchor: str = "middle", cls: str = "") -> str:
    return (f'<text class="sx-el sx-t {cls}{_on(a, z, f)}" x="{x}" y="{y}" text-anchor="{anchor}"'
            f'{_attrs(a, z)}>{esc(text)}</text>')


def _g(inner: str, a, z, f, cls: str = "") -> str:
    return f'<g class="sx-el {cls}{_on(a, z, f)}"{_attrs(a, z)}>{inner}</g>'


def _gaps(spans, x0=X0, x1=X1):
    """spans 以外的區段。"""
    out, cur = [], x0
    for a, b in spans:
        if a > cur:
            out.append((cur, a))
        cur = b
    if cur < x1:
        out.append((cur, x1))
    return out


def _rain(cls: str, y0: float, y1: float, a, z, f) -> str:
    lines = "".join(f'<line x1="{x}" y1="{y0}" x2="{x}" y2="{y1}" style="--d:{i * 0.13:.2f}s"/>'
                    for i, x in enumerate(range(28, 240, 24)))
    return f'<g class="sx-el rain {cls}{_on(a, z, f)}"{_attrs(a, z)}>{lines}</g>'


def board_section(final: int) -> str:
    f = final
    full = X1 - X0
    out = ""
    # ---- 第 5 步壓合：外面再疊一層膠片（先畫，內層線路會壓在它上面）
    out += _r("m-resin", X0, 88, full, 18, 5, None, f)
    out += _r("m-resin", X0, 144, full, 18, 5, None, f)
    out += _g("".join(f'<ellipse class="m-fiber" cx="{x}" cy="{y}" rx="6" ry="3"/>'
                      for x in FIBERS for y in (96, 154)), 5, None, f)
    # ---- 第 1 步含浸：樹脂把布包起來；第 2 步熱壓後變成硬的基板
    out += _r("m-resin", X0, 112, full, 26, 1, 2, f)
    out += _r("m-core", X0, 112, full, 26, 2, None, f, grow=False)
    # 玻纖紗（一直都在）
    yarns = "".join(f'<ellipse class="m-fiber" cx="{x}" cy="125" rx="8.5" ry="4.2"/>' for x in FIBERS)
    out += f'<g class="yarns">{yarns}<path class="warp" d="M{X0},121 ' + " ".join(
        f'Q{x - 11},{116 if i % 2 else 132} {x},125' for i, x in enumerate(range(X0 + 22, X1 + 1, 22))) + '"/></g>'
    # ---- 第 2 步：上下貼銅箔
    for y in (106, 138):
        out += _r("m-cu", X0, y, full, 6, 2, 4, f)
        for a, b in INNER:
            out += _r("m-cu", a, y, b - a, 6, 2, None, f, grow=False)
    # 熱壓板（第 2、5 步）
    for a, z in ((2, 3), (5, 6)):
        top = 70 if a == 2 else 54
        bot = 150 if a == 2 else 176
        out += _g(f'<rect class="sock" x="{X0}" y="{top}" width="{full}" height="14"/>'
                  f'<rect class="sock" x="{X0}" y="{bot}" width="{full}" height="14"/>'
                  f'<text class="sx-t" x="130" y="{top + 10}" text-anchor="middle">熱壓板</text>', a, z, f, "pressx")
    # ---- 第 3 步：壓乾膜、曝光；第 4 步：顯影、蝕刻、去膜
    for y in (100, 144):
        for a, b in INNER:
            out += _r("m-prx", a, y, b - a, 6, 3, 4, f, grow=False)
        for a, b in _gaps(INNER):
            out += _r("m-pr", a, y, b - a, 6, 3, 4, f, grow=False)
    art = "".join(f'<rect class="chrome" x="{a}" y="70" width="{b - a}" height="6"/>' for a, b in _gaps(INNER))
    rays = "".join(f'<rect class="uv" x="{a}" y="76" width="{b - a}" height="24"/>' for a, b in INNER)
    out += _g(f'<rect class="uv soft" x="{X0}" y="46" width="{full}" height="18"/>'
              f'<rect class="glass" x="{X0}" y="64" width="{full}" height="6"/>{art}{rays}'
              f'<text class="sx-t" x="{X1 - 4}" y="58" text-anchor="end">底片</text>', 3, 4, f)
    out += _rain("dev", 40, 96, 4, 5, f)
    # ---- 第 9 步防焊：蓋住開窗以外的地方。先畫，外層線路疊在它上面，看起來就是線路被漆包住
    for a, b in _gaps(OPEN):
        out += _r("m-mask", a, 72, b - a, 16, 9, None, f)
    for a, b in _gaps(((96, 124),)):
        out += _r("m-mask", a, 162, b - a, 16, 9, None, f)
    # ---- 第 5 步：外層銅箔；第 7 步加厚；第 8 步蝕刻成外層線路
    for y, yp in ((82, 79), (162, 168)):
        out += _r("m-cu", X0, y, full, 6, 5, 8, f)
        out += _r("m-cu", X0, yp, full, 3, 7, 8, f)
        for a, b in OUTER:
            out += _r("m-cu", a, min(y, yp), b - a, 9, 8, None, f, grow=False)
    # ---- 第 6 步鑽孔：一個穿過全部的洞；第 7 步孔壁鍍上銅
    out += _r("kerf", HOLE[0], 79, HOLE[1] - HOLE[0], 92, 6, None, f, grow=False)
    out += _g(f'<rect class="blade" x="{HOLE[0] + 1}" y="20" width="{HOLE[1] - HOLE[0] - 2}" height="70"/>'
              f'<text class="sx-t" x="{HOLE[1] + 8}" y="34" text-anchor="start">鑽針</text>', 6, 7, f, "cut")
    out += _r("m-cu", HOLE[0], 79, 2, 92, 7, None, f, grow=False)
    out += _r("m-cu", HOLE[1] - 2, 79, 2, 92, 7, None, f, grow=False)
    out += _rain("plate-x", 30, 74, 7, 8, f)
    out += _rain("dev", 30, 74, 8, 9, f)
    # ---- 第 10 步：開窗的接點鍍上一層金
    for a, b in OPEN:
        out += _r("m-au", a, 76, b - a, 3, 10, None, f, grow=False)
    out += _r("m-au", 96, 171, 28, 3, 10, None, f, grow=False)
    # ---- 第 11 步：飛針接觸接點
    out += _g('<line class="needle probe-x" x1="74" y1="24" x2="100" y2="75"/>'
              '<line class="needle probe-x" x1="246" y1="24" x2="223" y2="75"/>'
              '<text class="sx-t" x="160" y="34" text-anchor="middle">探針量兩點通不通</text>', 11, None, f)
    # ---- 名稱
    out += _t("玻纖紗", 130, 150, 0, 1, f)
    out += _t("膠片（樹脂還沒全乾）", 130, 108, 1, 2, f)
    out += _t("銅箔基板", 130, 180, 2, 3, f)
    out += _t("內層線路", 130, 162, 4, 5, f)
    out += _t("孔", sum(HOLE) / 2, 194, 6, 7, f)
    out += _t("導通孔", sum(HOLE) / 2, 194, 7, None, f)
    out += _t("防焊漆", 60, 66, 9, None, f)
    out += _t("接點", 223, 66, 10, 11, f)
    note = _g('<text class="sx-t sx-note" x="244" y="12" text-anchor="end">示意，厚度不按比例</text>', None, None, f)
    return _svg(out + note, "電路板剖面視角", "sx-section")


LEGEND = [
    ("m-fiber", "玻纖", None, None), ("m-resin", "樹脂（膠片）", 1, None), ("m-core", "基板", 2, None),
    ("m-cu", "銅", 2, None), ("m-pr", "乾膜", 3, 4), ("m-prx", "曝光後的乾膜", 3, 4),
    ("m-mask", "防焊漆", 9, None), ("m-au", "金", 10, None),
]


def legend(final: int) -> str:
    items = "".join(
        f'<li class="sx-el{_on(a, z, final)}"{_attrs(a, z)}><i class="{cls}"></i>{esc(name)}</li>'
        for cls, name, a, z in LEGEND)
    return f'<ul class="sx-legend" aria-label="材料圖例">{items}</ul>'


# ------------------------------------------------------- 三種電路板 ----

def board_types() -> str:
    """硬板、高密度連接板、軟板：三種結構的剖面對照。"""
    def panel(k: int, title: str, sub: str, inner: str) -> str:
        return (f'<g transform="translate({10 + k * 200} 0)">{inner}'
                f'<text class="tt-h" x="90" y="178" text-anchor="middle">{esc(title)}</text>'
                f'<text class="tt-s" x="90" y="193" text-anchor="middle">{esc(sub)}</text></g>')

    def layers(ys, x0=10, x1=170, hole=None):
        out = ""
        for i, (y, h) in enumerate(ys):
            cls = "m-cu" if i % 2 == 0 else ("m-core" if i == len(ys) // 2 else "m-resin")
            out += f'<rect class="{cls}" x="{x0}" y="{y}" width="{x1 - x0}" height="{h}"/>'
        return out

    rigid_ys = [(60, 5), (65, 18), (83, 5), (88, 24), (112, 5), (117, 18), (135, 5)]
    rigid = layers(rigid_ys) + ('<rect class="kerf" x="84" y="60" width="12" height="80"/>'
                                '<rect class="m-cu" x="84" y="60" width="2" height="80"/>'
                                '<rect class="m-cu" x="94" y="60" width="2" height="80"/>')
    hdi_ys = [(52, 4), (56, 10), (66, 4), (70, 10), (80, 4), (84, 24), (108, 4), (112, 10), (122, 4), (126, 10), (136, 4)]
    vias = "".join(f'<path class="m-cu" d="M{x},{y0} L{x + 10},{y0} L{x + 7},{y1} L{x + 3},{y1} Z"/>'
                   for x, y0, y1 in ((40, 52, 66), (48, 66, 80), (122, 126, 140), (114, 112, 126)))
    hdi = layers(hdi_ys) + vias
    flex = ('<path class="m-pi" d="M10,92 L110,92 Q150,92 160,60 L166,62 Q156,98 110,98 L10,98 Z"/>'
            '<path class="m-cu" d="M10,89 L110,89 Q148,89 157,59 L160,60 Q151,92 110,92 L10,92 Z"/>'
            '<path class="m-cu" d="M10,98 L110,98 Q156,98 166,62 L169,63 Q159,101 110,101 L10,101 Z"/>')
    inner = (panel(0, "多層硬板", "貫穿的導通孔接起各層", rigid)
             + panel(1, "高密度連接板（HDI）", "雷射小盲孔一層接一層", hdi)
             + panel(2, "軟板", "薄膜基材，可以彎折", flex))
    return ('<figure class="sm-fig"><svg class="tt-svg" viewBox="0 0 600 200" role="img" '
            'aria-label="多層硬板、高密度連接板、軟板三種電路板的剖面比較">'
            f'{inner}</svg><figcaption>三種電路板的剖面，橘色是銅。層數與厚度都是示意。</figcaption></figure>')


__all__ = ["board_section", "legend", "board_types", "roll", "E", "disc"]
