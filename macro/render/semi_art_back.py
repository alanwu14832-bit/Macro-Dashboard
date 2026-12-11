"""半導體頁的圖｜後段：封裝與測試。

畫法跟 `semi_art.py` 同一套（機台用等角、剖面用平面、顏色只給材料），工具函式也從那裡拿。
這裡多的是後段的機台、一顆封裝的剖面、四種封裝結構的對照圖。

剖面的十個狀態（第 0 步到第 9 步）跟 `pages/semi_packaging.STEPS` 的索引是同一套編號：
0 完成的晶圓、1 晶圓測試、2 研磨減薄、3 切割、4 黏晶、5 打線、6 封膠、7 植球、8 切單、9 成品測試。
第 0–3 步畫的是晶圓（兩顆相鄰的晶粒），第 4 步起畫的是一顆封裝。
"""
from __future__ import annotations

import math

from .html import esc
from .semi_art import (E, P, SCENES, _attrs, _on, _svg, box, cyl, disc, label, plane, poly)

# ------------------------------------------------------------------ 機台 ----


def _vdisc(xc: float, y0: float, zc: float, r: float, cls: str) -> str:
    """直立在 x–z 平面上的圓（切割刀片）。"""
    pts = [P(xc + r * math.cos(t / 24 * math.tau), y0, zc + r * math.sin(t / 24 * math.tau))
           for t in range(24)]
    return poly(pts, cls)


def _ring(r: float, z: float, cls: str = "k") -> str:
    """切割與研磨時撐住晶圓膠帶的金屬框：一圈扁平的環。"""
    return cyl(0, 0, z, r, 2, cls) + disc(0, 0, z + 2.1, r - 5, "tape")


def scene_prober() -> str:
    needles = ""
    for i, (x, y) in enumerate([(-10, -4), (-4, 6), (6, -8), (10, 4), (0, 0)]):
        a, b = P(x * 1.8, y * 1.8, 46), P(x, y, 18)
        needles += f'<line class="needle" x1="{a[0]}" y1="{a[1]}" x2="{b[0]}" y2="{b[1]}"/>'
    stage = cyl(0, 0, 12, 40, 4, "k") + cyl(0, 0, 16, 34, 2, "wf")
    return (box(-60, -60, 0, 120, 120, 12)
            + f'<g class="stage">{stage}</g>'
            + needles
            + cyl(0, 0, 46, 40, 4, "sub")
            + box(-26, -26, 50, 52, 52, 30)
            + label("測試頭：接到測試機", P(26, -26, 72), (204, 34))
            + label("探針卡", E(40, 48), (210, 88))
            + label("晶圓：一顆一顆移到探針下", E(34, 17, "L"), (30, 210), "start"))


def scene_grinder() -> str:
    wheel = ('<g class="spin"><path class="swirl" d="M-18,0 A18,18 0 0 1 0,-18"/>'
             '<path class="swirl" d="M18,0 A18,18 0 0 1 0,18"/></g>')
    return (box(-60, -60, 0, 120, 120, 10)
            + cyl(0, 0, 10, 42, 3, "k")
            + cyl(0, 0, 13, 38, 2, "wf")
            + plane(0, 0, 15.2, '<g class="spin slow"><path class="swirl" d="M-28,0 A28,28 0 0 1 0,-28"/></g>')
            + cyl(16, -16, 15, 22, 8, "grind")
            + plane(16, -16, 23.2, wheel)
            + cyl(16, -16, 23, 7, 52, "k")
            + box(6, -60, 75, 20, 54, 12)
            + label("研磨砂輪", E(22, 19, "R", 16, -16), (212, 96))
            + label("晶圓背面朝上（正面貼保護膠帶）", E(38, 14, "L"), (24, 206), "start"))


def scene_dicer() -> str:
    cuts = "".join(f'<line x1="-34" y1="{v}" x2="34" y2="{v}"/>' for v in (-24, -12, 0, 12, 24))
    blade = (box(-6, -4, 40, 34, 8, 16)
             + _vdisc(0, 0, 30, 16, "blade")
             + f'<ellipse class="drop d-dev" cx="{P(-14, 0, 44)[0]}" cy="{P(-14, 0, 44)[1]}" rx="1.6" ry="2.4"/>')
    return (box(-64, -64, 0, 128, 128, 10)
            + _ring(56, 10)
            + cyl(0, 0, 12.2, 36, 2, "wf")
            + '<clipPath id="sx-dcc"><circle r="35"/></clipPath>'
            + plane(0, 0, 14.4, f'<g class="kerfs" clip-path="url(#sx-dcc)">{cuts}</g>')
            + f'<g class="head">{blade}</g>'
            + label("鑽石切割刀：高速旋轉，邊沖水", P(10, 0, 46), (214, 40))
            + label("膠帶與框架：切開後晶粒不會散", E(52, 12, "L"), (22, 208), "start"))


