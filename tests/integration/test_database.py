import sqlite3
from pathlib import Path

import pytest

from rooms_api.storage.database import Database


def test_creates_the_database_file_in_a_missing_folder(tmp_path: Path) -> None:
    path = tmp_path / "nested" / "folder" / "rooms.db"

    Database(path).ping()

    assert path.is_file()


def test_opens_an_existing_database(tmp_path: Path) -> None:
    database = Database(tmp_path / "rooms.db")
    database.ping()

    database.ping()


def test_enforces_foreign_keys(tmp_path: Path) -> None:
    with Database(tmp_path / "rooms.db").connect() as connection:
        (enabled,) = connection.execute("PRAGMA foreign_keys").fetchone()

    assert enabled == 1


def test_ping_fails_on_a_file_that_is_not_a_database(tmp_path: Path) -> None:
    path = tmp_path / "rooms.db"
    path.write_bytes(b"not a SQLite database" * 64)

    with pytest.raises(sqlite3.DatabaseError):
        Database(path).ping()
