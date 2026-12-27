import json
import os
import re
from datetime import UTC, datetime
from html import unescape
from pathlib import Path

import feedparser
import httpx
import pytest


@pytest.mark.skipif(
    os.getenv("CHECK_LIVE") != "1", reason="Требуется доступ к реальным RSS"
)
def test_sources():
    sources = json.loads(Path("app/content/sources.json").read_text())
    assert len(sources) >= 2
    for source in sources:
        response = httpx.get(source["feed_url"], timeout=5, follow_redirects=True)
        response.raise_for_status()
        feed = feedparser.parse(response.content)
        assert feed.entries
        item = next(
            row
            for row in feed.entries
            if row.get("title") and row.get("link", "").startswith("https://")
        )
        original = httpx.get(item.link, timeout=5, follow_redirects=True)
        original.raise_for_status()
        assert "text/html" in original.headers["content-type"]
        title = re.search(r"<h1[^>]*>(.*?)</h1>", original.text, re.I | re.S)

        def tokens(value):
            return set(
                re.findall(
                    r"[а-яёa-z0-9]+", unescape(re.sub("<[^>]+>", " ", value)).lower()
                )
            )

        assert (
            title
            and len(tokens(title[1]) & tokens(item.title))
            >= len(tokens(item.title)) * 0.7
        )
        print(datetime.now(UTC).isoformat(), source["name"], item.link)
