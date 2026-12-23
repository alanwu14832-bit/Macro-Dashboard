"""頭版的三條規矩。壞了不會報錯，只會讓版面說謊，所以釘在這裡。

  1. 螢光筆只標「跟上一期不一樣」。離門檻多遠、幾天後公布也寫在頁邊，但不准上色；
     沒有變動的那一天，頁邊不准是黃的。
  2. 尺有兩種：有寫死門檻的才有刻度與格位；區間尺沒有刻度，也不准塗「移動」以外的東西。
  3. 頭版的段落標題帶責任印，側欄目錄與站內搜尋靠 data-title 找到它們。
"""
from __future__ import annotations

import re
import unittest
from datetime import date, datetime
from unittest import mock

from macro import clock, fomc
from macro.compute import events, freshness
from macro.data import Bundle
from macro.render.layout import extract_sections
from macro.render.pages import freshness as freshness_page
from macro.render.pages import front_blocks as front
from macro.series import Series
from macro.sources import treasury

BASE = dict(lo=1.5, hi=4.0, kind="threshold", step=0.1, ticks=[(2.3, "2.3"), (2.8, "2.8")],
            zones=[(1.5, 2.3, "低"), (2.3, 2.8, "中"), (2.8, 5.0, "高")])


class Highlighter(unittest.TestCase):
    def test_unchanged_reading_is_never_highlighted(self):
        html = front.ruler(now=3.0, prev=3.0, **BASE)
        self.assertNotIn("rm-move", html)
        self.assertNotIn("rm-prev", html)

    def test_missing_prior_is_not_treated_as_a_change(self):
        self.assertNotIn("rm-move", front.ruler(now=3.0, prev=None, **BASE))

    def test_a_move_is_drawn_between_the_two_readings(self):
        html = front.ruler(now=3.0, prev=2.9, **BASE)
        self.assertIn("rm-move", html)
        self.assertIn("rm-prev", html)

    def test_margin_note_is_coloured_only_for_a_change(self):
        gap = {"value": "0.21", "what": "離下一格", "unit": "個百分點"}
        changed = {"change": {"change": 0.07, "was": 5.21, "now": 5.28}, "gap": gap}
        distance = {"change": None, "gap": gap}
        nothing = {"change": None, "gap": None}
        self.assertIn('class="mn chg"', front._fact_note(changed, "2026-10-09"))
        self.assertIn("+0.07", front._fact_note(changed, "2026-10-09"))
        self.assertIn('class="mn"', front._fact_note(distance, "2026-10-09"))
        self.assertNotIn("chg", front._fact_note(distance, "2026-10-09"))
        self.assertIn("未變", front._fact_note(nothing, "2026-10-09"))

    def test_quiet_day_has_no_list_and_no_yellow(self):
        html = front.since_block([], {"date": "2026-10-09"}, False)
        self.assertNotIn('class="d"', html)
        self.assertIn("相同", html)


class Rulers(unittest.TestCase):
    def test_threshold_ruler_has_graduations_and_marks_the_current_zone(self):
        html = front.ruler(now=3.0, **BASE)
        self.assertIn("--step:", html)
        self.assertIn('<i class="rz on"', html)
        self.assertEqual(html.count('class="rz on"'), 1)
        self.assertIn(">高</i>", html[html.index('class="rz on"'):])

    def test_range_ruler_has_no_graduations(self):
        """區間的兩端不是規則。畫上刻度，它看起來就像一道門檻。"""
        html = front.ruler(lo=3.9, hi=5.4, now=5.28, kind="range", step=0.1,
                           ticks=[(3.97, "3.97 一年低點"), (5.31, "5.31 一年高點")])
        self.assertIn("ruler-range", html)
        self.assertNotIn("--step:", html)

    def test_missing_reading_draws_a_dash_not_an_empty_ruler(self):
        html = front.ruler(lo=0, hi=1, now=None)
        self.assertIn("—", html)
        self.assertNotIn("rm-now", html)

    def test_reference_label_yields_to_the_reading_when_they_collide(self):
        """參考點（2% 目標）跟現在的讀數太近時，只留讀數的小旗；空心刻度還在。"""
        far = front.ruler(now=3.0, refs=[(2.0, "目標 2%")], **BASE)
        near = front.ruler(now=2.05, refs=[(2.0, "目標 2%")], **BASE)
        self.assertIn("目標 2%", far)
        self.assertNotIn("目標 2%", near)
        self.assertIn('class="rr', near)


