"""半導體｜產業概覽：供應鏈地圖、一顆晶片的路、每個環節的五個問題。

範圍是半導體加上電路板（2026-12-11 使用者要求：半導體產業頁要包含相關產業，零組件是其中之一）。

內容是手寫的說明，不吃資料。每個環節固定回答五件事：做什麼、怎麼收錢、進入門檻、
全球主要廠商、台股公司。市占數字一律掛出處與期間（`semi_data.SOURCES`）；
查不到一致數字的環節只寫廠商名，不寫數字。

哪家公司屬於哪個環節是本站的分類，不是官方分類。這一頁只描述產業怎麼運作，
不評價任何一家公司，也不是投資建議。
"""
from __future__ import annotations

from .. import semi_art as art
from ..html import esc, section
from .semi_data import COMPANIES, REGISTER_DATE, cos, sources_list, src
from .semi_directory import DIRECTORY

LEDE = ("一顆晶片從設計、製造、封裝，到焊上電路板，要經過二十幾個環節。"
        "半導體和電路板兩條供應鏈，每個環節在做什麼、怎麼收錢、門檻在哪、台股有哪些公司，這一頁一次看完。")

# 欄：供應鏈地圖的四個直欄。make＝這一段的主角；feed＝供應他們的人。
COLUMNS = [
    ("design", "設計", "把功能變成電路圖", ("fabless", "asic"), ("ip", "eda")),
    ("fab", "製造", "把電路做在晶圓上", ("foundry", "memory", "compound", "power"),
     ("wafer", "mask", "equipment", "materials", "facility", "analysis")),
    ("backend", "封裝測試", "切開、封好、逐顆檢查", ("packaging", "testing"),
     ("substrate", "leadframe", "probe")),
    ("channel", "通路與模組", "賣到系統廠與消費者手上", ("distribution", "module"), ()),
    ("board", "電路板", "晶片最後焊在這上面", ("pcb", "fpc"), ("ccl", "pcbmat", "pcbeq")),
]

