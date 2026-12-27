"""Проверка SC-004/005 через API. Запуск из backend, без сети и рабочих баз."""
import os
import time
from pathlib import Path
from tempfile import TemporaryDirectory

os.environ["HF_HUB_OFFLINE"] = "1"

from fastapi.testclient import TestClient
from app.config import Settings
from app.main import create_app

API = "/api/v1"
SCENARIOS = [
    ({"opened": True}, 0.15),
    ({"favorite": True}, 0.70),
    ({"favorite": False, "rating": 1}, 1.0),
    ({"rating": -1}, -0.90),
    ({"hidden": True}, -1.0),
]


def check(mode):
    with TemporaryDirectory() as root:
        settings = Settings(
            data=Path(root),
            models=Path("models"),
            mode="demo",
            now="2026-05-01T07:30:00Z",
            recommender="auto" if mode == "semantic" else "lexical",
        )
        with TestClient(create_app(settings), headers={"X-Timezone": "Europe/Moscow"}) as c:
            def read():
                feed = c.get(API + "/feed").raise_for_status().json()
                assert feed["demo"]
                return feed

            def scores():
                feed = read()
                assert feed["mode"] == mode and not feed["refreshing"]
                return {item["article"]["id"]: item["explanation"]["score"] for item in feed["items"]}

            profile = {"birth_date": "2000-06-15", "interest_ids": ["space"]}
            c.put(API + "/profile", json=profile).raise_for_status()
            deadline = time.monotonic() + 60
            while True:
                feed = read()
                if not feed["refreshing"] and feed["mode"] == mode:
                    break
                if time.monotonic() > deadline:
                    raise RuntimeError(f"Режим {mode} недоступен. Проверьте локальный кэш модели.")
                time.sleep(0.25)

            ids = {x["article"]["url"].split("/")[-1]: x["article"]["id"] for x in feed["items"]}
            a, b = ids["orbit"], ids["telescope"]
            initial = scores()
            assert len(initial) == 4
            path = f"{API}/articles/{a}/state"
            changes = []
            for patch, weight in SCENARIOS:
                c.patch(path, json=patch).raise_for_status()
                result = scores()
                if patch.get("hidden"):
                    assert a not in result
                else:
                    assert abs(result[a] - initial[a]) < 0.0001
                delta = result[b] - initial[b]
                assert delta * weight > 0, (mode, patch, delta)
                changes.append(delta)

            for delta, (_, weight) in zip(changes, SCENARIOS):
                assert abs(delta - weight * changes[2]) < 0.0001
            c.patch(path, json={"favorite": True}).raise_for_status()
            summary = c.post(API + "/adaptation/reset").raise_for_status().json()
            assert not summary["active"] and summary["favorite_count"] == 1
            final = scores()
            assert list(final) == list(initial)
            assert all(abs(final[key] - value) < 0.0001 for key, value in initial.items())
            print(mode, [round(d, 3) for d in changes], "сброс и сохранение закладки проверены")


if __name__ == "__main__":
    check("lexical")
    check("semantic")
