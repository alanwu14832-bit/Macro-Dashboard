"""台灣資本市場的官方開放資料：可轉債發行資料、申請上市（本國、外國）、最近上市、申請上櫃。

五份都登記在政府資料開放平臺、採政府資料開放授權條款第 1 版（2026-12-23 逐份查過目錄）。
證交所與櫃買中心的網頁不准程式抓取，但「授權到 data.gov.tw 的資料」例外——所以**只抓登記的
下載網址**，不抓查詢頁，也不用 OpenAPI 的鏡像：

- OpenAPI 的「申請上市」欄名跟內容錯開一格（檔案最前面的「索引」欄沒有算進去），照字面讀會把
  申請日當成董事長；登記的 CSV 欄名是對的。
- OpenAPI 的「申請上櫃」只有最近九個月的 48 列，登記的 CSV 從 2004 年起有 834 列。
- 可轉債的 CSV 也比 OpenAPI 早一天換檔。

條款要求標示提供機關、年份與資料集名稱，沒標視為自始沒有取得授權，所以 `DATASETS` 一定要
出現在頁面上（`tests/test_capital.py` 釘住）。

讀這些檔案時要記得：

- **可轉債檔只留還在流通的債**，也沒有現行轉換價與市價：看不出是否在價內，拿它回算過去的
  發行量只能當下限。
- **賣回日空白不等於沒有賣回權**（檔案沒有說明），頁面寫「檔案未載」，不寫「無」。
- 申請上市的檔案看不到創新板的申請案；掛牌之後才會出現在「最近上市公司」。
- 董事長姓名不讀進來，頁面用不到。
"""
from __future__ import annotations

import csv
import html
import io
import re
import unicodedata
from datetime import date

from .. import http

CB_URL = "https://www.tpex.org.tw/storage/bond_publish/ISSBD5_data.csv"
OTC_URL = ("https://www.tpex.org.tw/web/regular_emerging/apply_schedule/applicant/"
           "applicant_companies_download_UTF-8.php?l=zh-tw&y=ALL")
APPLY_URL = "https://www.twse.com.tw/company/applylistingCsvAndHtml?type=open_data&selectType=Local"
FOREIGN_URL = "https://www.twse.com.tw/company/applylistingCsvAndHtml?type=open_data&selectType=Foreign"
LISTED_URL = "https://www.twse.com.tw/company/newlisting?response=open_data"
TTL = 6 * 3600

# 授權條款要求的標示：資料集名稱、產製單位、data.gov.tw 編號
AGENCY = "金融監督管理委員會證券期貨局"
DATASETS = [
    ("轉(交)換債發行資料下載", "證券櫃檯買賣中心", 11406),
    ("申請上櫃公司", "證券櫃檯買賣中心", 11394),
    ("向本公司申請上市之本國公司", "臺灣證券交易所", 11586),
    ("外國公司向證交所申請第一上市之公司", "臺灣證券交易所", 11540),
    ("最近上市公司", "臺灣證券交易所", 11542),
]
LICENCE = ("政府資料開放授權條款第 1 版", "https://data.gov.tw/license")


class FormatChanged(ValueError):
    """官方檔案跟本站認得的不一樣：寧可整段標缺，也不要錯位。"""


def _date(text: str | None) -> date | None:
    """20261222 或 1151222 → 日期。空白與認不得的都是 None。"""
    raw = (text or "").strip()
    if not raw.isdigit() or len(raw) not in (7, 8):
        return None
    year = int(raw[:-4]) + (1911 if len(raw) == 7 else 0)
    try:
        return date(year, int(raw[-4:-2]), int(raw[-2:]))
    except ValueError:
        return None


def _number(text: str | None) -> float | None:
    """數字；空白、認不得的與 0（檔案用 0 代表沒填）都是 None。"""
    try:
        return float((text or "").replace(",", "").strip()) or None
    except ValueError:
        return None


BLANKS = {"", "無", "NA", "N/A", "不適用"}


