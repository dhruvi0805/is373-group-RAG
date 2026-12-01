"""Settings read from the environment, with safe local defaults."""

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    database: Path
    host: str

    @classmethod
    def load(cls):
        return cls(
            database=Path(os.environ.get("APP_DATABASE", "runtime/reference.sqlite3")),
            host=os.environ.get("APP_HOST", "localhost"),
        )
