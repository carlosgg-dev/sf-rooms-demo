from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from rooms_api.main import app_from_env


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    """The real app over a fresh database of its own, one per scenario."""
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "rooms.db"))
    with TestClient(app_from_env()) as test_client:
        yield test_client
