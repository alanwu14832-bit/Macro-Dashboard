"""半導體｜IC 設計流程：從一份規格到一套光罩圖檔。

內容是手寫的說明，不吃資料。圖在 `semi_art_design.py`，互動共用 `semi.js`，樣式共用 `semi.css`。
步驟的順序、圖裡 `data-a`／`data-z` 的步數、`STEPS` 的索引是同一套編號，改一個要改三個
（`tests/test_semi.py` 釘住步數）。設計沒有機台，`mach` 是那一步用的工具，顯示在圖的右上角。
"""
from __future__ import annotations

from .. import semi_art_design as art
from ..html import esc, section
from .semi_data import cos, sources_list, src
from .semi_fab import _step

STEPS: list[dict] = [
    {"title": "規格", "verb": "決定要做什麼", "mach": "規格書",
     "body": "設計從一份規格開始：這顆晶片要做什麼、要多快、最多耗多少電、面積多大、用哪一個製程。"
             "客戶（手機廠、雲端業者）常一起參與。這些數字彼此拉扯：要更快，通常就更耗電、更大顆、更貴。",
     "parts": "規格書上的數字是示意，不是任何一顆真實的晶片。",
     "who": ("晶片設計公司與它的客戶一起定", ("2454", "3034", "2379"))},
    {"title": "架構", "verb": "切成功能區塊", "mach": "架構規劃",
     "body": "架構師把晶片切成幾個功能區塊：處理器核心、繪圖、AI 加速、影像處理、對外介面、記憶體控制器，"
             "並決定它們之間怎麼傳資料。不是每一塊都自己設計，處理器核心、高速介面這類標準零件常向矽智財公司授權。",
     "parts": "虛線框是向外授權來的矽智財。",
     "who": ("安謀（Arm）、新思科技、益華電腦（矽智財）", ("3529", "6533", "6643"))},
    {"title": "寫 RTL", "verb": "用程式碼描述電路", "mach": "程式碼編輯器",
     "body": "工程師用硬體描述語言（Verilog、VHDL 等）寫出每個區塊在每一拍時脈要做什麼。"
             "這一層叫暫存器傳輸級（RTL）：還看不到電晶體，看起來像程式，描述的卻是電路。",
     "parts": "右邊是一個 8 位元計數器：每一拍加 1，reset 時歸零。",
     "who": ("各家設計公司的工程師自己寫", ())},
    {"title": "驗證", "verb": "確認它做的是對的", "mach": "模擬器",
     "body": "用模擬器餵進各種輸入，看輸出的波形跟預期是否一致。晶片做出來就改不了，所以這是整個流程最花人力的一段；"
             "大型晶片還會先放到可程式化的硬體（FPGA）或專用的硬體模擬器上，直接跑真的軟體。",
     "parts": "波形圖：clk 是時脈，reset 放開之後，count 每一拍加 1。",
     "who": ("新思科技、益華電腦、西門子（模擬與驗證工具）", ())},
    {"title": "邏輯合成", "verb": "翻譯成邏輯閘", "mach": "邏輯合成工具",
     "body": "合成工具把程式碼翻譯成由邏輯閘與正反器組成的電路圖，叫網表。"
             "它從晶圓廠提供的標準元件庫裡挑元件，在速度、面積、耗電之間取捨。",
     "parts": "左邊是組成加法器的邏輯閘，右邊是存住結果的正反器（D 進、Q 出），虛線是時脈。",
     "who": ("新思科技、益華電腦", ())},
    {"title": "擺放", "verb": "決定每個元件放哪裡", "mach": "佈局工具",
     "body": "進入實體設計。先規劃晶片的平面：大塊的記憶體放哪裡、電源怎麼送、對外的接點排在四周；"
             "再把上千萬到上億個標準元件一排一排擺進去。放得好，線就短，訊號就快。",
     "parts": "大方塊是記憶體，細長的小格是一個個標準元件，四周是對外的接點。",
     "who": ("新思科技、益華電腦（佈局繞線工具）；設計服務公司常承接這一段", ("3443", "3661", "3035"))},
    {"title": "繞線", "verb": "把元件連起來", "mach": "繞線工具",
     "body": "繞線工具用十幾層金屬線把所有元件連起來。同一層的線多半走同一個方向，上下層之間用通孔接通。"
             "這些線，就是前段製程最後做出來的那幾層銅線。",
     "parts": "橫的、直的是不同層的金屬線，小方點是層與層之間的通孔。",
     "who": ("新思科技、益華電腦", ())},
    {"title": "簽核", "verb": "交出去前的總檢查", "mach": "簽核工具",
     "body": "投片前要通過一連串檢查：每一條路徑的訊號能不能在一拍之內跑完（時序）、耗電與發熱、"
             "有沒有違反晶圓廠的設計規則、佈局跟電路圖是否一致。沒過就回頭改擺放或繞線，常要來回好幾輪。",
     "parts": "粗線是最慢的一條路徑，它決定了這顆晶片最快能跑多快。",
     "who": ("新思科技、益華電腦、西門子；設計規則由晶圓廠提供", ("2330",))},
    {"title": "投片", "verb": "交給晶圓廠", "mach": "光罩圖檔",
     "body": "全部通過後，把每一層的圖形存成一個檔案（GDSII 或 OASIS 格式）交出去，接下來就是做光罩、開始製造。"
             "這一刻叫投片（tape-out），因為早年真的是把檔案存在磁帶上送過去。",
     "parts": "一層一個圖形；先進製程一套有幾十層。",
     "who": ("晶圓代工廠與光罩廠", ("2330", "2338"))},
]
FINAL = len(STEPS) - 1


