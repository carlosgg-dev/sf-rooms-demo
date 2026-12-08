from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from rooms_api.main import app_from_env


def test_serves_health_over_the_configured_database(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    database_path = tmp_path / "rooms.db"
    monkeypatch.setenv("DATABASE_PATH", str(database_path))

    response = TestClient(app_from_env()).get("/health")

    assert response.status_code == 200
    assert database_path.is_file()