class Sections(unittest.TestCase):
    def test_front_page_sections_are_found_by_their_data_title(self):
        body = (front.sec_open("facts", "四個數字", kind="實") + "</section>"
                + front.sec_open("voices", "別人怎麼說", kind="聞", cls="said") + "</section>")
        self.assertEqual(extract_sections(body), [("facts", "四個數字", 1), ("voices", "別人怎麼說", 1)])

    def test_each_responsibility_has_its_own_seal(self):
        self.assertEqual(len({front.seal(k) for k in "實判市聞缺"}), 5)

    def test_empty_margin_emits_nothing(self):
        """空的頁邊就是「沒變」——連一個空的 .m 都不輸出。"""
        self.assertNotIn('class="m"', front.row("<p>正文</p>"))
        self.assertIn('class="m"', front.row("<p>正文</p>", front.note("還差 <i>0.21</i>")))


if __name__ == "__main__":
    unittest.main()


class HeroRendersEveryKindOfLede(unittest.TestCase):
    """頭條有六種來源。平常只走得到「情境判定」那一條，其餘五條要等到決議日或數據日
    才會執行——那正是網站最不能壞的日子，所以每一種都先在這裡畫一遍。"""

    SCENARIO = {"name": "通膨未解", "regime": "inflation_first",
                "regime_explain": "依本站規則通膨仍屬高（核心 PCE 年增 3.0%），但近三月年化 2.0% 已經降溫；這是本站的分類，不是聯準會的決策門檻",
                "employment_label": "中", "inflation_label": "高", "regime_label": "通膨優先",
                "transitions": [{"name": "通膨由「高」轉「中」", "need": "核心 PCE 需降至 2.8% 以下",
                                 "gap": 0.21, "unit": "個百分點"}]}
    SUMMARY = {"total": 15, "dovish": 7, "hawkish": 4, "neutral": 4}

    def render(self, *events, verdict="今天沒有重大數據或政策決議。"):
        from macro.data import Bundle
        ctx = {"events": {"events": list(events), "verdict": verdict}, "_bundle": Bundle(),
               "rates": {"stance": {"market_implies": "市場定價未來一至二年升息"}}, "fedfunds": None}
        return front.hero(ctx, self.SCENARIO, self.SUMMARY, {}, [], {"date": "2026-10-09"})

    @staticmethod
    def event(kind, tag, title, **extra):
        return {"kind": kind, "tag": tag, "title": title, "today": True, "detail": "細節。",
                "href": "/fed/", **extra}

    def test_quiet_day_is_the_verdict_with_the_quiet_line(self):
        html, changed = self.render()
        self.assertIn("lede-verdict", html)
        self.assertIn("今天沒有重大數據或政策決議。", html)
        self.assertIn(">判</span>", html)
        self.assertFalse(changed)

    def test_decision_takes_the_headline_and_the_verdict_moves_below(self):
        html, _ = self.render(self.event("policy", "FOMC　政策轉向",
                                         "聯準會升息 1 碼　3.50%–3.75% → 3.75%–4.00%", policy="轉向"))
        self.assertIn("lede-policy", html)
        self.assertIn("聯準會升息 1 碼", html)
        self.assertIn("3.50%–3.75% → 3.75%–4.00%", html)
        self.assertIn(">實</span>", html)
        keys = html[html.index('class="keys"'):]
        self.assertIn("目前情境", keys)                 # 常設的判定沒有消失，退到頭條底下的四格
        self.assertIn("通膨未解", keys)

    def test_missing_decision_is_marked_as_a_gap(self):
        html, _ = self.render(self.event("policy", "FOMC　決議遺漏", "9/16 FOMC決議本站沒有取得",
                                         policy="遺漏"))
        self.assertIn("lede-gap", html)
        self.assertIn(">缺</span>", html)

    def test_pending_decision_and_data_days_render(self):
        for event in (self.event("policy", "FOMC　今晚公布", "FOMC利率決議", policy="待公布"),
                      self.event("data", "美國數據　已公布", "CPI", id="CPIAUCSL"),
                      self.event("data", "美國數據　今晚公布", "非農就業", id="PAYEMS")):
            html, _ = self.render(event)
            self.assertIn(event["title"], html)
            self.assertIn('id="lede"', html)


