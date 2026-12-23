"""期貨隱含機率的算法測試：反解、月底改用下月合約、機率拆檔、舊報價不准用。"""
import unittest
from datetime import date, datetime, timedelta
from unittest import mock

from macro import clock
from macro.compute import fedfunds
from macro.compute.fedfunds import implied_path, split_probability
from macro.data import Bundle
from macro.render.pages import front_blocks
from macro.series import Series
from macro.sources.fedfunds import contract_months, symbol_for


def price_for(avg: float) -> float:
    return 100.0 - avg


class TestSplitProbability(unittest.TestCase):
    def test_partial_hike(self):
        p = split_probability(15.0)
        self.assertAlmostEqual(p["hike25"], 0.6)
        self.assertAlmostEqual(p["hold"], 0.4)
        self.assertEqual(p["cut25"], 0.0)

    def test_between_one_and_two_cuts(self):
        p = split_probability(-37.5)
        self.assertAlmostEqual(p["cut25"], 0.5)
        self.assertAlmostEqual(p["cut50"], 0.5)

    def test_no_change(self):
        self.assertAlmostEqual(split_probability(0.0)["hold"], 1.0)


class TestImpliedPath(unittest.TestCase):
    def test_mid_month_meeting_uses_own_contract(self):
        # 9/16 決策，9 月 30 天：前 16 天 4.00、後 14 天 3.75
        avg = (16 * 4.00 + 14 * 3.75) / 30
        rows = implied_path({"2026-09": price_for(avg)}, 4.00,
                            [date(2026, 9, 16)], date(2026, 9, 7))
        self.assertEqual(len(rows), 1)
        self.assertAlmostEqual(rows[0]["after"], 3.75, places=3)
        self.assertAlmostEqual(rows[0]["change_bp"], -25.0, places=1)
        self.assertAlmostEqual(rows[0]["p_cut"], 1.0, places=3)
        self.assertEqual(rows[0]["basis"], "2026-09")

    def test_month_end_meeting_uses_next_month(self):
        rows = implied_path({"2026-10": price_for(4.0), "2026-11": price_for(4.25)},
                            4.00, [date(2026, 10, 28)], date(2026, 10, 1))
        self.assertEqual(rows[0]["basis"], "2026-11")
        self.assertAlmostEqual(rows[0]["after"], 4.25, places=3)
        self.assertAlmostEqual(rows[0]["p_hike"], 1.0, places=3)

    def test_chains_meetings_and_stops_without_contract(self):
        avg_sep = (16 * 4.00 + 14 * 3.75) / 30
        rows = implied_path({"2026-09": price_for(avg_sep), "2026-11": price_for(3.50)},
                            4.00, [date(2026, 9, 16), date(2026, 10, 28), date(2026, 12, 9)],
                            date(2026, 9, 7))
        self.assertEqual([r["label"] for r in rows], ["9/16", "10/28"])
        self.assertAlmostEqual(rows[1]["before"], 3.75, places=3)
        self.assertAlmostEqual(rows[1]["cumulative_bp"], -50.0, places=1)

    def test_past_meetings_skipped(self):
        rows = implied_path({"2026-09": 96.0}, 4.0, [date(2026, 9, 16)], date(2026, 9, 20))
        self.assertEqual(rows, [])


class TestOldQuotes(unittest.TestCase):
    """2026-12-23：站上寫 1/27「84% 不動」，用的是 10/23 的報價，早於 12/9 的升息。"""

    NOW = datetime(2026, 12, 22, 20, 0, tzinfo=clock.NEW_YORK)
    DECIDED = datetime(2026, 12, 9, 14, 0, tzinfo=clock.NEW_YORK)

    def compute(self, quoted_at: str) -> dict:
        bundle = Bundle()
        bundle.add("DFF", Series("DFF", [date(2026, 12, 21)], [4.14], frequency="d"))
        bundle.add("DFEDTARL", Series("DFEDTARL", [date(2026, 12, 21)], [4.0], frequency="d"))
        bundle.add("DFEDTARU", Series("DFEDTARU", [date(2026, 12, 9), date(2026, 12, 10)],
                                      [4.0, 4.25], frequency="d"))
        quotes = {"ZQG27.CBT": {"price": 95.82, "quoted_at": quoted_at, "stale": False}}
        with mock.patch.object(clock, "us_now", return_value=self.NOW), \
                mock.patch.object(clock, "us_today", return_value=self.NOW.date()), \
                mock.patch.object(fedfunds.source, "fetch", return_value=quotes):
            return fedfunds.compute(bundle)

    def test_quote_from_before_the_decision_is_refused(self):
        result = self.compute("2026-10-23T09:50+08:00")
        self.assertFalse(result["available"])
        self.assertNotIn("next", result)
        self.assertEqual(result["gap"], "報價停在 10/23，早於 12/9 的決議")
        self.assertIn("1/27", result["reason"])

    def test_fresh_quote_is_used(self):
        result = self.compute("2026-12-22T22:00+08:00")
        self.assertTrue(result["available"])
        self.assertEqual(result["next"]["label"], "1/27")

    def test_every_reader_sees_the_gap(self):
        """機率不算的時候，頭版那一句要寫缺，不能整句消失。"""
        result = self.compute("2026-10-23T09:50+08:00")
        self.assertIn("期貨定價：缺", front_blocks.futures_pricing(result))
        cells = front_blocks.key_cells(
            {"fedfunds": result, "rates": {"stance": {"market_gap": 0.31,
                                                      "market_implies": "市場定價未來一至二年升息"}}},
            {}, {}, "news")
        joined = "".join(cells)
        self.assertIn("+0.31", joined)
        self.assertIn("1/27 升降息機率缺", joined)
        self.assertNotIn("84", joined)

    def test_problem_rules(self):
        problem = lambda when: fedfunds.quote_problem(when, self.NOW, self.DECIDED)
        self.assertIsNone(problem("2026-12-18T21:00-05:00"))               # 週五報價、週二讀
        self.assertIn("天沒有更新", problem("2026-12-14T10:30+08:00"))
        self.assertIn("早於 12/9 的決議", problem("2026-12-09T09:00-05:00"))  # 決議當天早上
        self.assertEqual(problem(None), "沒有附報價時間")

    def test_unscheduled_move_also_ages_the_quotes(self):
        """臨時會議不在行事曆上：目標區間變動的生效日也算一次決議。"""
        bundle = Bundle()
        bundle.add("DFEDTARU", Series("DFEDTARU", [date(2026, 12, 17), date(2026, 12, 18)],
                                      [4.25, 3.75], frequency="d"))
        self.assertEqual(fedfunds.last_decision(bundle, self.NOW).date(), date(2026, 12, 18))

    def test_a_quote_from_the_same_night_reads_sensibly(self):
        """決議在台北是隔天凌晨：「報價停在 12/10，早於 12/9 的決議」讀起來是反的。"""
        self.assertEqual(
            fedfunds.quote_problem("2026-12-10T00:30+08:00", self.NOW, self.DECIDED),
            "報價停在 12/10 00:30，早於 03:00 公布的決議")


