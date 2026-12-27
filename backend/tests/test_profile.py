from contextlib import closing

import pytest
from app.config import Settings
from app.db import connect
from app.main import create_app
from fastapi.testclient import TestClient


@pytest.fixture
def client(tmp_path):
    settings = Settings(data=tmp_path, now="2026-06-14T12:00:00Z")
    with TestClient(create_app(settings), headers={"X-Timezone": "UTC"}) as api:
        yield api


profile = "/api/v1/profile"


def save(client, birth="2000-06-15", interests=None):
    return client.put(
        profile, json={"birth_date": birth, "interest_ids": interests or []}
    )


def test_first_run(client):
    assert client.get(profile).status_code == 204
    for invalid in ["", "2000-02-31", "2026-06-15", "20000615"]:
        assert save(client, invalid).status_code == 422
    assert save(client, interests=["unknown"]).status_code == 422
    assert client.get(profile).status_code == 204
    first = save(client).json()
    assert first["selected_date"] == first["today"] == "2026-06-14"
    assert first["age"] == 25 and first["zodiac"] == "Близнецы"
    assert first["interest_ids"] == []
    settings = client.app.state.settings
    with closing(connect(settings)) as db, db:
        db.execute("UPDATE profile SET selected_date='2026-04-30'")
    ids = {x["label"]: x["id"] for x in client.get("/api/v1/interests").json()}
    assert save(client, interests=[ids["Космос"]]).is_success
    assert save(client, interests=[ids["Спорт"]]).is_success
    saved = client.get(profile).json()
    assert saved["selected_date"] == "2026-04-30"
    assert saved["interest_ids"] == [ids["Спорт"]]
    assert save(client, interests=["unknown"]).status_code == 422
    assert client.get(profile).json() == saved


@pytest.mark.parametrize(
    "birth,sign",
    [
        ("2000-03-20", "Рыбы"),
        ("2000-03-21", "Овен"),
        ("2000-12-22", "Козерог"),
        ("2000-01-19", "Козерог"),
        ("2000-01-20", "Водолей"),
    ],
)
def test_sign(client, birth, sign):
    assert save(client, birth).json()["zodiac"] == sign


@pytest.mark.parametrize(
    "birth,day", [("2000-06-15", "06-15"), ("2000-02-29", "03-01")]
)
def test_birthday(client, birth, day):
    from datetime import datetime, timedelta

    settings = client.app.state.settings
    settings.now = datetime.fromisoformat(f"2026-{day}T00:00:00Z")
    assert save(client, birth).json()["age"] == 26
    settings.now -= timedelta(seconds=1)
    assert client.get(profile).json()["age"] == 25


def test_midnight(client):
    from datetime import datetime

    settings = client.app.state.settings
    moscow = {"X-Timezone": "Europe/Moscow"}
    settings.now = datetime.fromisoformat("2026-04-30T22:00:00Z")
    data = {"birth_date": "2026-05-01", "interest_ids": []}
    assert client.put(profile, json=data).status_code == 422
    assert client.get(profile).status_code == 204
    for _ in range(2):
        result = client.put(profile, headers=moscow, json=data).json()
        assert result["age"] == 0 and result["selected_date"] == "2026-05-01"
    utc = client.get(profile).json()
    assert utc["age"] == 0 and utc["today"] == "2026-04-30"
    assert utc["birth_date"] == utc["selected_date"] == "2026-05-01"
    save(client)
    with closing(connect(settings)) as db, db:
        db.execute("UPDATE profile SET selected_date='2030-01-01'")
    settings.now = datetime.fromisoformat("2026-06-14T20:59:59Z")
    assert client.get(profile, headers=moscow).json()["age"] == 25
    settings.now = datetime.fromisoformat("2026-06-14T21:00:00Z")
    assert client.get(profile, headers=moscow).json()["age"] == 26
    assert client.get(profile).json()["age"] == 25


def test_leap_year(client):
    from datetime import datetime

    save(client, "2000-02-29")
    for day, age in [
        ("2024-02-28", 23),
        ("2024-02-29", 24),
        ("2025-02-28", 24),
        ("2025-03-01", 25),
    ]:
        client.app.state.settings.now = datetime.fromisoformat(day + "T12:00:00Z")
        current = client.get(profile).json()
        assert current["age"] == age and current["zodiac"] == "Рыбы"
        assert current["birth_date"] == "2000-02-29"


def test_strict_input(client):
    original = save(client, interests=["space"]).json()
    for birth in ["2000-06-15T00:00:00Z", 961027200, "2000-6-5", "0000-01-01"]:
        result = save(client, birth)
        assert result.status_code == 422
        assert result.json()["field"] == "birth_date"
    for values, field in [
        ({"interest_ids": v}, "interest_ids")
        for v in (["sport", "missing"], ["sport", "sport"], None)
    ] + [({}, "interest_ids"), ({"interest_ids": [], "age": 99}, "age")]:
        result = client.put(profile, json={"birth_date": "1990-01-02", **values})
        assert result.status_code == 422
        assert result.json()["field"] == field
        assert client.get(profile).json() == original


def test_rollback(client):
    settings = client.app.state.settings
    original = save(client, interests=["space"]).json()
    with closing(connect(settings)) as db, db:
        db.execute("""CREATE TRIGGER broken BEFORE INSERT ON profile_interest
            WHEN NEW.interest_id='sport' BEGIN SELECT RAISE(ABORT,'test'); END""")
    response = save(client, "1990-01-02", ["sport"])
    assert response.status_code == 500 and response.json()["message"]
    assert client.get(profile).json() == original
    with closing(connect(settings)) as db, db:
        db.execute("DROP TRIGGER broken")
    saved = save(client, "1990-01-02", ["sport"]).json()
    assert saved["birth_date"] == "1990-01-02" and saved["interest_ids"] == ["sport"]
    assert saved["selected_date"] == original["selected_date"]


def test_fields_and_timezone(client):
    original = save(client).json()
    for birth in ["1900-02-29", "2026-06-15", ""]:
        response = save(client, birth)
        assert response.status_code == 422 and response.json()["field"] == "birth_date"
    for zone in [None, "", "Unknown"]:
        req = client.build_request(
            "PUT", profile, json={"birth_date": "1990-01-02", "interest_ids": []}
        )
        if zone is None:
            del req.headers["X-Timezone"]
        else:
            req.headers["X-Timezone"] = zone
        assert client.send(req).status_code == 422
        assert client.get(profile).json() == original
