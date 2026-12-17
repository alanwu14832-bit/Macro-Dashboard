"""報導者 RSS：只收自家網域的連結、照時間排、壞掉的 XML 不炸。"""
from __future__ import annotations

import unittest

from macro.render.pages import news as news_page
from macro.sources import twreporter

FEED = """<?xml version="1.0"?><rss><channel><title>報導者</title>
<item><title>舊的</title><link>https://www.twreporter.org/a/old</link>
<pubDate>Mon, 14 Dec 2026 16:00:00 GMT</pubDate><description>導言甲</description></item>
<item><title>新的</title><link>https://www.twreporter.org/a/new</link>
<pubDate>Wed, 16 Dec 2026 16:00:00 GMT</pubDate><description>導言乙</description></item>
<item><title>別家</title><link>https://evil.example/a</link>
<pubDate>Wed, 16 Dec 2026 17:00:00 GMT</pubDate></item>
<item><title>假冒</title><link>javascript:alert(1)</link></item>
</channel></rss>"""


class Parse(unittest.TestCase):
    def test_keeps_own_links_newest_first(self):
        out = twreporter.parse(FEED)
        self.assertEqual([i["title"] for i in out], ["新的", "舊的"])

    def test_broken_xml_is_empty(self):
        self.assertEqual(twreporter.parse("<rss><channel>"), [])


class Page(unittest.TestCase):
    def test_lists_titles_and_links_not_the_lede(self):
        items = twreporter.parse(FEED)
        html = news_page.render({"news": {"available": False, "error": "x",
                                          "twreporter": {"available": True, "items": items}}})
        self.assertIn("https://www.twreporter.org/a/new", html)
        self.assertIn("經報導者授權使用", html)
        self.assertNotIn("導言乙", html)           # RSS 導言是報導者的字，不照登

    def test_says_so_when_the_feed_is_missing(self):
        html = news_page.render({"news": {"available": False, "error": "x",
                                          "twreporter": {"available": False, "error": "逾時"}}})
        self.assertIn("報導者的 RSS 這一輪沒有取得", html)
