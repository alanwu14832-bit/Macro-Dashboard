"""半導體頁的圖｜零組件：積層陶瓷電容、連接器、散熱模組怎麼做出來。

畫法跟 `semi_art.py` 同一套（機台用等角、剖面用平面、顏色只給材料），工具函式也從那裡拿。
三段各自一套步數，跟 `pages/semi_parts` 裡三個 STEPS 的索引對齊：

電容（MLCC_STEPS）：0 調漿、1 成膜、2 印內電極、3 疊層壓合、4 切割、5 燒結、6 端電極與電鍍、7 測試編帶
連接器（CONN_STEPS）：0 沖壓端子、1 電鍍、2 射出塑膠座、3 組裝、4 檢測
散熱（COOL_STEPS）：0 銅管燒結銅粉、1 注水抽真空封口、2 打扁折彎、3 鰭片、4 焊接組裝、5 裝風扇與測試
"""
from __future__ import annotations

from .html import esc
from .semi_art import (P, SCENES, _attrs, _on, _svg, box, cyl, disc, label, plane)
from .semi_art_pcb import _g, _r, _t, roll

# ------------------------------------------------------------ 機台：電容 ----


def scene_mixer() -> str:
    balls = "".join(f'<circle class="m-cer" cx="{u}" cy="{v}" r="3" stroke="currentColor" stroke-width=".4"/>'
                    for u, v in ((-12, -6), (4, 10), (14, -10), (-4, 16), (-18, 8), (10, 2)))
    return (box(-56, -56, 0, 112, 112, 10)
            + cyl(0, 0, 10, 34, 50, "k tank")
            + plane(0, 0, 40, f'<circle class="bath" r="30"/>{balls}')
            + label("球磨桶：把陶瓷粉拌成漿", P(0, -34, 54), (252, 24), "end")
            + label("磨球把粉打散、拌勻", P(-20, 20, 40), (22, 204), "start"))


def scene_caster() -> str:
    belt = box(-66, -30, 10, 132, 60, 2, "k")
    sheet = box(-30, -26, 12, 96, 52, 1.2, "cer")
    blade = box(-38, -32, 12, 8, 64, 16)
    tank = box(-62, -32, 12, 22, 64, 18, "k shell")
    return (box(-70, -36, 0, 140, 72, 10)
            + belt + sheet + tank + blade
            + roll(66, -30, 30, 18, 10, "cer")
            + label("刮刀：控制漿料的厚度", P(-34, -32, 28), (130, 36))
            + label("陶瓷薄帶：比紙還薄，捲起來", P(66, 30, 20), (252, 196), "end")
            + label("漿料槽", P(-62, -32, 30), (40, 70), "start"))


def scene_eprint() -> str:
    pads = "".join(f'<rect class="m-ni" x="{u}" y="{v}" width="14" height="6"/>'
                   for u in range(-40, 40, 20) for v in range(-38, 40, 12))
    frame = box(-50, -50, 26, 100, 100, 3, "glass thin")
    squeegee = box(-6, -46, 29, 6, 92, 14)
    return (box(-64, -64, 0, 128, 128, 12)
            + box(-46, -46, 12, 92, 92, 1.5, "cer")
            + plane(0, 0, 13.6, pads)
            + frame
            + f'<g class="head">{squeegee}</g>'
            + label("網版", P(50, -50, 29), (214, 70))
            + label("刮刀把鎳漿刮過網版", P(0, -46, 43), (252, 22), "end")
            + label("一格一格的內電極", P(-40, 40, 14), (24, 204), "start"))


def scene_stacker() -> str:
    stack = "".join(box(-36, -36, 12 + i * 2.4, 72, 72, 1.6, "cer" if i % 2 else "cer ni")
                    for i in range(10))
    return (box(-58, -58, 0, 116, 116, 12)
            + stack
            + f'<g class="press">{box(-50, -50, 52, 100, 100, 14)}</g>'
            + label("均壓：四面八方一起壓", P(50, -50, 60), (214, 28))
            + label("印好電極的薄帶，錯開一層層疊", P(-36, 36, 22), (22, 206), "start"))