def scene_diebond() -> str:
    wafer_dies = "".join(
        f'<rect class="f-in" x="{u}" y="{v}" width="9" height="9"/>'
        for u in range(-22, 22, 11) for v in range(-22, 22, 11))
    strip = box(30, -58, 0, 24, 100, 4, "sub")
    placed = "".join(box(36, y, 4, 12, 12, 2, "wf") for y in (-52, -34, -16))
    pads = "".join(f'<rect class="m-paste" x="-6" y="{y}" width="12" height="12"/>' for y in (2, 20))
    head = (cyl(-6, 34, 36, 3, 40, "k") + box(-14, 26, 76, 16, 16, 10)
            + box(-11, 28, 30, 10, 10, 2, "wf"))
    return (box(-60, -64, -14, 120, 128, 14)
            + cyl(-6, 34, 0, 30, 2, "k") + disc(-6, 34, 2.1, 26, "tape")
            + plane(-6, 34, 2.4, f'<g>{wafer_dies}</g>')
            + strip + plane(42, -8, 4.2, pads) + placed
            + f'<g class="pick">{head}</g>'
            + label("吸嘴：從晶圓上吸起一顆晶粒", P(-6, 34, 80), (40, 30), "start")
            + label("載板條：先點黏晶膠", P(54, -40, 4), (220, 128))
            + label("切好的晶圓", E(26, 2, "L", -6, 34), (24, 212), "start"))


def scene_wirebond() -> str:
    fingers = "".join(f'<rect class="m-cu" x="{u - 3}" y="34" width="6" height="10"/>'
                      for u in range(-27, 30, 9))
    fingers += "".join(f'<rect class="m-cu" x="34" y="{v - 3}" width="10" height="6"/>'
                       for v in range(-27, 30, 9))
    wires = ""
    k = 0
    for u in range(-27, 30, 9):
        a, b = P(u * 0.75, 20, 11), P(u, 39, 6)
        c = ((a[0] + b[0]) / 2, min(a[1], b[1]) - 16)
        wires += f'<path class="wire" style="--d:{k * 0.18:.2f}s" d="M{a[0]},{a[1]} Q{c[0]},{c[1]} {b[0]},{b[1]}"/>'
        k += 1
    for v in range(-27, 30, 9):
        a, b = P(20, v * 0.75, 11), P(39, v, 6)
        c = ((a[0] + b[0]) / 2, min(a[1], b[1]) - 16)
        wires += f'<path class="wire" style="--d:{k * 0.18:.2f}s" d="M{a[0]},{a[1]} Q{c[0]},{c[1]} {b[0]},{b[1]}"/>'
        k += 1
    tip = P(20, -27 * 0.75, 11)
    capillary = (f'<g class="head">{cyl(20, -20, 30, 2.4, 34, "k")}'
                 f'<polygon class="k-tip" points="{tip[0] - 2},{tip[1] - 19} {tip[0] + 2},{tip[1] - 19} {tip[0]},{tip[1] - 2}"/>'
                 f'</g>')
    return (box(-50, -50, 0, 100, 100, 6, "sub")
            + plane(0, 0, 6.2, fingers)
            + box(-20, -20, 6, 40, 40, 5, "wf")
            + wires + capillary
            + label("焊針：拉出一條條細線", P(20, -20, 60), (206, 34))
            + label("焊線（金或銅）", P(0, 30, 13), (34, 56), "start")
            + label("晶粒", P(-20, -20, 11), (60, 104))
            + label("載板上的接點", P(-27, 39, 6), (28, 204), "start"))


def scene_mold() -> str:
    units = "".join(box(-36 + i * 24, -40, 15, 12, 12, 2, "wf") for i in range(4))
    return (box(-64, -56, 0, 128, 112, 12)
            + box(-48, -48, 12, 96, 96, 3, "sub")
            + units
            + f'<g class="moldbody">{box(-44, -44, 15, 88, 88, 8, "mold")}</g>'
            + f'<g class="press">{box(-64, -56, 48, 128, 112, 16)}</g>'
            + label("上模：合模加熱加壓", P(64, -56, 60), (214, 30))
            + label("封膠（環氧樹脂）把晶粒和焊線包起來", P(-44, 44, 20), (22, 210), "start")
            + label("下模", P(64, -56, 6), (222, 112)))