def _text(text: str | None) -> str:
    """去頭尾空白、把「無」「不適用」這類填法當成空白。

    檔案裡偶爾有寫成字元編號的部首字（「不適&#12132;」），先還原成平常的字再比。
    """
    name = unicodedata.normalize("NFKC", html.unescape(text or "")).strip()
    return "" if name in BLANKS else name


def _broker(text: str | None) -> str:
    """「920T富邦綜合證券」與「富邦綜合證券股份有限公司」→「富邦」，跟上市櫃申請檔的寫法一致。"""
    name = re.sub(r"^[0-9A-Z]{4}(?=[^\x00-\x7f])", "", _text(text))
    for tail in ("股份有限公司", "證券", "綜合"):
        name = name.removesuffix(tail)
    return name


def read_csv(body: str, columns: tuple[str, ...]) -> list[dict]:
    """登記的 CSV → 一列一個 dict。少任何一個要用的欄就停，不照位置猜。"""
    rows = list(csv.DictReader(io.StringIO(body.lstrip("\ufeff"))))
    missing = [c for c in columns if not rows or c not in rows[0]]
    if missing:
        raise FormatChanged(f"欄位不見了：{'、'.join(missing)}")
    return rows


def _load(url: str, columns: tuple[str, ...], *, ttl: float, least: int) -> list[dict]:
    def valid(body: str) -> bool:
        head = body.lstrip("\ufeff").split("\n", 1)[0]
        return all(c in head for c in columns)
    rows = read_csv(http.get(url, ttl=ttl, namespace="capital", timeout=30, retries=2,
                             validate=valid), columns)
    if len(rows) < least:
        raise FormatChanged(f"只有 {len(rows)} 列，少得不合理")
    return rows


# ------------------------------------------------------------------ 可轉債 ----

CB_COLUMNS = ("資料日期", "機構代碼", "機構名稱", "債券代碼", "債券期", "債券別", "發行日期",
              "到期日期", "發行總額", "目前餘額", "債券簡稱", "賣回權日期", "賣回權價格",
              "承銷機構", "幣別", "募集方式", "發行時轉換價格")


def parse_convertibles(raw: list[dict]) -> list[dict]:
    """官方欄位 → 本站欄位。只收新臺幣、還有餘額的。金額單位是元。"""
    rows = []
    for r in raw:
        outstanding = _number(r["目前餘額"])
        if r["幣別"].strip() != "1" or outstanding is None:
            continue
        issue, maturity = _date(r["發行日期"]), _date(r["到期日期"])
        if issue is None or maturity is None:
            raise FormatChanged(f'{r["機構名稱"].strip()} 的發行日或到期日讀不出來')
        issuer = r["機構代碼"].strip()
        rows.append({
            # 私募債多半沒有債券代碼，用發行人＋期別＋券別＋發行日當鍵
            "key": "-".join((issuer, r["債券期"].strip(), r["債券別"].strip(), issue.isoformat())),
            "code": _text(r["債券代碼"]),
            "issuer": issuer if re.fullmatch(r"\d{4}", issuer) else "",   # 8 碼的是未上市公司的內部代碼
            "issuer_name": r["機構名稱"].strip(),
            # 沒有代碼的私募債，簡稱常常只寫「私募可轉換公司債」，改用公司名
            "name": r["債券簡稱"].strip() if _text(r["債券代碼"]) else r["機構名稱"].strip(),
            "private": r["募集方式"].strip() == "8",
            "issue": issue, "maturity": maturity, "put": _date(r["賣回權日期"]),
            "put_price": _number(r["賣回權價格"]),
            "amount": _number(r["發行總額"]), "outstanding": outstanding,
            "price": _number(r["發行時轉換價格"]),
            "broker": _broker(r["承銷機構"]),
        })
    if len({r["key"] for r in rows}) != len(rows):
        raise FormatChanged("可轉債檔出現重複的列")
    return rows


