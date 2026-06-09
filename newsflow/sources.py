"""Source adapters. Each returns a list of Article objects.

The pipeline runs outside Claude (in CI / on demand), so it needs its own data
feeds. Google News RSS per-entity is the workhorse; generic RSS covers the
high-quality feeds in coverage.yaml.
"""
from __future__ import annotations

import time
import urllib.parse
from dataclasses import dataclass
from datetime import datetime, timezone

import feedparser
import requests

USER_AGENT = "newsflow-daily/1.0 (+https://github.com/jamesjamieson5/newsflow---daily)"


@dataclass
class Article:
    entity: str | None          # canonical entity name, or None until attributed
    title: str
    url: str
    source: str
    published: datetime | None  # aware UTC
    summary: str = ""


def _parsed_to_utc(entry) -> datetime | None:
    st = getattr(entry, "published_parsed", None) or getattr(entry, "updated_parsed", None)
    if not st:
        return None
    return datetime.fromtimestamp(time.mktime(st), tz=timezone.utc)


def _fetch(url: str) -> feedparser.FeedParserDict:
    # Fetch with a real UA (feedparser's default can get 403'd), then parse bytes.
    try:
        resp = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=20)
        resp.raise_for_status()
        return feedparser.parse(resp.content)
    except requests.RequestException:
        return feedparser.parse(url)  # fall back to feedparser's own fetch


def google_news_url(query: str, locale: dict[str, str], days: int = 1) -> str:
    q = f"{query} when:{days}d"
    params = {"q": q, **locale}
    return "https://news.google.com/rss/search?" + urllib.parse.urlencode(params)


def fetch_google_news(query: str, entity: str, locale: dict[str, str]) -> list[Article]:
    feed = _fetch(google_news_url(query, locale))
    out: list[Article] = []
    for e in feed.entries:
        # Google News puts the outlet in entry.source.title and "... - Outlet" suffix.
        source = ""
        if getattr(e, "source", None) and getattr(e.source, "title", None):
            source = e.source.title
        title = getattr(e, "title", "").rsplit(" - ", 1)[0] if source else getattr(e, "title", "")
        out.append(
            Article(
                entity=entity,
                title=title.strip(),
                url=getattr(e, "link", ""),
                source=source or "Google News",
                published=_parsed_to_utc(e),
                summary=getattr(e, "summary", "")[:500],
            )
        )
    return out


def fetch_rss(name: str, url: str) -> list[Article]:
    """Generic RSS feed; entity attribution happens downstream by alias match."""
    feed = _fetch(url)
    out: list[Article] = []
    for e in feed.entries:
        out.append(
            Article(
                entity=None,
                title=getattr(e, "title", "").strip(),
                url=getattr(e, "link", ""),
                source=name,
                published=_parsed_to_utc(e),
                summary=getattr(e, "summary", "")[:500],
            )
        )
    return out
