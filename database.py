import sqlite3

DB_NAME = "news.db"


def init_db(db_name=None):
    conn = sqlite3.connect(db_name or DB_NAME)
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS articles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            source TEXT,
            published TEXT,
            url TEXT UNIQUE,
            scraped_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            published_utc TEXT
        )
    """)

    # Databases created before published_utc existed get the column added.
    columns = {row[1] for row in cursor.execute("PRAGMA table_info(articles)")}
    if "published_utc" not in columns:
        cursor.execute("ALTER TABLE articles ADD COLUMN published_utc TEXT")

    conn.commit()
    conn.close()


def insert_article(title, source, published, url, published_utc=None, db_name=None):
    """Insert one article. Returns False if the URL is already stored."""
    conn = sqlite3.connect(db_name or DB_NAME)
    cursor = conn.cursor()

    try:
        cursor.execute("""
            INSERT INTO articles (title, source, published, url, published_utc)
            VALUES (?, ?, ?, ?, ?)
        """, (title, source, published, url, published_utc))
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()


if __name__ == "__main__":
    init_db()
    print("Database initialized.")
