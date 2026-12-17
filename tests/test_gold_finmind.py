"""金價：LBMA 斷掉後接 FinMind（2026-12-17）。"""
from __future__ import annotations

import unittest
from datetime import date

from macro.compute import commodities
from macro.data import Bundle
from macro.series import Series
from macro.sources import finmind


class DailyFix(unittest.TestCase):
    def test_takes_last_tick_at_or_before_london_three_pm(self):
        rows = [{"date": "2026-12-15 14:55:00", "Price": 3700.0},
                {"date": "2026-12-15 15:00:00", "Price": 3702.0},
                {"date": "2026-12-15 15:05:00", "Price": 3710.0}]
        self.assertEqual(finmind.daily_fix(rows), [(date(2026, 12, 15), 3702.0)])

    def test_a_day_that_has_not_reached_three_pm_is_left_out(self):
        rows = [{"date": "2026-12-17 09:00:00", "Price": 3690.0}]
        self.assertEqual(finmind.daily_fix(rows), [])

    def test_bad_rows_are_skipped(self):
        rows = [{"date": "", "Price": 1.0}, {"date": "2026-12-15 15:00:00", "Price": None}]
        self.assertEqual(finmind.daily_fix(rows), [])

    def test_splice_starts_the_day_after_lbma(self):
        self.assertEqual(finmind.splice_start(date(2026, 9, 29), date(2026, 12, 17)), date(2026, 9, 30))
        self.assertEqual(finmind.splice_start(None, date(2026, 12, 17)), date(2025, 11, 12))


class StaleSilver(unittest.TestCase):
    def test_stale_silver_is_flagged_and_the_ratio_is_paused(self):
        gold = Series.from_pairs("GOLD", [(date(2026, 9, 29), 4163.4), (date(2026, 12, 16), 3700.0)],
                                 frequency="d", meta={"switch": date(2026, 9, 29)})
        silver = Series.from_pairs("SILVER", [(date(2026, 9, 29), 60.87)], frequency="d")
        out = commodities.precious_metals(Bundle(), {"gold": gold, "silver": silver})
        self.assertTrue(out["silver_stale"])
        self.assertIsNone(out["gold_silver_ratio"])
        self.assertEqual(out["gold_switch"], date(2026, 9, 29))
        self.assertEqual([r["stale"] for r in out["rows"]], [False, True])
