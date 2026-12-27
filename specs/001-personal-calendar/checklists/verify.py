"""Проверки проектных документов и SQL без сервера и файловой базы."""
from pathlib import Path
from contextlib import closing
import re
import sqlite3

FEATURE = Path(__file__).resolve().parents[1]


def verify_docs():
    tasks = (FEATURE / "tasks.md").read_text()
    ids = re.findall(r"^- \[[ xX]\] T(\d{3}) ", tasks, re.M)
    assert ids and list(map(int, ids)) == list(range(1, len(ids) + 1)), ids
    for group in range(1, 6):
        assert f"[US{group}]" in tasks
    for criterion in range(1, 8):
        assert f"SC-{criterion:03}" in tasks
    requirements = set()
    for start, end in re.findall(r"FR-(\d+)(?:–(\d+))?", tasks):
        requirements.update(range(int(start), int(end or start) + 1))
    assert requirements == set(range(1, 19))
    for doc in FEATURE.rglob("*.md"):
        for link in re.findall(r"\]\(([^)]+)\)", doc.read_text()):
            if "://" not in link:
                target = link.split("#", 1)[0]
                assert (doc.parent / target).exists(), (doc.name, link)
    print(f"Задач {len(ids)}, покрыты US1–US5, FR-001–018 и SC-001–007")


def verify_schema():
    db = sqlite3.connect(":memory:")
    db.executescript((FEATURE / "contracts/schema.sql").read_text())

    def definitions(connection):
        return {
            name: " ".join(sql.split())
            for name, sql in connection.execute(
                "SELECT name, sql FROM sqlite_master WHERE sql IS NOT NULL"
            )
        }

    migrations = sorted((FEATURE.parents[1] / "backend/migrations").glob("*.sql"))
    with closing(sqlite3.connect(":memory:")) as upgraded:
        upgraded.executescript(migrations[0].read_text())
        upgraded.executescript("""
            INSERT INTO habit VALUES (1, 'Читать', '2026-04-30');
            INSERT INTO completion VALUES (1, '2026-04-30');
        """)
        for migration in migrations[1:]:
            upgraded.executescript(migration.read_text())
        assert definitions(upgraded) == definitions(db), "Миграции отличаются от схемы"
        assert upgraded.execute("SELECT * FROM completion").fetchall() == [(1, "2026-04-30")]
        assert not upgraded.execute("PRAGMA foreign_key_check").fetchall()

    def rejected(statement):
        try:
            db.execute(statement)
        except sqlite3.IntegrityError:
            return
        raise AssertionError(statement)

    assert db.execute("PRAGMA foreign_keys").fetchone() == (1,)
    db.execute("INSERT INTO profile VALUES (1,'2000-06-15','2026-04-30')")
    rejected("INSERT INTO profile VALUES (2,'2000-06-15','2026-04-30')")
    rejected("INSERT INTO profile_interest VALUES (1,'missing')")
    rejected("INSERT INTO habit VALUES (1,'  ','2026-04-30')")
    db.execute("INSERT INTO habit VALUES (1,'Читать','2026-04-30')")
    db.execute("INSERT INTO habit VALUES (2,'Читать','2026-04-30')")
    db.execute("INSERT INTO habit_request VALUES ('request-a',1)")
    rejected("INSERT INTO habit_request VALUES ('request-a',2)")
    rejected("INSERT INTO habit_request VALUES ('request-b',1)")
    rejected("INSERT INTO habit_request VALUES ('request-c',3)")
    db.execute("INSERT INTO habit_request VALUES ('request-b',2)")
    db.execute("INSERT INTO completion VALUES (1,'2026-04-30')")
    rejected("INSERT INTO completion VALUES (1,'2026-04-30')")
    db.execute("INSERT INTO completion VALUES (1,'2026-05-01')")
    db.execute("DELETE FROM completion WHERE day='2026-04-30'")
    assert db.execute("SELECT day FROM completion").fetchall() == [('2026-05-01',)]
    rejected("INSERT INTO day_result VALUES ('2026-04-30',NULL,NULL)")
    for value in (0, 7, 1.5):
        rejected(f"INSERT INTO day_result VALUES ('2026-04-30',NULL,{value})")
    db.execute("INSERT INTO day_result VALUES ('2026-04-30','star',1)")
    rejected("INSERT INTO day_result VALUES ('2026-04-30','sun',6)")
    db.execute("INSERT INTO source(id,name,feed_url) VALUES ('s','Test','https://example.org/rss')")
    db.execute("""INSERT INTO article(id,canonical_url,url,title,source_id)
                  VALUES (1,'https://example.org/a','https://example.org/a','Test','s')""")
    db.execute("INSERT INTO article_state VALUES (1,-1,1,1,1,1)")
    rejected("UPDATE article_state SET rating=2")
    rejected("UPDATE article_state SET favorite=0")
    reset = re.search(r"```sql\n(.*?)\n```", (FEATURE / "data-model.md").read_text(), re.S)
    db.execute(reset[1])
    assert db.execute("SELECT * FROM article_state").fetchall() == [(1, 0, 0, 1, 0, 0)]
    assert db.execute("SELECT card_id,roll FROM day_result").fetchall() == [('star', 1)]
    rejected("INSERT INTO embedding VALUES ('a','1','x',384,zeroblob(4))")
    db.execute("INSERT INTO embedding VALUES ('a','1','x',384,zeroblob(1536))")
    assert not db.execute("PRAGMA foreign_key_check").fetchall()
    assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
    db.close()
    print("SQLite — ограничения и сброс с сохранением закладки проверены")


if __name__ == "__main__":
    verify_docs()
    verify_schema()
