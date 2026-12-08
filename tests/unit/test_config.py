from pathlib import Path

import pytest

from rooms_api.config import MissingSettingError, Settings


def test_reads_the_database_path() -> None:
    settings = Settings.from_env({"DATABASE_PATH": "data/rooms.db"})

    assert settings.database_path == Path("data/rooms.db")


@pytest.mark.parametrize("env", [{}, {"DATABASE_PATH": ""}, {"DATABASE_PATH": "   "}])
def test_rejects_a_missing_database_path(env: dict[str, str]) -> None:
    with pytest.raises(MissingSettingError, match=r"^Missing required setting: DATABASE_PATH$"):
        Settings.from_env(env)