# 每個環節的五個回答。world_src：全球廠商那一格的數字出處（SOURCES 的鍵），沒有數字就不填。
SEGMENTS: dict[str, dict] = {
    "fabless": {
        "name": "IC 設計",
        "does": "只設計晶片，製造交給晶圓代工廠和封測廠，再用自己的品牌賣給手機、電腦、伺服器等客戶。",
        "money": "賣晶片，按顆計價。毛利高低看產品有沒有替代品。",
        "moat": "設計人才與矽智財的累積；先進製程開一次光罩的費用很高，做錯要重來；還要跟上客戶平台的認證時程。",
        "world": "輝達、高通、博通、超微、聯發科",
        "tw": ("2454", "3034", "2379", "8299", "6415", "5274", "5269", "4966", "6531"),
    },
    "asic": {
        "name": "設計服務",
        "does": "替沒有完整設計團隊的客戶（雲端業者、系統廠）把規格做成能量產的晶片，並代為向晶圓廠、封測廠下單。",
        "money": "分兩段：設計階段收委託設計費，量產後把晶片加價轉售給客戶。",
        "moat": "跟晶圓代工廠在先進製程與先進封裝上的合作關係；後段設計能力；拿得到產能。",
        "world": "博通與邁威爾的客製晶片部門、創意、世芯",
        "tw": ("3443", "3661", "3035"),
    },
    "ip": {
        "name": "矽智財",
        "does": "設計可以重複使用的電路區塊（處理器核心、記憶體單元、高速介面），授權給晶片設計公司放進自己的晶片。",
        "money": "簽約時收授權金；客戶的晶片開始出貨後，每片晶圓或每顆晶片再收一次權利金。",
        "moat": "每一代製程都要先通過晶圓廠驗證；客戶採用之後，同一條產品線很少更換。",
        "world": "安謀（Arm）、新思科技、益華電腦",
        "tw": ("3529", "6533", "6643"),
    },
    "eda": {
        "name": "設計軟體（EDA）",
        "does": "提供設計晶片用的軟體：畫電路、模擬、驗證，最後把電路轉成光罩圖形。",
        "money": "軟體授權，多半按年訂閱。",
        "moat": "工具要跟著每一代製程與晶圓廠一起開發；設計流程建立之後很難換。",
        "world": "新思科技 31%、益華電腦 30%、西門子 13%",
        "world_src": "eda",
        "tw": (),
    },
    "foundry": {
        "name": "晶圓代工",
        "does": "不設計自己的晶片，只替客戶把設計做成晶圓。",
        "money": "按片賣晶圓，製程越先進一片越貴。營收看產能利用率與製程組合。",
        "moat": "建廠與設備的資本支出極大；良率靠多年量產經驗累積；先進製程只剩少數幾家做得出來。",
        "world": "台積電 72.5%、三星 5.9%、中芯 5.4%、聯電 3.9%、格羅方德 3.2%；世界先進排第 8、力積電排第 10",
        "world_src": "foundry",
        "tw": ("2330", "2303", "5347", "6770"),
    },
    "memory": {
        "name": "記憶體",
        "does": "自己設計、自己製造記憶體（DRAM、快閃記憶體）。規格標準化，各家產品可以互相替代。",
        "money": "按容量賣。價格隨供需大幅起落，分合約價與現貨價。",
        "moat": "資本支出大，製程微縮靠專利與經驗；產業經過多次淘汰，DRAM 主要剩三家。",
        "world": "DRAM：三星 37.8%、SK 海力士 28.7%、美光 20.6%",
        "world_src": "dram",
        "tw": ("2408", "2344", "2337"),
    },
    "compound": {
        "name": "化合物半導體",
        "does": "用砷化鎵、碳化矽、氮化鎵這類材料做晶片或磊晶片，用在手機射頻、電動車功率元件、快速充電。",
        "money": "代工廠按片計價；磊晶廠賣長好薄膜的晶片。",
        "moat": "長晶與磊晶的良率；手機與車用客戶的認證時間長。",
        "world": "砷化鎵代工以穩懋規模最大；碳化矽有 Wolfspeed、英飛凌、意法半導體",
        "tw": ("3105", "8086", "3707"),
    },
    "power": {
        "name": "功率與分離式元件",
        "does": "做二極體、電晶體這類單一功能的元件，負責整流、開關、保護電路。很多廠商自己設計也自己製造。",
        "money": "按顆賣，單價低、數量大。車用與工業用的單價較高。",
        "moat": "車用認證時間長；成熟產品競爭者多，比的是成本與產能。",
        "world": "英飛凌、安森美、意法半導體、威世",
        "tw": ("2481", "5425"),
    },
    "packaging": {
        "name": "封裝",
        "does": "把晶圓切成一顆顆晶粒，接到載板或導線架上、封起來保護，讓它能焊上電路板。先進封裝把多顆晶粒並排或堆疊在一起。",
        "money": "按顆或按片收加工費；載板、金線等材料多半轉嫁給客戶。",
        "moat": "傳統封裝靠規模與成本；先進封裝需要接近晶圓廠等級的設備與製程，晶圓代工廠自己也在做。",
        "world": "前十大合計營收 415.6 億美元，其中日月光投控 185.4 億（近 45%）、艾克爾 63.2 億、長電科技 50 億；力成排第 5、南茂排第 10",
        "world_src": "osat",
        "tw": ("3711", "6239", "2441", "8150", "3374", "6147"),
    },
    "testing": {
        "name": "測試",
        "does": "用測試機台逐顆檢查晶片功能：切割前測一次（晶圓測試），封裝後再測一次（成品測試）。",
        "money": "按機台使用時間計費。晶片越複雜、測得越久，收得越多。",
        "moat": "測試機台的資本支出；要跟客戶一起開發測試程式；機台能不能跨客戶調度決定稼動率。",
        "world": "大型封裝廠多半兼做測試；專做測試的京元電子在封測前十大排第 9",
        "world_src": "osat",
        "tw": ("2449", "6257", "3264"),
    },
    "probe": {
        "name": "測試介面",
        "does": "做測試機台和晶片之間的接觸介面：探針卡接觸晶圓上的接點，測試座與測試載板接觸封裝好的晶片。每一款晶片都要訂做。",
        "money": "按件賣，屬於耗材。晶片改版或介面磨損就要重做。",
        "moat": "接點間距越來越細、訊號越來越快；要在客戶開發新晶片時就參與。",
        "world": "FormFactor、Technoprobe、Micronics Japan",
        "tw": ("6223", "6510", "6515", "6683"),
    },
    "substrate": {
        "name": "IC 載板",
        "does": "做晶粒和電路板之間那一片細線路板，把晶片上極密的接點展開成電路板接得上的間距。",
        "money": "按片賣。高階載板面積越大、層數越多越貴。",
        "moat": "細線路的良率；關鍵材料（增層膜）供應集中；擴產要兩三年。",
        "world": "揖斐電、新光電氣、欣興、奧特斯（AT&S）、三星電機",
        "tw": ("3037", "8046", "3189"),
    },
    "leadframe": {
        "name": "導線架與散熱片",
        "does": "導線架是傳統封裝用的金屬支架，承載晶粒並把訊號引出來。散熱片蓋在高功耗晶片上幫忙散熱。",
        "money": "按件賣，價格跟著銅價與加工難度走。",
        "moat": "精密沖壓與蝕刻；車用認證；高階散熱片要配合先進封裝的尺寸與平整度。",
        "world": "三井高科技、新光電氣、長華科技",
        "tw": ("2351", "6548", "3653"),
    },
    "wafer": {
        "name": "矽晶圓",
        "does": "把高純度多晶矽拉成單晶矽棒，切片、研磨、拋光成晶圓，賣給晶圓廠當基板。",
        "money": "按片賣，多數是長期合約，客戶會預付款鎖定供應。",
        "moat": "長晶與拋光的良率；客戶認證要一兩年；全球主要供應商只有五家。",
        "world": "信越化學、SUMCO、環球晶、Siltronic、SK Siltron（各機構統計的市占不一致，這裡不列數字）",
        "tw": ("6488", "3532", "6182", "5483", "3016"),
    },
    "mask": {
        "name": "光罩",
        "does": "把電路圖形做在石英玻璃板上，讓曝光機把圖形投影到晶圓。一款晶片要幾十張光罩。",
        "money": "按張賣。製程越先進，一套光罩越貴。",
        "moat": "先進製程的光罩多由晶圓代工廠自己做；獨立光罩廠主要做成熟製程。",
        "world": "凸版、大日本印刷、Photronics",
        "tw": ("2338",),
    },
    "equipment": {
        "name": "設備與零組件",
        "does": "做晶圓廠和封裝廠用的機台，以及機台裡的零組件、傳送晶圓與光罩的載具。",
        "money": "賣機台是一次性收入，跟著客戶的資本支出起落；零件與維修服務是持續性收入。",
        "moat": "前段關鍵機台由少數美國、日本、荷蘭廠商掌握；台廠多從零組件、濕製程與先進封裝設備切入。",
        "world": "艾司摩爾、應用材料、科林研發、東京威力科創、科磊",
        "tw": ("3413", "6937", "3680", "3131", "3583", "6187", "6640", "7734"),
    },
    "materials": {
        "name": "材料與化學品",
        "does": "供應製程裡會用掉的東西：光阻、特用化學品、特殊氣體、研磨液與研磨墊、鑽石碟。也包含代理這些材料的通路商。",
        "money": "按用量賣，跟著晶圓廠的產出量走，比設備穩定。",
        "moat": "純度與每一批的穩定度；換供應商要重新驗證，客戶不輕易更換。",
        "world": "信越化學、JSR、東京應化、默克、英特格",
        "tw": ("5434", "3010", "4755", "4749", "1560"),
    },
    "facility": {
        "name": "廠務與無塵室",
        "does": "蓋晶圓廠的無塵室，以及供應氣體、化學品、純水和排氣的管路系統。",
        "money": "按工程案認列營收，跟著客戶建廠進度走；完工後還有維護與改裝案。",
        "moat": "大型案的施工實績與安全紀錄；能不能跟著客戶到海外設廠。",
        "world": "多由各地的工程公司承攬",
        "tw": ("2404", "6139", "6196"),
    },
    "analysis": {
        "name": "檢測分析與再生晶圓",
        "does": "分析實驗室替客戶找出晶片失效的原因、檢驗材料結構。再生晶圓廠把測試用過的晶圓磨掉表層，讓它可以重複使用。",
        "money": "分析按件或按機台時間計費；再生晶圓按片收加工費。",
        "moat": "電子顯微鏡等分析設備的投資與人員經驗；再生晶圓要通過晶圓廠認證。",
        "world": "歐陸檢驗（EAG）、RS Technologies",
        "tw": ("3587", "8028"),
    },
    "distribution": {
        "name": "通路",
        "does": "向晶片原廠進貨，賣給數量龐大的中小型電子製造商，並提供技術支援、備貨與帳期。",
        "money": "賺進貨與出貨的價差，毛利率低，靠周轉。",
        "moat": "原廠代理權；營運資金與庫存管理；產業靠併購持續集中。",
        "world": "大聯大、文曄、艾睿（Arrow）、安富利（Avnet）",
        "tw": ("3702", "3036"),
    },
    "module": {
        "name": "記憶體模組",
        "does": "向記憶體原廠買 DRAM 與快閃記憶體晶片，配上控制晶片，做成記憶體模組、固態硬碟、記憶卡與隨身碟，"
                "用自己的品牌賣，或替客戶代工。",
        "money": "賣成品，賺晶片進價和成品售價之間的差價。記憶體價格起落會直接影響庫存價值與毛利。",
        "moat": "跟記憶體原廠的進貨關係、品牌與通路；工業用產品還要通過客戶驗證、承諾長期供貨。",
        "world": "金士頓（Kingston）、威騰電子（WD）、威剛、創見",
        "tw": ("2451", "3260", "4967", "8271", "4973", "8088", "8277", "3135"),
    },
    "pcb": {
        "name": "印刷電路板",
        "does": "做硬式電路板：把晶片、被動元件、連接器焊在上面，用一層層銅線路把它們接起來。"
                "從手機主機板、筆電、伺服器到汽車，每一台電子產品裡都有。",
        "money": "按面積或按片賣，依客戶設計訂做。層數越多、線路越細、材料越高階，單價越高。",
        "moat": "高層數與高密度板的良率；要通過客戶的產品認證；擴產要買鑽孔、電鍍、曝光等大量設備。"
                "一般板子競爭者多，比的是成本。",
        "world": "健鼎、華通、金像電、欣興、TTM、深南電路、滬電股份",
        "tw": ("2368", "3044", "2313", "2367", "5469", "6191", "3715", "8155", "6141"),
    },
    "fpc": {
        "name": "軟板",
        "does": "做可以彎折的軟性電路板，用在手機、平板、筆電、穿戴裝置與車上空間狹小、需要轉折的地方，"
                "例如連接螢幕、相機模組與電池。",
        "money": "按片賣，依客戶設計訂做；有些也把零件貼上去、組成模組一起賣。",
        "moat": "細線路與多層軟板的良率；跟著大客戶的新機開發；客戶集中，訂單起落跟著少數幾支產品走。",
        "world": "臻鼎、日本旗勝（Mektron）、東山精密、永豐（Young Poong）、台郡、嘉聯益",
        "tw": ("4958", "6269", "6153", "3390", "3321"),
    },
    "ccl": {
        "name": "銅箔基板",
        "does": "把玻纖布浸過樹脂做成膠片，再跟銅箔一起熱壓成銅箔基板（CCL）。它是電路板的底材，"
                "電路板廠買回去鑽孔、做線路、壓合成多層板。軟板用的是另一種以聚醯亞胺薄膜為底的軟性銅箔基板。",
        "money": "按張或按面積賣，膠片另外賣。價格跟著銅、玻纖布、樹脂的成本與材料等級走。",
        "moat": "高速、低損耗材料的配方與客戶認證：伺服器與網通板指定用哪一種材料，"
                "通過認證之後不輕易更換。一般材料規格化，比的是規模與成本。",
        "world": "建滔、生益科技、台光電、斗山、松下、聯茂、台燿、南亞",
        "tw": ("2383", "6213", "6274", "8039", "6672"),
    },
    "pcbmat": {
        "name": "基板原料",
        "does": "供應做銅箔基板的原料：電解銅箔、玻纖紗與玻纖布、樹脂；軟板用的聚醯亞胺（PI）薄膜也在這一段。",
        "money": "按重量或面積賣。銅箔價格是銅價加上加工費，玻纖布跟著原料與供需走。",
        "moat": "高頻高速用的低粗糙度銅箔、薄型與低介電玻纖布技術難度高、要通過認證；一般品項比的是規模。",
        "world": "銅箔：三井金屬、古河電工、長春、金居；玻纖布：日東紡、台玻、南亞、富喬；PI 薄膜：杜邦、鐘化、達邁",
        "tw": ("8358", "4989", "1815", "5475", "3645"),
    },
    "pcbeq": {
        "name": "電路板設備與耗材",
        "does": "供應電路板廠用的機台：鑽孔機、曝光機、壓合與壓膜設備、濕製程與電鍍線、自動光學檢測與電測、自動化搬運；"
                "也包含鑽針、墊板、化學品這類耗材，以及鑽孔、成型的加工代工。",
        "money": "設備是一次性收入，跟著電路板廠的擴產走；耗材與代工按用量收費，跟著電路板產量走。",
        "moat": "要配合電路板廠的製程一起調整；高階機台（雷射鑽孔、直接成像曝光）由少數國外廠商主導，"
                "台廠多從檢測、濕製程、自動化與耗材切入。",
        "world": "奧寶科技（科磊旗下）、Via Mechanics、Schmoll、大族數控",
        "tw": ("8021", "3563", "2467", "6664", "1595", "4577", "7795"),
    },
}

