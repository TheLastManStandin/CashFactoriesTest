from contextlib import closing

import numpy as np
from app.config import Settings
from app.db import connect, migrate
from app.recommendations.vectors import Vectors, lexical


def test_lexical():
    assert not lexical(["", ""]).any()
    assert (
        lexical(["космос", "космический", "теннис"])[0]
        @ lexical(["космос", "космический", "теннис"])[1]
        > 0
    )


def test_recovery(tmp_path):
    settings = Settings(data=tmp_path, recommender="auto")
    migrate(settings)
    vectors = Vectors(settings)
    calls = []

    def broken(batch):
        raise OSError("offline")

    vectors.encode = broken
    with closing(connect(settings)) as db:
        texts = ["Космос", "Луна"]
        assert vectors.similarities(db, texts)[0] == "lexical"
        with vectors.lock:
            assert vectors.retry > 0

        def encode(batch):
            calls.extend(batch)
            return np.eye(len(batch), 384, dtype=np.float32)

        vectors.encode = encode
        vectors.retry = 0
        assert vectors.similarities(db, texts)[0] == "lexical"
        with vectors.lock:
            assert vectors.similarities(db, texts)[0] == "semantic"
        assert calls == texts
        assert vectors.similarities(db, ["Марс", "Луна"])[0] == "lexical"
        with vectors.lock:
            assert calls == texts + ["Марс"]
