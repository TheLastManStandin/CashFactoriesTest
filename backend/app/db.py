import sqlite3
from contextlib import closing
from pathlib import Path

from fastapi import Request


def connect(settings):
    settings.data.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(
        settings.data / f"{settings.mode}.sqlite3", check_same_thread=False
    )
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    return db


def migrate(settings):
    with closing(connect(settings)) as db:
        for path in sorted(
            Path(__file__).parents[1].joinpath("migrations").glob("*.sql")
        ):
            version = int(path.name.split("_")[0])
            if version > db.execute("PRAGMA user_version").fetchone()[0]:
                sql = path.read_text().replace(
                    "COMMIT;", f"PRAGMA user_version={version};\nCOMMIT;"
                )
                db.executescript(sql)


def database(request: Request):
    with closing(connect(request.app.state.settings)) as db:
        yield db
