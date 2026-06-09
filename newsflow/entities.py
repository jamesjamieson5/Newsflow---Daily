"""Entity resolution: map any alias (e.g. 'Phoenix Group Holdings PLC') to its
canonical name (e.g. 'Standard Life')."""
from __future__ import annotations

import re

from .config import Coverage, Entity


class EntityResolver:
    def __init__(self, coverage: Coverage) -> None:
        self.entities = coverage.entities
        # Longest aliases first so 'Phoenix Group Holdings' wins over 'Phoenix'.
        self._index: list[tuple[re.Pattern[str], str]] = []
        pairs: list[tuple[str, str]] = []
        for ent in self.entities:
            for alias in ent.aliases:
                pairs.append((alias, ent.name))
        for alias, canonical in sorted(pairs, key=lambda p: len(p[0]), reverse=True):
            pattern = re.compile(r"\b" + re.escape(alias) + r"\b", re.IGNORECASE)
            self._index.append((pattern, canonical))

    def match(self, text: str) -> str | None:
        """Return the canonical name of the first entity whose alias appears."""
        for pattern, canonical in self._index:
            if pattern.search(text):
                return canonical
        return None

    def by_name(self, canonical: str) -> Entity | None:
        return next((e for e in self.entities if e.name == canonical), None)