# 一顆晶片的路：六站。scene 是 semi_art.SCENES 的鍵；go 是「這一站有誰」連到的環節。
PATH: list[dict] = [
    {"scene": "blueprint", "title": "設計", "verb": "畫出電路",
     "body": "晶片設計公司用設計軟體把功能寫成電路，再排成幾十層的平面圖形。"
             "一顆先進晶片有上百億顆電晶體，靠軟體自動擺放與繞線，人負責決定架構與驗證。",
     "go": ("fabless", "asic", "ip", "eda"),
     "more": ("/semi/design/", "看 IC 設計流程的九步圖解")},
    {"scene": "maskset", "title": "光罩", "verb": "做成底片",
     "body": "設計完成後，每一層圖形各做成一張光罩：石英玻璃板上有不透光的圖形。"
             "把設計交給晶圓廠的這個時間點，業界叫投片。",
     "go": ("mask",)},
    {"scene": "wafer", "title": "晶圓製造", "verb": "一層層做出來",
     "body": "晶圓廠拿光罩當底片，在矽晶圓上重複沉積、微影、蝕刻、研磨，花上幾個月把電路一層層做出來。"
             "一片晶圓上同時做出幾百到幾千顆晶片。",
     "go": ("foundry", "memory", "wafer", "equipment", "materials"),
     "more": ("/semi/fab/", "看十二個步驟的圖解")},
    {"scene": "die", "title": "切割", "verb": "一片變很多顆",
     "body": "做好的晶圓先逐顆測試，把壞的標出來，再沿著切割道切成一顆顆晶粒。"
             "一片晶圓上好的晶粒占多少，就是良率。",
     "go": ("testing", "probe"),
     "more": ("/semi/packaging/", "看封裝與測試的十步圖解")},
    {"scene": "package", "title": "封裝", "verb": "封好、再測一次",
     "body": "晶粒接到載板上，蓋上封膠或散熱片保護，再做一次成品測試。"
             "封裝之後它才是一般人看到的那顆黑色晶片。",
     "go": ("packaging", "substrate", "leadframe")},
    {"scene": "board", "title": "裝上電路板", "verb": "賣到系統廠",
     "body": "封裝好的晶片由原廠直接出貨，或經過通路商，賣到系統廠，焊上電路板，"
             "成為手機、伺服器或汽車的一部分。",
     "go": ("distribution", "pcb", "ccl"),
     "more": ("/semi/pcb/", "看電路板怎麼做出來的十二步圖解")},
]
LAST = len(PATH) - 1

