"""公司債利差：不滿十年的資料不准叫十年百分位；兩個數字各講各的；ICE 的序列不再出現。"""
from __future__ import annotations

import os
import sys
import unittest
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from macro import catalogue
from macro.compute import market, rates, signals
from macro.data import Bundle
from macro.series import Series
from macro.sources import credit as source


def monthly(series_id: str, values: list[float], end=(2026, 11)) -> Series:
    year, month = end
    dates = []
    for _ in values:
        dates.append(date(year, month, 1))
        month -= 1
        if month == 0:
            year, month = year - 1, 12
    return Series(series_id, dates[::-1], list(values), frequency="m")


def daily(series_id: str, values: list[float], end=date(2026, 12, 21)) -> Series:
    dates = [end - timedelta(days=i) for i in range(len(values))][::-1]
    return Series(series_id, dates, list(values), frequency="d")


class TestTenYearsMeansTenYears(unittest.TestCase):
    def test_three_years_of_data_has_no_ten_year_percentile(self):
        """2026-12 的錯：FRED 只給三年，頁面寫「十年第 93 百分位」。"""
        short = daily("X", [3.0 + i * 0.001 for i in range(3 * 365)])
        self.assertIsNone(short.percentile_rank(10))
        self.assertIsNone(short.zscore(10))
        self.assertIsNotNone(short.percentile_rank(3))

    def test_a_few_days_short_of_ten_years_still_counts(self):
        """標普在 FRED 上只有 9.99 年，不能因此整條消失。"""
        almost = daily("SP500", [float(i) for i in range(3640)])
        self.assertIsNotNone(almost.percentile_rank(10))


class TestCredit(unittest.TestCase):
    def bundle(self, spread, premium) -> Bundle:
        b = Bundle()
        b.add("GZ_SPREAD", monthly("GZ_SPREAD", spread))
        b.add("EBP", monthly("EBP", premium))
        return b

    def test_verdict_speaks_for_each_number(self):
        """利差低、溢酬高可以同時成立，不准取平均變成「中位附近」。"""
        rising = [i / 100 for i in range(140)]
        d = rates.credit(self.bundle(rising[::-1], rising))
        self.assertIn("公司債利差處在十年低檔", d["verdict"])
        self.assertIn("超額溢酬處在十年高檔", d["verdict"])

    def test_change_follows_the_calendar(self):
        """缺一個月時，「近一月」是缺，不是拿兩個月前頂替。"""
        b = Bundle()
        s = monthly("GZ_SPREAD", [1.0 + i / 100 for i in range(140)])
        del s.dates[-2], s.values[-2]
        b.add("GZ_SPREAD", s)
        row = rates.credit(b)["rows"][0]
        self.assertIsNone(row["chg_1m"])
        self.assertAlmostEqual(row["chg_3m"], 0.03)

    def test_missing_source_is_a_gap(self):
        self.assertEqual(rates.credit(Bundle())["verdict"], "資料不足")

    def test_one_column_alone_still_has_a_date(self):
        """兩欄來自同一份檔；只剩一欄讀得到時，表頭的月份不能是空的（會讓整頁算不出來）。"""
        b = Bundle()
        b.add("EBP", monthly("EBP", [0.1] * 130))
        d = rates.credit(b)
        self.assertEqual((d["verdict"], d["as_of"]), ("資料不足", date(2026, 11, 1)))

    def test_complacent_rule_reads_the_fed_spread(self):
        falling = [2.0 - i / 100 for i in range(140)]
        ctx = {"rates": {"credit": rates.credit(self.bundle(falling, falling))}}
        found = signals.credit_complacent(ctx)
        self.assertIn("公司債利差處在十年低檔", str(found))
        ctx = {"rates": {"credit": rates.credit(self.bundle(falling[::-1], falling))}}
        self.assertIsNone(signals.credit_complacent(ctx))

    def test_risk_appetite_uses_the_daily_stress_index(self):
        b = Bundle()
        b.add("OFR_CREDIT", daily("OFR_CREDIT", [float(-i) for i in range(3700)]))
        parts = {p["key"]: p for p in market.risk_appetite(b, {})["parts"]}
        self.assertGreater(parts["credit"]["score"], 95)      # 壓力在十年最低 ＝ 偏貪婪
        self.assertIn("OFR", parts["credit"]["name"])


class TestSourceFiles(unittest.TestCase):
    EBP = "date,gz_spread,ebp,est_prob\n" + "\n".join(
        f"{2000 + i // 12}-{i % 12 + 1:02d}-01,{1 + i / 1000},{-i / 1000},0.1" for i in range(120))

    def test_parse_by_column_name(self):
        pairs = source.parse(self.EBP, "date", "ebp")
        self.assertEqual(pairs[0], ("2000-01-01", 0.0))
        self.assertEqual(len(pairs), 120)

    def test_renamed_column_fails_instead_of_guessing(self):
        with self.assertRaises(KeyError):
            source.parse(self.EBP.replace("gz_spread", "spread"), "date", "gz_spread")

    def test_error_page_is_not_cached(self):
        check = source._valid(("date", "gz_spread"))
        self.assertTrue(check(self.EBP))
        self.assertFalse(check("<html>not found</html>"))
        self.assertFalse(check(self.EBP.replace("gz_spread", "spread")))

    def test_licensed_index_is_gone(self):
        """FRED 註明 ICE 的指數未經同意不得重製：目錄（自選比較也讀它）裡不能再有。"""
        ids = {series_id for group in catalogue.ALL_GROUPS.values() for series_id in group}
        self.assertEqual([i for i in ids if i.startswith("BAML")], [])


if __name__ == "__main__":
    unittest.main()