def convertibles(*, ttl: float = TTL) -> dict:
    """{"date": 資料日, "rows": [...]}。"""
    raw = _load(CB_URL, CB_COLUMNS, ttl=ttl, least=200)
    days = {_date(r["資料日期"]) for r in raw}
    if len(days) != 1 or None in days:
        raise FormatChanged("可轉債檔的資料日不一致")
    return {"date": days.pop(), "rows": parse_convertibles(raw)}


# ------------------------------------------------------------------ 新上市 ----

# 寫下一步在等什麼。審議那一欄只有日期、沒有結果，所以不寫「審議通過」
STAGES = ("待審議", "待董事會", "待簽約", "待掛牌", "已掛牌")
STEPS = ("applied", "reviewed", "approved", "signed", "listed")

_TWSE = {"code": "公司代號", "name": "公司簡稱", "applied": "申請日期",
         "reviewed": "上市審議委員會審議日期", "approved": "交易所董事會通過上市日期",
         "signed": "上市契約報請主管機關備查日期", "listed": "股票上市買賣日期",
         "broker": "承銷商", "price": "承銷價", "note": "備註"}
_TWSE_APPLY = {**_TWSE, "signed": "上市契約報請主管機關備查(主管機關核准)日期"}
_TPEX = {"code": "股票代號", "name": "公司名稱", "applied": "申請日期",
         "reviewed": "上櫃審議委員會審議日期", "approved": "櫃買董事會通過上櫃日期",
         "signed": "櫃買同意上櫃契約日期或證期局核准上櫃契約日期", "listed": "股票上櫃買賣日期",
         "broker": "主辦承銷商", "price": "承銷價", "note": "備註"}


def parse_listings(raw: list[dict], columns: dict[str, str], market: str) -> list[dict]:
    """一份申請或掛牌檔 → 本站欄位。階段是依日期欄推的，不是官方欄位。"""
    rows = []
    for r in raw:
        row = {k: _date(r[c]) if k in STEPS else r[c].strip() for k, c in columns.items()}
        row["price"] = _number(row["price"])
        row["market"] = market
        done = [i for i, step in enumerate(STEPS) if row[step] is not None]
        row["stage"] = max(done, default=0)
        # 「11587自撤」「112617退件」：撤回或退回的案子不算在排隊
        row["dropped"] = "撤" in row["note"] or "退件" in row["note"] or "退回" in row["note"]
        rows.append(row)
    # 內容錯位時（OpenAPI 發生過）欄名還在，代號不像代號、日期欄裡是別的字。
    # 日期空白不算錯：最近上市公司的檔案，2011 年以前掛牌的本來就沒有日期。
    odd = sum(1 for r, row in zip(raw, rows) if not re.fullmatch(r"\d{4,6}", row["code"])
              or any(r[columns[step]].strip() and row[step] is None for step in STEPS))
    if odd > 0.05 * len(rows):
        raise FormatChanged(f"{market}檔有 {odd} 列的代號或日期對不上")
    return rows


def listings(*, ttl: float = TTL) -> dict:
    """{"queue": 還沒掛牌的申請案, "listed": 已掛牌的}，兩個市場合在一起。"""
    def load(url: str, columns: dict[str, str], market: str, least: int) -> list[dict]:
        return parse_listings(_load(url, tuple(columns.values()), ttl=ttl, least=least),
                              columns, market)
    local = load(APPLY_URL, _TWSE_APPLY, "上市", 300)
    foreign = load(FOREIGN_URL, _TWSE_APPLY, "上市", 50)
    listed = load(LISTED_URL, _TWSE, "上市", 300)
    otc = load(OTC_URL, _TPEX, "上櫃", 300)
    return {
        # 已上市的以「最近上市公司」為準：只有它看得到創新板與上櫃轉上市
        "queue": [r for r in local + foreign + otc if r["listed"] is None],
        "listed": [r for r in listed + otc if r["listed"] is not None],
    }
