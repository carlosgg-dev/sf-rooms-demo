from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path


class MissingSettingError(Exception):
    def __init__(self, name: str) -> None:
        super().__init__(f"Missing required setting: {name}")


@dataclass(frozen=True)
class Settings:
    database_path: Path

    @classmethod
    def from_env(cls, env: Mapping[str, str]) -> Settings:
        database_path = env.get("DATABASE_PATH", "").strip()
        if not database_path:
            raise MissingSettingError("DATABASE_PATH")
        return cls(database_path=Path(database_path))
