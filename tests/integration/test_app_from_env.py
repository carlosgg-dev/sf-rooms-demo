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


@pytest.mark.parametrize(
    ("start", "end", "status"),
    [
        ("2020-03-01T10:00:00Z", "2020-03-01T11:00:00Z", 422),
        ("2099-03-01T10:00:00Z", "2099-03-01T11:00:00Z", 201),
    ],
)
def test_books_against_the_current_time_of_the_system(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, start: str, end: str, status: int
) -> None:
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "rooms.db"))
    client = TestClient(app_from_env())
    room_id = client.post("/rooms", json={"name": "Room A", "capacity": 8}).json()["id"]

    response = client.post(f"/rooms/{room_id}/bookings", json={"start": start, "end": end})

    assert response.status_code == status
