import time
from pathlib import Path

import yaml
from app.config import Settings
from app.main import create_app
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator, FormatChecker


def test_contract(tmp_path):
    api = "/api/v1"
    spec = yaml.safe_load(
        (
            Path(__file__).parents[2]
            / "specs/001-personal-calendar/contracts/openapi.yaml"
        ).read_text()
    )
    app = create_app(
        Settings(
            data=tmp_path,
            mode="demo",
            recommender="lexical",
            now="2026-05-01T10:00:00Z",
        )
    )
    checked = set()
    with TestClient(app, headers={"X-Timezone": "UTC"}) as client:

        def check(method, path, code=200, body=None):
            url = path.replace("{id}", "1").replace("{date}", "2026-04-30")
            route = path.split("?")[0]
            key = method.lower()
            operation = spec["paths"][route][key]
            result = client.request(method, api + url, json=body)
            assert result.status_code == code, (method, path, result.status_code)
            description = operation["responses"][str(code)]
            if "$ref" in description:
                description = spec["components"]["responses"][
                    description["$ref"].split("/")[-1]
                ]
            checked.add((route, key))
            if "content" not in description:
                assert result.content == b""
                return
            schema = description["content"]["application/json"]["schema"]
            validator = Draft202012Validator(
                {"components": spec["components"], **schema},
                format_checker=FormatChecker(),
            )
            validator.validate(result.json())
            return result.json()

        check("GET", "/profile", 204)
        check("GET", "/interests")
        check("PUT", "/profile", 422, {})
        check("PUT", "/profile", 200, {"birth_date": "2000-06-15", "interest_ids": []})
        check("GET", "/profile")
        check("PUT", "/selection", 200, {"date": "2026-04-30"})
        check("PUT", "/habits/{id}/days/{date}", 404, {"done": True})
        check("POST", "/habits", 201, {"name": "Чтение", "starts_on": "2026-04-30"})
        check("PUT", "/habits/{id}/days/{date}", 200, {"done": True})
        check("GET", "/calendar?month=2026-04")
        check("GET", "/days/{date}")
        check("PUT", "/days/{date}/tarot")
        check("POST", "/days/{date}/roll")
        check("POST", "/feed/refresh", 202)
        for _ in range(100):
            feed = check("GET", "/feed")
            if not feed["refreshing"]:
                break
            time.sleep(0.025)
        assert feed["items"]
        check("PATCH", "/articles/{id}/state", 200, {"favorite": True})
        check("GET", "/articles?list=favorites")
        check("GET", "/adaptation")
        check("POST", "/adaptation/reset")
        assert checked == {
            (path, method)
            for path, obj in spec["paths"].items()
            for method in obj
            if method in {"get", "post", "put", "patch", "delete"}
        }