def scene_cutter() -> str:
    grid = "".join(f'<line x1="{u}" y1="-36" x2="{u}" y2="36"/>' for u in range(-36, 37, 9))
    grid += "".join(f'<line x1="-36" y1="{v}" x2="36" y2="{v}"/>' for v in range(-36, 37, 6))
    blade = box(-2, -50, 40, 4, 100, 26, "blade-k")
    return (box(-60, -60, 0, 120, 120, 10)
            + box(-36, -36, 10, 72, 72, 14, "cer")
            + plane(0, 0, 24.2, f'<g class="kerfs">{grid}</g>')
            + f'<g class="head">{blade}</g>'
            + label("刀片一刀一刀壓下去", P(0, -50, 62), (252, 26), "end")
            + label("一塊疊好的料，切成上萬顆", P(-36, 36, 16), (22, 204), "start"))


def scene_kiln() -> str:
    heat = ""
    for z in (14, 40):
        a, b = P(-38, 34, z), P(38, 34, z)
        heat += f'<line class="heat" x1="{a[0]}" y1="{a[1]}" x2="{b[0]}" y2="{b[1]}"/>'
    trays = "".join(box(x, -16, 8, 22, 32, 4, "k") + box(x + 3, -12, 12, 16, 24, 3, "cer")
                    for x in (-58, -26, 6, 38))
    return (box(-72, -34, 0, 144, 68, 8)
            + trays
            + box(-40, -34, 8, 80, 68, 48, "k shell")
            + heat
            + label("隧道爐：一千多度，陶瓷燒到緻密", P(40, -34, 50), (252, 28), "end")
            + label("晶片放在承燒板上慢慢通過", P(-58, 16, 10), (22, 204), "start"))


def scene_termdip() -> str:
    paste = plane(26, 0, 12.2, '<rect class="paste-top" x="-24" y="-30" width="48" height="60"/>')
    chips = "".join(box(-6 + i * 0.1, y, 26, 6, 4, 14, "cer") for i, y in enumerate((-24, -14, -4, 6, 16)))
    holder = box(-14, -30, 40, 22, 60, 6)
    return (box(-60, -50, 0, 120, 100, 6)
            + box(2, -34, 6, 50, 68, 6, "k")
            + paste
            + f'<g class="press">{chips}{holder}</g>'
            + label("治具夾住晶片，兩端各沾一次", P(-14, -30, 46), (160, 34), "start")
            + label("銅漿：烘乾後成了端電極", P(48, 30, 12), (252, 204), "end"))


def scene_taper() -> str:
    pockets = "".join(f'<rect class="f-in" x="{u}" y="-5" width="8" height="10"/>'
                      f'<rect class="m-cer" x="{u + 1.5}" y="-3" width="5" height="6"/>'
                      for u in range(-50, 30, 14))
    return (box(-66, -40, 0, 132, 80, 8)
            + plane(0, 0, 8.2, f'<rect class="tape-strip" x="-60" y="-9" width="100" height="18"/>{pockets}')
            + cyl(58, 0, 8, 24, 6, "k")
            + f'<g class="probe probe-a">{cyl(-30, -6, 40, 3, 14, "k")}</g>'
            + label("量電容值、漏電，不良品挑掉", P(-30, -6, 54), (130, 28))
            + label("合格的一顆顆裝進載帶，捲成盤", P(58, 20, 14), (252, 206), "end"))


# ---------------------------------------------------------- 機台：連接器 ----


def scene_stamper() -> str:
    strip = plane(0, 0, 14.2, '<rect class="m-cu" x="-70" y="-6" width="140" height="12"/>'
                  + "".join(f'<rect class="f-in" x="{u}" y="-4" width="3" height="8"/>' for u in range(10, 66, 9)))
    return (box(-48, -40, 0, 96, 80, 14)
            + strip
            + f'<g class="press">{box(-40, -32, 36, 80, 64, 12)}{box(-30, -10, 48, 60, 20, 30, "k")}</g>'
            + roll(-70, -14, 14, 20, 12, "cu")
            + label("模具一次一次往下沖", P(40, -32, 44), (214, 26))
            + label("銅合金帶", P(-70, 14, 14), (22, 196), "start"))