def _design_step(index: int, step: dict) -> str:
    html = _step(index, {**step, "who": step["who"]})
    html = html.replace('<li class="sx-step"', f'<li class="sx-step" data-mach="{esc(step["mach"])}"', 1)
    if index == FINAL:
        html = html.replace("</li>", '<p class="sx-more"><a href="/semi/fab/">接下來：晶圓製造前段 →</a></p></li>', 1)
    return html


def story() -> str:
    steps = "".join(_design_step(i, s) for i, s in enumerate(STEPS))
    figure = (
        '<div class="sx-fig">'
        f'<p class="sx-head"><span class="sx-num">{FINAL:02d}／{FINAL:02d}</span>'
        f'<b class="sx-name">{esc(STEPS[FINAL]["title"])}</b>'
        f'<span class="sx-mach">{esc(STEPS[FINAL]["mach"])}</span></p>'
        '<div class="sx-views">'
        f'<figure><figcaption>現在在哪一層</figcaption>{art.ladder(FINAL)}</figure>'
        f'<figure><figcaption>這一層長什麼樣</figcaption>{art.view(FINAL)}</figure>'
        '</div>'
        '<div class="sx-ctl" hidden>'
        '<button type="button" class="sx-prev">上一步</button>'
        '<button type="button" class="sx-replay">重播這一步</button>'
        '<button type="button" class="sx-next">下一步</button>'
        '</div></div>')
    return f'<div class="sx" data-steps="{len(STEPS)}">{figure}<ol class="sx-steps">{steps}</ol></div>'


