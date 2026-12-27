from contextlib import closing

import pytest
from app.config import Settings
from app.db import connect
from app.main import create_app
from app.news.importer import parse, replace
from fastapi.testclient import TestClient

API = "/api/v1"
STAMP = "2026-04-30T12:00:00+00:00"


@pytest.fixture
def settings(tmp_path):
    return Settings(data=tmp_path, now=STAMP, recommender="lexical")


def snapshot(settings, titles, suffix=""):
    with closing(connect(settings)) as db:
        source = db.execute("SELECT id FROM source ORDER BY id").fetchone()[0]
        body = "".join(
            f"<item><title>{title}</title><link>https://news.example/{index}{suffix}</link></item>"
            for index, title in titles
        )
        replace(
            db,
            source,
            parse(f'<rss version="2.0"><channel>{body}</channel></rss>'.encode()),
            STAMP,
        )


def feed(client):
    response = client.get(API + "/feed")
    response.raise_for_status()
    return response.json()


def test_archived_signal_and_stable_corpus(settings):
    with TestClient(create_app(settings), headers={"X-Timezone": "UTC"}) as client:
        interest = next(
            t for t in client.get(API + "/interests").json() if t["label"] == "Космос"
        )
        client.put(
            API + "/profile",
            json={"birth_date": "2000-06-15", "interest_ids": [interest["id"]]},
        ).raise_for_status()
        titles = [(1, "Космос"), (2, "Космос и орбита"), (3, "Хоккей")]
        snapshot(settings, titles)
        snapshot(settings, titles[1:])

        def explanation():
            return next(
                i["explanation"]
                for i in feed(client)["items"]
                if i["article"]["id"] == 2
            )

        original = explanation()
        client.patch(
            API + "/articles/1/state", json={"favorite": True}
        ).raise_for_status()
        liked = explanation()
        assert liked["positive"]["article_id"] == 1
        assert liked["interest_points"] == original["interest_points"]
        client.patch(
            API + "/articles/1/state", json={"hidden": True}
        ).raise_for_status()
        assert explanation()["negative"]["article_id"] == 1

    with TestClient(create_app(settings)) as client:
        for group in ("favorites", "hidden"):
            assert [
                r["id"] for r in client.get(API + "/articles?list=" + group).json()
            ] == [1]
        for _ in range(2):
            assert not client.post(API + "/adaptation/reset").json()["active"]
        assert explanation() == original
        assert len(feed(client)["items"]) == 2
        snapshot(settings, titles, "?utm_source=new")
        result = feed(client)["items"]
        assert sorted(i["article"]["id"] for i in result) == [1, 2, 3]
        state = next(i["article"]["state"] for i in result if i["article"]["id"] == 1)
        assert (
            state["favorite"] and not state["favorite_active"] and not state["hidden"]
        )


def test_window_before_hiding(settings):
    with TestClient(create_app(settings)) as client:
        snapshot(settings, [(i, f"Статья {i}") for i in range(1, 502)])
        with closing(connect(settings)) as db, db:
            db.execute("UPDATE article SET published_at=? WHERE id<=500", (STAMP,))
            db.execute("INSERT INTO article_state(article_id,hidden) VALUES(1,1)")
        assert sorted(i["article"]["id"] for i in feed(client)["items"]) == list(
            range(2, 501)
        )
        with closing(connect(settings)) as db, db:
            db.execute(
                "INSERT INTO article_state(article_id,hidden) SELECT id,1 FROM article WHERE id BETWEEN 2 AND 500"
            )
        result = feed(client)
        assert result["empty_reason"] == "all_hidden" and result["items"] == []
        client.patch(
            API + "/articles/2/state", json={"hidden": False}
        ).raise_for_status()
        assert [i["article"]["id"] for i in feed(client)["items"]] == [2]


def test_archived_and_topic_vectors_fall_back_together(settings):
    import numpy as np
    from app.recommendations.vectors import DIM, digest

    settings.recommender = "auto"
    app = create_app(settings)
    with TestClient(app) as client:
        vectors = app.state.vectors
        queued = []

        def encode(texts):
            queued.extend(texts)
            matrix = np.zeros((len(texts), DIM), dtype=np.float32)
            for i, text in enumerate(texts):
                matrix[i, 0 if text.startswith("Космос") else 1] = 1
            return matrix

        vectors.encode = encode
        snapshot(settings, [(1, "Космос"), (2, "Космос и орбита"), (3, "Хоккей")])
        client.patch(API + "/articles/1/state", json={"rating": 1}).raise_for_status()
        snapshot(settings, [(2, "Космос и орбита"), (3, "Хоккей")])
        assert feed(client)["mode"] == "lexical"
        with vectors.lock:
            assert feed(client)["mode"] == "semantic"
        assert "Космос " in queued
        topic = next(
            text for text in queued if text.startswith("Космос ") and text != "Космос "
        )
        for text in ("Космос и орбита ", topic, "Космос "):
            with closing(connect(settings)) as db, db:
                assert (
                    db.execute(
                        "DELETE FROM embedding WHERE text_hash=?", (digest(text),)
                    ).rowcount
                    == 1
                )
            queued.clear()
            assert feed(client)["mode"] == "lexical"
            with vectors.lock:
                assert feed(client)["mode"] == "semantic"
            assert queued == [text]
        # При исключении загрузчик должен вернуть всю выдачу в лексический
        # режим, а после восстановления вернуть вклад архивного действия.
        before = feed(client)
        with closing(connect(settings)) as db, db:
            db.execute("DELETE FROM embedding WHERE text_hash=?", (digest("Космос "),))

        def offline(_):
            raise OSError("offline")

        vectors.encode = offline
        assert feed(client)["mode"] == "lexical"
        with vectors.lock:
            assert vectors.retry
        assert feed(client)["mode"] == "lexical"
        vectors.encode = encode
        vectors.retry = 0
        assert feed(client)["mode"] == "lexical"
        with vectors.lock:
            restored = feed(client)
        assert restored["mode"] == "semantic"
        assert restored["as_of"] == before["as_of"]
        assert restored["items"] == before["items"]
        assert [
            i["article_id"] for i in client.get(API + "/adaptation").json()["active"]
        ] == [1]


def test_simultaneous_refresh_requests_share_one_cycle(settings, monkeypatch):
    from asyncio import Event
    from collections import Counter
    from app.news.refresh import Refresh, sources

    calls = Counter()
    release = Event()

    async def delayed(self, source):
        calls[source["id"]] += 1
        await release.wait()

    monkeypatch.setattr(Refresh, "fetch", delayed)
    with TestClient(create_app(settings)) as client:
        worker = client.app.state.refresh
        portal = client.portal
        assert portal is not None
        try:
            portal.call(worker.start)
            pending = worker.active
            for _ in range(2):
                assert client.post(API + "/feed/refresh").status_code == 202
            assert worker.active is pending and worker.busy
            assert calls == Counter(source["id"] for source in sources)
        finally:
            portal.call(release.set)
