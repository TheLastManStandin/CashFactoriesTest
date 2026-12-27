import hashlib
import json
from contextlib import closing
from threading import Lock
from time import monotonic

import numpy as np

from ..db import connect

MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
REVISION = "e8f8c211226b894fcb81acc59f3b34ba3efd5f42"
DIM = 384


def load_model(settings, local=False):
    import torch
    from sentence_transformers import SentenceTransformer

    torch.set_num_threads(2)
    return SentenceTransformer(
        MODEL,
        revision=REVISION,
        device="cpu",
        cache_folder=str(settings.models / "hub"),
        local_files_only=local,
        trust_remote_code=False,
        model_kwargs={"use_safetensors": True},
    )


def lexical(texts, corpus=None):
    from sklearn.feature_extraction.text import TfidfVectorizer

    vectorizer = TfidfVectorizer(
        analyzer="char_wb", ngram_range=(3, 5), dtype=np.float32
    )
    try:
        if corpus is None:
            return vectorizer.fit_transform(texts).toarray()
        # Словарь и IDF зависят от импорта, а не от текущих реакций.
        vectorizer.fit(corpus)
        return vectorizer.transform(texts)
    except ValueError:
        return np.zeros((len(texts), 1), dtype=np.float32)


def stored_texts(db):
    for row in db.execute("SELECT title,description FROM article ORDER BY id"):
        yield row[0] + " " + (row[1] or "")[:500]
    for row in db.execute("SELECT label,keywords FROM interest ORDER BY id"):
        yield row[0] + " " + row[1]


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def cached(db, keys):
    if not keys:
        return {}
    rows = db.execute(
        """SELECT text_hash,vector FROM embedding WHERE model=? AND revision=?
        AND dimensions=? AND text_hash IN (SELECT value FROM json_each(?))""",
        (MODEL, REVISION, DIM, json.dumps(keys)),
    )
    result = {}
    for key, blob in rows:
        vector = np.frombuffer(blob, dtype="<f4")
        if np.isfinite(vector).all() and abs(np.linalg.norm(vector) - 1) < 1e-4:
            result[key] = vector
    return result


class Vectors:
    def __init__(self, settings):
        self.settings = settings
        self.mode = "lexical"
        self.model = None
        self.retry = 0
        self.lock = Lock()
        self.stopped = False

    def encode(self, texts):
        if not self.model:
            self.model = load_model(self.settings)
        return self.model.encode(
            texts, normalize_embeddings=True, batch_size=32, show_progress_bar=False
        )

    def prepare(self, missing):
        try:
            records = list(missing.items())
            for start in range(0, len(records), 32):
                if self.stopped:
                    return
                batch = records[start : start + 32]
                matrix = self.encode([text for _, text in batch])
                if matrix.shape != (len(batch), DIM) or not np.isfinite(matrix).all():
                    raise ValueError("Повреждённые векторы")
                with closing(connect(self.settings)) as db, db:
                    db.executemany(
                        "INSERT OR REPLACE INTO embedding VALUES(?,?,?,?,?)",
                        [
                            (MODEL, REVISION, key, DIM, row.astype("<f4").tobytes())
                            for (key, _), row in zip(batch, matrix)
                        ],
                    )
        except Exception:
            self.model = None
            self.mode = "lexical"
            self.retry = monotonic() + 60
        finally:
            self.lock.release()

    def similarities(self, db, texts):
        if self.settings.recommender == "auto" and texts:
            keys = [digest(text) for text in texts]
            found = cached(db, keys)
            missing = {key: text for key, text in zip(keys, texts) if key not in found}
            if not missing:
                self.mode = "semantic"
                vectors = np.stack([found[key] for key in keys])
                return "semantic", np.clip(vectors @ vectors.T, 0, 1)
            if (
                not self.stopped
                and monotonic() >= self.retry
                and self.lock.acquire(False)
            ):
                from threading import Thread

                Thread(target=self.prepare, args=(missing,), daemon=True).start()
        self.mode = "lexical"
        # Корпус включает архив и все темы. Матрица сходства нужна только для
        # текущей выдачи, тем и активных сигналов.
        matrix = lexical(texts, stored_texts(db))
        product = matrix @ matrix.T
        return "lexical", np.clip(
            product.toarray() if hasattr(product, "toarray") else product, 0, 1
        )
