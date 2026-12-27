from app.clock import today
from app.config import Settings
from app.main import create_app
from fastapi import Depends
from fastapi.testclient import TestClient


def test_timezone(tmp_path):
    app = create_app(Settings(data=tmp_path, now="2026-04-30T22:00:00Z"), static=False)
    app.get("/clock")(lambda day=Depends(today): day)
    with TestClient(app) as client:
        for zone, expected in [("UTC", "2026-04-30"), ("Europe/Moscow", "2026-05-01")]:
            assert client.get("/clock", headers={"X-Timezone": zone}).json() == expected
        result = client.get("/clock", headers={"X-Timezone": "Unknown"})
        assert result.status_code == 422
        assert set(result.json()) == {"code", "message", "field"}
