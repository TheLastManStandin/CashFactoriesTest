from contextlib import closing

from app.config import Settings
from app.db import connect, migrate


def test_restart(tmp_path):
    for mode in ("demo", "live"):
        settings = Settings(data=tmp_path, mode=mode)
        migrate(settings)
        with closing(connect(settings)) as db, db:
            assert db.execute("PRAGMA foreign_keys").fetchone()[0]
            assert not db.execute("SELECT * FROM profile").fetchall()
            db.execute("INSERT INTO profile VALUES(1,'2000-01-01','2026-01-01')")
        migrate(settings)
        with closing(connect(settings)) as db:
            assert (
                db.execute("SELECT selected_date FROM profile").fetchone()[0]
                == "2026-01-01"
            )


def test_isolated_modes(tmp_path):
    for mode, value in [("demo", "2001-02-01"), ("live", "2002-03-01")]:
        settings = Settings(data=tmp_path, mode=mode)
        migrate(settings)
        with closing(connect(settings)) as db, db:
            assert not db.execute("SELECT * FROM profile").fetchall()
            db.execute("INSERT INTO profile VALUES(1,?,?)", (value, "2026-04-30"))
    for mode, value in [("demo", "2001-02-01"), ("live", "2002-03-01")]:
        settings = Settings(data=tmp_path, mode=mode)
        migrate(settings)
        with closing(connect(settings)) as db:
            assert db.execute("SELECT birth_date FROM profile").fetchone()[0] == value
