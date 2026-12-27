from concurrent.futures import ThreadPoolExecutor
from contextlib import closing

import pytest
from app.config import Settings
from app.db import connect
from app.main import create_app
from fastapi.testclient import TestClient


@pytest.fixture
def client(tmp_path):
    settings = Settings(data=tmp_path)
    with TestClient(create_app(settings)) as client:
        client.put(
            "/api/v1/profile",
            json={"birth_date": "2000-06-15", "interest_ids": []},
            headers={"X-Timezone": "UTC"},
        ).raise_for_status()
        yield client


day = "/api/v1/days/2026-04-30"
other = "/api/v1/days/2026-05-01"


def test_read(client):
    result = client.get(day).json()
    assert result == client.get(day).json()
    assert result["card"] is None and result["roll"] is None
    assert (
        result["affirmation"] and result["horoscope"] and result["zodiac"] == "Близнецы"
    )
    assert client.get(other).json()["affirmation"] != result["affirmation"]
    with closing(connect(client.app.state.settings)) as db:
        assert db.execute("SELECT COUNT(*) FROM day_result").fetchone()[0] == 0
    assert client.get("/api/v1/days/2025-02-29").status_code == 422


def test_concurrent(client):
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = [pool.submit(client.put, day + "/tarot") for _ in range(3)]
        roll = pool.submit(client.post, day + "/roll")
        cards = [f.result().json()["card"] for f in futures]
        value = roll.result().json()["roll"]
    assert cards[0] and cards[0] == cards[1] == cards[2]
    assert 1 <= value <= 6
    current = client.get(day).json()
    assert current["card"] == cards[0] and current["roll"] == value
    client.put(
        "/api/v1/profile",
        json={"birth_date": "2000-03-21", "interest_ids": []},
        headers={"X-Timezone": "UTC"},
    ).raise_for_status()
    changed = client.get(day).json()
    assert changed["zodiac"] == "Овен" and changed["card"] == cards[0]
    assert changed["horoscope"] != current["horoscope"]
    assert client.get(other).json()["roll"] is None


def test_roll(client, monkeypatch):
    from app import days

    queue = iter([0, 5])
    monkeypatch.setattr(days, "randbelow", lambda _: next(queue))
    for value in (1, 6):
        assert client.post(day + "/roll").json()["roll"] == value
    assert client.get(day).json()["roll"] == 6