def scene_ballmount() -> str:
    balls = "".join(
        f'<circle class="ball" cx="{u}" cy="{v}" r="2.8" style="--d:{(i % 7) * 0.12 + (i // 7) * 0.05:.2f}s"/>'
        for i, (u, v) in enumerate((u, v) for v in range(-30, 31, 10) for u in range(-30, 31, 10)))
    return (box(-62, -62, 0, 124, 124, 10)
            + box(-44, -44, 10, 88, 88, 6, "mold")
            + box(-44, -44, 16, 88, 88, 3, "sub")
            + plane(0, 0, 19.2, balls)
            + f'<g class="head">{box(-30, -30, 50, 60, 60, 12)}</g>'
            + label("植球頭：一次放上一整排錫球", P(30, -30, 60), (212, 36))
            + label("錫球", P(30, 30, 20), (214, 150))
            + label("封好的條，翻面朝上", P(-44, 44, 14), (24, 206), "start"))


def scene_singulate() -> str:
    cuts = ("".join(f'<line x1="-44" y1="{v}" x2="44" y2="{v}"/>' for v in (-22, 0, 22))
            + "".join(f'<line x1="{u}" y1="-44" x2="{u}" y2="44"/>' for u in (-22, 0, 22)))
    blade = box(-6, -4, 44, 34, 8, 16) + _vdisc(0, 0, 32, 14, "blade")
    return (box(-64, -64, 0, 128, 128, 10)
            + box(-44, -44, 10, 88, 88, 4, "sub")
            + box(-44, -44, 14, 88, 88, 6, "mold")
            + plane(0, 0, 20.3, f'<g class="kerfs">{cuts}</g>')
            + f'<g class="head">{blade}</g>'
            + label("切割刀", P(12, 0, 50), (212, 40))
            + label("一整條切成一顆顆", P(-44, 44, 16), (24, 206), "start"))


def scene_handler() -> str:
    return (box(-64, -64, 0, 128, 128, 10)
            + box(-44, -44, 10, 88, 88, 4, "sub")
            + box(-14, -14, 14, 28, 28, 7)
            + box(-9, -9, 21, 18, 18, 3, "chip")
            + f'<g class="press">{box(-11, -11, 50, 22, 22, 12)}{box(-4, -4, 62, 8, 8, 26)}</g>'
            + box(30, -64, 10, 34, 40, 40)
            + label("推桿：把晶片壓進測試座", P(11, -11, 58), (210, 34))
            + label("測試座", P(-14, 14, 18), (34, 116), "start")
            + label("測試板：接到測試機", P(-44, 44, 12), (24, 206), "start"))


SCENES.update({
    "prober": ("探針台", scene_prober),
    "grinder": ("背面研磨機", scene_grinder),
    "dicer": ("晶圓切割機", scene_dicer),
    "diebond": ("黏晶機", scene_diebond),
    "wirebond": ("打線機", scene_wirebond),
    "mold": ("封膠機", scene_mold),
    "ballmount": ("植球機", scene_ballmount),
    "singulate": ("切單機", scene_singulate),
    "handler": ("測試分類機", scene_handler),
})

# ------------------------------------------------------------------ 剖面 ----

X0, X1 = 16, 244


def _r(cls: str, x, y, w, h, a, z, f, grow: bool = True) -> str:
    kind = " grow" if grow else ""
    return (f'<rect class="sx-el{kind} {cls}{_on(a, z, f)}" x="{x}" y="{y}" width="{w}" height="{h}"'
            f'{_attrs(a, z)}/>')


def _t(text: str, x, y, a, z, f, anchor: str = "middle", cls: str = "") -> str:
    return (f'<text class="sx-el sx-t {cls}{_on(a, z, f)}" x="{x}" y="{y}" text-anchor="{anchor}"'
            f'{_attrs(a, z)}>{esc(text)}</text>')


def _g(inner: str, a, z, f, cls: str = "") -> str:
    return f'<g class="sx-el {cls}{_on(a, z, f)}"{_attrs(a, z)}>{inner}</g>'


BALLS = (52, 78, 104, 130, 156, 182, 208)


