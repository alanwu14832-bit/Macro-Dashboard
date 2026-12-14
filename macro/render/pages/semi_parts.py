"""半導體｜零組件怎麼做：積層陶瓷電容、連接器、散熱模組，三段圖解。

內容是手寫的說明，不吃資料。圖在 `semi_art_parts.py`，互動共用 `semi.js`（一頁三段，各自一組按鈕），
樣式共用 `semi.css`。每段的步驟順序、圖裡 `data-a`／`data-z` 的步數、STEPS 的索引是同一套編號，
改一個要改三個（`tests/test_semi.py` 釘住步數）。
"""
from __future__ import annotations

from .. import semi_art as art
from .. import semi_art_parts as parts
from ..html import esc, section
from .semi_data import cos
from .semi_fab import _step

MLCC_STEPS: list[dict] = [
    {"scene": "mixer", "title": "調漿", "verb": "起點",
     "body": "積層陶瓷電容的身體是陶瓷。把鈦酸鋇這類陶瓷粉，加上黏結劑和溶劑，放進球磨桶跟磨球一起滾，"
             "打散、拌勻成像優酪乳一樣的漿料。粉越細、越均勻，後面才能做出越薄的層。",
     "parts": "剖面看到的一顆顆小圓點，是陶瓷粉。",
     "who": ("堺化學、富士鈦（陶瓷粉體）", ())},
    {"scene": "caster", "title": "成膜", "verb": "刮成比紙還薄的帶子",
     "body": "漿料倒在移動的塑膠載帶上，經過一把刮刀，攤成厚度只有幾微米的陶瓷薄帶，烘乾後捲成一捲。"
             "這時的陶瓷還沒燒過，軟軟的，業界叫生胚。",
     "parts": "刮刀和載帶之間的縫隙，決定薄帶有多厚。",
     "who": ("", ())},
    {"scene": "eprint", "title": "印內電極", "verb": "印上金屬",
     "body": "用網版印刷，在薄帶上印一格一格的鎳漿，烘乾後就是電容的內電極。一張薄帶上同時印幾千顆電容的電極。",
     "parts": "網版鋪在薄帶上方，刮刀把鎳漿刮過去。",
     "who": ("", ())},
    {"scene": "stacker", "title": "疊層與壓合", "verb": "錯開疊幾百層",
     "body": "印好電極的薄帶一張張疊起來，每疊一層就把電極的位置錯開一點，讓單數層的電極靠左、雙數層的靠右。"
             "高容量的電容要疊好幾百層，再四面八方均勻加壓，壓成一整塊。",
     "parts": "圖上只畫十層。層越多、每層越薄，同樣大小能存的電越多。",
     "who": ("", ())},
    {"scene": "cutter", "title": "切割", "verb": "一塊切成上萬顆",
     "body": "壓好的整塊料用刀片切開，切成一顆顆米粒大小的晶片。切的位置剛好讓單數層的電極露在左邊、"
             "雙數層的露在右邊，等一下兩端各接一組。",
     "parts": "刀片一刀一刀往下壓，不是旋轉的鋸片。",
     "who": ("", ())},
    {"scene": "kiln", "title": "燒結", "verb": "燒到一千多度",
     "body": "先低溫把黏結劑燒掉，再送進一千多度的爐子燒結：陶瓷粉黏成緻密的一整塊，變硬、縮小。"
             "內電極用鎳，爐子裡要控制氣氛，免得鎳氧化。",
     "parts": "晶片放在承燒板上，慢慢通過一條長長的隧道爐。",
     "who": ("", ())},
    {"scene": "termdip", "title": "端電極與電鍍", "verb": "兩端包上金屬",
     "body": "晶片兩端沾上銅漿再燒一次，變成外電極，把裡面同一側的幾百層電極全部接在一起。"
             "接著鍍一層鎳、一層錫：鎳擋住焊錫侵蝕，錫讓它焊得上電路板。",
     "parts": "治具夾住一排晶片，兩端各沾一次銅漿。",
     "who": ("", ())},
    {"scene": "taper", "title": "測試與編帶", "verb": "量過才出貨",
     "body": "每一顆都要量電容值、漏電與耐壓，不合格的挑掉。合格品一顆顆裝進載帶的小格子裡，捲成一盤，"
             "電子代工廠的貼片機直接從盤上取用。",
     "parts": "兩組電極隔著一層層陶瓷，就是一顆電容。",
     "who": ("村田、三星電機、太陽誘電", ("2327", "2492", "6173", "3026"))},
]

