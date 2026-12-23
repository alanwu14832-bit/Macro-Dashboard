"""台灣資本市場：檔案格式變了要停下來、月曆不重複計、一份檔案壞掉另一塊照常、顯名聲明不能少。"""
from __future__ import annotations

import unittest
from datetime import date, timedelta
from unittest import mock

from macro import http
from macro.compute import capital
from macro.render import layout
from macro.render.pages import capital as page
from macro.series import Series
from macro.sources import capital as source

TODAY = date(2026, 12, 23)


def cb_raw(**over: str) -> dict:
    """官方可轉債檔的一列（只放用得到的欄）。"""
    return {**dict(zip(source.CB_COLUMNS, (
        "20261223", "3526", "凡甲", "35266", "6", "", "20250129", "20300129",
        "1000000000", "670000000", "凡甲六", "20270129", "100.0000",
        "920T凱基證券", "1", "7", "223.2000"))), **over}


def bond(**over) -> dict:
    return {**source.parse_convertibles([cb_raw()])[0], **over}


def apply_raw(columns: dict[str, str], **over: str) -> dict:
    base = {"code": "7909", "name": "鈺祥", "applied": "1151006", "reviewed": "1151112",
            "approved": "1151124", "signed": "1151202", "listed": "", "broker": "凱基",
            "price": "", "note": ""}
    return {columns[k]: v for k, v in {**base, **over}.items()}


def listing(**over) -> dict:
    return {**source.parse_listings([apply_raw(source._TWSE_APPLY)], source._TWSE_APPLY, "上市")[0], **over}


class TestSource(unittest.TestCase):
    def test_reads_both_calendars(self):
        self.assertEqual(source._date("20261222"), date(2026, 12, 22))
        self.assertEqual(source._date("1151222"), date(2026, 12, 22))
        for raw in ("", " ", "0", "1159999", "林邦充", None):
            self.assertIsNone(source._date(raw), raw)

    def test_zero_means_not_filled_in(self):
        self.assertIsNone(source._number("0.0000"))
        self.assertIsNone(source._number(""))
        self.assertEqual(source._number("1,000.5"), 1000.5)

    def test_broker_names_match_the_listing_files(self):
        for raw, name in (("920T凱基證券", "凱基"), ("960T富邦綜合證券", "富邦"),
                          ("凱基證券股份有限公司", "凱基"), ("5850統一綜合證券", "統一"),
                          ("無", ""), ("NA", ""), ("不適&#12132;", ""), ("", ""), (None, "")):
            self.assertEqual(source._broker(raw), name, raw)

    def test_bond_row(self):
        row = bond()
        self.assertEqual((row["outstanding"], row["amount"]), (670000000, 1000000000))
        self.assertEqual((row["put"], row["maturity"]), (date(2027, 1, 29), date(2030, 1, 29)))
        self.assertEqual((row["put_price"], row["price"]), (100.0, 223.2))
        self.assertFalse(row["private"])

    def test_foreign_currency_and_repaid_bonds_are_left_out(self):
        self.assertEqual(source.parse_convertibles([cb_raw(幣別="2")]), [])
        self.assertEqual(source.parse_convertibles([cb_raw(目前餘額="0")]), [])

    def test_private_bond_without_a_code_shows_the_company(self):
        row = source.parse_convertibles([cb_raw(債券代碼="", 債券簡稱="私募可轉換公司債", 募集方式="8",
                                                機構代碼="24542411", 機構名稱="昱銘")])[0]
        self.assertEqual((row["name"], row["issuer"], row["private"]), ("昱銘", "", True))

    def test_stops_when_the_file_changes(self):
        with self.assertRaises(source.FormatChanged):
            source.read_csv("\ufeff資料日期,機構代碼\n20261223,3526\n", source.CB_COLUMNS)
        with self.assertRaises(source.FormatChanged):
            source.parse_convertibles([cb_raw(), cb_raw()])            # 同一檔出現兩次
        with self.assertRaises(source.FormatChanged):
            source.parse_convertibles([cb_raw(到期日期="林邦充")])

    def test_stops_when_columns_shift(self):
        """OpenAPI 那份的欄名跟內容錯開一格：欄名還在，內容是別欄的。"""
        shifted = apply_raw(source._TWSE_APPLY, code="鈺祥", name="1151006", applied="林邦充")
        with self.assertRaises(source.FormatChanged):
            source.parse_listings([shifted] * 20, source._TWSE_APPLY, "上市")

    def test_old_listings_without_dates_are_fine(self):
        old = apply_raw(source._TWSE, applied="", reviewed="", approved="", signed="", listed="")
        self.assertEqual(len(source.parse_listings([old] * 5, source._TWSE, "上市")), 5)

    def test_stage_is_the_last_step_with_a_date(self):
        for blank, stage in (((), "待掛牌"), (("signed",), "待簽約"),
                             (("signed", "approved"), "待董事會"),
                             (("signed", "approved", "reviewed"), "待審議")):
            raw = apply_raw(source._TWSE_APPLY, **{k: "" for k in blank})
            row = source.parse_listings([raw], source._TWSE_APPLY, "上市")[0]
            self.assertEqual(source.STAGES[row["stage"]], stage)

    def test_only_registered_addresses(self):
        """授權只及於登記在 data.gov.tw 的下載網址，不能換成 OpenAPI 或查詢頁。"""
        for url in (source.CB_URL, source.OTC_URL, source.APPLY_URL, source.FOREIGN_URL, source.LISTED_URL):
            self.assertNotIn("openapi", url)