def scene_reelplate() -> str:
    liquid = "".join(plane(x, 0, 22, '<rect class="bath" x="-16" y="-24" width="32" height="48"/>')
                     for x in (-36, 0, 36))
    tanks = "".join(box(x - 16, -24, 4, 32, 48, 22, "k tank") for x in (-36, 0, 36))
    s0, s1 = P(-72, 0, 30), P(72, 0, 30)
    strip = f'<line class="web cu-web" x1="{s0[0]}" y1="{s0[1]}" x2="{s1[0]}" y2="{s1[1]}"/>'
    return (box(-60, -30, 0, 120, 60, 4)
            + liquid + tanks + strip
            + roll(-74, -10, 10, 30, 8, "cu") + roll(74, -10, 10, 30, 8, "cu")
            + label("料帶連續走過一槽槽電鍍液", P(36, -24, 26), (252, 30), "end")
            + label("頭鍍金、腳鍍錫，只鍍需要的地方", P(-36, 24, 10), (22, 204), "start"))


def scene_molder() -> str:
    return (box(-70, -30, 0, 140, 60, 16)
            + cyl(-50, 0, 30, 12, 14, "k")
            + box(-60, -10, 16, 50, 20, 14, "k")
            + box(-10, -26, 16, 22, 52, 40, "k")
            + box(14, -26, 16, 22, 52, 40, "k shell")
            + label("料斗：塑膠粒", P(-50, 0, 44), (100, 52), "start")
            + label("螺桿把塑膠加熱熔化，推進模具", P(-36, 10, 22), (22, 204), "start")
            + label("模具：冷卻後打開取出塑膠座", P(36, -26, 50), (252, 30), "end"))


def scene_inserter() -> str:
    housing = box(-44, -10, 12, 88, 20, 12, "mold")
    slots = plane(0, 0, 24.2, "".join(f'<rect class="f-in" x="{u}" y="-4" width="4" height="8"/>'
                                      for u in range(-38, 40, 10)))
    pins = "".join(box(u, -2, 30, 3, 3, 18, "cu") for u in range(-37, 41, 10))
    return (box(-60, -40, 0, 120, 80, 12)
            + housing + slots
            + f'<g class="press">{pins}{box(-46, -8, 48, 92, 16, 8)}</g>'
            + label("一排端子一起壓進去", P(46, -8, 52), (214, 28))
            + label("射出好的塑膠座", P(-44, 10, 18), (22, 204), "start"))


def scene_ctest() -> str:
    housing = box(-40, -10, 12, 80, 20, 10, "mold")
    return (box(-60, -40, 0, 120, 80, 12)
            + housing
            + f'<g class="press">{box(-38, -8, 34, 76, 16, 12)}</g>'
            + cyl(52, 26, 12, 6, 30, "k")
            + label("對插治具：量每一根通不通、耐不耐壓", P(38, -8, 44), (252, 22), "end")
            + label("相機量尺寸、看外觀", P(52, 26, 42), (252, 200), "end"))


# ------------------------------------------------------------ 機台：散熱 ----


def scene_pipesinter() -> str:
    tubes = "".join(roll(x, -40, 40, 14, 4, "cu") for x in (-30, -18, -6, 6, 18, 30))
    heat = ""
    for z in (8, 40):
        a, b = P(-44, 44, z), P(44, 44, z)
        heat += f'<line class="heat" x1="{a[0]}" y1="{a[1]}" x2="{b[0]}" y2="{b[1]}"/>'
    return (box(-50, -50, 0, 100, 100, 8)
            + tubes
            + box(-50, -50, 8, 100, 100, 44, "k tank")
            + heat
            + label("銅管裡插一根心棒，縫隙填銅粉", P(30, 40, 18), (252, 206), "end")
            + label("燒結爐：銅粉燒成多孔的一層", P(50, -50, 46), (252, 30), "end"))


