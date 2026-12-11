"""半導體｜封裝與測試：晶圓做好之後，怎麼變成一顆能焊上電路板的晶片。

內容是手寫的說明，不吃資料。圖在 `semi_art_back.py`，互動共用 `semi.js`，樣式共用 `semi.css`。
步驟的順序、圖裡 `data-a`／`data-z` 的步數、`STEPS` 的索引是同一套編號，改一個要改三個
（`tests/test_semi.py` 釘住步數）。
"""
from __future__ import annotations

from .. import semi_art as art
from .. import semi_art_back as back
from ..html import esc, section
from .semi_data import cos, sources_list, src
from .semi_fab import _step

STEPS: list[dict] = [
    {"scene": "wafer", "title": "做好的晶圓", "verb": "起點",
     "body": "前段做完的晶圓上已經有幾百到幾千顆電路，但還是連在一起的一整片，"
             "每一顆好不好也還不知道。後段要做三件事：挑出壞的、切開、包起來，最後再測一次。",
     "parts": "剖面畫的是兩顆相鄰的晶粒，中間那條空白是預留給刀子的切割道。",
     "who": ("", ("2330", "2303"))},
    {"scene": "prober", "title": "晶圓測試", "verb": "先挑出壞的",
     "body": "探針卡上有幾百到幾萬根細針，同時壓在晶粒的接點上；測試機送訊號進去、讀結果回來。"
             "探針台帶著晶圓一顆一顆移過去，壞的標記起來，後面就不封裝它，省下封裝的錢。",
     "parts": "上面是測試頭與探針卡，下面是帶著晶圓移動的探針台。",
     "who": ("愛德萬測試、泰瑞達（測試機）；東京精密、東京威力科創（探針台）；FormFactor（探針卡）",
             ("2449", "3264", "6257", "6223", "6510"))},
    {"scene": "grinder", "title": "研磨減薄", "verb": "把背面磨薄",
     "body": "晶圓正面貼上保護膠帶、翻過來，用鑽石砂輪把背面磨掉一大半。"
             "封裝要做得薄，晶片才塞得進手機；疊好幾層晶片時，每一層更要磨得更薄。",
     "parts": "砂輪和晶圓各自旋轉，只磨背面；電路在正面，被膠帶保護著。",
     "who": ("DISCO、東京精密", ())},
    {"scene": "dicer", "title": "切割", "verb": "一片切成很多顆",
     "body": "晶圓背面貼在框架的膠帶上，鑽石刀片沿著切割道切開，邊切邊沖水降溫、帶走粉屑。"
             "膠帶只切到一半，所以切完的晶粒還整齊黏在原位，方便下一台機器一顆一顆拿。",
     "parts": "刀片很薄，高速旋轉；也有用雷射切的做法。",
     "who": ("DISCO、東京精密", ())},
    {"scene": "diebond", "title": "黏晶", "verb": "放到載板上",
     "body": "吸嘴把好的晶粒一顆一顆從膠帶上吸起來，放到載板（或金屬導線架）上預先點好的黏晶膠上，"
             "再加熱讓膠硬化固定。一條載板上有好幾個位置，一次處理一整條。",
     "parts": "左邊是切好的晶圓，右邊是載板條，吸嘴在兩邊來回。",
     "who": ("Besi、ASMPT（黏晶機）", ("6640", "3037", "8046", "3189"))},
    {"scene": "wirebond", "title": "打線", "verb": "把晶粒接到載板",
     "body": "打線機的焊針拉著一條比頭髮還細的金線或銅線，先壓在晶粒的接點上，拉出一道弧，"
             "再壓到載板的接點上剪斷。一秒可以打十幾條，一顆晶片要打幾十到幾百條。",
     "parts": "焊針在晶粒和載板之間來回，每一條線都是一道拱起來的弧。",
     "who": ("庫力索法、ASMPT（打線機）；賀利氏、田中貴金屬（焊線）", ("3711", "6239", "2441", "8150"))},
    {"scene": "mold", "title": "封膠", "verb": "包起來保護",
     "body": "整條載板放進模具，合模後把加熱軟化的環氧樹脂擠進去，把晶粒和焊線整個包住，"
             "冷卻硬化後就是一般看到的黑色外殼。它擋住濕氣、灰塵和碰撞。",
     "parts": "上下兩塊模具合起來，中間的空間就是封裝的形狀。",
     "who": ("TOWA（封膠機）；力森諾科、住友電木（封膠材料）", ("7734",))},
    {"scene": "ballmount", "title": "植球", "verb": "長出腳",
     "body": "把整條翻過來，在載板背面的每個接點放上一顆小錫球，再進迴焊爐加熱，讓錫球熔接上去。"
             "之後這些錫球就是晶片焊上電路板的腳。",
     "parts": "植球頭一次放一整排錫球；這種封裝叫球柵陣列（BGA）。",
     "who": ("千住金屬（錫球）", ())},
    {"scene": "singulate", "title": "切單", "verb": "一條切成一顆顆",
     "body": "封膠和植球都是整條一起做，最後才沿著格線把它切成一顆一顆獨立的封裝。",
     "parts": "跟切晶圓一樣用刀片，只是這次切的是封膠和載板。",
     "who": ("DISCO", ())},
    {"scene": "handler", "title": "成品測試", "verb": "再測一次",
     "body": "分類機把封好的晶片一顆顆壓進測試座，測試機在不同的電壓、溫度下跑完整的測試，"
             "依結果分成良品、不良品，以及不同的速度等級。通過的才包裝出貨。",
     "parts": "推桿把晶片壓進測試座，測試座底下的彈簧針接到每一顆錫球。",
     "who": ("愛德萬測試、泰瑞達（測試機）；Cohu（分類機）", ("2449", "6515", "6683"))},
]
FINAL = len(STEPS) - 1


