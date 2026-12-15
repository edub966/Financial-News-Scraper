import calendar
import json
import os
import sys
from datetime import datetime, timezone

import feedparser

import database

FEEDS = {
    "MarketWatch": "https://feeds.content.dowjones.io/public/rss/mw_realtimeheadlines",
    "Yahoo Finance": "https://finance.yahoo.com/news/rssindex",
    "WSJ Markets": "https://feeds.a.dj.com/rss/RSSMarketsMain.xml",
    "CoinDesk": "https://www.coindesk.com/arc/outboundfeeds/rss/?outputType=xml",
    "Investing Commodities/Futures": "https://www.investing.com/rss/news_11.rss",
    "Investing Forex": "https://www.investing.com/rss/news_1.rss",
    "Investing Earnings": "https://www.investing.com/rss/news_1062.rss",
    "Investing SEC Filings": "https://www.investing.com/rss/news_1064.rss",
    "SEC Current Filings": "https://www.sec.gov/cgi-bin/browse-edgar?action=getcurrent&owner=include&count=40&output=atom",
}

# SEC asks automated clients to identify themselves; set a real contact in
# FEED_USER_AGENT before running against sec.gov.
DEFAULT_USER_AGENT = "financial-news-scraper/1.0 (set FEED_USER_AGENT with contact info)"


def entry_timestamps(entry):
    """Return (raw published string, ISO-8601 UTC string or None).

    RSS items usually carry ``published``; Atom feeds such as SEC EDGAR carry
    ``updated`` instead.
    """
    raw = entry.get("published") or entry.get("updated") or ""
    parsed = entry.get("published_parsed") or entry.get("updated_parsed")
    iso = None
    if parsed:
        iso = datetime.fromtimestamp(calendar.timegm(parsed), tz=timezone.utc).isoformat()
    return raw, iso


def scrape_source(source, url, db_name=None, user_agent=DEFAULT_USER_AGENT):
    """Fetch one feed and store its entries. Returns a per-source report."""
    report = {"source": source, "returned": 0, "saved": 0, "duplicates": 0,
              "skipped_malformed": 0, "with_timestamp": 0, "error": None}
    try:
        feed = feedparser.parse(url, agent=user_agent)
    except Exception as exc:  # network stack errors that feedparser re-raises
        report["error"] = f"{type(exc).__name__}: {exc}"
        return report

    status = getattr(feed, "status", None)
    if status is not None and status >= 400:
        report["error"] = f"HTTP {status}"
    elif feed.get("bozo") and not feed.entries:
        report["error"] = f"parse/fetch error: {feed.get('bozo_exception')}"

    for entry in feed.entries:
        report["returned"] += 1
        title = (entry.get("title") or "").strip()
        link = (entry.get("link") or "").strip()
        if not title or not link:
            # Without a link every such entry would collide on url="" after
            # the first; without a title the row is useless for analysis.
            report["skipped_malformed"] += 1
            continue

        published, published_utc = entry_timestamps(entry)
        if published_utc:
            report["with_timestamp"] += 1
        if database.insert_article(title, source, published, link, published_utc,
                                   db_name=db_name):
            report["saved"] += 1
        else:
            report["duplicates"] += 1
    return report


def scrape_all(feeds=None, db_name=None, user_agent=None, verbose=True):
    """Scrape every configured feed and return one report per source.

    One failing source does not stop the rest.
    """
    user_agent = user_agent or os.environ.get("FEED_USER_AGENT", DEFAULT_USER_AGENT)
    reports = []
    for source, url in (feeds or FEEDS).items():
        if verbose:
            print(f"Scraping {source}...")
        try:
            report = scrape_source(source, url, db_name=db_name, user_agent=user_agent)
        except Exception as exc:  # e.g. database errors
            report = {"source": source, "returned": 0, "saved": 0, "duplicates": 0,
                      "skipped_malformed": 0, "with_timestamp": 0,
                      "error": f"{type(exc).__name__}: {exc}"}
        reports.append(report)
        if verbose and report["error"]:
            print(f"  failed: {report['error']}")
    if verbose:
        print(f"Done. Saved {sum(r['saved'] for r in reports)} articles.")
    return reports


def scrape_feeds(**kwargs):
    """Scrape every feed and return the number of new articles saved."""
    return sum(r["saved"] for r in scrape_all(**kwargs))


def format_report(reports):
    lines = ["| Source | Returned | Saved | Duplicates | Skipped | With timestamp | Error |",
             "|---|---:|---:|---:|---:|---:|---|"]
    for r in reports:
        lines.append(f"| {r['source']} | {r['returned']} | {r['saved']} | {r['duplicates']} | "
                     f"{r['skipped_malformed']} | {r['with_timestamp']} | {r['error'] or ''} |")
    working = sum(1 for r in reports if not r["error"] and r["returned"])
    lines.append("")
    lines.append(f"{working} of {len(reports)} configured feeds returned entries without error.")
    return "\n".join(lines)


if __name__ == "__main__":
    database.init_db()
    reports = scrape_all()
    print()
    print(format_report(reports))
    if "--json" in sys.argv:
        print(json.dumps({"run_at_utc": datetime.now(timezone.utc).isoformat(),
                          "sources": reports}, indent=2))
