from datetime import datetime

from ..news.article import article
from .actions import signals

weights = {
    "hidden": -1,
    "dislike": -0.9,
    "like": 1,
    "favorite": 0.7,
    "opened": 0.15,
    None: 0,
}


def explain(key, freshness, interests, actions):
    best = 0
    topic = None
    for interest, similarity in sorted(interests, key=lambda pair: pair[0]["id"]):
        if similarity > best:
            best = similarity
            topic = interest
    effects = {"positive": None, "negative": None}
    for other, similarity in sorted(actions, key=lambda pair: pair[0]["id"]):
        if key == other["id"]:
            continue
        signal = other["signal"]
        points = 30 * weights[signal] * similarity
        field = "positive" if points > 0 else "negative"
        previous = effects[field]
        if abs(points) > (abs(previous["points"]) if previous else 0):
            effects[field] = dict(
                article_id=other["id"],
                title=other["title"],
                signal=signal,
                points=points,
            )
    positive = effects["positive"]
    negative = effects["negative"]
    interest_points = 50 * best
    freshness_points = 20 * freshness
    score = (
        interest_points
        + freshness_points
        + sum(item["points"] for item in effects.values() if item)
    )

    # max сохраняет порядок при равенстве. Сравниваем баллы до округления.
    reasons = []
    if topic:
        reasons.append((interest_points, "Ваш интерес · " + topic["label"]))
    if positive:
        reasons.append(
            (positive["points"], "Похоже на публикацию, которая вас заинтересовала")
        )
    if negative:
        reasons.append(
            (abs(negative["points"]), "Позиция снижена из-за прошлой реакции")
        )
    if freshness:
        reasons.append((freshness_points, "По свежести"))
    _, reason = max(
        reasons,
        key=lambda pair: pair[0],
        default=(0, "Нет совпадений, дата неизвестна"),
    )
    return dict(
        reason=reason,
        interest=topic,
        interest_points=interest_points,
        freshness_points=freshness_points,
        score=score,
        **effects,
    )


def recommend(db, rows, stamp, vectors):
    actions = signals(db)
    chosen = {row[0] for row in db.execute("SELECT interest_id FROM profile_interest")}
    topics = list(db.execute("SELECT * FROM interest ORDER BY id"))
    corpus = {row["id"]: row for row in [*rows, *actions]}
    texts = [r["title"] + " " + (r["description"] or "")[:500] for r in corpus.values()]
    texts.extend(t["label"] + " " + t["keywords"] for t in topics)
    positions = {key: index for index, key in enumerate(corpus)}
    mode, similarities = vectors.similarities(db, texts)
    items = []
    for row in rows:
        if row["hidden"]:
            continue
        sims = similarities[positions[row["id"]]]
        interests = [
            (dict(id=t["id"], label=t["label"]), float(sims[len(corpus) + i]))
            for i, t in enumerate(topics)
            if t["id"] in chosen
        ]
        related = [(item, float(sims[positions[item["id"]]])) for item in actions]
        freshness = 0
        if row["published_at"]:
            hours = (
                stamp - datetime.fromisoformat(row["published_at"])
            ).total_seconds() / 3600
            freshness = 2 ** (-max(0, hours) / 24)
        explanation = explain(row["id"], freshness, interests, related)
        items.append(dict(article=article(row), explanation=explanation))
    # Кандидаты уже упорядочены по дате и ID, сортировка устойчива.
    items.sort(key=lambda item: -item["explanation"]["score"])
    return mode, items
