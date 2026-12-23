"""每日摘要（晨報與導讀的素材）跟建置要看到同一個政策利率。

決議隔天生效，FRED 又要再晚一兩天才補上。建置會先用聲明校正政策利率再算任何東西，摘要原本
沒有這一步：決議隔天早上，它拿舊利率當現在的政策利率，也拿舊利率當期貨機率的起點。
2026-12-10 到 12 日的導讀因此寫「1/27 升息機率 100%」，同一時間 /fed/ 算的是 16%。
"""
from __future__ import annotations

import contextlib
import io
import os
import sys
import tempfile
import unittest
from datetime import date, datetime
from types import SimpleNamespace
from unittest import mock

from macro import clock
from macro.clock import TAIPEI
from macro.data import Bundle
from macro.series import Series

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
import daily_digest  # noqa: E402


class PolicyRateIsCorrectedFirst(unittest.TestCase):
    HIKE = {"status": "ok", "date": "2026-12-09", "url": "u", "action": "raise",
            "lower": 4.0, "upper": 4.25, "step": 0.25, "vote": "12–0"}

    def load(self, latest_decision):
        """跑一次載入，回傳（模組看到的政策利率上緣, ctx）。"""
        bundle = Bundle()
        for series_id, value in (("DFEDTARU", 4.0), ("DFEDTARL", 3.75)):
            bundle.add(series_id, Series(series_id, [date(2026, 12, 8), date(2026, 12, 9)],
                                         [value, value], frequency="d"))
        seen = []
        probe = SimpleNamespace(compute=lambda b: seen.append(b["DFEDTARU"].last) or {})
        with mock.patch.object(daily_digest.http, "OFFLINE", True), \
                mock.patch.object(daily_digest.news, "TTL_OVERRIDE", None), \
                mock.patch.object(daily_digest, "MODULES", (("probe", probe),)), \
                mock.patch.object(daily_digest.data, "load", return_value=bundle), \
                mock.patch.object(daily_digest.fomc_text, "latest_decision", latest_decision), \
                mock.patch.object(daily_digest.taiwan, "compute", return_value={}), \
                mock.patch.object(daily_digest.events, "compute", return_value={}), \
                mock.patch.object(daily_digest.sys, "stderr"):
            _, ctx = daily_digest.load_context()
        return seen[0], ctx

    def test_modules_read_the_rate_the_statement_announced(self):
        rate, _ = self.load(mock.Mock(return_value=dict(self.HIKE)))
        self.assertEqual(rate, 4.25)

    def test_a_statement_that_cannot_be_read_does_not_stop_the_digest(self):
        rate, ctx = self.load(mock.Mock(side_effect=RuntimeError("聯準會網站沒有回應")))
        self.assertEqual(rate, 4.0)
        self.assertIsInstance(ctx["fomc"], list)


class NextBoardMeeting(unittest.TestCase):
    def line(self, *when) -> str:
        """台灣那一段寫的下次理監事會。"""
        now = datetime(*when, tzinfo=TAIPEI)
        ctx = {"taiwan": {"cbc_schedule": [date(2026, 12, 17), date(2027, 3, 18)]}}
        out = io.StringIO()
        with tempfile.TemporaryDirectory() as empty, \
                mock.patch.object(daily_digest.paths, "ARCHIVE_DIR", empty), \
                mock.patch.object(clock, "now", return_value=now), contextlib.redirect_stdout(out):
            daily_digest.section_taiwan(ctx, [])
        return next(text for text in out.getvalue().splitlines() if text.startswith("下次理監事會"))

    def test_it_moves_on_when_the_decision_is_due(self):
        self.assertEqual(self.line(2026, 12, 17, 9, 0), "下次理監事會：2026-12-17（0 天後）")
        self.assertEqual(self.line(2026, 12, 17, 18, 40), "下次理監事會：2027-03-18（91 天後）")


if __name__ == "__main__":
    unittest.main()