def story() -> str:
    steps = "".join(_step(i, s) for i, s in enumerate(STEPS))
    figure = (
        '<div class="sx-fig">'
        f'<p class="sx-head"><span class="sx-num">{FINAL:02d}／{FINAL:02d}</span>'
        f'<b class="sx-name">{esc(STEPS[FINAL]["title"])}</b>'
        f'<span class="sx-mach">{esc(art.SCENES[STEPS[FINAL]["scene"]][0])}</span></p>'
        '<div class="sx-views">'
        f'<figure><figcaption>機台裡發生什麼事</figcaption>{art.machine_view(STEPS, FINAL)}</figure>'
        f'<figure><figcaption>封裝的剖面</figcaption>{back.package_section(FINAL)}</figure>'
        '</div>'
        f'{back.legend(FINAL)}'
        '<div class="sx-ctl" hidden>'
        '<button type="button" class="sx-prev">上一步</button>'
        '<button type="button" class="sx-replay">重播這一步</button>'
        '<button type="button" class="sx-next">下一步</button>'
        '</div></div>')
    return f'<div class="sx" data-steps="{len(STEPS)}">{figure}<ol class="sx-steps">{steps}</ol></div>'


WHO = [
    ("封裝代工", "日月光投控、艾克爾、長電科技、通富微電", ("3711", "6239", "2441", "8150", "3374", "6147")),
    ("測試代工", "大型封裝廠多半兼做；專做測試的有京元電子、欣銓、矽格", ("2449", "3264", "6257")),
    ("晶圓廠自己做的先進封裝", "台積電、英特爾、三星", ("2330",)),
    ("測試機", "愛德萬測試、泰瑞達", ()),
    ("探針卡", "FormFactor、Technoprobe、Micronics Japan", ("6223", "6510")),
    ("測試座與測試板", "LEENO、ISC", ("6515", "6683")),
    ("研磨與切割設備", "DISCO、東京精密", ()),
    ("黏晶與打線設備", "Besi、ASMPT、庫力索法", ("6640",)),
    ("封膠設備與材料", "TOWA；力森諾科、住友電木", ("7734",)),
    ("先進封裝的濕製程、點膠與檢測", "東京威力科創、迪恩士、科林研發", ("3131", "3583", "6187")),
    ("載板", "揖斐電、新光電氣、欣興、奧特斯", ("3037", "8046", "3189")),
    ("導線架與散熱片", "三井高科技、新光電氣、長華科技", ("2351", "6548", "3653")),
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
        "idea", "後段在做什麼",
        '<div class="sm-prose">'
        '<p>晶圓廠交出來的是一整片晶圓，上面的電路細到沒辦法直接焊上電路板，也禁不起碰撞和濕氣。'
        '後段做三件事：<b>挑</b>（測出哪幾顆是壞的）、<b>包</b>（切開、接線、封起來、長出焊腳）、'
        '<b>再挑</b>（封好之後完整測一次、分等級）。</p>'
        '<p>這一段多半交給專業的封裝測試廠，也就是封測廠；近年最先進的封裝，晶圓代工廠也自己做。</p>'
        '</div>'
        '<p class="sm-how">往下捲，圖會跟著每一步變化。左邊是機台，右邊是同一時間的剖面：'
        '前四步看的是晶圓，第四步起看的是一顆封裝。也可以用圖下方的按鈕一步一步看。</p>'))

    body.append(section(
        "build", "一顆晶片怎麼封裝與測試", story(),
        note="以最常見的打線、球柵陣列封裝示意，共十步。"))

    body.append(section(
        "test", "為什麼要測兩次",
        '<div class="sm-prose">'
        '<p><b>晶圓測試</b>在切割前做，目的是省錢：壞的晶粒不要再花錢封裝。'
        '<b>成品測試</b>在封裝後做，因為切割、打線、封膠都可能把好的弄壞，而且要在接近實際使用的條件下'
        '確認速度與耗電，依結果分級出貨。不少晶片還會再做高溫長時間的預燒測試，或裝進接近真實的系統裡跑一遍。</p>'
        '<p>測試是按機台時間收費的：晶片越複雜、要測的功能越多，測得越久，測試費越高。'
        '把好幾顆晶片封在一起時，任何一顆是壞的整組就報廢，所以封裝前的測試越來越重要。</p>'
        '</div>'))

    body.append(section(
        "advanced", "先進封裝：把好幾顆晶片做成一顆",
        '<div class="sm-prose">'
        '<p>上面畫的打線封裝，一顆晶片只用幾十到幾百條線對外連接。'
        '高效能晶片需要的連線多得多，於是有了不同的做法：</p>'
        '</div>'
        + back.package_types()
        + '<div class="sm-prose">'
        '<p><b>覆晶</b>：晶粒翻面朝下，用整面的小凸塊直接接到載板，連線短、數量多，'
        '電腦的處理器與顯示晶片大多這樣封。</p>'
        '<p><b>2.5D</b>：一顆晶片的面積受曝光機一次能照的範圍限制（約 26×33 毫米），'
        '做不了更大，就把運算晶片和高頻寬記憶體（HBM）並排放在一片佈滿細線路的矽中介層上，再整片接到載板。'
        'AI 加速器多用這種做法。台積電的 CoWoS 是代表。</p>'
        '<p><b>3D</b>：把晶片直接疊起來，接點做在晶片表面，上下面對面接合。'
        '高頻寬記憶體本身就是好幾層 DRAM 疊起來、用穿過矽的垂直導線（TSV）連通。'
        '台積電的 SoIC、英特爾的 Foveros 屬於這一類。</p>'
        '<p>這些做法用到的機台和製程越來越像晶圓廠，所以晶圓代工廠也做先進封裝；'
        '封測廠則有自己的平台，兩者既合作也競爭。</p>'
        '</div>'))

    body.append(section(
        "who", "這一段有哪些公司",
        _who_table()
        + f'<p class="sm-how">封測廠的規模：2024 年前十大封測廠合計營收 415.6 億美元，其中日月光投控約占四成五 '
        f'{src("osat")}。</p>',
        note="哪家公司屬於哪個環節是本站的分類，不是官方分類；一家公司常橫跨好幾個環節。"))

    body.append(section(
        "limits", "這一頁畫了什麼、省略了什麼",
        '<ul class="sm-notes">'
        '<li><b>只畫了一種封裝。</b>圖上是打線加錫球的球柵陣列封裝，流程最完整、最好懂。'
        '覆晶、晶圓級封裝、先進封裝的步驟不同，順序也不一樣。</li>'
        '<li><b>比例誇大。</b>晶粒、封膠、載板、錫球的厚度不按比例；剖面裡的線路也大幅簡化。</li>'
        '<li><b>省略的步驟。</b>封膠後的雷射刻字、植球後的迴焊與清洗、出貨前的外觀檢查與包裝都沒有畫。</li>'
        '<li><b>顏色是示意。</b>材料的顏色是為了區分，不是實際顏色。</li>'
        '<li><b>數字的來源。</b>封測營收出自下方出處；「幾十到幾百條線」「一秒十幾條」是業界通用的約略說法，'
        '各家各產品不同，沒有單一出處。</li>'
        '<li><b>公司名單。</b>代號與簡稱取自公開資訊觀測站；歸在哪個環節是本站的判斷。'
        '列出公司只是說明它在供應鏈的位置，不是推薦，也不是投資建議。</li>'
        '</ul>'
        f'<h3 class="sm-h">出處</h3>{sources_list()}'))
    return "".join(body)


__all__ = ["STEPS", "FINAL", "render", "story"]
