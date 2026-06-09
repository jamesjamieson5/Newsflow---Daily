# Newsflow — Daily

A scoped, automated daily news-flow digest. It sweeps news for a fixed coverage
universe, keeps only material developments, dedupes against prior runs, writes a
dated Markdown digest, and emails it.

## How it works

```
Gate 0 (coverage.yaml)  →  sweep  →  London window  →  dedup (SQLite)
   →  materiality + summarise (Claude Opus 4.8)  →  render  →  email + dated file  →  persist state
```

- **Gate 0** — `config/coverage.yaml` defines the universe (your ~90 names),
  entity aliases, and rules. Everything is scoped to this file. The entity rule
  (e.g. *Phoenix Group Holdings PLC → Standard Life*) lives in each entity's
  `aliases`.
- **Sources** — per-name Google News RSS (the workhorse) plus the quality RSS
  feeds listed in `coverage.yaml`. Articles from generic feeds are attributed to
  an entity only if one of its aliases appears in the headline.
- **"FT preferred"** — when several outlets cover the same story, the link is
  chosen from `source_priority` (FT first). Summaries use only visible text
  (headlines + RSS standfirsts); the model never invents paywalled body detail.
- **Dedup** — SQLite (`state/newsflow.db`). A story is never reported twice.
  In CI the DB is committed back to the repo after each run (audit trail).
- **Summarise** — one structured-output call per entity to Claude Opus 4.8;
  returns only material items with what-happened / why-it-matters / best source.
- **Delivery** — Gmail SMTP (App Password) + a dated file in `digests/`.

## Run it

```bash
pip install -r requirements.txt
cp .env.example .env        # fill in keys, then: set -a; . ./.env; set +a

python -m newsflow.run --dry-run    # fetch + summarise, print only (no email/state)
python -m newsflow.run --no-email   # also write the dated file + persist state
python -m newsflow.run              # full run incl. email
```

## Schedule it (later)

`.github/workflows/daily.yml` runs it daily via GitHub Actions. Add these repo
**Secrets** (Settings → Secrets and variables → Actions): `ANTHROPIC_API_KEY`,
`GMAIL_USER`, `GMAIL_APP_PASSWORD`, `EMAIL_TO`. Use *Run workflow* on the Actions
tab to trigger on demand; the cron block turns on the daily 08:00 London send.

## Replace the placeholder universe

`config/coverage.yaml` ships with a 5-name sample so the pipeline runs
end-to-end. Replace `entities` with your real list (any format you have — it
gets normalised into this YAML).

## Known limitations (v1)

- Google News RSS links point at the Google News item, not always the publisher
  URL directly. Source name is shown alongside. Resolving to canonical
  publisher URLs is a future enhancement.
- FT/Reuters article bodies are paywalled; summaries are built from headlines +
  free standfirsts only.
- LSE RNS regulatory feeds (high-signal for UK names) are not yet wired in — a
  planned source addition.