class Dedup20261217(unittest.TestCase):
    """2026-12-17 頭版去重：一個數字只在一個地方完整出現。"""

    def test_front_page_has_no_contents_block(self):
        from macro.render.pages import front_blocks
        self.assertFalse(hasattr(front_blocks, "contents"))

    def test_ten_year_lives_in_the_four_figures_not_in_prices(self):
        ctx = {"rates": {"curve": {"rows": [{"name": "10Y", "value": 4.8, "chg_1m": -0.3}]},
                         "stance": {"market_implies": "市場定價未來一至二年升息"}}}
        self.assertNotIn("10 年期公債", [r["name"] for r in front.price_rows(ctx)])
        self.assertIn("利率路徑", front.prices(ctx))

    def test_strip_answers_market_with_the_most_likely_outcome(self):
        ctx = {"fedfunds": {"next": {"label": "1/27", "probs": {"hold": 0.84, "hike25": 0.16}}}}
        cells = front.key_cells(ctx, {"transitions": []}, {"total": 8, "dovish": 4, "hawkish": 4},
                                "verdict")
        html = "".join(cells)
        self.assertIn("規則訊號", html)              # 頭條已是判定，第一格不重複它
        self.assertIn("84", html)
        self.assertIn("1/27 會議不動的機率；升息 1 碼 16%", html)
        self.assertIn("s-mkt", html)                 # 市場那一格蓋「市」


# -------------------------------------------------- 相對日期照台北的日曆 ----

def at_taipei(*when):
    """把全站的「現在」釘在台北某一刻。美東的今天由 clock 自己換算，不另外假造。"""
    instant = datetime(*when, tzinfo=clock.TAIPEI)

    class Frozen(datetime):
        @classmethod
        def now(cls, tz=None):
            return instant.astimezone(tz)

    return mock.patch.object(clock, "datetime", Frozen)