class TestCalendar(unittest.TestCase):
    def test_thirteen_months_across_the_year_end(self):
        months = capital.calendar([], TODAY)["months"]
        self.assertEqual(len(months), 13)
        self.assertEqual((months[0]["start"], months[1]["start"], months[-1]["start"]),
                         (date(2026, 12, 1), date(2027, 1, 1), date(2027, 12, 1)))

    def test_put_and_maturity_are_counted_apart(self):
        k = capital.calendar([bond(put=date(2027, 1, 29), maturity=date(2027, 12, 31))], TODAY)
        self.assertEqual((k["put_n"], k["maturity_n"]), (1, 1))
        self.assertEqual((k["months"][1]["put_amount"], k["months"][12]["maturity_amount"]),
                         (670000000, 670000000))

    def test_put_on_the_maturity_date_is_not_an_early_repayment(self):
        k = capital.calendar([bond(put=date(2027, 5, 30), maturity=date(2027, 5, 30))], TODAY)
        self.assertEqual((k["put_n"], k["maturity_n"]), (0, 1))

    def test_past_and_far_dates_stay_out(self):
        k = capital.calendar([bond(put=date(2026, 12, 22), maturity=date(2028, 1, 1))], TODAY)
        self.assertEqual((k["events"], k["peak"]), ([], None))

    def test_near_and_later_split_without_overlap(self):
        rows = [bond(key=str(i), put=TODAY + timedelta(days=i * 30), maturity=date(2032, 1, 1)) for i in range(12)]
        k = capital.calendar(rows, TODAY)
        self.assertEqual(len(k["near"]) + len(k["later"]), len(k["events"]))
        self.assertTrue(all((e["date"] - TODAY).days <= capital.NEAR_DAYS for e in k["near"]))


