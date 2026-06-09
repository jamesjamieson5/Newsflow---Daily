"""Persistent dedup (SQLite) + in-run clustering.

State persists between runs so a story is never reported twice. In CI the DB
file is committed back to the repo after each run, giving an audit trail.
"""
from __future__ import annotations

import hashlib
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from .sources import Article

_WORD = re.compile(r"[^a-z0-9 ]+")
_SPACE = re.compile(r"\s+")


def normalize_title(title: str) -> str:
    t = _WORD.sub(" ", title.lower())
    return _SPACE.sub(" ", t).strip()


def fingerprint(art: Article) -> str:
    key = f"{art.entity}|{normalize_title(art.title)}"
    return hashlib.sha1(key.encode("utf-8")).hexdigest()


class StateStore:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.path)
        self.conn.execute(
            """CREATE TABLE IF NOT EXISTS seen (
                   fingerprint TEXT PRIMARY KEY,
                   entity TEXT,
                   title TEXT,
                   url TEXT,
                   reported INTEGER DEFAULT 0,
                   first_seen TEXT
               )"""
        )
        self.conn.commit()

    def is_seen(self, fp: str) -> bool:
        cur = self.conn.execute("SELECT 1 FROM seen WHERE fingerprint = ?", (fp,))
        return cur.fetchone() is not None

    def record(self, art: Article, fp: str, reported: bool) -> None:
        self.conn.execute(
            """INSERT OR IGNORE INTO seen
                   (fingerprint, entity, title, url, reported, first_seen)
                   VALUES (?, ?, ?, ?, ?, ?)""",
            (fp, art.entity, art.title, art.url, int(reported),
             datetime.now(timezone.utc).isoformat()),
        )
        self.conn.commit()

    def close(self) -> None:
        self.conn.close()


def cluster_within_run(articles: list[Article], source_priority: list[str]) -> list[list[Article]]:
    """Group near-duplicate articles (same entity + normalised title), best
    source first within each cluster so the 'best source link' is index 0."""
    clusters: dict[str, list[Article]] = {}
    for art in articles:
        clusters.setdefault(fingerprint(art), []).append(art)

    def rank(art: Article) -> int:
        for i, name in enumerate(source_priority):
            if name.lower() in (art.source or "").lower():
                return i
        return len(source_priority)

    return [sorted(group, key=rank) for group in clusters.values()]
