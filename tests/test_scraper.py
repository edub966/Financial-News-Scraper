"""Offline tests for parsing, deduplication and per-source reporting."""

import sqlite3

import pytest

import database
import scraper

RSS = """<?xml version="1.0"?>
<rss version="2.0"><channel><title>t</title>
<item><title>Fed holds rates</title><link>https://example.com/a</link>
<pubDate>Mon, 15 Dec 2026 14:00:00 -0500</pubDate></item>
<item><title>Oil rises</title><link>https://example.com/b</link></item>
<item><title>No link here</title></item>
<item><link>https://example.com/no-title</link></item>
<item><title>Fed holds rates</title><link>https://example.com/a</link></item>
</channel></rss>"""

ATOM = """<?xml version="1.0"?>
<feed xmlns="http://www.w3.org/2005/Atom"><title>EDGAR</title>
<entry><title>8-K - Example Corp</title><link href="https://example.com/8k"/>
<updated>2026-12-15T10:30:00-05:00</updated></entry>
</feed>"""


@pytest.fixture
def db(tmp_path):
    path = str(tmp_path / "news.db")
    database.init_db(path)
    return path


def test_rss_report_counts_saved_duplicates_and_malformed(db):
    report = scraper.scrape_source("Test RSS", RSS, db_name=db)
    assert report == {"source": "Test RSS", "returned": 5, "saved": 2, "duplicates": 1,
                      "skipped_malformed": 2, "with_timestamp": 1, "error": None}
    rows = sqlite3.connect(db).execute(
        "SELECT title, url, published_utc FROM articles ORDER BY id").fetchall()
    assert rows == [("Fed holds rates", "https://example.com/a", "2026-12-15T19:00:00+00:00"),
                    ("Oil rises", "https://example.com/b", None)]


def test_atom_updated_is_used_as_publish_time(db):
    report = scraper.scrape_source("Atom", ATOM, db_name=db)
    assert report["saved"] == 1 and report["with_timestamp"] == 1
    published, utc = sqlite3.connect(db).execute(
        "SELECT published, published_utc FROM articles").fetchone()
    assert published == "2026-12-15T10:30:00-05:00"
    assert utc == "2026-12-15T15:30:00+00:00"


def test_second_run_only_counts_duplicates(db):
    scraper.scrape_source("Test RSS", RSS, db_name=db)
    again = scraper.scrape_source("Test RSS", RSS, db_name=db)
    assert again["saved"] == 0 and again["duplicates"] == 3


def test_one_failing_source_does_not_stop_others(db, monkeypatch):
    def boom(*args, **kwargs):
        raise RuntimeError("database locked")

    real = scraper.scrape_source
    monkeypatch.setattr(scraper, "scrape_source",
                        lambda source, url, **kw: boom() if source == "Bad" else real(source, url, **kw))
    reports = scraper.scrape_all({"Bad": RSS, "Good": RSS}, db_name=db, verbose=False)
    assert reports[0]["error"] == "RuntimeError: database locked"
    assert reports[1]["saved"] == 2
    assert "1 of 2 configured feeds" in scraper.format_report(reports)


def test_unparseable_source_is_reported(db):
    report = scraper.scrape_source("Broken", "this is not a feed <", db_name=db)
    assert report["returned"] == 0 and report["error"]


def test_init_db_adds_column_to_existing_database(tmp_path):
    path = str(tmp_path / "old.db")
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE articles (id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL,"
                 " source TEXT, published TEXT, url TEXT UNIQUE,"
                 " scraped_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)")
    conn.commit(); conn.close()
    database.init_db(path)
    cols = [r[1] for r in sqlite3.connect(path).execute("PRAGMA table_info(articles)")]
    assert "published_utc" in cols


def test_feed_count_matches_configuration():
    assert len(scraper.FEEDS) == 9
