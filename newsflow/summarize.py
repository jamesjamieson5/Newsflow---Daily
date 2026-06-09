"""Materiality gate + summarisation via Claude (Opus 4.8).

One structured-output call per entity that has candidate articles. The model
decides what's material, dedupes, prefers FT for the source link, and writes
the what-happened / why-it-matters lines. Honest about the paywall: it only
summarises text it can see (headlines + RSS standfirsts), never invents body
detail.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass

import anthropic

from .cutoff import london_label
from .sources import Article

MODEL = "claude-opus-4-8"

SYSTEM = """You are a sell-side-grade news analyst producing a scoped daily \
flow digest. You are given ONE company and a numbered list of candidate news \
items (headline, outlet, time, and an RSS snippet). Your job:

- Select ONLY material items: real, market-moving developments (results, \
guidance, M&A, regulatory/legal, management change, major contracts, rating \
actions, significant share moves with a cause). Skip reposts, round-ups, \
opinion, and filler.
- Deduplicate: if several items cover the same development, emit ONE entry and \
point best_source_index at the single best source for it. Prefer the Financial \
Times when present, then other wires/quality outlets.
- For each material item write:
    what_happened : one factual sentence, no hype.
    why_it_matters: one sentence on the read-through for the company.
- For SCHEDULED financial results / trading updates / earnings, keep \
what_happened to just the company and the reporting event and period \
(e.g. "FY2025 results", "Q3 trading update", "H1 results") with no \
embellishment, and keep why_it_matters to a single short clause.
- Use ONLY information visible in the supplied headlines and snippets. Do NOT \
fabricate figures or detail you cannot see (sources may be paywalled). If only \
a headline is visible, keep the entry to what the headline states.
- If nothing is material, return an empty items list.

Return strictly the requested JSON schema."""

SCHEMA = {
    "type": "object",
    "properties": {
        "items": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "what_happened": {"type": "string"},
                    "why_it_matters": {"type": "string"},
                    "best_source_index": {"type": "integer"},
                },
                "required": ["what_happened", "why_it_matters", "best_source_index"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["items"],
    "additionalProperties": False,
}


@dataclass
class DigestItem:
    entity: str
    what_happened: str
    why_it_matters: str
    source_name: str
    source_url: str
    timestamp_london: str


def _render_candidates(articles: list[Article], tz: str) -> str:
    lines = []
    for i, a in enumerate(articles):
        ts = london_label(a.published, tz) if a.published else "time unknown"
        lines.append(
            f"[{i}] ({a.source}, {ts}) {a.title}\n    snippet: {a.summary or '—'}"
        )
    return "\n".join(lines)


def summarize_entity(
    client: anthropic.Anthropic,
    entity: str,
    articles: list[Article],
    tz: str,
) -> list[DigestItem]:
    """articles: one representative Article per in-run cluster, best source first."""
    if not articles:
        return []

    prompt = (
        f"Company: {entity}\n\nCandidate items:\n{_render_candidates(articles, tz)}"
    )
    resp = client.messages.create(
        model=MODEL,
        max_tokens=4000,
        thinking={"type": "adaptive"},
        output_config={"effort": "high", "format": {"type": "json_schema", "schema": SCHEMA}},
        system=SYSTEM,
        messages=[{"role": "user", "content": prompt}],
    )
    text = next((b.text for b in resp.content if b.type == "text"), "")
    data = json.loads(text)

    items: list[DigestItem] = []
    for raw in data.get("items", []):
        idx = raw.get("best_source_index", 0)
        src = articles[idx] if 0 <= idx < len(articles) else articles[0]
        items.append(
            DigestItem(
                entity=entity,
                what_happened=raw["what_happened"].strip(),
                why_it_matters=raw["why_it_matters"].strip(),
                source_name=src.source,
                source_url=src.url,
                timestamp_london=london_label(src.published, tz) if src.published else "—",
            )
        )
    return items


def make_client() -> anthropic.Anthropic:
    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise RuntimeError("ANTHROPIC_API_KEY is not set")
    return anthropic.Anthropic()
