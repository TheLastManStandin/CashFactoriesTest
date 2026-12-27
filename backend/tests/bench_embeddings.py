"""Run from backend with .venv/bin/python -m tests.bench_embeddings."""

import platform
import resource
from pathlib import Path
from time import perf_counter

from app.config import Settings
from app.recommendations.vectors import MODEL, REVISION, lexical, load_model

triples = [
    ("космос", "астрономы открыли далёкую планету", "завершился турнир теннисистов"),
    (
        "спорт",
        "футбольные команды сыграли вничью",
        "телескоп сфотографировал галактику",
    ),
    ("еда", "рецепт вкусного пирога", "новый чип ускорил вычисления"),
    ("музыка", "оркестр выступил в концертном зале", "вырос урожай зерна"),
    ("животные", "ветеринары вылечили котёнка", "начался футбольный матч"),
]


def measure(encode):
    for query, match, other in triples:
        a, b, c = encode([query, match, other])
        print(query, round(float(a @ b), 4), round(float(a @ c), 4))
    for count in (50, 500):
        texts = [f"{triples[i % len(triples)][1]} · {i}" for i in range(count)]
        start = perf_counter()
        vectors = encode(texts)
        elapsed = perf_counter() - start
        print(count, round(elapsed, 3), vectors.shape)


if __name__ == "__main__":
    print(MODEL, REVISION, platform.machine())
    print(
        next(
            (
                s
                for s in Path("/proc/cpuinfo").read_text().splitlines()
                if s.startswith("model name")
            ),
            "CPU",
        )
    )
    start = perf_counter()
    model = load_model(Settings(), local=True)
    print("cold", round(perf_counter() - start, 3))
    measure(
        lambda texts: model.encode(
            texts, batch_size=32, normalize_embeddings=True, show_progress_bar=False
        )
    )
    print("peak KiB", resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    measure(lexical)
    from contextlib import closing
    from tempfile import TemporaryDirectory

    from app.db import connect, migrate
    from app.recommendations.vectors import Vectors

    with TemporaryDirectory() as data:
        settings = Settings(data=data, recommender="auto")
        migrate(settings)
        service = Vectors(settings)
        service.model = model
        texts = [f"{triples[i % len(triples)][1]} · {i}" for i in range(500)]
        with closing(connect(settings)) as db:
            service.similarities(db, texts)
            with service.lock:
                start = perf_counter()
                mode, scores = service.similarities(db, texts)
                print("cache", mode, scores.shape, round(perf_counter() - start, 4))
                assert mode == "semantic"
