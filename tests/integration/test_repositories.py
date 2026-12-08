import sqlite3
from datetime import UTC, datetime
from pathlib import Path

import pytest

from rooms_api.domain.bookings import Booking
from rooms_api.domain.rooms import DuplicateRoomNameError, NewRoom, Room
from rooms_api.domain.times import TimeSlot
from rooms_api.storage.bookings import SqliteBookingRepository
from rooms_api.storage.database import Database
from rooms_api.storage.rooms import SqliteRoomRepository


def _slot(start_hour: int, end_hour: int) -> TimeSlot:
    return TimeSlot(
        start=datetime(2027, 3, 1, start_hour, tzinfo=UTC),
        end=datetime(2027, 3, 1, end_hour, tzinfo=UTC),
    )


@pytest.fixture
def database(tmp_path: Path) -> Database:
    database = Database(tmp_path / "rooms.db")
    database.create_schema()
    return database


@pytest.fixture
def rooms(database: Database) -> SqliteRoomRepository:
    return SqliteRoomRepository(database)


@pytest.fixture
def bookings(database: Database) -> SqliteBookingRepository:
    return SqliteBookingRepository(database)


def test_creating_the_schema_twice_keeps_the_data(
    database: Database, rooms: SqliteRoomRepository
) -> None:
    room = rooms.add(NewRoom(name="Room A", capacity=8))

    database.create_schema()

    assert rooms.exists(room.id)


def test_adds_a_room_with_a_new_id(rooms: SqliteRoomRepository) -> None:
    first = rooms.add(NewRoom(name="Room A", capacity=8))
    second = rooms.add(NewRoom(name="Room B", capacity=4))

    assert second == Room(id=second.id, name="Room B", capacity=4)
    assert second.id != first.id


def test_rejects_a_room_whose_name_matches_ignoring_case(rooms: SqliteRoomRepository) -> None:
    rooms.add(NewRoom(name="Room A", capacity=8))

    with pytest.raises(DuplicateRoomNameError):
        rooms.add(NewRoom(name="ROOM A", capacity=4))


def test_tells_whether_a_room_exists(rooms: SqliteRoomRepository) -> None:
    room = rooms.add(NewRoom(name="Room A", capacity=8))

    assert rooms.exists(room.id)
    assert not rooms.exists(room.id + 1)


def test_lists_the_bookings_of_a_room_in_order_of_start(
    rooms: SqliteRoomRepository, bookings: SqliteBookingRepository
) -> None:
    room_a = rooms.add(NewRoom(name="Room A", capacity=8)).id
    room_b = rooms.add(NewRoom(name="Room B", capacity=4)).id
    late = bookings.add(room_a, _slot(14, 15))
    early = bookings.add(room_a, _slot(9, 10))
    bookings.add(room_b, _slot(12, 13))

    assert bookings.of_room(room_a) == [early, late]
    assert early == Booking(id=early.id, room_id=room_a, slot=_slot(9, 10))


def test_a_room_with_no_bookings_lists_none(
    rooms: SqliteRoomRepository, bookings: SqliteBookingRepository
) -> None:
    room = rooms.add(NewRoom(name="Room A", capacity=8))

    assert bookings.of_room(room.id) == []


def test_stores_times_as_utc_text_to_the_second(
    database: Database, rooms: SqliteRoomRepository, bookings: SqliteBookingRepository
) -> None:
    room = rooms.add(NewRoom(name="Room A", capacity=8))
    bookings.add(room.id, _slot(9, 10))

    with database.connect() as connection:
        stored = connection.execute("SELECT starts_at, ends_at FROM bookings").fetchall()

    assert stored == [("2027-03-01T09:00:00Z", "2027-03-01T10:00:00Z")]


def test_a_booking_needs_an_existing_room(bookings: SqliteBookingRepository) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        bookings.add(1, _slot(9, 10))


@pytest.mark.parametrize("room_id", [2**63, -(2**63) - 1])
def test_a_room_id_beyond_the_integer_range_does_not_exist(
    rooms: SqliteRoomRepository, room_id: int
) -> None:
    assert not rooms.exists(room_id)
