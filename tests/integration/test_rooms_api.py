from datetime import UTC, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from rooms_api.main import app_from_env

LARGEST_STORED_INTEGER = 2**63 - 1
ROOM_NOT_FOUND = {"detail": "Room not found"}
NOW = datetime(2027, 3, 1, 8, tzinfo=UTC)


def _fixed_clock() -> datetime:
    return NOW


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "rooms.db"))
    monkeypatch.setenv("BOOKING_EXPIRY_MINUTES", "15")
    return TestClient(app_from_env(clock=_fixed_clock))


def _create_room(client: TestClient) -> int:
    response = client.post("/rooms", json={"name": "Room A", "capacity": 8})
    assert response.status_code == 201
    room_id: int = response.json()["id"]
    return room_id


@pytest.mark.parametrize(
    "slot",
    [
        {"start": "2027-03-01+00:00", "end": "2027-03-02+00:00"},
        {"start": "2027-03-01+00:00", "end": "2027-03-01T10:00:00Z"},
    ],
)
def test_rejects_a_booking_whose_times_have_no_time_of_day(
    client: TestClient, slot: dict[str, str]
) -> None:
    room_id = _create_room(client)

    response = client.post(f"/rooms/{room_id}/bookings", json=slot)

    assert response.status_code == 422
    assert client.get(f"/rooms/{room_id}/bookings").json() == []


def test_stores_the_largest_capacity_the_database_holds(client: TestClient) -> None:
    response = client.post("/rooms", json={"name": "Hall", "capacity": LARGEST_STORED_INTEGER})

    assert response.status_code == 201
    assert response.json()["capacity"] == LARGEST_STORED_INTEGER


def test_rejects_a_capacity_beyond_what_the_database_holds(client: TestClient) -> None:
    response = client.post("/rooms", json={"name": "Hall", "capacity": LARGEST_STORED_INTEGER + 1})

    assert response.status_code == 422


@pytest.mark.parametrize("room_id", [10**20, -(10**20)])
def test_a_room_id_beyond_what_the_database_holds_is_not_found(
    client: TestClient, room_id: int
) -> None:
    slot = {"start": "2027-03-01T10:00:00Z", "end": "2027-03-01T11:00:00Z"}

    listing = client.get(f"/rooms/{room_id}/bookings")
    booking = client.post(f"/rooms/{room_id}/bookings", json=slot)

    assert (listing.status_code, listing.json()) == (404, ROOM_NOT_FOUND)
    assert (booking.status_code, booking.json()) == (404, ROOM_NOT_FOUND)


def test_rejects_a_booking_too_long_before_checking_the_overlap(client: TestClient) -> None:
    room_id = _create_room(client)
    slot = {"start": "2027-03-01T10:00:00Z", "end": "2027-03-01T11:00:00Z"}
    assert client.post(f"/rooms/{room_id}/bookings", json=slot).status_code == 201

    response = client.post(
        f"/rooms/{room_id}/bookings",
        json={"start": "2027-03-01T09:00:00Z", "end": "2027-03-01T17:00:01Z"},
    )

    assert response.status_code == 422
    assert response.json() == {
        "detail": [
            {
                "type": "value_error",
                "loc": ["body"],
                "msg": "A booking cannot last longer than 8 hours",
            }
        ]
    }


def test_rejects_a_booking_in_the_past_before_looking_up_the_room(client: TestClient) -> None:
    response = client.post(
        "/rooms/1/bookings", json={"start": "2027-03-01T07:00:00Z", "end": "2027-03-01T09:00:00Z"}
    )

    assert response.status_code == 422


def test_cancelling_answers_no_content(client: TestClient) -> None:
    room_id = _create_room(client)
    slot = {"start": "2027-03-01T10:00:00Z", "end": "2027-03-01T11:00:00Z"}
    booking_id = client.post(f"/rooms/{room_id}/bookings", json=slot).json()["id"]

    response = client.delete(f"/rooms/{room_id}/bookings/{booking_id}")

    assert response.status_code == 204
    assert response.content == b""


@pytest.mark.parametrize("booking_id", [10**20, -(10**20)])
def test_a_booking_id_beyond_what_the_database_holds_is_not_found(
    client: TestClient, booking_id: int
) -> None:
    room_id = _create_room(client)

    response = client.delete(f"/rooms/{room_id}/bookings/{booking_id}")

    assert (response.status_code, response.json()) == (404, {"detail": "Booking not found"})