class TestListings(unittest.TestCase):
    def build(self, queue=(), listed=()):
        with mock.patch.object(source, "listings", return_value={"queue": list(queue), "listed": list(listed)}):
            return capital.listings(TODAY)

    def test_withdrawn_and_forgotten_cases_are_not_queuing(self):
        got = self.build(queue=[listing(), listing(code="1", dropped=True, note="1151113自撤"),
                                listing(code="2", applied=date(2006, 10, 3), reviewed=None,
                                        approved=None, signed=None, stage=0)])
        self.assertEqual([r["code"] for r in got["queue"]], ["7909"])
        self.assertEqual([r["note"] for r in got["dropped"]], ["1151113自撤"])

    def test_this_year_is_compared_with_the_same_days_last_year(self):
        rows = [listing(code=str(i), listed=d, stage=4) for i, d in enumerate(
            (date(2026, 1, 5), date(2025, 12, 23), date(2025, 12, 24), date(2025, 3, 1)))]
        got = self.build(listed=rows)
        self.assertEqual((got["yearly"][0]["total"], got["yearly"][1]["total"]), (1, 3))
        self.assertEqual(got["last_year_to_date"], 2)

    def test_kinds_come_from_the_note(self):
        for note, want in (("創新板", "tib"), ("櫃轉市", "moved"), ("轉換為投控", "holding"), ("科技事業", "plain"), ("", "plain")):
            self.assertEqual(capital.kind({"note": note}), want, note)

    def test_time_to_list_leaves_out_other_routes(self):
        rows = [listing(code="1", applied=date(2026, 1, 1), listed=date(2026, 7, 1), stage=4),
                listing(code="2", applied=date(2026, 6, 1), listed=date(2026, 7, 1), stage=4, note="櫃轉市")]
        self.assertEqual(self.build(listed=rows)["pace"]["上市"], {"n": 1, "median": 181, "min": 181, "max": 181})

    def test_a_scheduled_bond_is_not_outstanding_yet(self):
        """檔案會先列還沒到發行日的債：表上看得到，檔數與金額不算它。"""
        rows = [bond(code="11111", issue=TODAY), bond(code="22222", issue=date(2026, 12, 31))]
        with mock.patch.object(source, "convertibles", return_value={"date": TODAY, "rows": rows}):
            got = capital.convertibles(TODAY)
        self.assertEqual((got["count"], got["recent_n"], len(got["recent"])), (1, 1, 2))
        self.assertEqual(got["outstanding"], rows[0]["outstanding"])
        self.assertEqual(got["recent_amount"], rows[0]["amount"])
        text = page._issued(got, TODAY)
        self.assertIn("可轉債 1 檔", text)
        self.assertIn("另有 1 檔排定了發行日", text)
        self.assertIn("（預定）", text)

    def test_events_are_recent_and_never_in_the_future(self):
        cb = {"rows": [bond(issue=TODAY), bond(issue=date(2026, 12, 31)), bond(issue=date(2026, 12, 9))]}
        got = capital.events(cb, {"all": {"queue": [listing()], "listed": []}}, TODAY)
        self.assertEqual([(e["date"], e["what"]) for e in got], [(TODAY, "發行可轉債")])


