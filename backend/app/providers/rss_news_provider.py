"""Curated multi-tier financial RSS/Atom news fetcher (stdlib XML parsing)."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import html
import re
import xml.etree.ElementTree as ET

import httpx

from app.models.news import RawNewsItem
from app.providers.base import NewsProvider


TAG_RE = re.compile(r"<[^>]+>")


def _strip_html(text: str) -> str:
    unescaped = html.unescape(text or "")
    cleaned = TAG_RE.sub(" ", unescaped)
    return re.sub(r"\s+", " ", cleaned).strip()


def _parse_pub_date(raw_date: str | None) -> str:
    if not raw_date:
        return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    text = raw_date.strip()
    try:
        dt = parsedate_to_datetime(text)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    except Exception:
        pass
    try:
        iso_text = text[:-1] + "+00:00" if text.endswith("Z") else text
        dt = datetime.fromisoformat(iso_text)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    except Exception:
        return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _local_name(tag: str) -> str:
    return tag.split("}", 1)[-1] if "}" in tag else tag


def parse_rss_or_atom(xml_text: str, source: str, tier: int, weight: float) -> list[RawNewsItem]:
    """Parse RSS 2.0 or Atom XML feed into RawNewsItem records."""
    root = ET.fromstring(xml_text.strip())
    items: list[RawNewsItem] = []

    # Collect <item> (RSS) or <entry> (Atom)
    candidates = [elem for elem in root.iter() if _local_name(elem.tag) in ("item", "entry")]
    for node in candidates:
        title = ""
        link = ""
        pub_date = None
        summary = ""

        for child in node:
            name = _local_name(child.tag)
            if name == "title" and child.text:
                title = _strip_html(child.text)
            elif name == "link":
                href = child.attrib.get("href")
                if href:
                    link = href.strip()
                elif child.text:
                    link = child.text.strip()
            elif name in ("pubDate", "published", "updated", "date") and child.text:
                pub_date = child.text.strip()
            elif name in ("description", "summary", "content") and child.text and not summary:
                summary = _strip_html(child.text)[:280]

        if not title or not link:
            continue

        items.append(
            RawNewsItem(
                title=title,
                url=link,
                source=source,
                tier=tier,
                weight=weight,
                published_at=_parse_pub_date(pub_date),
                summary=summary,
            )
        )
    return items


class RssNewsProvider(NewsProvider):
    """Fetches curated financial RSS/Atom feeds concurrently."""

    name = "rss_news"
    capabilities = {"news"}

    def __init__(self, feeds: list[dict], user_agent: str, timeout: float = 10.0) -> None:
        self.feeds = feeds
        self.user_agent = user_agent
        self.timeout = timeout

    async def _fetch_feed(self, client: httpx.AsyncClient, feed: dict) -> list[RawNewsItem]:
        resp = await client.get(
            feed["url"],
            headers={"User-Agent": self.user_agent, "Accept": "application/rss+xml, application/xml, text/xml, */*"},
        )
        resp.raise_for_status()
        return parse_rss_or_atom(
            resp.text,
            source=feed["name"],
            tier=int(feed["tier"]),
            weight=float(feed["weight"]),
        )

    async def get_raw_news(self) -> list[RawNewsItem]:
        async with httpx.AsyncClient(timeout=self.timeout, follow_redirects=True) as client:
            results = await asyncio.gather(
                *(self._fetch_feed(client, f) for f in self.feeds),
                return_exceptions=True,
            )

        all_items: list[RawNewsItem] = []
        success_count = 0
        for res in results:
            if isinstance(res, Exception):
                continue
            success_count += 1
            all_items.extend(res)

        if success_count == 0 or not all_items:
            raise RuntimeError("All configured RSS news feeds failed or returned empty")
        return all_items
