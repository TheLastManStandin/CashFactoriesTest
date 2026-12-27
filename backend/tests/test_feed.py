import time
from pathlib import Path

import jsonschema
import yaml
from app.config import Settings
from app.main import create_app
from fastapi.testclient import TestClient


def test_demo(tmp_path):
    settings = Settings(data=tmp_path, mode="demo", recommender="lexical", now="2026-05-01T07:30:00Z")
    with TestClient(create_app(settings)) as client:
        for _ in range(80):
            result = client.get("/api/v1/feed")
            if not result.json()["refreshing"]:
                break
            time.sleep(0.025)
        data = result.json()
        assert data["demo"] and not data["refreshing"]
        assert len(data["items"]) == 4
        spec = yaml.safe_load(
            (
                Path(__file__).parents[2]
                / "specs/001-personal-calendar/contracts/openapi.yaml"
            ).read_text()
        )
        jsonschema.validate(
            data,
            {"components": spec["components"], "$ref": "#/components/schemas/Feed"},
        )
        response = client.post("/api/v1/feed/refresh")
        assert response.status_code == 202 and response.content == b""