def scene_pipefill() -> str:
    tubes = "".join(cyl(x, 0, 10, 4, 52, "cu") for x in (-30, -10, 10, 30))
    return (box(-50, -24, 0, 100, 48, 10)
            + tubes
            + box(-44, -8, 62, 88, 16, 10)
            + cyl(0, 0, 72, 3, 22, "k")
            + label("注入少量水、抽成真空", P(0, 0, 90), (252, 26), "end")
            + label("封口：管子裡只剩水和水蒸氣", P(-30, 0, 30), (22, 200), "start"))


def scene_bender() -> str:
    pipe = box(-60, -3, 16, 120, 6, 3, "cu")
    return (box(-66, -30, 0, 132, 60, 16)
            + pipe
            + f'<g class="press">{box(-30, -14, 30, 60, 28, 14)}</g>'
            + cyl(48, 0, 16, 10, 8, "k")
            + label("壓扁：讓模組做得更薄", P(30, -14, 40), (214, 28))
            + label("沿著模具折出彎角", P(48, 10, 20), (252, 206), "end"))


def scene_finline() -> str:
    fins = "".join(box(-30 + i * 5, -26, 12, 1.2, 52, 34, "al") for i in range(13))
    return (box(-60, -40, 0, 120, 80, 12)
            + fins
            + roll(-56, -26, 26, 22, 10, "al")
            + label("鋁捲", P(-56, 26, 22), (22, 196), "start")
            + label("沖成一片片鰭片，扣成一疊", P(30, -26, 46), (252, 30), "end"))


def scene_reflow() -> str:
    parts = box(-50, -14, 10, 30, 28, 4, "cu") + box(-24, -12, 10, 30, 24, 20, "al") + box(10, -14, 10, 30, 28, 4, "cu")
    heat = ""
    for z in (12, 38):
        a, b = P(-28, 28, z), P(28, 28, z)
        heat += f'<line class="heat" x1="{a[0]}" y1="{a[1]}" x2="{b[0]}" y2="{b[1]}"/>'
    return (box(-72, -28, 0, 144, 56, 8)
            + parts
            + box(-30, -28, 8, 60, 56, 40, "k shell")
            + heat
            + label("焊錫膏熔化，把三樣東西黏牢", P(30, -28, 44), (252, 28), "end")
            + label("底板、熱導管、鰭片先組好", P(-50, 14, 12), (22, 204), "start"))


def scene_fantest() -> str:
    fins = "".join(box(-6 + i * 4, -22, 14, 1, 44, 26, "al") for i in range(9))
    return (box(-60, -40, 0, 120, 80, 10)
            + box(-40, -16, 10, 26, 32, 4, "cu")
            + fins
            + box(32, -22, 14, 8, 44, 26, "k")
            + disc(36, 0, 27, 9, "fan-hub")
            + label("風扇把熱從鰭片吹走", P(40, -22, 40), (252, 28), "end")
            + label("底下放加熱塊，量溫度差算熱阻", P(-40, 16, 12), (22, 204), "start"))


SCENES.update({
    "mixer": ("球磨調漿", scene_mixer),
    "caster": ("流延成膜機", scene_caster),
    "eprint": ("網版印刷機", scene_eprint),
    "stacker": ("疊層與均壓機", scene_stacker),
    "cutter": ("切割機", scene_cutter),
    "kiln": ("隧道式燒結爐", scene_kiln),
    "termdip": ("端電極沾附機", scene_termdip),
    "taper": ("測試編帶機", scene_taper),
    "stamper": ("連續沖壓機", scene_stamper),
    "reelplate": ("連續電鍍線", scene_reelplate),
    "molder": ("射出成型機", scene_molder),
    "inserter": ("組裝機", scene_inserter),
    "ctest": ("檢測機", scene_ctest),
    "pipesinter": ("熱導管燒結爐", scene_pipesinter),
    "pipefill": ("注液封口機", scene_pipefill),
    "bender": ("打扁折彎機", scene_bender),
    "finline": ("鰭片沖壓機", scene_finline),
    "reflow": ("焊接爐", scene_reflow),
    "fantest": ("熱阻測試台", scene_fantest),
})

