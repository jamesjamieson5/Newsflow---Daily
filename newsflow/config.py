"""Gate 0: load and validate the coverage universe."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml


@dataclass
class Entity:
    name: str
    aliases: list[str] = field(default_factory=list)
    queries: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        # The canonical name is always a searchable alias.
        if self.name not in self.aliases:
            self.aliases = [self.name, *self.aliases]
        if not self.queries:
            self.queries = [f'"{self.name}"']


@dataclass
class Feed:
    name: str
    url: str


@dataclass
class Settings:
    timezone: str = "Europe/London"
    cutoff_hour: int = 8
    window_hours: int = 24
    google_news_locale: dict[str, str] = field(
        default_factory=lambda: {"hl": "en-GB", "gl": "GB", "ceid": "GB:en"}
    )
    source_priority: list[str] = field(default_factory=list)


@dataclass
class Coverage:
    settings: Settings
    entities: list[Entity]
    feeds: list[Feed]


def load_coverage(path: str | Path) -> Coverage:
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if not raw or "entities" not in raw:
        raise ValueError(f"{path}: missing required 'entities' section")

    settings = Settings(**(raw.get("settings") or {}))
    entities = [Entity(**e) for e in raw["entities"]]
    if not entities:
        raise ValueError(f"{path}: coverage universe is empty")
    feeds = [Feed(**f) for f in (raw.get("feeds") or [])]
    return Coverage(settings=settings, entities=entities, feeds=feeds)
