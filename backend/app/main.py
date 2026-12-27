import asyncio
import sqlite3
from contextlib import asynccontextmanager, closing
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException

from . import calendar, days, profile
from .config import Settings
from .db import migrate
from .news import feed, refresh
from .recommendations import actions, vectors


def create_app(settings=None, static=True):
    @asynccontextmanager
    async def lifespan(app):
        migrate(app.state.settings)
        from .db import connect

        with closing(connect(app.state.settings)) as db:
            profile.seed(db)
            refresh.seed(db)
        app.state.vectors = vectors.Vectors(app.state.settings)
        worker = refresh.Refresh(app.state.settings)
        app.state.refresh = worker
        if settings is None or app.state.settings.mode == "demo":
            worker.start()
            worker.timer = asyncio.create_task(worker.periodic())
        try:
            yield
        finally:
            app.state.vectors.stopped = True
            await worker.close()

    app = FastAPI(lifespan=lifespan)
    app.state.settings = settings or Settings()

    @app.exception_handler(HTTPException)
    @app.exception_handler(RequestValidationError)
    @app.exception_handler(sqlite3.Error)
    async def problem(request: Request, exc):
        field = None
        if isinstance(exc, RequestValidationError):
            status, message = 422, "Проверьте введённые данные"
            field = str(exc.errors()[0]["loc"][-1])
        elif isinstance(exc, HTTPException):
            status, message = exc.status_code, exc.detail
            field = (exc.headers or {}).get("Problem-Field")
        else:
            status, message = 500, "Ошибка базы данных"
        return JSONResponse(
            dict(code=f"http_{status}", message=message, field=field), status
        )

    app.include_router(actions.router, prefix="/api/v1")
    app.include_router(feed.router, prefix="/api/v1")
    app.include_router(profile.router, prefix="/api/v1")
    app.include_router(calendar.router, prefix="/api/v1")
    app.include_router(days.router, prefix="/api/v1")
    dist = Path(__file__).parents[2] / "frontend/dist"
    if static and dist.is_dir():
        app.mount("/", StaticFiles(directory=dist, html=True))
    return app


app = create_app()
