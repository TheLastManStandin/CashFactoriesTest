import xml.etree.ElementTree as ET
from datetime import UTC, datetime
from html.parser import HTMLParser
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import feedparser


class Text(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)


def clean(value):
    parser = Text()
    parser.feed(value or "")
    parser.close()
    return " ".join(" ".join(parser.parts).split())


def canonical(url):
    if any(c.isspace() or ord(c) < 32 or c == "\\" for c in url):
        return None
    try:
        parts = urlsplit(url)
        if (
            parts.scheme not in ("http", "https")
            or not parts.hostname
            or parts.username is not None
        ):
            return None
        port = parts.port
    except ValueError:
        return None
    host = parts.hostname.lower()
    if ":" in host:
        host = f"[{host}]"
    if port and (parts.scheme, port) not in (("https", 443), ("http", 80)):
        host += f":{port}"
    query = [
        (k, v)
        for k, v in parse_qsl(parts.query, keep_blank_values=True)
        if not k.lower().startswith("utm_")
    ]
    return urlunsplit((parts.scheme, host, parts.path or "/", urlencode(query), ""))


def parse(content):
    if len(content) > 5_000_000 or b"<!DOCTYPE" in content.upper():
        raise ValueError("Недопустимый документ")
    try:
        root = ET.fromstring(content)
    except ET.ParseError:
        raise ValueError("Некорректный XML")
    channel = root.find("channel")
    if root.tag != "rss" or channel is None:
        raise ValueError("Нет канала")
    articles = {}
    for entry in feedparser.parse(content).entries:
        title = clean(entry.get("title"))
        url = entry.get("link", "").strip()
        key = canonical(url)
        if not title or not key or key in articles:
            continue
        parsed = entry.get("published_parsed")
        published = datetime(*parsed[:6], tzinfo=UTC).isoformat() if parsed else None
        articles[key] = dict(
            canonical_url=key,
            url=url,
            title=title,
            description=clean(entry.get("summary")) or None,
            published_at=published,
        )
    if channel.findall("item") and not articles:
        raise ValueError("Нет допустимых записей")
    return list(articles.values())


def replace(db, source_id, articles, stamp):
    with db:
        db.execute("DELETE FROM source_item WHERE source_id=?", (source_id,))
        for article in articles:
            item = db.execute(
                """INSERT INTO article(canonical_url,url,title,description,published_at,source_id)
                VALUES(:canonical_url,:url,:title,:description,:published_at,:source_id)
                ON CONFLICT(canonical_url) DO UPDATE SET
                title=excluded.title,description=excluded.description,published_at=excluded.published_at,
                url=excluded.url WHERE article.source_id=excluded.source_id
                RETURNING id""",
                {**article, "source_id": source_id},
            ).fetchone()
            if item is None:
                item = db.execute(
                    "SELECT id FROM article WHERE canonical_url=?",
                    (article["canonical_url"],),
                ).fetchone()
            db.execute("INSERT INTO source_item VALUES(?,?)", (source_id, item[0]))
        db.execute(
            """UPDATE source SET last_attempt_at=?,last_success_at=?,error_code=NULL
            WHERE id=?""",
            (stamp, stamp, source_id),
        )


def failure(db, source_id, code, stamp):
    with db:
        db.execute(
            "UPDATE source SET error_code=?,last_attempt_at=? WHERE id=?",
            (code, stamp, source_id),
        )
