import pytest
from app.recommendations.rank import explain


@pytest.mark.parametrize(
    "signal,expected",
    [
        (None, 50),
        ("opened", 53.6),
        ("favorite", 66.8),
        ("like", 74),
        ("dislike", 28.4),
        ("hidden", 26),
    ],
)
def test_example(signal, expected):
    a = {"id": 1, "title": "А", "signal": signal}
    interest = {"id": "space", "label": "Космос"}
    for similarity, related, target in [(0.6, 0.8, expected), (0.65, 0, 52.5)]:
        result = explain(2, 1, [(interest, similarity)], [(a, related)])
        assert result["score"] == pytest.approx(target)
        assert (
            sum(
                [
                    result["interest_points"],
                    result["freshness_points"],
                    *[
                        result[key]["points"]
                        for key in ["positive", "negative"]
                        if result[key]
                    ],
                ]
            )
            == result["score"]
        )


def test_maximum_and_ties():
    def signal(key, kind="like"):
        return {"id": key, "title": "Тест", "signal": kind}

    result = explain(
        1,
        0,
        [],
        [
            (signal(1), 1),
            (signal(4), 0.6),
            (signal(3), 0.6),
            (signal(2, "hidden"), 0.4),
        ],
    )
    assert result["positive"]["article_id"] == 3
    assert result["negative"]["points"] == -12
    assert result["score"] == 6
    assert explain(1, 0, [], [(signal(2), 0)])["score"] == 0


@pytest.mark.parametrize(
    "similarity,freshness,positive,negative,expected",
    [
        (0.02, 1, 0, 0, "По свежести"),
        (0.02, 1, 0.9, 0, "Похоже на публикацию, которая вас заинтересовала"),
        (0.02, 1, 0.1, 0.9, "Позиция снижена из-за прошлой реакции"),
        (0.3, 0.75, 0.5, 0, "Ваш интерес · Космос"),
        (0.1, 0.75, 0, 0.5, "Позиция снижена из-за прошлой реакции"),
        (0.02, 0.05, 0, 0, "Ваш интерес · Космос"),
        (0, 0, 0, 0, "Нет совпадений, дата неизвестна"),
    ],
)
def test_reason_follows_largest_absolute_contribution(
    similarity, freshness, positive, negative, expected
):
    topic = {"id": "space", "label": "Космос"}
    actions = [
        ({"id": 2, "title": "Б", "signal": "like"}, positive),
        ({"id": 3, "title": "В", "signal": "hidden"}, negative),
    ]
    result = explain(1, freshness, [(topic, similarity)], actions)
    assert result["reason"] == expected
    assert result["interest_points"] == 50 * similarity
    assert result["freshness_points"] == 20 * freshness
    assert result["score"] == pytest.approx(
        50 * similarity + 20 * freshness + 30 * positive - 30 * negative
    )
