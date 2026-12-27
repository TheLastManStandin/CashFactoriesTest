from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from fastapi import Header, HTTPException, Request


def now(request: Request):
    return request.app.state.settings.now or datetime.now(UTC)


def today(request: Request, x_timezone: str = Header()):
    try:
        return now(request).astimezone(ZoneInfo(x_timezone)).date()
    except (ValueError, KeyError):
        raise HTTPException(422, "Неизвестный часовой пояс")
