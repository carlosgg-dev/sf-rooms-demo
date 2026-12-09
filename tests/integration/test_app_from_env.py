from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from rooms_api.config import MissingSettingError
from rooms_api.main import app_from_env


def test_serves_health_over_the_configured_database(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    database_path = tmp_path / "rooms.db"
    monkeypatch.setenv("DATABASE_PATH", str(database_path))
    monkeypatch.setenv("BOOKING_EXPIRY_MINUTES", "15")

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
    monkeypatch.setenv("BOOKING_EXPIRY_MINUTES", "15")
    client = TestClient(app_from_env())
    room_id = client.post("/rooms", json={"name": "Room A", "capacity": 8}).json()["id"]

    response = client.post(f"/rooms/{room_id}/bookings", json={"start": start, "end": end})

    assert response.status_code == status


def test_does_not_start_without_the_booking_expiry(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "rooms.db"))
    monkeypatch.delenv("BOOKING_EXPIRY_MINUTES", raising=False)

    with pytest.raises(MissingSettingError, match="BOOKING_EXPIRY_MINUTES"):
        app_from_env()
