from datetime import UTC

from fastapi import APIRouter, Request, Response

from ..clock import now
from ..profile import DB
from ..recommendations.rank import recommend

router = APIRouter()


@router.get("/feed")
def feed(request: Request, db: DB):
    settings = request.app.state.settings
    stamp = now(request).astimezone(UTC)
    busy = request.app.state.refresh.busy
    db.execute("BEGIN")
    sources = []
    for row in db.execute("""SELECT *,EXISTS(SELECT 1 FROM source_item WHERE source_id=source.id) AS present
                             FROM source ORDER BY rowid"""):
        status = (
            "error"
            if row["error_code"]
            else "pending"
            if not row["last_success_at"]
            else "ok"
            if row["present"]
            else "empty"
        )
        sources.append(
            dict(
                id=row["id"],
                name=row["name"],
                status=status,
                last_success_at=row["last_success_at"],
                error=row["error_code"],
            )
        )
    candidates = db.execute("""SELECT a.*,s.name AS source_name, st.rating,st.opened,
        st.favorite,st.hidden,st.favorite_active FROM article a JOIN source s ON a.source_id=s.id
        LEFT JOIN article_state st ON a.id=st.article_id
        WHERE EXISTS(SELECT 1 FROM source_item WHERE article_id=a.id)
        ORDER BY a.published_at DESC,a.id LIMIT 500""").fetchall()
    mode, items = recommend(
        db,
        [row for row in candidates if not row["hidden"]],
        stamp,
        request.app.state.vectors,
    )
    reason = None
    if not items:
        if candidates:
            reason = "all_hidden"
        elif busy:
            reason = "loading"
        elif all(item["error"] for item in sources):
            reason = "unavailable"
        else:
            reason = "no_items"
    return dict(
        as_of=stamp,
        mode=mode,
        demo=settings.mode == "demo",
        refreshing=busy,
        sources=sources,
        empty_reason=reason,
        items=items,
    )


@router.post("/feed/refresh", status_code=202)
async def refresh(request: Request):
    request.app.state.refresh.start()
    return Response(status_code=202)
