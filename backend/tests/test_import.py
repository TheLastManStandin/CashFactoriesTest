from contextlib import closing

import httpx
import pytest
from app.config import Settings
from app.db import connect, migrate
from app.news.importer import parse
from app.news.refresh import refresh_one, seed


def rss(*links):
    items = "".join(
        f"<item><title><![CDATA[<b>Луна</b>]]></title><link>{url}</link><pubDate>вчера</pubDate></item>"
        for url in links
    )
    return f"<rss version='2.0'><channel>{items}</channel></rss>".encode()


def test_parse():
    records = parse(
        rss(
            "ftp://x.org/a",
            "/a",
            "https://x.org/a?id=7&amp;utm_medium=x#test",
            "https://x.org/a?id=7",
            "https://x.org/a?id=8",
        )
    )
    assert [r["canonical_url"] for r in records] == [
        "https://x.org/a?id=7",
        "https://x.org/a?id=8",
    ]
    assert records[0]["title"] == "Луна"
    assert records[0]["published_at"] is None and records[0]["description"] is None
    assert parse(rss()) == []
    for data in [
        b"",
        b"<rss><channel>",
        rss("relative"),
        rss("https://user@example.com/"),
    ]:
        with pytest.raises(ValueError):
            parse(data)


def test_recovery(tmp_path):
    settings = Settings(data=tmp_path)
    migrate(settings)
    with closing(connect(settings)) as db:
        seed(db)
        source = dict(db.execute("SELECT * FROM source LIMIT 1").fetchone())

        def download(url):
            return rss("https://example.org/a")

        refresh_one(settings, source, download)
        original = dict(
            db.execute("SELECT * FROM source WHERE id=?", (source["id"],)).fetchone()
        )
        assert original["last_success_at"]

        def timeout(url):
            raise httpx.ReadTimeout("timeout")

        refresh_one(settings, source, timeout)
        copy = db.execute("SELECT * FROM source WHERE id=?", (source["id"],)).fetchone()
        assert (
            copy["error_code"] == "timeout"
            and copy["last_success_at"] == original["last_success_at"]
        )
        assert db.execute("SELECT COUNT(*) FROM source_item").fetchone()[0] == 1
        refresh_one(settings, source, lambda _: rss())
        assert not db.execute("SELECT * FROM source_item").fetchall()
        assert not db.execute(
            "SELECT error_code FROM source WHERE id=?", (source["id"],)
        ).fetchone()[0]


def test_interrupted_snapshot(tmp_path):
    import sqlite3

    settings = Settings(data=tmp_path)
    migrate(settings)
    with closing(connect(settings)) as db:
        seed(db)
        source = dict(db.execute("SELECT * FROM source LIMIT 1").fetchone())
        refresh_one(settings, source, lambda _: rss("https://example.org/a"))
        db.execute("""CREATE TRIGGER reject_snapshot BEFORE INSERT ON source_item
            BEGIN SELECT RAISE(ABORT,'rollback'); END""")
        try:
            refresh_one(settings, source, lambda _: rss("https://example.org/b"))
        except sqlite3.IntegrityError:
            pass
    with closing(connect(settings)) as db:
        current = db.execute(
            "SELECT url FROM article a JOIN source_item s ON s.article_id=a.id"
        ).fetchall()
        assert [row[0] for row in current] == ["https://example.org/a"]


def test_failed_downloads(tmp_path):
    settings = Settings(data=tmp_path)
    migrate(settings)
    with closing(connect(settings)) as db:
        seed(db)
        source = dict(db.execute("SELECT * FROM source LIMIT 1").fetchone())

        def unavailable(url):
            httpx.Response(503, request=httpx.Request("GET", url)).raise_for_status()

        def disconnected(url):
            raise httpx.ReadError("offline")

        for download, expected in [
            (unavailable, "http"),
            (disconnected, "network"),
            (lambda _: b"<broken", "parse"),
        ]:
            refresh_one(settings, source, download)
            current = db.execute(
                "SELECT * FROM source WHERE id=?", (source["id"],)
            ).fetchone()
            assert (
                current["error_code"] == expected and current["last_success_at"] is None
            )