CONN_STEPS: list[dict] = [
    {"scene": "stamper", "title": "沖壓端子", "verb": "起點",
     "body": "連接器裡負責導電的是金屬端子。一捲薄薄的銅合金帶送進連續沖壓模具，每往前走一格就沖一次，"
             "一路沖出形狀複雜的端子。端子先不切斷，還連在料帶上，方便後面一起電鍍、組裝。",
     "parts": "沖壓模具一分鐘可以沖上千次。",
     "who": ("", ())},
    {"scene": "reelplate", "title": "電鍍", "verb": "頭鍍金、腳鍍錫",
     "body": "連在料帶上的端子一路走過好幾槽電鍍液。跟別的端子接觸的地方鍍金，導電好、不生鏽、插拔很多次也不壞；"
             "要焊到電路板的腳鍍錫。金很貴，所以只鍍在需要的那一小段。",
     "parts": "料帶從左邊的捲盤出來，走過一槽槽電鍍液，再捲回右邊。",
     "who": ("", ())},
    {"scene": "molder", "title": "射出塑膠座", "verb": "做出外殼",
     "body": "塑膠座把端子固定在正確的位置、彼此絕緣。工程塑膠粒在射出機裡加熱熔化，推進精密模具，"
             "冷卻後取出。耐高溫的塑膠才撐得住後面焊電路板的溫度。",
     "parts": "料斗加料，螺桿加熱推料，右邊是模具。",
     "who": ("", ())},
    {"scene": "inserter", "title": "組裝", "verb": "端子插進塑膠座",
     "body": "組裝機把一排端子壓進塑膠座的孔裡，剪掉料帶。處理器插座有好幾千根端子，要一根不歪地裝好。",
     "parts": "端子從上面一排一起壓下去。",
     "who": ("", ())},
    {"scene": "ctest", "title": "檢測", "verb": "量過才出貨",
     "body": "用對插治具量每一根端子通不通、彼此之間有沒有短路、耐不耐高壓，再用相機量尺寸、看外觀，"
             "確定每根端子的高度都在範圍內，焊上電路板時才不會有空焊。",
     "parts": "上面的治具壓下去對插，旁邊的相機拍照量尺寸。",
     "who": ("安費諾、泰科電子、莫仕", ("3533", "3217", "2392", "3605", "6279"))},
]

COOL_STEPS: list[dict] = [
    {"scene": "pipesinter", "title": "熱導管：燒結銅粉", "verb": "起點",
     "body": "熱導管是一根中空的銅管。管子中間插一根心棒，縫隙填滿銅粉，送進爐子燒結，"
             "銅粉就在內壁黏成一層多孔的海綿狀結構，之後靠它把水吸回來。",
     "parts": "剖面上下兩條是銅管壁，裡面一顆顆的是燒結的銅粉。",
     "who": ("", ())},
    {"scene": "pipefill", "title": "注水、抽真空、封口", "verb": "讓它會搬熱",
     "body": "管子裡注入一點點水，抽成真空後封口。真空裡的水不到一百度就會沸騰：熱的一端水變成蒸氣，"
             "跑到冷的一端凝結成水、放出熱，水再沿著銅粉流回熱的一端。整個過程不用馬達，搬熱比實心的銅快很多。",
     "parts": "藍色虛線是水蒸氣往冷端走，淺藍色是水沿著銅粉流回來。",
     "who": ("", ())},
    {"scene": "bender", "title": "打扁、折彎", "verb": "配合機器的形狀",
     "body": "圓管壓扁，模組才放得進薄薄的筆電或伺服器；再沿著模具折出彎角，讓一端貼著晶片、一端接到鰭片。",
     "parts": "圖改成從側面看：一根壓扁、折彎的熱導管。",
     "who": ("", ())},
    {"scene": "finline", "title": "鰭片", "verb": "增加散熱面積",
     "body": "鋁捲沖成一片片很薄的鰭片，邊緣折出扣點，一片扣一片疊成一整排。面積越大，風扇越容易把熱吹走。",
     "parts": "灰色的直條是一片片鋁鰭片。",
     "who": ("", ())},
    {"scene": "reflow", "title": "焊接組裝", "verb": "接成一個模組",
     "body": "銅底板、熱導管、鰭片塗上焊錫膏組好，送進焊接爐。焊錫熔化後把三樣東西黏牢，"
             "熱才能順利從晶片傳到底板、熱導管，再傳到鰭片。",
     "parts": "圓點是焊點。底板貼晶片，熱導管把熱帶到鰭片。",
     "who": ("", ())},
    {"scene": "fantest", "title": "裝風扇與測試", "verb": "量熱阻",
     "body": "裝上風扇後，用加熱塊模擬晶片發熱，量底板和空氣的溫度差，算出熱阻：同樣的發熱量，溫度差越小，散熱越好。"
             "伺服器的液冷模組還要做加壓測漏。",
     "parts": "最下面是晶片（測試時用加熱塊），右邊是風扇。",
     "who": ("台達電、Vertiv", ("3017", "3324", "6230", "3338", "2421"))},
]


