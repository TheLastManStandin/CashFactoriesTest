from datetime import date
from typing import Annotated

from fastapi import APIRouter, Header, HTTPException, Path, Query
from uuid import UUID
from pydantic import BaseModel, Field, StrictBool

from .profile import DB, Today

router = APIRouter()
ISO = Annotated[str, Field(pattern=r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")]


def parse_day(value):
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise HTTPException(422, "Такой даты нет")


class Selection(BaseModel, extra="forbid"):
    date: ISO


class NewHabit(BaseModel, extra="forbid"):
    name: str
    starts_on: ISO


class Completion(BaseModel, extra="forbid"):
    done: StrictBool


@router.put("/selection")
def select_day(data: Selection, db: DB):
    parse_day(data.date)
    with db:
        changed = db.execute(
            "UPDATE profile SET selected_date=? WHERE id=1", (data.date,)
        )
        if not changed.rowcount:
            raise HTTPException(404, "Профиль не найден")
    return data


@router.get("/calendar")
def calendar(
    db: DB, day: Today, month: str = Query(pattern=r"^[0-9]{4}-(0[1-9]|1[0-2])$")
):
    first = parse_day(month + "-01")
    rows = db.execute(
        """
        SELECT h.*, c.day FROM habit h
        LEFT JOIN completion c ON c.habit_id=h.id AND c.day BETWEEN ? AND ?
        WHERE h.starts_on<=? ORDER BY h.id, c.day
    """,
        (first.isoformat(), month + "-31", month + "-31"),
    )
    history = {}
    for row in rows:
        key = row["id"]
        if key not in history:
            habit = {field: row[field] for field in ("id", "name", "starts_on")}
            history[key] = dict(habit=habit, completed_dates=[])
        if row["day"]:
            history[key]["completed_dates"].append(row["day"])
    return dict(month=month, today=day, habits=list(history.values()))


@router.post("/habits", status_code=201)
def create_habit(data: NewHabit, db: DB, idempotency_key: UUID | None = Header(None)):
    parse_day(data.starts_on)
    name = data.name.strip()
    if not name:
        raise HTTPException(
            422, "Введите название привычки", headers={"Problem-Field": "name"}
        )
    with db:
        if idempotency_key is not None:
            # Захватить запись до чтения ключа: одновременные повторы увидят один ID.
            db.execute("BEGIN IMMEDIATE")
            existing = db.execute(
                """SELECT h.* FROM habit_request r JOIN habit h ON h.id=r.habit_id
                   WHERE r.request_id=?""",
                (str(idempotency_key),),
            ).fetchone()
            if existing:
                if existing["name"] != name or existing["starts_on"] != data.starts_on:
                    raise HTTPException(
                        409, "Этот ключ уже использован для другой привычки"
                    )
                return dict(existing)
        result = db.execute(
            "INSERT INTO habit(name,starts_on) VALUES(?,?)", (name, data.starts_on)
        )
        if idempotency_key is not None:
            db.execute(
                "INSERT INTO habit_request(request_id,habit_id) VALUES(?,?)",
                (str(idempotency_key), result.lastrowid),
            )
        return dict(id=result.lastrowid, name=name, starts_on=data.starts_on)


@router.put("/habits/{id}/days/{date}")
def set_completion(
    data: Completion,
    db: DB,
    day: Today,
    id: int,
    date: str = Path(pattern=r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$"),
):
    selected = parse_day(date)
    habit = db.execute("SELECT starts_on FROM habit WHERE id=?", (id,)).fetchone()
    if not habit:
        raise HTTPException(404, "Привычка не найдена")
    if date < habit["starts_on"]:
        raise HTTPException(422, "Эта привычка ещё не началась")
    if selected > day:
        raise HTTPException(422, "Отметить выполнение можно, когда этот день наступит")
    with db:
        if data.done:
            db.execute(
                "INSERT INTO completion VALUES(?,?) ON CONFLICT DO NOTHING", (id, date)
            )
        else:
            db.execute("DELETE FROM completion WHERE habit_id=? AND day=?", (id, date))
    return data
