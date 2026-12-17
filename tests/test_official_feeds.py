"""央行與官方新聞稿：七天內、新的在前、連結解開 &amp;、單一來源失敗照常。"""
from __future__ import annotations

import unittest
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from unittest import mock

from macro.compute import news
from macro.render.pages import news as news_page


def feed(*items):
    rows = "".join(f"<item><title>{t}</title><link>{l}</link><pubDate>{format_datetime(d)}</pubDate></item>"
                   for t, l, d in items)
    return f"<rss><channel>{rows}</channel></rss>"


class Official(unittest.TestCase):
    def test_recent_items_newest_first_and_failures_named(self):
        now = datetime.now(timezone.utc)
        bodies = {
            news.OFFICIAL_FEEDS[0][1]: feed(("FOMC statement", "https://fed.example/a", now - timedelta(days=1)),
                                            ("Old", "https://fed.example/old", now - timedelta(days=30))),
            news.OFFICIAL_FEEDS[6][1]: feed(("金管會新聞稿", "https://fsc.example/?a=1&amp;amp;b=2", now - timedelta(hours=2))),
        }

        def fake_get(url, **_):
            if url in bodies:
                return bodies[url]
            raise OSError("down")

        with mock.patch.object(news.http, "get", side_effect=fake_get):
            out = news.official(ttl=0)
        self.assertEqual([i["title"] for i in out["items"]], ["金管會新聞稿", "FOMC statement"])
        self.assertEqual(out["items"][0]["link"], "https://fsc.example/?a=1&b=2")
        self.assertEqual(len(out["failed"]), len(news.OFFICIAL_FEEDS) - 2)

    def test_page_lists_them_even_when_the_media_catalogue_is_broken(self):
        item = {"title": "Bank Rate maintained at 4%", "link": "https://boe.example/x",
                "published": datetime.now(timezone.utc), "source": "英國央行"}
        html = news_page.render({"news": {"available": False, "error": "x",
                                          "official": {"items": [item], "failed": ["日本央行"]}}})
        self.assertIn("Bank Rate maintained at 4%", html)
        self.assertIn("這一輪沒有取得：日本央行", html)