GROUPS = [
    ("design", "設計端", ("fabless", "asic", "ip", "eda")),
    ("manufacture", "製造端", ("foundry", "memory", "compound", "power")),
    ("backend", "封測端", ("packaging", "testing", "probe", "substrate", "leadframe")),
    ("upstream", "設備與材料", ("wafer", "mask", "equipment", "materials", "facility", "analysis")),
    ("channel", "通路與模組", ("distribution", "module")),
    ("board", "電路板與材料", ("pcb", "fpc", "ccl", "pcbmat", "pcbeq")),
]

CHAPTERS = [
    ("/semi/design/", "IC 設計流程", "從規格、架構、程式碼、驗證，一路到擺放、繞線、簽核與投片，九步圖解。", True),
    ("/semi/fab/", "晶圓製造前段", "一顆電晶體怎麼做出來：氧化、沉積、微影、蝕刻、佈植、研磨，十二步圖解。", True),
    ("/semi/packaging/", "封裝與測試", "晶圓測試、切割、打線、封膠、植球、成品測試，以及先進封裝的四種結構。", True),
    ("/semi/pcb/", "電路板製程", "從玻纖布、銅箔基板，到內層線路、壓合、鑽孔、電鍍、防焊，十二步圖解。", True),
]
# 不是製程圖解、但也掛在總覽頁下的頁
LISTS = [
    ("/semi/companies/", "公司總表", "官方產業別「半導體業」的上市櫃公司全部列出，加上電路板產業鏈的公司，每家一句話說它做什麼。"),
]