# ---------------------------------------------------------- 剖面：電容 ----

CX0, CX1 = 40, 220           # 切好之後一顆晶片的左右邊界
CY0, CY1 = 70, 160           # 疊層的上下邊界
LAYERS = 10                  # 圖上只畫十層電極（實物是幾百層）


def mlcc_section(final: int) -> str:
    f = final
    out = ""
    # 第 0 步：粉
    dots = "".join(f'<circle class="m-cer pw" cx="{60 + (i * 37) % 140}" cy="{92 + (i * 23) % 60}" r="{2 + i % 3}"/>'
                   for i in range(36))
    out += _g(dots, 0, 1, f)
    out += _t("鈦酸鋇陶瓷粉、黏結劑、溶劑", 130, 172, 0, 1, f)
    # 第 1 步：一張薄帶；第 2 步印上電極
    out += _r("m-cer", 30, 132, 200, 8, 1, 3, f)
    out += _g("".join(f'<rect class="m-ni" x="{x}" y="128" width="34" height="4"/>' for x in (38, 88, 138, 188)), 2, 3, f)
    out += _t("陶瓷薄帶，厚度只有幾微米", 130, 160, 1, 2, f)
    out += _t("印上一格格鎳電極", 130, 160, 2, 3, f)
    # 第 3 步起：一整塊疊層（第 5 步燒結後換色）
    gap = (CY1 - CY0) / (LAYERS + 1)
    out += _r("m-cer", 16, CY0, 228, CY1 - CY0, 3, 4, f)
    out += _r("m-cer", CX0, CY0, CX1 - CX0, CY1 - CY0, 4, 5, f, grow=False)
    out += _r("m-cer", 16, CY0, CX0 - 20, CY1 - CY0, 4, 5, f, grow=False)
    out += _r("m-cer", CX1 + 4, CY0, 244 - CX1 - 4, CY1 - CY0, 4, 5, f, grow=False)
    out += _r("m-cerx", CX0 + 3, CY0 + 3, CX1 - CX0 - 6, CY1 - CY0 - 6, 5, None, f, grow=False)
    els_wide, els_chip = "", ""
    for i in range(LAYERS):
        y = CY0 + gap * (i + 1) - 1
        a, b = (16, 190) if i % 2 == 0 else (70, 244)
        els_wide += f'<rect class="m-ni" x="{a}" y="{y:.1f}" width="{b - a}" height="2.2"/>'
        a2, b2 = (CX0, 190) if i % 2 == 0 else (70, CX1)
        if f >= 5:
            a2, b2 = (CX0 + 3, 187) if i % 2 == 0 else (73, CX1 - 3)
        els_chip += f'<rect class="m-ni" x="{a2}" y="{y:.1f}" width="{b2 - a2}" height="2.2"/>'
    out += _g(els_wide, 3, 4, f)
    out += _g(els_chip, 4, None, f)
    out += _t("錯開疊好幾百層（圖上畫十層）", 130, 182, 3, 4, f)
    # 第 4 步：切割
    out += _g(f'<rect class="blade" x="{CX0 - 3}" y="20" width="3" height="56"/>'
              f'<rect class="blade" x="{CX1 + 1}" y="20" width="3" height="56"/>'
              '<text class="sx-t" x="130" y="34" text-anchor="middle">從這裡切開</text>', 4, 5, f, "cut")
    out += _t("單數層的電極碰到左邊，雙數層碰到右邊", 130, 182, 4, 5, f)
    # 第 5 步：燒結
    zig = " ".join(f"l6,-5 l6,5" for _ in range(16))
    out += _g(f'<path class="heat" d="M36,52 {zig}"/><path class="heat" d="M36,184 {zig}"/>', 5, 6, f)
    out += _t("燒結後陶瓷變硬、縮小", 130, 206, 5, 6, f)
    # 第 6 步：端電極（銅）、鍍鎳、鍍錫
    for x0, x1 in ((CX0 - 12, CX0 + 3), (CX1 - 3, CX1 + 12)):
        out += _r("m-sn", x0 - 4, CY0 - 8, x1 - x0 + 8, CY1 - CY0 + 16, 6, None, f, grow=False)
        out += _r("m-ni", x0 - 2, CY0 - 6, x1 - x0 + 4, CY1 - CY0 + 12, 6, None, f, grow=False)
        out += _r("m-cu", x0, CY0 - 4, x1 - x0, CY1 - CY0 + 8, 6, None, f, grow=False)
    out += _t("兩端包上銅，再鍍鎳、鍍錫", 130, 186, 6, 7, f)
    # 第 7 步：量電容
    out += _g('<line class="needle" x1="10" y1="20" x2="22" y2="64"/>'
              '<line class="needle" x1="250" y1="20" x2="238" y2="64"/>'
              '<text class="sx-t" x="130" y="34" text-anchor="middle">兩端量電容值</text>', 7, None, f)
    out += _t("兩組電極隔著陶瓷，就是一顆電容", 130, 186, 7, None, f)
    note = _g('<text class="sx-t sx-note" x="244" y="12" text-anchor="end">示意，厚度不按比例</text>', None, None, f)
    return _svg(out + note, "積層陶瓷電容剖面視角", "sx-section")


