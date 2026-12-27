import json
from datetime import date
from pathlib import Path
from secrets import choice, randbelow
from typing import Annotated

from fastapi import APIRouter, HTTPException
from fastapi import Path as ApiPath

from .calendar import parse_day
from .profile import DB, zodiac

router = APIRouter()
Day = Annotated[str, ApiPath(pattern=r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")]
content = Path(__file__).with_name("content") / "days"
texts = json.loads((content / "texts.json").read_text())
cards = {item["id"]: item for item in json.loads((content / "cards.json").read_text())}


def result(db, day, action=None):
    ordinal = parse_day(day).toordinal()
    row = db.execute("SELECT birth_date FROM profile").fetchone()
    if not row:
        raise HTTPException(404, "Сначала сохраните профиль")
    sign = zodiac(date.fromisoformat(row[0]))
    with db:
        if action == "card":
            db.execute(
                """INSERT INTO day_result(day,card_id) VALUES(?,?)
                ON CONFLICT(day) DO UPDATE SET card_id=excluded.card_id
                WHERE day_result.card_id IS NULL""",
                (day, choice(tuple(cards))),
            )
        elif action == "roll":
            db.execute(
                """INSERT INTO day_result(day,roll) VALUES(?,?)
                ON CONFLICT(day) DO UPDATE SET roll=excluded.roll""",
                (day, 1 + randbelow(6)),
            )
        saved = db.execute(
            "SELECT card_id,roll FROM day_result WHERE day=?", (day,)
        ).fetchone()
        index = list(
            "Козерог Водолей Рыбы Овен Телец Близнецы Рак Лев Дева Весы Скорпион Стрелец".split()
        ).index(sign)
        return dict(
            date=day,
            zodiac=sign,
            affirmation=texts["affirmations"][ordinal % len(texts["affirmations"])],
            horoscope=texts["horoscopes"][(ordinal + index) % len(texts["horoscopes"])],
            card=cards[saved["card_id"]] if saved and saved["card_id"] else None,
            roll=saved["roll"] if saved else None,
        )


@router.get("/days/{date}")
def read(date: Day, db: DB):
    return result(db, date)


@router.put("/days/{date}/tarot")
def tarot(date: Day, db: DB):
    return result(db, date, "card")


@router.post("/days/{date}/roll")
def roll(date: Day, db: DB):
    return result(db, date, "roll")
