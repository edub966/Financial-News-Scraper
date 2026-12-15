# Financial News Scraper & Data Pipeline

**Stack:** Python · feedparser · SQLite · collections

---

## What This Is

A lightweight financial news pipeline configured with nine RSS/Atom feeds across equities, crypto, commodities, forex, earnings, and SEC filings. It stores headlines, sources, URLs and timestamps in SQLite for downstream analysis and future ML work.

`scheduler.py` can run it on a loop to build up a dataset over time for future projects in sentiment analysis and anomaly detection. How much has actually been collected depends on how long it has run and which feeds respond; each scrape prints a per-source report.

---

## Why It Exists

Most ML trading models fail not because of bad algorithms — they fail because of bad or insufficient data. This pipeline was built to solve that problem from day one by collecting diverse, timestamped financial headlines at scale before any modeling begins.

The core idea: by the time sentiment analysis and anomaly detection projects start, there will already be a structured, timestamped history of headlines to work from. The stored records are **unlabeled**. Sentiment labels would have to come later, for example from manual annotation of a sample, an off-the-shelf model such as VADER or FinBERT (whose output is a model prediction, not ground truth), or market reactions aligned on `published_utc`.

---

## Features

- 9 configured RSS/Atom feeds across 6 financial categories (feeds can fail or change; see the per-source report)
- Deduplicates articles via a URL uniqueness constraint
- Skips entries without a title or link instead of storing empty rows
- Stores title, source, URL, the feed's raw publish time, a normalized UTC publish time, and the scrape timestamp
- Prints a per-source report each run: entries returned, saved, duplicates, skipped, timestamp coverage, and errors; one failing feed does not stop the others
- Runs on a configurable schedule (default: every 15 minutes)
- Analyzes collected data by source volume, recency, hourly velocity, and keyword frequency
- Keyword groups mapped to ML-relevant categories: macro, markets, earnings, filings, crypto, commodities, international, banks

---

## Data Sources

Configured in `scraper.py` (`FEEDS`). Configured does not mean working: run `python scraper.py` to see which feeds returned entries.

| Source name in `FEEDS` | Category |
|---|---|
| Yahoo Finance | General markets |
| WSJ Markets | US equities & trading |
| MarketWatch | Real-time market headlines |
| CoinDesk | Crypto |
| Investing Commodities/Futures | Oil, gold, futures |
| Investing Forex | Currency & international markets |
| Investing Earnings | Earnings reports & guidance |
| Investing SEC Filings | Filing news |
| SEC Current Filings | Official EDGAR filings (Atom) |

SEC asks automated clients to send a descriptive User-Agent with contact information. Set `FEED_USER_AGENT`, for example `export FEED_USER_AGENT="financial-news-scraper you@example.com"`, or the SEC feed may return HTTP 403.

---

## Project Structure

```
financial-news-scraper/
├── scraper.py        # Pulls and parses RSS feeds, calls database inserts
├── database.py       # SQLite schema definition and insert logic
├── scheduler.py      # Runs scraper on a timed loop
├── analyze.py        # Query and summarize collected data
├── tests/            # Offline parser, dedup and report tests
└── news.db           # SQLite database (auto-generated, not committed)
```

---

## Setup & Installation

**Prerequisites:** Python 3.8+

```bash
# Clone the repo
git clone https://github.com/edub966/Financial-News-Scraper.git
cd Financial-News-Scraper

# Create and activate virtual environment
python -m venv venv
venv\Scripts\activate        # Windows
source venv/bin/activate     # Mac/Linux

# Install dependencies
pip install feedparser
pip install pytest   # optional, for the tests
```

---

## Usage

**Initialize the database:**
```bash
python database.py
```

**Run a single scrape and print the per-source report:**
```bash
python scraper.py           # add --json for a machine-readable report
```

**Run the offline tests:**
```bash
python -m pytest
```

**Start the scheduler (runs every 15 minutes indefinitely):**
```bash
python scheduler.py
```
Stop with `Ctrl+C`.

**Analyze what's been collected:**
```bash
python analyze.py
```

---

## Database Schema

```sql
CREATE TABLE articles (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    title       TEXT NOT NULL,
    source      TEXT,
    published   TEXT,
    url         TEXT UNIQUE,
    scraped_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    published_utc TEXT    -- ISO-8601 UTC, NULL if the feed gave no parseable time
);
```

`init_db()` adds `published_utc` to databases created before it existed. `scraped_at` is SQLite's `CURRENT_TIMESTAMP`, which is UTC. `published` keeps the feed's original string; Atom feeds such as EDGAR supply `updated` instead of `published`, and that value is used.

`url` is unique — duplicate articles across feeds are silently dropped on insert. Both `published` (outlet timestamp) and `scraped_at` (pipeline timestamp) are stored because ML models that correlate news with price movements need to know when news actually hit the market, not just when it was collected.

---

## Sample Output

Illustrative output of `analyze.py`; the counts depend entirely on how long the collector has run and which feeds responded.

```
=== Articles by Source ===
Yahoo Finance: 210 articles
WSJ Markets: 45 articles
MarketWatch: 38 articles
CoinDesk: 25 articles
...

=== Recent Headlines ===
Yahoo Finance: Fed holds rates steady, signals two cuts in 2025
MarketWatch: Powell says labor market not a source of significant inflation pressure
WSJ Markets: Heard on the Street's Stock-Picking Series
...

=== Articles in Last Hour ===
34 articles in the last hour

=== Coverage by Topic ===
markets: 87 articles
macro: 64 articles
international: 41 articles
crypto: 28 articles
earnings: 22 articles
commodities: 19 articles
banks: 14 articles
filings: 8 articles
```

---

## Future Development

This pipeline is intentionally designed as infrastructure for future projects:

- **Sentiment Tracker:** Add a sentiment scorer (for example VADER or a HuggingFace model) as a separate step that writes predictions to a new column or table, and keep a manually labeled sample to measure it against.
- **Stock Anomaly Detection:** Use collected headlines as feature input alongside price data. Correlate keyword spikes in the `macro` and `markets` groups with price movement anomalies.
- **End-to-End ML Pipeline:** Wrap this scraper as the ingestion layer of a full training pipeline with MLflow experiment tracking.

The `published` timestamp stored per article is specifically preserved for this reason — it enables time-aligned correlation between news events and market data.

---

## Notes

- RSS feeds vary in update frequency. Yahoo Finance updates in near real-time. WSJ and MarketWatch rotate on a slower cycle. Investing.com feeds update roughly hourly.
- Some feeds append tracking parameters to URLs, which can cause near-duplicate articles to slip past the uniqueness constraint. Title-based deduplication is a planned improvement.
- SEC EDGAR feed returns Atom XML rather than standard RSS — `feedparser` handles both formats transparently.

---

## License

MIT