MLCC_LEGEND = [("m-cer", "陶瓷", None, 5), ("m-cerx", "燒結後的陶瓷", 5, None), ("m-ni", "鎳電極", 2, None),
               ("m-cu", "銅端電極", 6, None), ("m-sn", "錫", 6, None)]

# -------------------------------------------------------- 剖面：連接器 ----

PINS = (60, 95, 130, 165, 200)


def conn_section(final: int) -> str:
    f = final
    out = ""
    # 第 2 步起：塑膠座（先畫，端子疊在上面）
    out += _g('<rect class="m-mold" x="40" y="22" width="180" height="40"/>'
              + "".join(f'<rect class="slot" x="{x - 2}" y="22" width="12" height="40"/>' for x in PINS)
              + '<text class="sx-t on-dark" x="130" y="46" text-anchor="middle">塑膠座</text>', 2, 3, f)
    out += _r("m-mold", 40, 104, 180, 44, 3, None, f, grow=False)
    # 料帶（第 3 步剪掉）
    out += _r("m-cu", 30, 180, 200, 10, 0, 3, f, grow=False)
    out += _g("".join(f'<circle class="kerf" cx="{x + 4}" cy="185" r="2.5"/>' for x in (45, 112, 147, 182, 216)), 0, 3, f)
    # 端子：第 0–2 步在下面、第 3 步起往上插進塑膠座
    for x in PINS:
        out += _r("m-cu", x, 80, 8, 100, 0, 3, f, grow=False)
        out += _r("m-au", x, 80, 8, 18, 1, 3, f, grow=False)
        out += _r("m-sn", x, 160, 8, 20, 1, 3, f, grow=False)
        out += _r("m-cu", x, 60, 8, 112, 3, None, f, grow=False)
        out += _r("m-au", x, 60, 8, 18, 3, None, f, grow=False)
        out += _r("m-sn", x, 152, 8, 20, 3, None, f, grow=False)
    out += _t("沖好的端子還連在料帶上", 130, 206, 0, 1, f)
    out += _t("頭鍍金（接觸點）、腳鍍錫（焊到電路板）", 130, 206, 1, 2, f)
    out += _t("端子插進塑膠座，剪掉料帶", 130, 206, 3, 4, f)
    # 第 4 步：對插治具
    out += _g('<rect class="sock" x="40" y="22" width="180" height="30"/>'
              '<text class="sx-t" x="130" y="41" text-anchor="middle">對插治具</text>', 4, None, f, "press")
    out += _t("插上去量導通、耐壓", 130, 206, 4, None, f)
    note = _g('<text class="sx-t sx-note" x="244" y="12" text-anchor="end">示意，不按比例</text>', None, None, f)
    return _svg(out + note, "連接器剖面視角", "sx-section")