def _node(key: str) -> str:
    seg = SEGMENTS[key]
    n = segment_count(key)
    count = f'{n} 家' if n else "—"
    return (f'<a class="mp-n" href="#seg-{key}"><b>{esc(seg["name"])}</b>'
            f'<small>{count}</small></a>')


def supply_map() -> str:
    cols = ""
    for key, name, what, make, feed in COLUMNS:
        feed_html = (f'<div class="mp-feed"><p class="mp-l">供應他們的</p>'
                     f'{"".join(_node(k) for k in feed)}</div>') if feed else ""
        cols += (f'<div class="mp-col mp-{key}">'
                 f'<p class="mp-h"><b>{esc(name)}</b><span>{esc(what)}</span></p>'
                 f'<div class="mp-make">{"".join(_node(k) for k in make)}</div>'
                 f'{feed_html}</div>')
    return (f'<nav class="mp" aria-label="半導體供應鏈地圖">{cols}'
            '<p class="mp-end"><b>系統廠與品牌</b><span>手機、電腦、伺服器、汽車。不在這一頁的範圍。</span></p>'
            '</nav>'
            '<p class="sm-how">由左到右是一顆晶片經過的順序，最後焊上電路板；每一欄上面是主角，下面是供應他們設備、材料與工具的人。'
            '數字是公司總表裡歸在該環節的上市櫃家數，點進去看說明。'
            f'<a href="/semi/companies/">全部 {len(DIRECTORY)} 家的公司總表 →</a></p>')


