"""報價頁的狀態列：拿到、只拿到一部分、沒拿到，讀者看到的要不一樣。

2026-12-23 證交所塞車，代理每一次都回 HTTP 200 加一個空清單，/tw/ 照樣寫「已更新
10:13:42」、燈照樣閃，讀者看到的其實是 09:45 的建置快照。沒有任何東西報錯。這裡釘的是：

  1. 三種結果三種寫法。沒拿到時寫明現在顯示的是哪個時間的數字，燈是灰的。
  2. 「沒有變化」跟「沒有拿到」是兩回事，只有前者才寫「盤外沒有變化」。
  3. 一批失敗不拖垮其他批，而且說得出缺了哪些。
  4. 燈只在數字真的是活的時候亮：收盤、放慢、報價過舊都要熄。原本 class 加在 <html>
     上，CSS 只認 .live-bar，所以收盤後一直閃。
  5. 上一輪沒回來就不再送——塞車時一輪十幾秒，原本會變成兩條輪詢同時跑。

跑的是真的 api/quotes.js 接真的 static/quotes.js（tests/quotes_harness.js），上游、時鐘與
DOM 是假的。需要 node；CI 的 ubuntu 映像有。
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import unittest
from datetime import datetime

from macro import paths
from macro.clock import TAIPEI
from macro.render.pages import equities

HARNESS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "quotes_harness.js")
NODE = shutil.which("node")
BUILT = datetime(2026, 12, 23, 10, 42, tzinfo=TAIPEI)
STOCKS = [str(code) for code in range(2301, 2311)]       # 十檔；加兩個指數共十二檔
SECOND_BATCH = STOCKS[3:]                                # 前五檔自己一批，其餘七檔是第二批


def at(hour, minute, *, day=23):
    return datetime(2026, 12, day, hour, minute, tzinfo=TAIPEI)


def quote(symbol, when):
    return {"symbol": symbol, "name": symbol, "price": 90.0, "change": 0.0, "change_percent": 0.0,
            "open": 90.0, "high": 90.0, "low": 90.0, "previous_close": 90.0,
            "limit_up": 99.0, "limit_down": 81.0, "quoted_at": when}


def taiwan_page():
    """建置那一輪自己也只拿到一半：指數與前五檔是 10:38 的，後五檔停在 09:19。"""
    rows = [quote(s, at(10, 38) if i < 5 else at(9, 19)) for i, s in enumerate(STOCKS)]
    return equities.render_tw({"equities": {"available": True, "fetched_at": BUILT, "tw": {
        "status": "盤中報價", "index": [quote("^TWII", at(10, 38)), quote("^TWOII", at(10, 38))],
        "stocks": rows, "breadth": {}, "etfs": [], "groups": [{"name": "一組", "rows": rows[5:]}]}}})


def us_page():
    rows = [quote(s, at(5, 0)) for s in ("SPY", "QQQ", "NVDA")]
    return equities.render_us({"equities": {
        "available": True, "fetched_at": BUILT,
        "us": {"status": "", "indices": [], "proxies": rows[:2], "stocks": rows[2:], "breadth": {},
               "sectors": [], "sector_breadth": {}},
        "em": {"status": "", "indices": [quote("^KS11", at(14, 30, day=22))], "breadth": {}, "etfs": []}}})


@unittest.skipUnless(NODE, "需要 node 才能跑瀏覽器端與代理")
class Live(unittest.TestCase):
    def play(self, *rounds, page=None, now=None, run=None, **options):
        """依序給上游的反應，回傳每一輪之後讀者看到的樣子。預設有金鑰——正式站有。"""
        done = subprocess.run([NODE, HARNESS], capture_output=True, text=True, timeout=60, input=json.dumps({
            "html": page or taiwan_page(), "now": (now or at(10, 50)).isoformat(),
            "rounds": rounds or [{}], "run": run or len(rounds) or 1,
            "env": {"FINNHUB_API_KEY": "x"}, **options}))
        self.assertEqual(done.returncode, 0, done.stderr[-2000:])
        return json.loads(done.stdout)

    # ------------------------------------------------------------ 三種結果 --

    def test_the_three_results_read_differently(self):
        full, part, none = self.play({"price": 100}, {"answer": "head", "price": 101},
                                     {"answer": "none"})["rounds"]

        self.assertEqual(full["status"], "已更新 10:50:00　·　台股每 5 秒")
        self.assertEqual((full["lamp"], full["old"]), ("亮", []))

        self.assertEqual(part["lead"], "只拿到 5／12 檔")
        self.assertIn("證交所在 12 秒內沒有回應。畫虛線的 7 檔停在 10:50，5 秒後再試", part["status"])
        self.assertEqual((part["lamp"], part["old"]), ("空心", SECOND_BATCH))
        self.assertEqual(part["tiles"], STOCKS[5:])          # 熱力圖的磁磚也要標

        self.assertEqual(none["lead"], "沒拿到新報價")
        self.assertIn("現在顯示的是稍早拿到的報價（10:50）", none["status"])
        self.assertEqual(none["lamp"], "灰")

    def test_nothing_ever_arrived_names_the_build_and_its_quote_times(self):
        """第一輪就沒拿到：寫明是哪個時間的建置快照，以及快照裡的報價其實是幾點的。"""
        played = self.play({"answer": "none"}, run=5)
        self.assertEqual((played["before"]["lamp"], played["before"]["status"]),
                         ("灰", "建置快照 2026-12-23 10:42（報價 09:19–10:38）"))
        for seen in played["rounds"]:
            self.assertIn("現在顯示的是 10:42 的建置快照，報價時間 09:19–10:38", seen["status"])
            self.assertNotRegex(seen["status"], "已更新|沒有變化")
            self.assertEqual(seen["lamp"], "灰")
        self.assertEqual([seen["wait"] for seen in played["rounds"]], [10_000, 20_000, 30_000, 30_000, 30_000])

    def test_recovery_returns_to_the_normal_pace(self):
        *_, back = self.play({"answer": "none"}, {"answer": "none"}, {"price": 100})["rounds"]
        self.assertEqual((back["lamp"], back["wait"], back["lead"]), ("亮", 5000, ""))

    def test_every_way_of_getting_nothing_is_a_miss(self):
        """空白內容、錯誤代碼、代理自己掛掉、連不上：都是沒拿到，都不准寫已更新。"""
        for name, options, reason in [
                ("空白", {"rounds": [{"answer": "blank"}]}, "證交所回了空白的內容"),
                ("錯誤代碼", {"rounds": [{"answer": "rtcode"}]}, "證交所回了錯誤代碼 9999"),
                ("兩種都有", {"rounds": [{"answer": "mixed"}]},
                 "證交所回了空白的內容，另一部分在 12 秒內沒有回應"),
                ("代理 500", {"proxy": "500"}, "本站的報價代理回了 HTTP 500"),
                ("連不上", {"proxy": "down"}, "連不上本站的報價代理")]:
            with self.subTest(name):
                seen = self.play(*options.pop("rounds", []), **options)["rounds"][0]
                self.assertEqual((seen["lead"], seen["lamp"], seen["wait"]), ("沒拿到新報價", "灰", 10_000))
                self.assertIn(reason, seen["status"])

    # ------------------------------------------------- 沒有變化 ≠ 沒有拿到 --

    def test_after_the_close_the_lamp_is_off_and_the_reason_is_no_change(self):
        rounds = self.play({"quoted": at(13, 30).isoformat()}, now=at(13, 40), run=9)["rounds"]
        self.assertEqual({seen["lamp"] for seen in rounds}, {"灰"})
        self.assertIn("已更新 13:40:00　·　台股每 5 秒（最後報價 13:30）", rounds[0]["status"])
        self.assertEqual([seen["wait"] // 1000 for seen in rounds], [5, 5, 10, 20, 40, 80, 90, 90, 90])
        for seen in rounds[2:]:
            self.assertIn("（盤外沒有變化，自動放慢）", seen["status"])

    def test_the_us_page_after_the_close(self):
        rounds = self.play({"quoted": at(5, 0).isoformat()}, page=us_page(), now=at(11, 0), run=4)["rounds"]
        self.assertEqual({seen["lamp"] for seen in rounds}, {"灰"})
        self.assertEqual(rounds[0]["status"],
                         "已更新 11:00:00　·　美股經 finnhub　·　美股每 45 秒（最後報價 05:00）")
        self.assertIn("美股每 90 秒（盤外沒有變化，自動放慢）", rounds[2]["status"])

    def test_the_us_page_while_trading(self):
        seen = self.play({}, page=us_page(), now=at(23, 0))["rounds"][0]
        self.assertEqual((seen["status"], seen["lamp"]),
                         ("已更新 23:00:00　·　美股經 finnhub　·　美股每 45 秒", "亮"))

    def test_us_quotes_without_a_key_are_a_gap_not_an_update(self):
        seen = self.play({}, page=us_page(), now=at(23, 0), env={})["rounds"][0]
        self.assertEqual((seen["lead"], seen["lamp"]), ("沒拿到新報價", "灰"))
        self.assertIn("代理未設定 Finnhub 金鑰", seen["status"])

    def test_frozen_quotes_during_the_session(self):
        """來源回得很好，但給的一直是三分鐘前那一筆：燈要熄，也不能說是盤外。"""
        rounds = self.play({"quoted": at(10, 47).isoformat()}, run=8)["rounds"]
        self.assertEqual({seen["lamp"] for seen in rounds}, {"灰"})
        self.assertIn("最後報價 10:47", rounds[0]["status"])
        self.assertIn("（最後報價 10:47，沒有變化，自動放慢）", rounds[-1]["status"])
        self.assertEqual(max(seen["wait"] for seen in rounds), 30_000)       # 盤中不慢到 90 秒

    def test_a_partial_answer_during_the_session(self):
        """盤中還缺幾檔就不放慢；拿到的那幾檔也過舊時，燈是灰的，而且說得出原因。"""
        same = {"quoted": at(10, 47).isoformat()}
        *_, seen = self.play(same, same, same, {"answer": "head", **same})["rounds"]
        self.assertEqual((seen["lamp"], seen["wait"]), ("灰", 5000))
        self.assertIn("只拿到 5／12 檔（10:50:32，最後報價 10:47）：", seen["status"])

    # -------------------------------------------------------- 沒有代理的環境 --

    def test_without_a_proxy_it_stops_and_says_so(self):
        for kind in ("404", "html"):
            with self.subTest(kind):
                played = self.play({}, proxy=kind, run=5)
                self.assertEqual(played["asks"], 2)                         # 確認一次就停
                seen = played["rounds"][-1]
                self.assertEqual((seen["lamp"], seen["muted"], seen["wait"]), ("灰", True, None))
                self.assertIn("此環境沒有報價代理。現在顯示的是 10:42 的建置快照", seen["status"])

    # -------------------------------------------------------------- 自選清單 --

    def test_a_mistyped_symbol_is_not_a_gap(self):
        seen = self.play({}, watch=["9999"], unknown=["9999"])["rounds"][0]
        self.assertEqual((seen["lamp"], seen["old"]), ("亮", []))
        self.assertIn("沒有 9999 這個代號的報價", seen["status"])

    def test_a_listed_symbol_that_goes_missing_is_a_gap(self):
        """頁面自己列的代號一定存在：來源說沒有，是這一輪沒給。"""
        seen = self.play({}, unknown=["2305"])["rounds"][0]
        self.assertEqual((seen["lead"], seen["old"]), ("只拿到 11／12 檔", ["2305"]))
        self.assertIn("來源這次沒有給其餘的。畫虛線的 1 檔停在 10:38", seen["status"])

    def test_one_symbol_missing_for_good_still_slows_down_after_the_close(self):
        """停牌或下市的那一檔永遠拿不到，不能因此整夜每 5 秒問一次。"""
        rounds = self.play({"quoted": at(13, 30).isoformat()}, now=at(13, 40), run=8, unknown=["2305"])["rounds"]
        self.assertEqual([seen["wait"] // 1000 for seen in rounds], [5, 5, 10, 20, 40, 80, 90, 90])
        self.assertIn("只拿到 11／12 檔", rounds[-1]["status"])

    def test_a_new_symbol_that_never_had_a_quote(self):
        """剛加進自選、第一輪就沒拿到：它沒有「停在幾點」可講。"""
        seen = self.play({"answer": "head"}, watch=["2603"])["rounds"][0]
        self.assertEqual(seen["lead"], "只拿到 5／13 檔")
        self.assertIn("畫虛線的 8 檔停在 09:19–10:38", seen["status"])

    # ------------------------------------------------------------------ 送出 --

    def test_never_two_requests_at_once(self):
        """塞車時切到背景再切回來，也不能多開一條輪詢。"""
        played = self.play({"answer": "none"}, run=4, leave=2)
        self.assertEqual((played["peak"], played["asks"]), (1, 4))

    def test_batches_stay_within_what_the_exchange_accepts(self):
        """2026-12-23 量到：120 個 channel 會回，196 個立刻回錯誤代碼 9999。

        一輪也不超過三次請求，連自選清單加滿二十檔的人都是。
        """
        self.assertEqual(self.play({})["upstream"], [8, 14])                # 指數一個、個股兩個
        rows = [quote(str(3000 + i), at(10, 38)) for i in range(98)]
        crowded = equities.render_tw({"equities": {"available": True, "fetched_at": BUILT, "tw": {
            "status": "", "index": [quote("^TWII", at(10, 38)), quote("^TWOII", at(10, 38))],
            "stocks": rows, "breadth": {}, "etfs": []}}})
        self.assertEqual(self.play({}, page=crowded)["upstream"], [8, 96, 94])
        full = self.play({}, page=crowded, watch=[str(5000 + i) for i in range(20)])["upstream"]
        self.assertEqual((len(full), sum(full)), (3, 238))
        self.assertLessEqual(max(full), 120)


class Page(unittest.TestCase):
    """建置端：送出去的頁面在第一輪回來之前就要是對的。"""

    def test_the_lamp_starts_off(self):
        for name, html in (("tw", taiwan_page()), ("us", us_page())):
            with self.subTest(name):
                self.assertIn('class="live-bar is-static"', html)
                self.assertIn("建置快照 2026-12-23 10:42（報價 ", html)

    def test_every_polled_symbol_carries_its_own_quote_time(self):
        """少一檔不會報錯，只會讓狀態列把那一檔的時間漏掉。"""
        for name, html in (("tw", taiwan_page()), ("us", us_page())):
            with self.subTest(name):
                times = json.loads(re.search(r'id="quote-times">(.*?)</script>', html).group(1))
                shown = set(re.findall(r'data-quote="([^"]+)"', html))
                polled = {s for s in shown if name == "tw" or not s.startswith("^")}
                self.assertEqual(polled - set(times), set())

    def test_quote_time_ranges(self):
        day = BUILT.date()
        self.assertEqual(equities._span([at(10, 38), at(9, 19)], day), "09:19–10:38")
        self.assertEqual(equities._span([at(5, 0), at(5, 0)], day), "05:00")
        self.assertEqual(equities._span([at(14, 30, day=22), at(9, 9)], day), "12/22 14:30–12/23 09:09")
        self.assertEqual(equities._span([at(14, 30, day=22), at(13, 30, day=22)], day), "12/22 13:30–14:30")

    def test_each_lamp_state_has_a_style(self):
        with open(os.path.join(paths.STATIC_DIR, "style.css"), encoding="utf-8") as fh:
            css = fh.read()
        for selector in (".live-bar.is-static .live-dot", ".live-bar.is-partial .live-dot"):
            rule = re.search(re.escape(selector) + r"\s*{([^}]*)}", css)
            self.assertIsNotNone(rule, selector)
            self.assertIn("animation: none", rule.group(1), f"{selector} 不能閃")
        self.assertRegex(css, r"\.q-old\s*{[^}]*dashed")


if __name__ == "__main__":
    unittest.main()
