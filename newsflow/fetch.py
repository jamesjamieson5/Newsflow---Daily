"""Sweep all sources, attribute to entities, filter to the time window."""
from __future__ import annotations

from .config import Coverage
from .cutoff import window
from .entities import EntityResolver
from .sources import Article, fetch_google_news, fetch_rss


def sweep(coverage: Coverage, resolver: EntityResolver, ref=None) -> list[Article]:
    start, end = window(coverage.settings, ref)
    articles: list[Article] = []

    # 1. Per-entity Google News queries (already attributed).
    for ent in coverage.entities:
        for query in ent.queries:
            articles.extend(
                fetch_google_news(query, ent.name, coverage.settings.google_news_locale)
            )

    # 2. Generic high-quality feeds — attribute by alias match in the headline.
    for feed in coverage.feeds:
        for art in fetch_rss(feed.name, feed.url):
            canonical = resolver.match(art.title)
            if canonical:
                art.entity = canonical
                articles.append(art)

    # 3. Keep only in-window, attributed, with a URL.
    kept: list[Article] = []
    for art in articles:
        if not art.entity or not art.url:
            continue
        if art.published is None:
            continue  # can't place it in the window — drop rather than guess
        if start <= art.published <= end:
            kept.append(art)
    return kept