def story(steps: list[dict], section_svg, legend_items, view_name: str) -> str:
    final = len(steps) - 1
    html = "".join(_step(i, s) for i, s in enumerate(steps))
    figure = (
        '<div class="sx-fig">'
        f'<p class="sx-head"><span class="sx-num">{final:02d}／{final:02d}</span>'
        f'<b class="sx-name">{esc(steps[final]["title"])}</b>'
        f'<span class="sx-mach">{esc(art.SCENES[steps[final]["scene"]][0])}</span></p>'
        '<div class="sx-views">'
        f'<figure><figcaption>機台裡發生什麼事</figcaption>{art.machine_view(steps, final)}</figure>'
        f'<figure><figcaption>{esc(view_name)}</figcaption>{section_svg(final)}</figure>'
        '</div>'
        f'{parts.legend(legend_items, final)}'
        '<div class="sx-ctl" hidden>'
        '<button type="button" class="sx-prev">上一步</button>'
        '<button type="button" class="sx-replay">重播這一步</button>'
        '<button type="button" class="sx-next">下一步</button>'
        '</div></div>')
    return f'<div class="sx" data-steps="{len(steps)}">{figure}<ol class="sx-steps">{html}</ol></div>'


WHO = [
    ("陶瓷粉體、電極漿料", "堺化學、富士鈦、住友金屬礦山", ()),
    ("電容用鋁箔、陶瓷基板、磁性材料", "日本 JCC、京瓷", ("6175", "6127", "8121")),
    ("積層陶瓷電容", "村田、三星電機、太陽誘電、TDK", ("2327", "2492", "6173", "3026")),
    ("鋁質與固態電容", "日本貴彌功、尼吉康", ("2472", "6449", "2375")),
    ("連接器", "安費諾、泰科電子、莫仕、鴻騰精密", ("3533", "3217", "2392", "3526", "3605", "6279")),
    ("線材與線束", "立訊精密、矢崎", ("3665", "3023", "6197", "6715")),
    ("熱導管、均熱片與散熱模組", "奇鋐、雙鴻、尼得科超眾、台達電", ("3017", "3324", "6230", "3483", "3338", "6124")),
    ("液冷系統", "Vertiv、台達電", ("3017", "3324", "3483", "3338", "8996")),
    ("散熱風扇", "尼得科、台達電、山洋電氣", ("2421", "6275", "3071", "6591")),
]


def _who_table() -> str:
    body = "".join(
        f'<tr><th scope="row">{esc(name)}</th><td>{esc(world)}</td>'
        f'<td>{cos(*tw) if tw else "<span class=sm-none>沒有主要的上市櫃公司</span>"}</td></tr>'
        for name, world, tw in WHO)
    return ('<div class="table-wrap"><table class="sm-table"><thead><tr><th>環節</th>'
            '<th>全球主要廠商</th><th>台股相關公司</th></tr></thead>'
            f'<tbody>{body}</tbody></table></div>')