def monthly(series_id, last, updated):
    """十五個月的假序列，最後一期是 last。updated 照 FRED 的寫法（美中時間）。"""
    months = [last[0] * 12 + last[1] - 1 - back for back in range(14, -1, -1)]
    return Series.from_pairs(series_id, [(date(m // 12, m % 12 + 1, 1), 100.0 + i)
                                         for i, m in enumerate(months)],
                             frequency="m", meta={"updated": updated})


class RelativeDaysFollowTheTaipeiCalendar(unittest.TestCase):
    """2026-12-23 台北早上，頭條是「核心 PCE，今晚公布」，底下第四格卻寫「12/23 核心 PCE
    （明天）」：同一件事講兩次，日期還是錯的。

    天數原本拿美東的今天去減。台北早上美東還在前一天，早上 8:30 公布的數據會多算一天；
    FOMC 聲明（美東 14:00，台北隔天凌晨）則是台北下午以後少算一天。壞了不會報錯，
    而且只在一天裡的某幾個小時出現，所以把「現在」釘在幾個時刻，走一遍真的
    freshness → events → 頭條與「接下來」，比對讀者看到的字。
    """
    SCENARIO = {**HeroRendersEveryKindOfLede.SCENARIO, "transitions": [
        {"name": "通膨由「高」轉「中」", "need": "核心 PCE 需降至 2.8% 以下", "gap": 0.46,
         "unit": "個百分點", "series": "PCEPILFE", "line": 2.8, "cross": "below"}]}
    # FRED 發布行事曆在 2026-12-23 的樣子（發布編號 → 美東日期）：核心 PCE 隔年的日期還沒公告
    CALENDAR = {54: ["2026-12-23"], 180: ["2026-12-24", "2026-12-31"]}
    BEFORE = "2026-11-25 07:42:00-06"      # 上一次登出：今晚的還沒到
    TONIGHT = "2026-12-23 07:44:00-06"     # 台北 21:44 登出

    def front_page(self, *now, calendar=None, posted=BEFORE, pce=(2026, 10), estimate=(2026, 11)):
        """那一刻建置出來的 (頭條, 接下來)。pce＝本站手上到哪一期，estimate＝模型在估哪一期。"""
        calendar = self.CALENDAR if calendar is None else calendar
        bundle = Bundle()
        bundle.add("PCEPILFE", monthly("PCEPILFE", pce, posted))
        bundle.add("ICSA", Series.from_pairs(
            "ICSA", [("2026-12-05", 220.0), ("2026-12-12", 222.0)], frequency="w",
            meta={"updated": "2026-12-17 07:34:00-06"}))
        with at_taipei(*now), \
                mock.patch.object(freshness, "_release_dates", lambda rid: calendar.get(rid, [])), \
                mock.patch.object(freshness, "load_state", dict), \
                mock.patch.object(treasury, "upcoming", return_value=[]):
            fresh = freshness.compute(bundle)
            ctx = {"_bundle": bundle, "freshness": fresh, "fedfunds": None, "expectations": {"items": {
                "core_pce": {"key": "core_pce", "name": "核心 PCE", "last": None, "track": None,
                             "next": {"target": estimate, "yoy": 3.36, "mom": 0.25}}}}}
            listed = events.build(fomc.decision_states(None), None, fresh, [], clock.now(), tw_ok=True)
            listed = front.with_expectations(ctx, events.for_region(listed, "美國"))
            hero, _ = front.hero(ctx, self.SCENARIO, HeroRendersEveryKindOfLede.SUMMARY,
                                 {}, [], None, events=listed)
            return hero, front.next_up(ctx, self.SCENARIO, fomc.next_meeting())

    @staticmethod
    def headline(hero):
        return re.sub(r"<[^>]+>", "", re.search(r"<h1.*?</h1>", hero).group())

    @staticmethod
    def fourth(hero):
        """第四格：（大字的日期, 底下那一行）。"""
        cell = re.search(r"下一個關鍵</dt><dd><a[^>]*><b[^>]*>(.*?)</b><small>(.*?)</small>", hero)
        return cell.groups() if cell else None

    @staticmethod
    def schedule(coming):
        """「接下來」的日程：{名稱: 頁邊寫的相對日期}。"""
        out = {}
        for item in re.findall(r'<article class="row when rv".*?</article>', coming):
            when = re.sub(r"<[^>]+>", "", re.search(r'<span class="k">.*?</span>', item).group())
            for name in re.search(r"<h3>(.*?)</h3>", item).group(1).split("、"):
                out[name] = when
        return out

    # ---- 第四格不重複頭條 ----

    def test_the_fourth_cell_moves_on_when_the_headline_is_todays_release(self):
        for hour, minute in ((9, 21), (20, 0), (21, 40)):        # 早上、公布前、公布了但 FRED 還沒登出
            with self.subTest(taipei=f"12/23 {hour}:{minute:02d}"):
                hero, _ = self.front_page(2026, 12, 23, hour, minute)
                self.assertEqual(self.headline(hero), "核心 PCE")
                self.assertEqual(self.fourth(hero), ("12/24", "初領失業金（明天）"))

    def test_late_at_night_after_the_release_it_still_moves_on(self):
        hero, _ = self.front_page(2026, 12, 23, 23, 30, posted=self.TONIGHT, pce=(2026, 11))
        self.assertEqual(self.headline(hero), "核心 PCE年增")
        self.assertIn("已公布", hero)
        self.assertEqual(self.fourth(hero), ("12/24", "初領失業金（明天）"))

    def test_the_fourth_cell_does_not_repeat_a_pending_fomc(self):
        """聲明在台北 1/28 03:00。前一天（1/27）整天的頭條就是它，它又剛好是「明天」的事，
        光靠「從明天起找」擋不掉。"""
        for hour in (9, 20):
            with self.subTest(taipei=f"1/27 {hour}:00"):
                hero, _ = self.front_page(2027, 1, 27, hour, calendar={180: ["2027-01-28"]})
                self.assertEqual(self.headline(hero), "FOMC利率決議")
                self.assertEqual(self.fourth(hero), ("1/28", "初領失業金（明天）"))

    def test_without_other_news_the_fourth_cell_may_be_the_fomc(self):
        """日期是台北的那一天；旁邊「市場定價」寫的是美東的 1/27 會議，所以標明凌晨。"""
        hero, _ = self.front_page(2027, 1, 25, 10, calendar={})
        self.assertEqual(self.fourth(hero), ("1/28", "凌晨 FOMC 利率決策（3 天後）"))

    # ---- 今天／明天／N 天後 ----

    def test_a_us_morning_release_is_today_for_the_whole_taipei_day(self):
        for hour, minute in ((0, 30), (9, 21), (12, 59), (13, 1), (20, 0), (21, 40)):
            with self.subTest(taipei=f"12/23 {hour}:{minute:02d}"):
                _, coming = self.front_page(2026, 12, 23, hour, minute)
                days = self.schedule(coming)
                self.assertEqual((days["核心 PCE"], days["初領失業金"]), ("今天", "明天"))
                self.assertIn("下一次公布 12/23（今天）", coming)

    def test_after_taipei_midnight_last_nights_release_is_no_longer_today(self):
        """台北 12/24 00:30，美東還是 12/23。昨晚公布的核心 PCE 不能還寫「今天」。"""
        hero, coming = self.front_page(2026, 12, 24, 0, 30, posted=self.TONIGHT, pce=(2026, 11))
        self.assertEqual(self.fourth(hero), ("12/24", "初領失業金（今天）"))
        self.assertEqual(self.schedule(coming)["初領失業金"], "今天")
        self.assertNotIn("核心 PCE", self.schedule(coming))
        self.assertNotIn("下一次公布", coming)                   # 行事曆還沒有下一次的日期

    def test_a_release_already_on_the_site_is_not_the_next_one(self):
        """公布當晚 23:30，數字已經進站：頭條寫「已公布」，「接下來」不能還寫今天要公布。"""
        _, coming = self.front_page(2026, 12, 23, 23, 30, posted=self.TONIGHT, pce=(2026, 11))
        self.assertNotIn("核心 PCE", self.schedule(coming))
        self.assertNotIn("下一次公布", coming)
        self.assertEqual(self.schedule(coming)["初領失業金"], "明天")

    def test_the_fomc_statement_lands_on_the_next_taipei_day(self):
        """美東 1/27 14:00＝台北 1/28 03:00。名稱裡的日期跟頁邊的天數要是同一套日曆。"""
        for now, expected in (((2027, 1, 26, 10), "2 天後"), ((2027, 1, 27, 9), "明天"),
                              ((2027, 1, 27, 20), "明天"), ((2027, 1, 28, 0, 30), "今天")):
            with self.subTest(taipei=now):
                _, coming = self.front_page(*now, calendar={})
                self.assertEqual(self.schedule(coming).get("FOMC 利率決策（1/28 凌晨）"), expected)

    def test_a_meeting_that_has_been_held_is_no_longer_coming(self):
        """聲明台北 03:00 公布，美東要到台北 13:00 才換日。這十個小時「接下來」原本還寫
        「今天　FOMC 利率決策」，而頭條已經是那次會議的決議。"""
        for hour, minute in ((3, 0), (5, 50), (12, 50), (13, 10)):
            with self.subTest(taipei=f"1/28 {hour}:{minute:02d}"):
                _, coming = self.front_page(2027, 1, 28, hour, minute, calendar={})
                self.assertEqual([name for name in self.schedule(coming) if "FOMC" in name], [])

    def test_options_expiry_counts_the_same_in_the_morning_and_at_night(self):
        for hour in (0, 9, 23):
            with self.subTest(taipei=f"12/23 {hour}:30"):
                _, coming = self.front_page(2026, 12, 23, hour, 30)
                self.assertEqual(self.schedule(coming)["月選擇權到期日（1/15）"], "23 天後")
        _, coming = self.front_page(2027, 1, 15, 23, calendar={})
        self.assertEqual(self.schedule(coming)["月選擇權到期日（1/15）"], "今天")

    def test_auctions_close_after_taipei_midnight(self):
        """競標截止是美東 13:00，台北已經是隔天凌晨。"""
        rows = [{"securityTerm": "10-Year", "securityType": "Note", "auctionDate": "2027-01-12T00:00:00"}]
        for now, days in (((2027, 1, 11, 9), 2), ((2027, 1, 12, 9), 1), ((2027, 1, 12, 23), 1),
                          ((2027, 1, 13, 0, 30), 0)):
            with self.subTest(taipei=now), at_taipei(*now), \
                    mock.patch.object(treasury, "get_json", return_value=rows):
                self.assertEqual([a["days"] for a in treasury.upcoming()], [days])

    def test_auctions_are_dated_by_the_close_of_bidding_not_by_settlement(self):
        """2026-12-23 的來源就是這個樣子：auctionDate 是空的。原本退到 issueDate（交割日），
        12/28 的標售寫成「9 天後」，而且不報錯。只有交割日的那一列寧可不列。"""
        rows = [{"securityTerm": "2-Year", "securityType": "Note", "auctionDate": None,
                 "competitiveAuctionCloseDate": "2026-12-28T00:00:00", "issueDate": "2026-12-31T00:00:00"},
                {"securityTerm": "7-Year", "securityType": "Note", "auctionDate": None,
                 "competitiveAuctionCloseDate": None, "issueDate": "2026-12-31T00:00:00"}]
        with at_taipei(2026, 12, 23, 9, 21), mock.patch.object(treasury, "get_json", return_value=rows):
            self.assertEqual([(a["term"], a["date"], a["days"]) for a in treasury.upcoming()],
                             [("2 年期", date(2026, 12, 28), 6)])       # 台北 12/29 凌晨截止

    # ---- 日期往前推之後，預估不能還是上一期的 ----

    def test_the_model_estimate_belongs_to_the_release_it_is_printed_beside(self):
        """公布隔天早上，來源還沒登錄實際值，它的「下一期」仍是本站手上這一期。
        那個預估不能印在下一次公布的日期旁邊。"""
        after = dict(calendar={54: ["2026-12-23", "2027-01-29"], 180: ["2026-12-31"]},
                     posted=self.TONIGHT, pce=(2026, 11))
        hero, coming = self.front_page(2026, 12, 24, 9, **after, estimate=(2026, 11))
        self.assertEqual(self.fourth(hero), ("1/29", "核心 PCE（36 天後）"))
        self.assertIn("下一次公布 1/29（36 天後）。</p>", coming)
        hero, coming = self.front_page(2026, 12, 25, 9, **after, estimate=(2026, 12))
        self.assertEqual(self.fourth(hero), ("1/29", "核心 PCE（35 天後）；模型預估年增 3.36%"))
        self.assertIn("下一次公布 1/29（35 天後）。模型預估 12 月 核心 PCE", coming)

    # ---- 資料新鮮度頁：同一批天數，旁邊的日期也要是同一套日曆 ----

    def freshness_row(self, *now, series_id, frequency, updated, calendar):
        """那一刻「各指標的資料日期與下次發布」表上，這一檔的 [下次發布, 倒數]。"""
        bundle = Bundle()
        bundle.add(series_id, Series.from_pairs(series_id, [("2026-10-01", 1.0), ("2026-11-01", 2.0)],
                                                frequency=frequency, meta={"updated": updated}))
        with at_taipei(*now), \
                mock.patch.object(freshness, "_release_dates", lambda rid: calendar), \
                mock.patch.object(freshness, "load_state", dict):
            html = freshness_page.render({"freshness": freshness.compute(bundle)})
        body = re.search(r'id="schedule".*?<tbody>(.*?)</tbody>', html, re.S).group(1)
        cells = re.findall(r"<td[^>]*>(.*?)</td>", body)
        return [re.sub(r"<[^>]+>", "", cell) for cell in cells[-2:]]

    def test_the_freshness_page_prints_the_date_and_the_countdown_on_one_calendar(self):
        pce = dict(series_id="PCEPILFE", frequency="m", updated=self.BEFORE, calendar=["2026-12-23"])
        self.assertEqual(self.freshness_row(2026, 12, 23, 9, 21, **pce), ["2026-12-23", "今天"])
        # 放款標準調查美東 14:00 公布：台北是隔天凌晨
        sloos = dict(series_id="DRTSCILM", frequency="q", updated="2026-11-02 13:02:00-06",
                     calendar=["2027-02-01"])
        self.assertEqual(self.freshness_row(2027, 2, 1, 10, **sloos), ["2027-02-02", "明天"])
        self.assertEqual(self.freshness_row(2027, 2, 2, 0, 30, **sloos), ["2027-02-02", "今天"])
        # 公債殖利率美東 16:15 公布：台北清晨。今天清晨那一份已經到了，下一份是明天
        yields = dict(series_id="DGS10", frequency="d", updated="2026-12-22 15:16:00-06",
                      calendar=["2026-12-21", "2026-12-22", "2026-12-23", "2026-12-24"])
        self.assertEqual(self.freshness_row(2026, 12, 23, 9, 45, **yields), ["2026-12-24", "明天"])