def package_section(final: int) -> str:
    f = final
    full = X1 - X0
    out = ""
    # ---- 晶圓（第 0–3 步）：兩顆相鄰的晶粒，中間是切割道
    out += _r("m-si", X0, 120, full, 30, None, 4, f, grow=False)
    out += _r("m-si", X0, 150, full, 44, None, 2, f, grow=False)
    for x in (34, 92, 148, 206):
        out += _r("m-cu", x, 115, 20, 5, None, 4, f, grow=False)
    out += _t("晶粒", 73, 140, None, 4, f) + _t("晶粒", 187, 140, None, 4, f)
    out += _g('<line class="guide" x1="130" y1="100" x2="130" y2="118"/>'
              '<text class="sx-t" x="130" y="96" text-anchor="middle">切割道</text>', None, 3, f)
    # 第 1 步：探針卡
    needles = "".join(
        f'<line class="needle" x1="{x + (10 if x < 130 else -10)}" y1="62" x2="{x + 10}" y2="115"/>'
        for x in (34, 92, 148, 206))
    out += _g(f'<rect class="sock" x="{X0}" y="44" width="{full}" height="18"/>'
              f'<text class="sx-t" x="130" y="57" text-anchor="middle">探針卡</text>{needles}', 1, 2, f)
    # 第 2 步：正面貼保護膠帶，背面被砂輪磨掉
    out += _r("m-tape", X0, 108, full, 7, 2, 3, f)
    out += _g(f'<rect class="pad-x" x="{X0}" y="152" width="{full}" height="18"/>'
              '<text class="sx-t" x="130" y="165" text-anchor="middle">研磨砂輪</text>', 2, 3, f, "polish")
    # 第 3 步：背面貼切割膠帶，刀片從切割道切下去
    out += _r("m-tape", X0, 150, full, 7, 3, 4, f)
    out += _r("kerf", 126, 115, 8, 35, 3, 4, f, grow=False)
    out += _g('<rect class="blade" x="127" y="40" width="6" height="113"/>', 3, 4, f, "cut")
    # ---- 一顆封裝（第 4 步起）
    out += _r("m-sub", 40, 160, 180, 18, 4, None, f, grow=False)
    out += _r("m-sub", X0, 160, 24, 18, 4, 8, f, grow=False)
    out += _r("m-sub", 220, 160, 24, 18, 4, 8, f, grow=False)
    out += _r("m-mold", 40, 96, 180, 64, 6, None, f)
    out += _r("m-mold", X0, 96, 24, 64, 6, 8, f)
    out += _r("m-mold", 220, 96, 24, 64, 6, 8, f)
    for x in (46, 198):
        out += _r("m-cu", x, 156, 16, 4, 4, None, f, grow=False)
    for x in BALLS:
        out += _r("m-cu", x - 2, 160, 4, 18, 4, None, f, grow=False)
    out += _r("m-paste", 88, 155, 84, 5, 4, None, f, grow=False)
    out += _r("m-si", 88, 133, 84, 22, 4, None, f, grow=False)
    for x in (92, 158):
        out += _r("m-cu", x, 130, 10, 3, 4, None, f, grow=False)
    out += _t("晶粒", 130, 148, 4, None, f)
    out += _t("載板", 130, 173, 4, None, f)
    out += _t("封膠", 130, 116, 6, None, f, cls="on-dark")
    wires = ('<path class="wire" d="M97,131 C97,104 62,108 54,156"/>'
             '<path class="wire" style="--d:.3s" d="M163,131 C163,104 198,108 206,156"/>')
    out += _g(wires, 5, None, f, "wires")
    balls = "".join(f'<circle class="m-sn" cx="{x}" cy="{184}" r="6.5" style="--d:{i * 0.08:.2f}s"/>'
                    for i, x in enumerate(BALLS))
    out += _g(balls, 7, None, f, "balls")
    # 第 8 步：兩邊切開
    out += _g('<rect class="blade" x="37" y="70" width="6" height="112"/>'
              '<rect class="blade" x="217" y="70" width="6" height="112"/>', 8, 9, f, "cut")
    # 第 9 步：推桿把封裝壓進測試座
    pins = "".join(f'<line class="needle" x1="{x}" y1="191" x2="{x}" y2="204"/>' for x in BALLS)
    out += _g(f'<rect class="sock" x="30" y="200" width="200" height="16"/>{pins}'
              '<text class="sx-t" x="130" y="213" text-anchor="middle">測試座</text>'
              '<rect class="sock" x="70" y="60" width="120" height="22"/>'
              '<text class="sx-t" x="130" y="75" text-anchor="middle">推桿</text>', 9, None, f, "test")
    scale = _g('<text class="sx-t sx-note" x="244" y="12" text-anchor="end">示意，厚度不按比例</text>', None, None, f)
    return _svg(out + scale, "封裝剖面視角", "sx-section")


LEGEND = [
    ("m-si", "矽", None, None), ("m-cu", "銅", None, None), ("m-tape", "膠帶", 2, 4),
    ("m-sub", "載板", 4, None), ("m-paste", "黏晶膠", 4, None), ("m-wire", "焊線", 5, None),
    ("m-mold", "封膠", 6, None), ("m-sn", "錫球", 7, None),
]


