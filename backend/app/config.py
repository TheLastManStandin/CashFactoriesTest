import os
from datetime import datetime
from pathlib import Path
from typing import Literal

from pydantic import BaseModel


class Settings(BaseModel, validate_default=True):
    data: Path = Path(os.getenv("DATA_DIR", "data"))
    models: Path = Path(os.getenv("MODEL_DIR", "models"))
    mode: Literal["live", "demo"] = os.getenv("NEWS_MODE", "live")
    recommender: Literal["auto", "lexical"] = os.getenv("RECOMMENDER", "auto")
    now: datetime | None = os.getenv("NOW_UTC")
