from concurrent.futures import ThreadPoolExecutor

import pytest
from app.config import Settings
from app.main import create_app
from fastapi.testclient import TestClient

api = "/api/v1"


@pytest.fixture
def client(tmp_path):
    settings = Settings(data=tmp_path, now="2026-04-30T22:00:00Z")
    with TestClient(
        create_app(settings), headers={"X-Timezone": "Europe/Moscow"}
    ) as client:
        client.put(
            api + "/profile", json={"birth_date": "2000-06-15", "interest_ids": []}
        ).raise_for_status()
        yield client


def create(client, name="  Шаги  ", start="2026-04-30"):
    return client.post(api + "/habits", json={"name": name, "starts_on": start})


def test_limits(client):
    for name in [" ", "\t\u00a0"]:
        assert create(client, name).status_code == 422
    for month in ["2026-13", "2026-2", "0000-01"]:
        assert client.get(api + "/calendar", params={"month": month}).status_code == 422
    for day in ["2025-02-29", "20260501"]:
        assert client.put(api + "/selection", json={"date": day}).status_code == 422
    assert client.put(api + "/selection", json={"date": "2024-02-29"}).json() == {
        "date": "2024-02-29"
    }
    assert client.get(api + "/profile").json()["selected_date"] == "2024-02-29"


def test_month(client):
    created = create(client)
    assert created.status_code == 201 and created.json()["name"] == "Шаги"
    path = api + "/habits/1/days/"
    for day in ("2026-04-29", "2026-05-02"):
        assert client.put(path + day, json={"done": True}).status_code == 422
    assert (
        client.put(
            path + "2026-05-01", headers={"X-Timezone": "UTC"}, json={"done": True}
        ).status_code
        == 422
    )
    for day in ["2026-04-30", "2026-05-01"]:
        assert client.put(path + day, json={"done": True}).json() == {"done": True}
        month = client.get(api + "/calendar", params={"month": day[:7]}).json()
        assert month["today"] == "2026-05-01"
        assert month["habits"] == [{"habit": created.json(), "completed_dates": [day]}]
    assert not client.get(api + "/calendar?month=2026-03").json()["habits"]


def test_concurrent(client):
    create(client)
    path = api + "/habits/1/days/2026-04-30"
    for done in (True, False):
        with ThreadPoolExecutor(max_workers=2) as pool:
            responses = list(
                pool.map(lambda _: client.put(path, json={"done": done}), range(2))
            )
        assert all(r.status_code == 200 for r in responses)
        history = client.get(api + "/calendar?month=2026-04").json()["habits"][0]
        assert history["completed_dates"] == (["2026-04-30"] if done else [])
    assert (
        client.put(path.replace("/1/", "/9999/"), json={"done": False}).status_code
        == 404
    )


def test_habit_retry_reuses_operation_not_title(client):
    data = {"name": "Прогулка", "starts_on": "2026-04-30"}
    headers = {"Idempotency-Key": "9902660f-19eb-4bc3-8858-e6f337361c08"}

    def create(_):
        result = client.post(api + "/habits", json=data, headers=headers)
        assert result.status_code == 201
        return result.json()

    with ThreadPoolExecutor(max_workers=2) as pool:
        first, retry = pool.map(create, range(2))
    assert first == retry == create(3)
    assert (
        client.post(
            api + "/habits", json={**data, "name": "Чтение"}, headers=headers
        ).status_code
        == 409
    )
    independent = client.post(api + "/habits", json=data).json()
    assert independent["id"] != first["id"]
    assert len(client.get(api + "/calendar?month=2026-04").json()["habits"]) == 2
