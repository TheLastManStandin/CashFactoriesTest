from typing import Literal

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict, StrictBool, model_validator

from ..news.article import article
from ..profile import DB

router = APIRouter()


class Patch(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    rating: Literal[-1, 0, 1] | None = None
    favorite: StrictBool | None = None
    hidden: StrictBool | None = None
    opened: Literal[True] | None = None

    @model_validator(mode="before")
    @classmethod
    def validate_changes(cls, data):
        if not isinstance(data, dict) or not data or None in data.values():
            raise ValueError("Нет изменений")
        if "rating" in data and type(data["rating"]) is not int:
            raise ValueError("Проверьте оценку")
        if "opened" in data and data["opened"] is not True:
            raise ValueError("Открытие можно только добавить")
        return data


def signal(row):
    if row["hidden"]:
        return "hidden"
    if row["rating"] == -1:
        return "dislike"
    if row["rating"] == 1:
        return "like"
    if row["favorite_active"]:
        return "favorite"
    if row["opened"]:
        return "opened"
    return None


def signals(db):
    rows = db.execute("""SELECT a.*,st.* FROM article a JOIN article_state st ON a.id=st.article_id
        WHERE st.hidden OR st.rating<>0 OR st.favorite_active OR st.opened ORDER BY a.id""")
    return [{**row, "signal": signal(row)} for row in rows]


@router.patch("/articles/{id}/state")
def change(id: int, patch: Patch, db: DB):
    with db:
        inserted = db.execute(
            """INSERT INTO article_state(article_id)
            SELECT id FROM article WHERE id=? ON CONFLICT DO NOTHING""",
            (id,),
        )
        if (
            not inserted.rowcount
            and not db.execute("SELECT id FROM article WHERE id=?", (id,)).fetchone()
        ):
            raise HTTPException(404, "Статья не найдена")
        db.execute(
            """UPDATE article_state SET
            rating=coalesce(:rating,rating),opened=coalesce(:opened,opened),
            favorite_active=CASE WHEN :favorite IS NULL OR :favorite=favorite THEN favorite_active
                                 ELSE :favorite END,
            favorite=coalesce(:favorite,favorite),hidden=coalesce(:hidden,hidden)
            WHERE article_id=:id""",
            {**patch.model_dump(), "id": id},
        )
        state = dict(
            db.execute(
                "SELECT * FROM article_state WHERE article_id=?", (id,)
            ).fetchone()
        )
        state.pop("article_id")
        return {
            key: value if key == "rating" else bool(value)
            for key, value in state.items()
        }


@router.get("/articles")
def articles(db: DB, list: Literal["favorites", "hidden"]):
    field = "favorite" if list == "favorites" else "hidden"
    rows = db.execute(f"""SELECT a.*,s.name AS source_name,st.* FROM article a
        JOIN source s ON s.id=a.source_id JOIN article_state st ON st.article_id=a.id
        WHERE st.{field}=1 ORDER BY a.published_at DESC,a.id""")
    return [article(row) for row in rows]


@router.get("/adaptation")
def adaptation(request: Request, db: DB):
    if not db.in_transaction:
        db.execute("BEGIN")
    active = [
        dict(article_id=r["id"], title=r["title"], signal=r["signal"])
        for r in signals(db)
    ]
    counts = db.execute(
        "SELECT total(favorite),total(hidden) FROM article_state"
    ).fetchone()
    ids = [
        row[0]
        for row in db.execute(
            "SELECT interest_id FROM profile_interest ORDER BY interest_id"
        )
    ]
    return dict(
        mode=request.app.state.vectors.mode,
        interest_ids=ids,
        active=active,
        favorite_count=int(counts[0]),
        hidden_count=int(counts[1]),
    )


@router.post("/adaptation/reset")
def reset(request: Request, db: DB):
    with db:
        db.execute(
            "UPDATE article_state SET rating=0,opened=0,hidden=0,favorite_active=0"
        )
        return adaptation(request, db)