def legend(final: int) -> str:
    items = "".join(
        f'<li class="sx-el{_on(a, z, final)}"{_attrs(a, z)}><i class="{cls}"></i>{esc(name)}</li>'
        for cls, name, a, z in LEGEND)
    return f'<ul class="sx-legend" aria-label="材料圖例">{items}</ul>'


# ------------------------------------------------------- 四種封裝結構 ----

def package_types() -> str:
    """打線、覆晶、2.5D、3D：從側面切開看。"""
    def panel(title: str, sub: str, inner: str) -> str:
        return (f'<svg class="tt-svg" viewBox="0 60 200 144" role="img" aria-label="{esc(title)}：{esc(sub)}">'
                '<rect class="m-sub" x="16" y="132" width="168" height="16"/>'
                + "".join(f'<circle class="m-sn" cx="{x}" cy="153" r="5"/>' for x in range(30, 180, 20))
                + inner
                + f'<text class="tt-h" x="100" y="180" text-anchor="middle">{esc(title)}</text>'
                f'<text class="tt-s" x="100" y="196" text-anchor="middle">{esc(sub)}</text></svg>')

    def bumps(x0: float, x1: float, y: float, step: float = 8, r: float = 2.2) -> str:
        n = int((x1 - x0) // step)
        return "".join(f'<circle class="m-sn" cx="{x0 + step / 2 + i * step:.1f}" cy="{y}" r="{r}"/>'
                       for i in range(n))

    wire = ('<rect class="m-mold" x="30" y="84" width="140" height="48"/>'
            '<rect class="m-paste" x="60" y="127" width="80" height="5"/>'
            '<rect class="m-si" x="60" y="111" width="80" height="16"/>'
            '<path class="wire" d="M66,111 C66,92 40,96 36,132"/>'
            '<path class="wire" d="M134,111 C134,92 160,96 164,132"/>')
    flip = ('<rect class="m-si" x="50" y="104" width="100" height="20"/>'
            + bumps(50, 150, 128, 10, 3.4)
            + '<rect class="lid" x="40" y="94" width="120" height="10"/>'
            '<rect class="lid" x="40" y="94" width="6" height="38"/><rect class="lid" x="154" y="94" width="6" height="38"/>')
    hbm = "".join(f'<rect class="m-si dram" x="122" y="{106 - i * 9}" width="46" height="8"/>' for i in range(4))
    tsv = "".join(f'<line class="tsv" x1="{x}" y1="{y0}" x2="{x}" y2="{y1}"/>'
                  for x in (132, 145, 158) for y0, y1 in ((79, 114),))
    tsv += "".join(f'<line class="tsv" x1="{x}" y1="118" x2="{x}" y2="128"/>' for x in range(36, 170, 16))
    two5 = ('<rect class="m-ild interposer" x="26" y="118" width="148" height="10"/>'
            + bumps(26, 174, 130.5, 8, 2)
            + '<rect class="m-si" x="32" y="90" width="82" height="24"/>' + bumps(32, 114, 116, 7, 1.8)
            + hbm + bumps(122, 168, 116, 7, 1.8) + tsv
            + '<text class="sx-t" x="73" y="106" text-anchor="middle">運算</text>'
            '<text class="sx-t" x="145" y="72" text-anchor="middle">記憶體</text>')
    three = ('<rect class="m-si" x="50" y="104" width="100" height="20"/>' + bumps(50, 150, 128, 10, 3.4)
             + '<rect class="m-cu" x="56" y="100" width="88" height="4"/>'
             '<rect class="m-si" x="56" y="80" width="88" height="20"/>'
             '<text class="sx-t" x="100" y="94" text-anchor="middle">上層晶片</text>'
             '<text class="sx-t" x="100" y="118" text-anchor="middle">下層晶片</text>')
    inner = (panel("打線封裝", "晶粒朝上，用細線接到載板", wire)
             + panel("覆晶封裝", "晶粒翻面，用凸塊直接接", flip)
             + panel("2.5D：並排在中介層上", "運算晶片旁邊擺記憶體", two5)
             + panel("3D：直接疊起來", "兩顆晶片面對面接合", three))
    return ('<figure class="sm-fig sm-fig-wide"><div class="pk-grid">'
            f'{inner}</div><figcaption>從側面切開看，厚度不按比例。由左到右，晶片之間的連線越來越短、'
            '越來越密，訊號走得更快、更省電，但製程也越來越接近晶圓廠。</figcaption></figure>')
