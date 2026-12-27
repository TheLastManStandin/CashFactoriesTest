def article(row):
    state = {
        flag: bool(row[flag])
        for flag in ("opened", "favorite", "hidden", "favorite_active")
    }
    state["rating"] = row["rating"] or 0
    return dict(
        id=row["id"],
        title=row["title"],
        url=row["url"],
        published_at=row["published_at"],
        source_id=row["source_id"],
        source_name=row["source_name"],
        state=state,
    )