def render(ctx: dict | None = None) -> str:
    body = []
    body.append(section(
        "idea", "板子上除了晶片還有什麼",
        '<div class="sm-prose">'
        '<p>打開一台伺服器或一支手機，電路板上除了幾顆大晶片，還密密麻麻排著上千顆米粒大小的<b>被動元件</b>'
        '（電容、電阻、電感），讓電壓穩定、雜訊變少；板子和板子、板子和外面的設備之間靠<b>連接器與線材</b>接起來；'
        '發熱的晶片上面蓋著<b>散熱模組</b>。</p>'
        '<p>這一頁挑三樣最有代表性的東西，各用一段圖解說明怎麼做出來：用量最大的積層陶瓷電容、'
        '伺服器裡到處都是的連接器，以及把熱從晶片搬走的熱導管散熱模組。</p>'
        '</div>'
        '<p class="sm-how">往下捲，圖會跟著每一步變化。左邊是機台，右邊是同一時間零件的樣子；'
        '也可以用圖下方的按鈕一步一步看。三段各自獨立。</p>'))

    body.append(section(
        "mlcc", "一顆積層陶瓷電容",
        story(MLCC_STEPS, parts.mlcc_section, parts.MLCC_LEGEND, "電容的剖面"),
        note="陶瓷和金屬電極交錯疊幾百層，做成米粒大小的電容。共八步。"))

    body.append(section(
        "conn", "一個連接器",
        story(CONN_STEPS, parts.conn_section, parts.CONN_LEGEND, "端子與塑膠座"),
        note="金屬端子加塑膠座，以最簡單的一排端子示意。共五步。"))

    body.append(section(
        "cool", "一組散熱模組",
        story(COOL_STEPS, parts.cool_section, parts.COOL_LEGEND, "熱導管與模組"),
        note="以筆電與一般伺服器常見的熱導管氣冷模組示意。共六步。"))

    body.append(section(
        "liquid", "氣冷和液冷",
        parts.cooling_types()
        + '<div class="sm-prose">'
        '<p><b>氣冷</b>：上面畫的就是這一種。熱導管或均熱片把熱帶到鰭片，風扇把熱吹出機殼。'
        '結構簡單、便宜，筆電、桌機和大部分伺服器都用它。</p>'
        '<p><b>水冷板液冷</b>：AI 加速器一顆耗電上千瓦，風扇吹不走那麼多熱，'
        '改在晶片上貼一塊裡面有細流道的金屬板，讓冷卻液流過帶走熱。整個機櫃的冷卻液再送到冷卻液分配裝置，'
        '跟機房的冷卻水交換熱。水比空氣更能帶熱，但管路、快接頭不能漏，驗證更嚴。</p>'
        '<p>還有把整台伺服器泡進不導電液體的<b>浸沒式冷卻</b>，目前用得比較少。</p>'
        '</div>'))

    body.append(section(
        "who", "這一段有哪些公司", _who_table(),
        note="哪家公司屬於哪個環節是本站的分類，不是官方分類；一家公司常橫跨好幾個環節。"))

    body.append(section(
        "limits", "這一頁畫了什麼、省略了什麼",
        '<ul class="sm-notes">'
        '<li><b>只挑三樣。</b>電阻、電感、石英元件、線材的做法各不相同，這裡沒有畫；'
        '它們在各自的<a href="/semi/#passive">環節頁</a>有文字說明。</li>'
        '<li><b>比例誇大。</b>積層陶瓷電容實際疊幾百層、每層只有幾微米；圖上只畫十層。'
        '連接器只畫一排五根端子，實際產品從幾根到好幾千根都有。</li>'
        '<li><b>省略的步驟。</b>電容的脫脂、倒角、外觀分選，連接器的模具製作與包裝，'
        '散熱模組的表面處理與組裝治具都沒有畫。</li>'
        '<li><b>顏色是示意。</b>材料的顏色是為了區分，不是實際顏色。</li>'
        '<li><b>數字的來源。</b>「一支手機裡有上千顆電容」「AI 加速器一顆耗電上千瓦」「一千多度燒結」'
        '是業界通用的約略說法，各家各產品不同，沒有單一出處。</li>'
        '<li><b>公司名單。</b>代號與簡稱取自公開資訊觀測站；歸在哪個環節是本站的判斷。'
        '列出公司只是說明它在供應鏈的位置，不是推薦，也不是投資建議。</li>'
        '</ul>'))
    return "".join(body)


__all__ = ["MLCC_STEPS", "CONN_STEPS", "COOL_STEPS", "render", "story"]