class TestAfterTheDecision(unittest.TestCase):
    """2026-12-10 早上的頭版：頭條是「聯準會升息 1 碼」，市場欄寫「12/9 降息機率 82%」。

    聲明台北 03:00 公布，程式等美東換日（台北 13:00）才換下一場會，中間還在算剛開完的那一場。
    起點已經是升息後的利率，當月合約的均價卻含著會前九天的舊利率，反解出來就成了降息。
    """

    # 市場早就算準升一碼、之後不動，所以決議前後報價一樣。寫的是各月的平均 EFFR
    PRICED = {"ZQZ26.CBT": (9 * 3.88 + 22 * 4.13) / 31, "ZQF27.CBT": 4.13, "ZQG27.CBT": 4.13}

    def compute(self, *when, announced: bool, effr=(date(2026, 12, 8), 3.88)) -> dict:
        """announced：本站讀到聲明了沒有。讀到了，目標區間會補上隔天生效的新值。"""
        now = datetime(*when, tzinfo=clock.NEW_YORK)
        days, lower = [date(2026, 12, 8), date(2026, 12, 9)], [3.75, 3.75]
        if announced:
            days, lower = days + [date(2026, 12, 10)], lower + [4.0]
        bundle = Bundle()
        bundle.add("DFF", Series("DFF", [effr[0]], [effr[1]], frequency="d"))
        bundle.add("DFEDTARL", Series("DFEDTARL", days, lower, frequency="d"))
        bundle.add("DFEDTARU", Series("DFEDTARU", days, [v + 0.25 for v in lower], frequency="d"))
        quotes = {symbol: {"price": price_for(avg), "stale": False,
                           "quoted_at": (now - timedelta(minutes=5)).isoformat()}
                  for symbol, avg in self.PRICED.items()}
        with mock.patch.object(clock, "us_now", return_value=now), \
                mock.patch.object(clock, "us_today", return_value=now.date()), \
                mock.patch.object(fedfunds.source, "fetch", return_value=quotes):
            return fedfunds.compute(bundle)

    def test_until_the_statement_it_prices_this_meeting(self):
        nxt = self.compute(2026, 12, 9, 13, 59, announced=False)["next"]
        self.assertEqual(nxt["label"], "12/9")
        self.assertAlmostEqual(nxt["p_hike"], 1.0, places=2)

    def test_after_the_statement_it_prices_the_next_meeting(self):
        for when in ((2026, 12, 9, 14, 6), (2026, 12, 9, 16, 50), (2026, 12, 9, 23, 30),
                     (2026, 12, 10, 9, 0)):
            with self.subTest(new_york=when):
                nxt = self.compute(*when, announced=True)["next"]
                self.assertEqual(nxt["label"], "1/27")
                self.assertAlmostEqual(nxt["p_hold"], 1.0, places=2)

    def test_an_unread_decision_is_a_gap_not_a_hike_at_the_next_meeting(self):
        """聲明還沒讀到，起點就還是舊利率。硬算會把剛宣布的一碼掛到 1/27 頭上。"""
        for when in ((2026, 12, 9, 14, 6), (2026, 12, 9, 16, 50), (2026, 12, 10, 10, 0)):
            with self.subTest(new_york=when):
                result = self.compute(*when, announced=False)
                self.assertFalse(result["available"])
                self.assertEqual((result["meeting"], result["gap"]),
                                 ("1/27", "12/9 的決議本站還沒取得"))

    def test_an_effr_from_after_the_decision_is_enough(self):
        """聲明一直讀不出來，但 EFFR 已經有生效日之後的值：起點知道了，照算。"""
        result = self.compute(2026, 12, 11, 10, 0, announced=False, effr=(date(2026, 12, 10), 4.13))
        self.assertEqual(result["next"]["label"], "1/27")
        self.assertAlmostEqual(result["next"]["p_hold"], 1.0, places=2)


class TestContracts(unittest.TestCase):
    def test_symbol(self):
        self.assertEqual(symbol_for(2026, 9), "ZQU26.CBT")
        self.assertEqual(symbol_for(2027, 1), "ZQF27.CBT")

    def test_rolls_over_year(self):
        months = contract_months(date(2026, 11, 15), 3)
        self.assertEqual([ym for ym, _ in months], ["2026-11", "2026-12", "2027-01"])


if __name__ == "__main__":
    unittest.main()
