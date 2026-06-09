"""Source adapters. Each returns a list of Article objects.

The pipeline runs outside Claude (in CI / on demand), so it needs its own data
feeds. Google News RSS per-entity is the workhorse; generic RSS covers the
high-quality feeds in coverage.yaml.

RSS/Atom parsing uses only the standard library (xml.etree) + dateutil — no
feedparser, so there's nothing to compile and it deploys cleanly anywhere.
"""
from __future__ import annotations

import re
import urllib.parse
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime, timezone

import requests
from dateutil import parser as dateparser

USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124 Safari/537.36"
)
ATOM = "{http://www.w3.org/2005/Atom}"
DC = "{http://purl.org/dc/elements/1.1/}"
_TAGS = re.compile(r"<[^>]+>")


@dataclass
class Article:
    entity: str | None          # canonical entity name, or None until attributed
    title: str
    url: str
    source: str
    published: datetime | None  # aware UTC
    summary: str = ""


def _text(el) -> str:
    return (el.text or "").strip() if el is not None else ""


def _strip_html(s: str) -> str:
    return _TAGS.sub("", s).strip()


def _parse_date(s: str) -> datetime | None:
    if not s:
        return None
    try:
        dt = dateparser.parse(s)
    except (ValueError, OverflowError, TypeError):
        return None
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _http_get(url: str) -> bytes | None:
    try:
        resp = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=20)
        resp.raise_for_status()
        return resp.content
    except requests.RequestException:
        return None


def _parse_items(content: bytes) -> list[dict]:
    """Return raw item dicts from an RSS 2.0 or Atom feed."""
    try:
        root = ET.fromstring(content)
    except ET.ParseError:
        return []

    items: list[dict] = []
    channel = root.find("channel")
    if channel is not None:  # RSS 2.0
        for it in channel.findall("item"):
            src_el = it.find("source")
            items.append(
                {
                    "title": _text(it.find("title")),
                    "link": _text(it.find("link")),
                    "source": _text(src_el),
                    "published": _parse_date(_text(it.find("pubDate")) or _text(it.find(f"{DC}date"))),
                    "summary": _strip_html(_text(it.find("description")))[:500],
                }
            )
        return items

    if root.tag.endswith("feed"):  # Atom
        for e in root.findall(f"{ATOM}entry"):
            link_el = e.find(f"{ATOM}link")
            items.append(
                {
                    "title": _text(e.find(f"{ATOM}title")),
                    "link": link_el.get("href", "") if link_el is not None else "",
                    "source": "",
                    "published": _parse_date(
                        _text(e.find(f"{ATOM}published")) or _text(e.find(f"{ATOM}updated"))
                    ),
                    "summary": _strip_html(_text(e.find(f"{ATOM}summary")) or _text(e.find(f"{ATOM}content")))[:500],
                }
            )
    return items


def google_news_url(query: str, locale: dict[str, str], days: int = 1) -> str:
    params = {"q": f"{query} when:{days}d", **locale}
    return "https://news.google.com/rss/search?" + urllib.parse.urlencode(params)


def fetch_google_news(query: str, entity: str, locale: dict[str, str]) -> list[Article]:
    content = _http_get(google_news_url(query, locale))
    if not content:
        return []
    out: list[Article] = []
    for it in _parse_items(content):
        # Google News puts the outlet in <source> and a " - Outlet" title suffix.
        source = it["source"]
        title = it["title"]
        if source and title.endswith(f" - {source}"):
            title = title[: -(len(source) + 3)]
        out.append(
            Article(
                entity=entity,
                title=title.strip(),
                url=it["link"],
                source=source or "Google News",
                published=it["published"],
                summary=it["summary"],
            )
        )
    return out


def fetch_rss(name: str, url: str) -> list[Article]:
    """Generic RSS/Atom feed; entity attribution happens downstream by alias match."""
    content = _http_get(url)
    if not content:
        return []
    return [
        Article(
            entity=None,
            title=it["title"],
            url=it["link"],
            source=name,
            published=it["published"],
            summary=it["summary"],
        )
        for it in _parse_items(content)
    ]
