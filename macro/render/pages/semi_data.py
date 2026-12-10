"""半導體頁共用的公司名單與出處。

公司的代號、簡稱、上市櫃別取自公開資訊觀測站的公司基本資料（2026-12-10 的檔）。
**哪一家屬於哪個環節是本站的分類**：官方只分到「半導體業」這一層，再往下沒有官方分類，
一家公司也常常橫跨好幾個環節。頁面上要寫明這一點，名單要給使用者過目。

連結一律連到 Yahoo 奇摩股市的個股頁（使用者指定）：上市 `.TW`、上櫃 `.TWO`。
"""
from __future__ import annotations

from ..html import esc

# 代號 → (簡稱, 市場)。L＝上市，O＝上櫃。
COMPANIES: dict[str, tuple[str, str]] = {
    "2330": ("台積電", "L"), "2303": ("聯電", "L"), "5347": ("世界", "O"), "6770": ("力積電", "L"),
    "2454": ("聯發科", "L"), "3034": ("聯詠", "L"), "2379": ("瑞昱", "L"), "3443": ("創意", "L"),
    "3661": ("世芯-KY", "L"), "3035": ("智原", "L"), "3529": ("力旺", "O"), "6533": ("晶心科", "L"),
    "6643": ("M31", "O"), "2408": ("南亞科", "L"), "2344": ("華邦電", "L"), "2337": ("旺宏", "L"),
    "3105": ("穩懋", "O"), "8086": ("宏捷科", "O"), "3707": ("漢磊", "O"), "3016": ("嘉晶", "L"),
    "3711": ("日月光投控", "L"), "6239": ("力成", "L"), "2449": ("京元電子", "L"), "6257": ("矽格", "L"),
    "8150": ("南茂", "L"), "2441": ("超豐", "L"), "3374": ("精材", "O"), "6147": ("頎邦", "O"),
    "3264": ("欣銓", "O"), "6223": ("旺矽", "O"), "6510": ("精測", "O"), "6515": ("穎崴", "L"),
    "6683": ("雍智科技", "O"), "3037": ("欣興", "L"), "8046": ("南電", "L"), "3189": ("景碩", "L"),
    "6488": ("環球晶", "O"), "3532": ("台勝科", "L"), "6182": ("合晶", "O"), "5483": ("中美晶", "O"),
    "2338": ("光罩", "L"), "5434": ("崇越", "L"), "3010": ("華立", "L"), "4755": ("三福化", "L"),
    "4749": ("新應材", "O"), "1560": ("中砂", "L"), "3413": ("京鼎", "L"), "3680": ("家登", "O"),
    "6937": ("天虹", "L"), "6196": ("帆宣", "L"), "3131": ("弘塑", "O"), "3583": ("辛耘", "L"),
    "6187": ("萬潤", "O"), "6640": ("均華", "O"), "7734": ("印能科技", "O"), "2404": ("漢唐", "L"),
    "6139": ("亞翔", "L"), "3702": ("大聯大", "L"), "3036": ("文曄", "L"), "8299": ("群聯", "O"),
    "6415": ("矽力*-KY", "L"), "5274": ("信驊", "O"), "5269": ("祥碩", "L"), "4966": ("譜瑞-KY", "O"),
    "2481": ("強茂", "L"), "5425": ("台半", "O"), "2351": ("順德", "L"), "6548": ("長科*", "O"),
    "3653": ("健策", "L"), "3587": ("閎康", "O"), "8028": ("昇陽半導體", "L"), "6531": ("愛普*", "L"),
}

REGISTER_DATE = "2026-12-10"


def yahoo_url(code: str) -> str:
    suffix = "TW" if COMPANIES[code][1] == "L" else "TWO"
    return f"https://tw.stock.yahoo.com/quote/{code}.{suffix}"


def co(code: str) -> str:
    """一家公司：簡稱加代號，連到 Yahoo 奇摩股市的個股頁。"""
    name = COMPANIES[code][0]
    return (f'<a class="co" href="{yahoo_url(code)}" target="_blank" rel="noopener">'
            f'{esc(name)}<i>{code}</i></a>')


def cos(*codes: str) -> str:
    return '<span class="cos">' + "".join(co(code) for code in codes) + "</span>"


# 出處。每個市占率數字都要對得上這裡的一筆，並在頁面上寫明資料期。
SOURCES = {
    "foundry": {
        "what": "晶圓代工營收市占（前十大）",
        "period": "2026 年第 2 季",
        "by": "TrendForce 新聞稿，2026-09-09",
        "url": "https://www.trendforce.com/presscenter/news/20260909-13225.html",
    },
    "dram": {
        "what": "DRAM 營收市占",
        "period": "2026 年第 3 季",
        "by": "TrendForce 新聞稿，evertiq 2026-12-01 轉述",
        "url": "https://evertiq.com/news/2026-12-01-dram-revenue-jumps-245-as-cloud-giants-keep-ordering",
    },
    "osat": {
        "what": "封測營收（前十大）",
        "period": "2024 年全年",
        "by": "TrendForce 新聞稿，2025-05-13",
        "url": "https://www.trendforce.com/presscenter/news/20250513-12577.html",
    },
    "eda": {
        "what": "EDA 市占",
        "period": "2024 年",
        "by": "TrendForce 新聞報導引述，2025-07-03",
        "url": "https://www.trendforce.com/news/?p=41625",
    },
}


def src(key: str) -> str:
    """數字後面的出處標記：資料期加來源，連到原文。"""
    item = SOURCES[key]
    return (f'<a class="sm-cite" href="{esc(item["url"])}" target="_blank" rel="noopener">'
            f'{esc(item["period"])}，{esc(item["by"])}</a>')


def sources_list() -> str:
    rows = "".join(
        f'<li><b>{esc(item["what"])}</b>　{esc(item["period"])}　'
        f'<a href="{esc(item["url"])}" target="_blank" rel="noopener">{esc(item["by"])}</a></li>'
        for item in SOURCES.values())
    return f'<ul class="sm-src">{rows}</ul>'
