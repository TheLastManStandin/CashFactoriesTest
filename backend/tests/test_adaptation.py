import time

from app.config import Settings
from app.main import create_app
from fastapi.testclient import TestClient


def test_signals_and_reset(tmp_path):
    settings = Settings(data=tmp_path, mode="demo", recommender="lexical")
    with TestClient(create_app(settings)) as client:
        for _ in range(100):
            feed = client.get("/api/v1/feed").json()
            items = feed["items"]
            if items and not feed["refreshing"]:
                break
            time.sleep(0.025)
        key = items[0]["article"]["id"]
        path = f"/api/v1/articles/{key}/state"

        def patch(**values):
            result = client.patch(path, json=values)
            assert result.status_code == 200
            return result.json()

        def active():
            return [
                a["signal"] for a in client.get("/api/v1/adaptation").json()["active"]
            ]

        for _ in range(2):
            patch(opened=True)
            assert active() == ["opened"]
        patch(favorite=True)
        for value, expected in [(1, "like"), (-1, "dislike"), (0, "favorite")]:
            patch(rating=value)
            assert active() == [expected]
        patch(hidden=True)
        assert active() == ["hidden"]
        assert len(client.get("/api/v1/feed").json()["items"]) == len(items) - 1
        patch(hidden=False)
        assert active() == ["favorite"]
        patch(hidden=True)
        result = client.post("/api/v1/adaptation/reset").json()
        assert (
            not result["active"]
            and result["favorite_count"] == 1
            and not result["hidden_count"]
        )
        assert patch(favorite=True)["favorite_active"] is False
        patch(favorite=False)
        assert patch(favorite=True)["favorite_active"]
        assert client.patch(path, json={"rating": 2}).status_code == 422
        assert client.patch(path, json={}).status_code == 422
        assert client.patch(path, json={"opened": False}).status_code == 422


def test_atomic_reset_and_archive(tmp_path):
    from contextlib import closing

    from app.db import connect

    settings = Settings(data=tmp_path, mode="demo", recommender="lexical")
    with TestClient(create_app(settings)) as client:
        for _ in range(100):
            snapshot = client.get("/api/v1/feed").json()
            if not snapshot["refreshing"]:
                break
            time.sleep(0.025)
        keys = [item["article"]["id"] for item in snapshot["items"]][:2]
        for key in keys:
            client.patch(
                f"/api/v1/articles/{key}/state", json={"hidden": True, "favorite": True}
            ).raise_for_status()
        with closing(connect(settings)) as db, db:
            db.execute("DELETE FROM source_item")
            db.execute(f"""CREATE TRIGGER stop_reset BEFORE UPDATE ON article_state
                WHEN OLD.article_id={int(keys[-1])} BEGIN SELECT RAISE(ABORT,'stop'); END""")
        assert client.post("/api/v1/adaptation/reset").status_code == 500
        assert len(client.get("/api/v1/articles?list=hidden").json()) == 2
        with closing(connect(settings)) as db, db:
            db.execute("DROP TRIGGER stop_reset")
        assert client.post("/api/v1/adaptation/reset").json()["active"] == []
        favorites = client.get("/api/v1/articles?list=favorites").json()
        assert len(favorites) == 2 and not favorites[0]["state"]["favorite_active"]
        assert not client.get("/api/v1/articles?list=hidden").json()