def _path_step(index: int, step: dict) -> str:
    go = "、".join(f'<a href="#seg-{k}">{esc(SEGMENTS[k]["name"])}</a>' for k in step["go"])
    more = ""
    if step.get("more"):
        href, text = step["more"]
        more = f'<p class="sx-more"><a href="{esc(href)}">{esc(text)} →</a></p>'
    return (f'<li class="sx-step" data-title="{esc(step["title"])}">'
            f'<p class="sx-k"><i>{index + 1:02d}</i>{esc(step["verb"])}</p>'
            f'<h3>{esc(step["title"])}</h3>'
            f'<p>{esc(step["body"])}</p>'
            f'<dl class="sx-who"><dt>這一站有誰</dt><dd>{go}</dd></dl>{more}</li>')


def path_story() -> str:
    steps = "".join(_path_step(i, s) for i, s in enumerate(PATH))
    figure = (
        '<div class="sx-fig">'
        f'<p class="sx-head"><span class="sx-num">{LAST + 1:02d}／{LAST + 1:02d}</span>'
        f'<b class="sx-name">{esc(PATH[LAST]["title"])}</b>'
        f'<span class="sx-mach">{esc(art.SCENES[PATH[LAST]["scene"]][0])}</span></p>'
        f'<div class="sx-views"><figure>{art.machine_view(PATH, LAST, "晶片在這一站的樣子")}</figure></div>'
        '<div class="sx-ctl" hidden>'
        '<button type="button" class="sx-prev">上一站</button>'
        '<button type="button" class="sx-replay">重播這一站</button>'
        '<button type="button" class="sx-next">下一站</button>'
        '</div></div>')
    return (f'<div class="sx sx-one" data-steps="{len(PATH)}" data-base="1">{figure}'
            f'<ol class="sx-steps">{steps}</ol></div>')