WHO = [
    ("IC 設計公司", "輝達、高通、博通、超微、聯發科",
     ("2454", "3034", "2379", "8299", "6415", "5274", "5269", "4966", "6531")),
    ("設計服務", "創意、世芯，以及博通、邁威爾的客製晶片部門", ("3443", "3661", "3035")),
    ("矽智財", "安謀（Arm）、新思科技、益華電腦", ("3529", "6533", "6643")),
    ("設計軟體（EDA）", "新思科技、益華電腦、西門子", ()),
    ("設計規則與元件庫", "由晶圓代工廠提供：台積電、三星、英特爾等", ("2330", "2303")),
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
        "idea", "IC 設計在做什麼",
        '<div class="sm-prose">'
        '<p>設計公司交出去的不是晶片，而是一套圖檔：晶片上每一層要長什麼樣子。'
        '一顆先進晶片有上百億個電晶體，沒有人一個一個畫，而是一層一層往下翻譯：'
        '先寫規格，切成功能區塊，用程式碼描述電路，翻成邏輯閘，再擺成實際的平面圖。'
        '越往下越接近實體，細節也越多。</p>'
        '<p>每一層都靠設計軟體（EDA）完成，很多零件直接向矽智財公司授權，不必自己從頭設計。'
        '大型晶片從規格到投片，常要一到兩年以上。</p>'
        '</div>'
        '<p class="sm-how">往下捲，圖會跟著每一步變化。左邊是目前在哪一層，右邊是那一層實際長的樣子。'
        '也可以用圖下方的按鈕一步一步看。</p>'))

    body.append(section(
        "build", "從規格到投片", story(),
        note="以一顆手機處理器為例示意，共九步。"))

    body.append(section(
        "right", "為什麼要一次做對",
        '<div class="sm-prose">'
        '<p>軟體寫錯了可以發更新，晶片做錯了只能重做。先進製程一套光罩很貴，'
        '重新投片又要再等幾個月的製造時間，可能錯過客戶產品上市的時機。'
        '所以業界常說，驗證佔掉一半以上的工夫。</p>'
        '<p>如果錯誤不大，有時只改最上面幾層金屬線的連法，只重做那幾張光罩，省下時間和錢。'
        '這也是為什麼設計時常會預留一些備用的元件，散在晶片各處。</p>'
        '</div>'))

    body.append(section(
        "split", "設計這一行怎麼分工",
        '<div class="sm-prose">'
        '<p><b>IC 設計公司</b>從頭做到尾，用自己的品牌賣晶片。'
        '<b>設計服務公司</b>替沒有完整團隊的客戶接手，特別是擺放、繞線、簽核這幾段，並代客戶向晶圓廠下單。'
        '<b>矽智財公司</b>賣現成的區塊，收授權金與每顆晶片的權利金。'
        '<b>設計軟體公司</b>賣每一步都要用的工具。</p>'
        '<p>晶圓代工廠也在裡面：它提供設計規則與標準元件庫，設計是照某一家、某一個製程的規則做的。'
        '要換一家代工廠，後半段的實體設計通常得重做，這是客戶不輕易換廠的原因之一。</p>'
        '</div>'))

    body.append(section(
        "who", "這一段有哪些公司",
        _who_table()
        + f'<p class="sm-how">設計軟體的市占：新思科技 31%、益華電腦 30%、西門子 13% {src("eda")}。</p>',
        note="哪家公司屬於哪個環節是本站的分類，不是官方分類；一家公司常橫跨好幾個環節。"))

    body.append(section(
        "limits", "這一頁畫了什麼、省略了什麼",
        '<ul class="sm-notes">'
        '<li><b>流程簡化。</b>實際的流程會反覆來回，很多步驟同時進行；類比電路、記憶體、射頻晶片的設計方式也不一樣。'
        '這裡畫的是數位晶片最常見的順序。</li>'
        '<li><b>圖是示意。</b>規格書的數字、程式碼、波形、佈局都是為了說明而畫的，不是任何一顆真實晶片。</li>'
        '<li><b>省略的步驟。</b>可測試性設計（讓晶片出廠後測得到）、電源與時脈網路、功能安全等都沒有畫。</li>'
        '<li><b>數字的來源。</b>設計軟體的市占出自下方出處；「上百億個電晶體」「一到兩年」「驗證佔一半以上」'
        '是業界通用的約略說法，各家各產品不同，沒有單一出處。</li>'
        '<li><b>公司名單。</b>代號與簡稱取自公開資訊觀測站；歸在哪個環節是本站的判斷。'
        '列出公司只是說明它在供應鏈的位置，不是推薦，也不是投資建議。</li>'
        '</ul>'
        f'<h3 class="sm-h">出處</h3>{sources_list()}'))
    return "".join(body)


__all__ = ["STEPS", "FINAL", "render", "story"]