class TestReading(unittest.TestCase):
    def bundle(self, base: float, spread: float):
        """兩條十年月資料，最後一筆放在指定的百分位附近。"""
        def series(series_id: str, rank: float) -> Series:
            days = [date(2016 + i // 12, i % 12 + 1, 1) for i in range(132)]
            values = [float(i) for i in range(131)]
            return Series.from_pairs(series_id, list(zip((d.isoformat() for d in days), values + [rank / 100 * 131])),
                                     frequency="m")
        return {"DGS10": series("DGS10", base), "GZ_SPREAD": series("GZ_SPREAD", spread), "EBP": None}

    def test_which_side_is_expensive(self):
        for base, spread, tail in ((95, 20, "貴在基準利率，不在信用加價"), (20, 95, "貴在信用加價，不在基準利率"),
                                   (95, 95, "兩邊都貴"), (20, 20, "兩邊都不算貴")):
            self.assertIn(tail, capital.cost(self.bundle(base, spread))["verdict"])

    def test_no_verdict_without_both_readings(self):
        self.assertIsNone(capital.cost(None)["verdict"])
        self.assertIsNone(capital.cost({**self.bundle(95, 20), "GZ_SPREAD": None})["verdict"])

    def test_index_swing(self):
        days = [(date(2026, 7, 1) + timedelta(days=i)).isoformat() for i in range(100)]
        flat = [100.0 + (i % 2) * 0.1 for i in range(80)]
        wild = [100.0 * (1.05 if i % 2 else 0.95) for i in range(20)]
        s = capital.swing(Series.from_pairs("TWII.D", list(zip(days, flat + wild)), frequency="d"))
        self.assertGreater(s["vol"], s["vol_before"] * 5)
        self.assertEqual(s["high"], 105.0)
        self.assertIsNone(capital.swing(Series.from_pairs("TWII.D", list(zip(days[:30], flat)), frequency="d")))
        self.assertIsNone(capital.swing(None))


class TestPage(unittest.TestCase):
    def context(self, *, cb_fails: bool = False, ipo_fails: bool = False) -> dict:
        def stub(value, fails):
            return {"side_effect": http.FetchError("503")} if fails else {"return_value": value}
        bonds = {"date": TODAY, "rows": [bond(), bond(key="b", issue=date(2026, 12, 21), put=None)]}
        found = {"queue": [listing()], "listed": [listing(code="7874", listed=date(2026, 12, 22), stage=4, price=96.13)]}
        with mock.patch.object(capital.clock, "today", return_value=TODAY), \
                mock.patch.object(source, "convertibles", **stub(bonds, cb_fails)), \
                mock.patch.object(source, "listings", **stub(found, ipo_fails)):
            return {"capital": capital.compute(None)}

    def test_names_every_dataset_agency_and_year(self):
        text = page.render(self.context())
        for name, _maker, number in source.DATASETS:
            self.assertIn(name, text)
            self.assertIn(f"https://data.gov.tw/dataset/{number}", text)
        self.assertEqual(text.count(f"{source.AGENCY}（"), len(source.DATASETS))
        self.assertIn("2026 年", text)
        self.assertIn(source.LICENCE[0], text)

    def test_one_missing_file_leaves_the_other_half(self):
        half = page.render(self.context(cb_fails=True))
        self.assertIn("可轉債檔這一輪沒有取得", half)
        self.assertIn('id="queue"', half)
        self.assertNotIn('id="calendar"', half)
        other = page.render(self.context(ipo_fails=True))
        self.assertIn("上市櫃申請檔這一輪沒有取得", other)
        self.assertIn('id="calendar"', other)
        self.assertIn("缺", page.render({}))

    def test_an_old_file_is_called_old(self):
        """抓不到時 http.get 會默默沿用快取，頁面要講明停在哪一天。"""
        fresh = self.context()
        self.assertEqual(fresh["capital"]["gaps"], [])
        old = {"date": date(2026, 12, 10), "rows": [bond()]}
        with mock.patch.object(capital.clock, "today", return_value=TODAY), \
                mock.patch.object(source, "convertibles", return_value=old), \
                mock.patch.object(source, "listings", return_value={"queue": [listing(signed=date(2026, 11, 25))], "listed": []}):
            text = page.render({"capital": capital.compute(None)})
        self.assertIn("可轉債檔停在 2026-12-10", text)
        self.assertIn("上市櫃申請檔最新的一筆停在 2026-11-25", text)

    def test_no_dates_at_all_is_not_printed_as_none(self):
        with mock.patch.object(capital.clock, "today", return_value=TODAY), \
                mock.patch.object(source, "convertibles", return_value={"date": TODAY, "rows": [bond()]}), \
                mock.patch.object(source, "listings", return_value={"queue": [], "listed": []}):
            got = capital.compute(None)
        self.assertEqual(got["gaps"], ["上市櫃申請檔裡讀不到任何日期，沒辦法確認是不是最新的一份"])

    def test_states_the_limits(self):
        text = page.render(self.context())
        for words in ("不是預計要還的錢", "兩欄不能相加", "不能拿來跟股價比", "檔案未載", "看不到創新板"):
            self.assertIn(words, text)
        for words in ("窗口打開", "窗口關閉", "建議發行", "可能違約", "可能被併購"):
            self.assertNotIn(words, text)

    def test_is_in_the_navigation(self):
        self.assertIn(("/capital/", "台灣資本市場", "capital", "台灣"), layout.NAV)
        self.assertIn("capital", layout.ICONS)


if __name__ == "__main__":
    unittest.main()