CONN_LEGEND = [("m-cu", "銅合金", None, None), ("m-au", "金", 1, None), ("m-sn", "錫", 1, None),
               ("m-mold", "工程塑膠", 2, None)]

# ------------------------------------------------------------ 剖面：散熱 ----


def cool_section(final: int) -> str:
    f = final
    out = ""
    # 第 0–1 步：直的熱導管縱剖面
    wick = "".join(f'<circle class="m-cu wick" cx="{x}" cy="{y}" r="2.4"/>'
                   for x in range(34, 228, 6) for y in (99, 127))
    out += _g('<rect class="m-cu" x="28" y="90" width="204" height="6"/>'
              '<rect class="m-cu" x="28" y="130" width="204" height="6"/>' + wick, 0, 2, f)
    out += _g('<rect class="m-cu" x="24" y="90" width="6" height="46"/>'
              '<rect class="m-cu" x="230" y="90" width="6" height="46"/>', 1, 2, f)
    out += _t("銅管內壁燒上一層多孔的銅粉", 130, 160, 0, 1, f)
    # 第 1 步：熱的一端蒸發，冷的一端凝結
    out += _g('<path class="heat" d="M36,150 l8,-6 l8,6 l8,-6 l8,6"/>'
              '<text class="sx-t" x="52" y="168" text-anchor="middle">受熱</text>'
              '<path class="flow vap" d="M60,113 L196,113"/><path class="flow" d="M188,108 L198,113 L188,118"/>'
              '<path class="flow liq" d="M200,124 L64,124"/>'
              '<text class="sx-t" x="130" y="80" text-anchor="middle">水蒸氣跑到冷的那頭，凝結成水，再沿銅粉流回來</text>'
              '<text class="sx-t" x="214" y="168" text-anchor="middle">散熱</text>', 1, 2, f)
    # 第 2 步：打扁、折彎（側視）
    out += _g('<path class="hpipe" d="M40,170 L120,170 Q140,170 146,150 L170,70"/>'
              '<text class="sx-t" x="120" y="196" text-anchor="middle">壓扁、折成要的形狀</text>', 2, 3, f)
    # 第 3 步起：模組（側視）
    out += _g('<path class="hpipe" d="M40,166 L120,166 Q140,166 146,146 L170,66"/>', 3, None, f)
    out += _r("m-cu", 36, 166, 92, 10, 3, None, f, grow=False)
    fins = "".join(f'<rect class="m-al" x="{x}" y="58" width="2.4" height="92"/>' for x in range(150, 210, 6))
    out += _g(fins, 3, None, f)
    out += _t("鋁鰭片", 180, 52, 3, 4, f)
    out += _t("銅底板", 82, 196, 3, 4, f)
    out += _g('<circle class="m-sn" cx="132" cy="166" r="4"/><circle class="m-sn" cx="164" cy="104" r="4"/>'
              '<circle class="m-sn" cx="156" cy="132" r="4"/><circle class="m-sn" cx="60" cy="166" r="4"/>', 4, None, f)
    out += _t("焊點", 132, 196, 4, 5, f)
    # 第 5 步：風扇、熱源
    out += _r("m-mold", 56, 176, 52, 10, 5, None, f, grow=False)
    out += _g('<rect class="sock" x="214" y="60" width="26" height="88"/>'
              '<circle class="fan-hub" cx="227" cy="104" r="9"/>'
              '<path class="flow" d="M210,84 L196,84 M210,104 L196,104 M210,124 L196,124"/>', 5, None, f)
    out += _t("晶片（測試時用加熱塊）", 82, 204, 5, None, f)
    out += _t("風扇", 227, 52, 5, None, f)
    note = _g('<text class="sx-t sx-note" x="244" y="12" text-anchor="end">示意，不按比例</text>', None, None, f)
    return _svg(out + note, "散熱模組剖面視角", "sx-section")


