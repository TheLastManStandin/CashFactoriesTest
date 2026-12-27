import json
from datetime import date
from pathlib import Path
from sqlite3 import Connection
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field

from .clock import today
from .db import database

router = APIRouter()
DB = Annotated[Connection, Depends(database)]
Today = Annotated[date, Depends(today)]


def seed(db):
    catalog = json.loads(
        Path(__file__).with_name("content").joinpath("interests.json").read_text()
    )
    with db:
        db.executemany(
            """INSERT INTO interest VALUES(:id,:label,:keywords)
            ON CONFLICT(id) DO UPDATE SET label=excluded.label, keywords=excluded.keywords""",
            catalog,
        )


class ProfileInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    birth_date: str = Field(pattern=r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
    interest_ids: list[str]


def zodiac(birth):
    signs = "Козерог Водолей Рыбы Овен Телец Близнецы Рак Лев Дева Весы Скорпион Стрелец".split()
    boundaries = (20, 19, 21, 20, 21, 21, 23, 23, 23, 23, 22, 22)
    month = birth.month - 1
    return signs[(month + (birth.day >= boundaries[month])) % 12]


@router.get("/interests")
def interests(db: DB):
    return [
        dict(row) for row in db.execute("SELECT id,label FROM interest ORDER BY rowid")
    ]


@router.get("/profile")
def profile(db: DB, day: Today):
    row = db.execute("""SELECT birth_date, selected_date,
        json_group_array(interest_id) FILTER (WHERE interest_id IS NOT NULL) AS ids
        FROM profile LEFT JOIN profile_interest ON profile.id=profile_id GROUP BY profile.id""").fetchone()
    if not row:
        return Response(status_code=204)
    birth = date.fromisoformat(row["birth_date"])
    age = day.year - birth.year - ((day.month, day.day) < (birth.month, birth.day))
    return dict(
        birth_date=birth,
        selected_date=row["selected_date"],
        today=day,
        age=max(0, age),
        zodiac=zodiac(birth),
        interest_ids=json.loads(row["ids"]),
    )


@router.put("/profile")
def save_profile(data: ProfileInput, db: DB, day: Today):
    try:
        birth = date.fromisoformat(data.birth_date)
    except ValueError:
        raise HTTPException(
            422, "Такой даты нет", headers={"Problem-Field": "birth_date"}
        )
    if birth > day:
        raise HTTPException(
            422,
            "Дата рождения не может быть в будущем",
            headers={"Problem-Field": "birth_date"},
        )
    ids = data.interest_ids
    if len(set(ids)) != len(ids) or set(ids).difference(
        item["id"] for item in interests(db)
    ):
        raise HTTPException(
            422,
            "Проверьте выбранные интересы",
            headers={"Problem-Field": "interest_ids"},
        )
    with db:
        db.execute(
            """INSERT INTO profile VALUES(1,?,?)
            ON CONFLICT(id) DO UPDATE SET birth_date=excluded.birth_date""",
            (birth.isoformat(), day.isoformat()),
        )
        db.execute("DELETE FROM profile_interest")
        db.executemany(
            "INSERT INTO profile_interest VALUES(1,?)", [(item,) for item in ids]
        )
        return profile(db, day)
