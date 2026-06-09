"""Orchestrator: Gate 0 -> sweep -> window -> dedup -> materiality+summarise
-> render -> email -> persist state.

Usage:
    python -m newsflow.run                 # full run (fetch, summarise, email, persist)
    python -m newsflow.run --dry-run       # no email, no state writes; prints digest
    python -m newsflow.run --no-email      # write file + persist, but don't email
"""
from __future__ import annotations

import argparse
from pathlib import Path

from . import email_out, render
from .config import load_coverage
from .cutoff import london_label, now_utc, to_london
from .dedup import StateStore, cluster_within_run, fingerprint
from .entities import EntityResolver
from .fetch import sweep
from .summarize import make_client, summarize_entity

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG = ROOT / "config" / "coverage.yaml"
DEFAULT_STATE = ROOT / "state" / "newsflow.db"
DIGEST_DIR = ROOT / "digests"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Newsflow daily digest")
    parser.add_argument("--config", default=str(DEFAULT_CONFIG))
    parser.add_argument("--state", default=str(DEFAULT_STATE))
    parser.add_argument("--dry-run", action="store_true", help="no email, no state writes")
    parser.add_argument("--no-email", action="store_true", help="persist + write file, skip email")
    args = parser.parse_args(argv)

    coverage = load_coverage(args.config)
    resolver = EntityResolver(coverage)
    tz = coverage.settings.timezone

    ref = now_utc()
    date_label = to_london(ref, tz).strftime("%A %d %B %Y")
    cutoff_label = london_label(ref, tz)

    print(f"[newsflow] {len(coverage.entities)} names in universe; sweeping...")
    articles = sweep(coverage, resolver, ref)
    print(f"[newsflow] {len(articles)} in-window attributed articles")

    store = StateStore(args.state)

    # Drop anything already seen in a prior run, then cluster within this run.
    fresh = [a for a in articles if not store.is_seen(fingerprint(a))]
    clusters = cluster_within_run(fresh, coverage.settings.source_priority)

    # One representative (best source first) per cluster, grouped by entity.
    by_entity: dict[str, list] = {}
    for group in clusters:
        rep = group[0]
        by_entity.setdefault(rep.entity, []).append(rep)

    items = []
    if by_entity:
        client = make_client()
        for entity, reps in by_entity.items():
            print(f"[newsflow] summarising {entity} ({len(reps)} candidates)...")
            items.extend(summarize_entity(client, entity, reps, tz))

    md = render.render_markdown(items, date_label, cutoff_label)
    html = render.render_html(items, date_label, cutoff_label)
    subject = f"Daily News Flow — {date_label}"

    print("\n" + md)

    if args.dry_run:
        print("[newsflow] dry-run: no file, no email, no state writes")
        store.close()
        return 0

    # Persist the dated digest.
    DIGEST_DIR.mkdir(parents=True, exist_ok=True)
    out_path = DIGEST_DIR / f"{to_london(ref, tz).strftime('%Y-%m-%d')}.md"
    out_path.write_text(md, encoding="utf-8")
    print(f"[newsflow] wrote {out_path}")

    if not args.no_email:
        email_out.send(subject, md, html)
        print("[newsflow] emailed digest")

    # Record every fresh article as seen so it's never reconsidered; flag the
    # ones we actually reported.
    reported_urls = {it.source_url for it in items}
    for a in fresh:
        store.record(a, fingerprint(a), reported=a.url in reported_urls)
    store.close()
    print("[newsflow] state updated")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