COOL_LEGEND = [("m-cu", "銅", None, None), ("m-liquid", "水與水蒸氣", 1, 2), ("m-al", "鋁", 3, None),
               ("m-sn", "焊錫", 4, None)]


def legend(items, final: int) -> str:
    lis = "".join(
        f'<li class="sx-el{_on(a, z, final)}"{_attrs(a, z)}><i class="{cls}"></i>{esc(name)}</li>'
        for cls, name, a, z in items)
    return f'<ul class="sx-legend" aria-label="材料圖例">{lis}</ul>'


# ------------------------------------------------------ 氣冷與液冷 ----

def cooling_types() -> str:
    """氣冷模組與水冷板液冷：熱從晶片走到哪裡。"""
    def panel(k: int, title: str, sub: str, inner: str) -> str:
        return (f'<g transform="translate({10 + k * 300} 0)">{inner}'
                f'<text class="tt-h" x="135" y="184" text-anchor="middle">{esc(title)}</text>'
                f'<text class="tt-s" x="135" y="198" text-anchor="middle">{esc(sub)}</text></g>')

    fins = "".join(f'<rect class="m-al" x="{x}" y="30" width="3" height="90"/>' for x in range(150, 214, 7))
    air = ('<rect class="m-mold" x="40" y="146" width="70" height="12"/>'
           '<rect class="m-cu" x="34" y="134" width="82" height="12"/>'
           '<path class="hpipe" d="M44,134 L44,120 Q44,100 70,90 L150,70"/>'
           '<path class="hpipe" d="M100,134 L100,124 Q100,110 120,104 L150,96"/>'
           f'{fins}'
           '<rect class="sock" x="220" y="30" width="34" height="90"/><circle class="fan-hub" cx="237" cy="75" r="11"/>'
           '<path class="flow" d="M216,50 L200,50 M216,75 L200,75 M216,100 L200,100"/>'
           '<text class="tt-s" x="34" y="156" text-anchor="end">晶片</text>')
    liquid = ('<rect class="m-mold" x="40" y="146" width="70" height="12"/>'
              '<rect class="m-cu" x="30" y="126" width="90" height="20"/>'
              '<path class="loop-c" d="M50,126 L50,60 L200,60 L200,90"/>'
              '<path class="loop-h" d="M100,126 L100,80 L180,80 L180,90"/>'
              '<rect class="sock" x="160" y="90" width="64" height="40"/>'
              '<text class="tt-s" x="192" y="114" text-anchor="middle">分配裝置</text>'
              '<text class="tt-s" x="75" y="140" text-anchor="middle">水冷板</text>'
              '<text class="tt-s" x="125" y="54" text-anchor="middle">冷水進</text>'
              '<text class="tt-s" x="140" y="76" text-anchor="middle">熱水出</text>'
              '<text class="tt-s" x="34" y="156" text-anchor="end">晶片</text>')
    inner = (panel(0, "氣冷", "熱導管把熱帶到鰭片，風扇吹走", air)
             + panel(1, "水冷板液冷", "冷卻液流過貼在晶片上的金屬板", liquid))
    return ('<figure class="sm-fig"><svg class="tt-svg" viewBox="0 0 600 205" role="img" '
            'aria-label="氣冷模組與水冷板液冷的結構比較">'
            f'{inner}</svg><figcaption>兩種散熱方式的側面示意。橘色是銅，灰色是鋁。</figcaption></figure>')


__all__ = ["mlcc_section", "conn_section", "cool_section", "legend", "cooling_types",
           "MLCC_LEGEND", "CONN_LEGEND", "COOL_LEGEND"]