def _segment(key: str) -> str:
    seg = SEGMENTS[key]
    world = esc(seg["world"])
    if seg.get("world_src"):
        world += f' {src(seg["world_src"])}'
    tw = cos(*seg["tw"]) if seg["tw"] else '<span class="sm-none">沒有主要的上市櫃公司</span>'
    n = segment_count(key)
    if n > len(seg["tw"]):
        tw += f'<a class="sg-all" href="/semi/companies/#cx-{key}">這一段全部 {n} 家 →</a>'
    return (f'<article class="sg" id="seg-{key}"><h3><a href="/semi/seg/{key}/">{esc(seg["name"])}</a></h3>'
            f'<p class="sg-does">{esc(seg["does"])}</p>'
            '<dl>'
            f'<dt>怎麼收錢</dt><dd>{esc(seg["money"])}</dd>'
            f'<dt>進入門檻</dt><dd>{esc(seg["moat"])}</dd>'
            f'<dt>全球主要廠商</dt><dd>{world}</dd>'
            f'<dt>台股公司</dt><dd>{tw}</dd>'
            '</dl>'
            f'<a class="sg-more" href="/semi/seg/{key}/">概況、景氣循環、上下游與名詞 →</a></article>')


def _chapters() -> str:
    items = ""
    for href, name, what, ready in CHAPTERS:
        if ready:
            items += (f'<li><a class="ch" href="{esc(href)}"><b>{esc(name)}</b>'
                      f'<span>{esc(what)}</span><i>閱讀 →</i></a></li>')
        else:
            items += (f'<li><div class="ch ch-wait"><b>{esc(name)}</b>'
                      f'<span>{esc(what)}</span><i>製作中</i></div></li>')
    for href, name, what in LISTS:
        items += (f'<li><a class="ch" href="{esc(href)}"><b>{esc(name)}</b>'
                  f'<span>{esc(what)}</span><i>查表 →</i></a></li>')
    return f'<ul class="chs">{items}</ul>'


def render(ctx: dict | None = None) -> str:
    total = len(DIRECTORY)
    body = [
        section("map", "供應鏈地圖", supply_map(),
                note=f"{len(SEGMENTS)} 個環節，{total} 家台股公司。"),
        section("path", "一顆晶片的路", path_story(),
                note="從設計檔到裝上電路板，六站。往下捲，圖會跟著換。"),
    ]
    for anchor, name, keys in GROUPS:
        body.append(section(
            anchor, name, f'<div class="sgs">{"".join(_segment(k) for k in keys)}</div>'))
    body.append(section("chapters", "製程圖解與公司總表", _chapters(),
                        note="四章圖解用動畫把機台和材料的變化一步一步畫出來。"))
    body.append(section(
        "notes", "資料與分類說明",
        '<ul class="sm-notes">'
        '<li><b>分類是本站的。</b>哪家公司放在哪個環節，是依主要業務所做的歸類，不是交易所的產業分類；'
        '一家公司常橫跨好幾個環節，這裡只放在最主要的一個。</li>'
        f'<li><b>公司名單。</b>代號與簡稱對照證交所與櫃買中心的上市櫃公司基本資料（{esc(REGISTER_DATE)}）。'
        '名單沒有列完，也不代表推薦；點公司名稱會開啟 Yahoo 奇摩股市的個股頁。</li>'
        '<li><b>市占數字。</b>只引用找得到出處與期間的數字，各家機構的統計口徑不同，不能跨來源相加或比較。'
        '查不到一致數字的環節只列廠商名。</li>'
        '<li><b>不是投資建議。</b>這一頁說明產業怎麼運作，不評價任何公司的股價或前景。</li>'
        '</ul>'
        f'<h3 class="sm-h">出處</h3>{sources_list()}'))
    return "".join(body)


def segment_count(key: str) -> int:
    """公司總表裡歸在這一段的家數（總覽卡片只列一部分，地圖上的數字是全部）。"""
    return sum(1 for v in DIRECTORY.values() if v[2] == key)


def used_codes() -> set[str]:
    return {code for seg in SEGMENTS.values() for code in seg["tw"]}


assert used_codes() <= set(COMPANIES), sorted(used_codes() - set(COMPANIES))
