"""公司債利差：聯準會的 GZ 利差與超額溢酬（月）、OFR 壓力指數的信用分項（日）。

2026-12-23 以前這裡用的是 FRED 上的 ICE BofA 利差指數。兩個問題讓它不能再用：

- FRED 從 2026-04 起只給最近三年。頁面照樣寫「十年百分位」，把一個在十年裡偏低的
  利差說成「十年第 93 百分位」——方向相反，而且沒有任何東西報錯。
- FRED 的序列說明寫明：未經 ICE 書面同意不得重製這份資料。

換成兩份聯邦機構自己發布的檔案：

- **聯準會 GZ 利差與超額溢酬**（`GZ_SPREAD`、`EBP`）：Gilchrist–Zakrajšek 用一大批美國
  非金融公司的無擔保債算出來的平均利差，以及扣掉預期違約之後剩下的部分。1973 年起，
  月資料，每月第四個工作日更新，**每次更新會重估整段歷史**。內容屬公共領域，
  引用時註明聯準會。它不是高收益債專屬的指標，頁面上不要叫它「高收益利差」。
- **OFR 金融壓力指數的信用分項**（`OFR_CREDIT`）：美國財政部金融研究辦公室的日資料，
  2000 年起、落後兩個交易日。單位是「對指數的貢獻」，不是百分點；大於 0 是壓力高於
  平均。給需要每天跟 VIX 對照的地方用（`compute/market.py`）。
"""
from __future__ import annotations

import csv
import io

from .. import http
from ..series import EMPTY, Series

EBP_URL = "https://www.federalreserve.gov/econres/notes/feds-notes/ebp_csv.csv"
EBP_PAGE = ("https://www.federalreserve.gov/econres/notes/feds-notes/"
            "updating-the-recession-risk-and-the-excess-bond-premium-20161006.html")
OFR_URL = "https://www.financialresearch.gov/financial-stress-index/data/fsi.csv"
OFR_PAGE = "https://www.financialresearch.gov/financial-stress-index/"
MIN_TTL = 6 * 3600       # 一份每月、一份每天更新，用不著每一輪都重抓

# 序列代號 → (網址, 日期欄, 數值欄, 名稱, 單位, 頻率, 來源)
SERIES = {
    "GZ_SPREAD": (EBP_URL, "date", "gz_spread", "公司債利差（GZ）", "%", "m", "聯準會"),
    "EBP": (EBP_URL, "date", "ebp", "超額債券溢酬", "%", "m", "聯準會"),
    "OFR_CREDIT": (OFR_URL, "Date", "Credit", "信用壓力（OFR）", "指數", "d", "OFR"),
}


def _valid(columns: tuple[str, ...]):
    """第一行欄名要在、而且要有足夠的列數——改版或錯誤頁不能進快取。"""
    def check(body: str) -> bool:
        lines = body.lstrip("\ufeff").splitlines()
        if len(lines) < 100:
            return False
        head = [cell.strip() for cell in next(csv.reader([lines[0]]))]
        return all(column in head for column in columns)
    return check


def parse(body: str, date_column: str, value_column: str) -> list[tuple[str, float]]:
    """欄名對不上就丟 KeyError，不用鄰近的欄位頂替。"""
    pairs = []
    for row in csv.DictReader(io.StringIO(body.lstrip("\ufeff"))):
        day, raw = row[date_column], (row[value_column] or "").strip()
        if raw and raw.upper() not in ("NA", "NAN", "."):
            pairs.append((day.strip()[:10], float(raw)))
    return pairs


def load(*, ttl: float = MIN_TTL) -> dict[str, Series]:
    """三條序列。抓不到的回空序列（頁面標缺），不讓整個建置失敗。"""
    wait = ttl if ttl == 0 else max(ttl, MIN_TTL)
    out: dict[str, Series] = {}
    for series_id, (url, day, column, label, unit, freq, source) in SERIES.items():
        columns = tuple(spec[2] for spec in SERIES.values() if spec[0] == url) + (day,)
        try:
            body = http.get(url, ttl=wait, namespace="credit", timeout=60,
                            validate=_valid(columns))
            out[series_id] = Series.from_pairs(series_id, parse(body, day, column), label=label,
                                               unit=unit, frequency=freq, source=source)
        except Exception:
            out[series_id] = EMPTY
    return out
