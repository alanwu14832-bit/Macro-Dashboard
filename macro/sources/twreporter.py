"""報導者（The Reporter）的最新報導，取自它公開的 RSS。

授權（2026-12-17）：報導者口頭授權使用者在學術研究用途下使用其內容——可以放上
公開網站、可以讓語言模型讀全文寫摘要。報導者的 robots.txt 預設禁止任何自動抓取，
這個來源完全靠那次授權，不是因為技術上抓得到。所以：

  只讀 RSS        public.twreporter.org 的那一份，十則、建置時讀一次；不走它的 API
                  批次撈歷史文章
  只放標題與連結  網站上列標題、日期、原文連結；RSS 裡的導言是報導者寫的字，
                  不照登。要聞裡的摘要由排程用自己的話寫
  連結只認自家    不是 twreporter.org 網域的連結一律丟掉

授權範圍有變（例如報導者要求撤下），刪掉這個模組與新聞頁那一段就好，其餘不受影響。
"""
from __future__ import annotations

import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import urlparse

from .. import http

FEED = "https://public.twreporter.org/rss/twreporter-rss.xml"
TTL = 3 * 3600
LIMIT = 10


def _own(link: str) -> bool:
    host = urlparse(link).hostname or ""
    return urlparse(link).scheme == "https" and (host == "twreporter.org"
                                                  or host.endswith(".twreporter.org"))


def parse(body: str) -> list[dict]:
    """RSS → [{title, link, published}]。壞掉的 XML 回空陣列。"""
    try:
        root = ET.fromstring(body.strip())
    except ET.ParseError:
        return []
    out = []
    for item in root.iter("item"):
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        if not title or not _own(link):
            continue
        try:
            published = parsedate_to_datetime(item.findtext("pubDate") or "")
        except (TypeError, ValueError):
            published = None
        out.append({"title": title, "link": link, "published": published})
    out.sort(key=lambda i: i["published"] or datetime.min.replace(tzinfo=timezone.utc),
             reverse=True)
    return out[:LIMIT]


def latest(*, ttl: float = TTL) -> dict:
    """{available, items, error}。抓不到就明講，不拿空清單假裝今天沒有報導。"""
    try:
        body = http.get(FEED, ttl=ttl, namespace="twreporter", retries=2, timeout=20)
    except Exception as exc:
        return {"available": False, "items": [], "error": str(exc)[:200]}
    items = parse(body)
    if not items:
        return {"available": False, "items": [], "error": "RSS 解析不出任何報導"}
    return {"available": True, "items": items, "error": ""}
