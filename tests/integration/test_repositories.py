import sqlite3
import threading
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from rooms_api.domain.bookings import (
    Booking,
    BookingNotFoundError,
    BookingOverlapError,
    NewBooking,
)
from rooms_api.domain.rooms import DuplicateRoomNameError, NewRoom, Room
from rooms_api.domain.times import TimeSlot
from rooms_api.storage.bookings import SqliteBookingRepository
from rooms_api.storage.database import Database
from rooms_api.storage.rooms import SqliteRoomRepository

NOW = datetime(2027, 3, 1, 8, tzinfo=UTC)
EXPIRES = NOW + timedelta(minutes=15)
SECOND = timedelta(seconds=1)


def _new(room_id: int, slot: TimeSlot, expires_at: datetime = EXPIRES) -> NewBooking:
    return NewBooking(room_id=room_id, slot=slot, expires_at=expires_at)


def _slot(start_hour: int, end_hour: int) -> TimeSlot:
    return TimeSlot(
        start=datetime(2027, 3, 1, start_hour, tzinfo=UTC),
        end=datetime(2027, 3, 1, end_hour, tzinfo=UTC),
    )


class _SignallingDatabase(Database):
    """Signals once a connection runs its first statement after opening."""

    def __init__(self, path: Path) -> None:
        super().__init__(path)
        self.reached = threading.Event()

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        with super().connect() as connection:
            connection.set_trace_callback(lambda _statement: self.reached.set())
            yield connection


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
    late = bookings.add(_new(room_a, _slot(14, 15)), NOW)
    early = bookings.add(_new(room_a, _slot(9, 10)), NOW)
    bookings.add(_new(room_b, _slot(12, 13)), NOW)

    assert bookings.of_room(room_a, NOW) == [early, late]
    assert early == Booking(id=early.id, room_id=room_a, slot=_slot(9, 10), expires_at=EXPIRES)


def test_a_room_with_no_bookings_lists_none(
    rooms: SqliteRoomRepository, bookings: SqliteBookingRepository
) -> None:
    room = rooms.add(NewRoom(name="Room A", capacity=8))

    assert bookings.of_room(room.id, NOW) == []


def test_stores_times_as_utc_text_to_the_second(
    database: Database, rooms: SqliteRoomRepository, bookings: SqliteBookingRepository
) -> None:
    room = rooms.add(NewRoom(name="Room A", capacity=8))
    bookings.add(_new(room.id, _slot(9, 10)), NOW)

    with database.connect() as connection:
        stored = connection.execute(
            "SELECT starts_at, ends_at, expires_at FROM bookings"
        ).fetchall()

    assert stored == [("2027-03-01T09:00:00Z", "2027-03-01T10:00:00Z", "2027-03-01T08:15:00Z")]


def test_a_booking_needs_an_existing_room(bookings: SqliteBookingRepository) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        bookings.add(_new(1, _slot(9, 10)), NOW)


@pytest.mark.parametrize("room_id", [2**63, -(2**63) - 1])
def test_a_room_id_beyond_the_integer_range_does_not_exist(
    rooms: SqliteRoomRepository, room_id: int
) -> None:
    assert not rooms.exists(room_id)


def test_rejects_a_booking_that_overlaps_another_of_the_same_room(
    rooms: SqliteRoomRepository, bookings: SqliteBookingRepository
) -> None:
    room = rooms.add(NewRoom(name="Room A", capacity=8)).id
    kept = bookings.add(_new(room, _slot(10, 11)), NOW)

    with pytest.raises(BookingOverlapError):
        bookings.add(_new(room, _slot(9, 12)), NOW)

    assert bookings.of_room(room, NOW) == [kept]


def test_books_the_slot_of_another_room_and_back_to_back_slots(
    rooms: SqliteRoomRepository, bookings: SqliteBookingRepository
) -> None:
    room_a = rooms.add(NewRoom(name="Room A", capacity=8)).id
    room_b = rooms.add(NewRoom(name="Room B", capacity=4)).id
    bookings.add(_new(room_a, _slot(10, 11)), NOW)

    bookings.add(_new(room_b, _slot(10, 11)), NOW)
    bookings.add(_new(room_a, _slot(11, 12)), NOW)
    bookings.add(_new(room_a, _slot(9, 10)), NOW)

    assert len(bookings.of_room(room_a, NOW)) == 3


def test_checks_the_overlap_after_a_concurrent_booking_is_stored(
    tmp_path: Path, database: Database, rooms: SqliteRoomRepository
) -> None:
    room = rooms.add(NewRoom(name="Room A", capacity=8)).id
    signalling = _SignallingDatabase(tmp_path / "rooms.db")
    bookings = SqliteBookingRepository(signalling)
    with database.connect() as other, ThreadPoolExecutor(max_workers=1) as pool:
        other.execute("BEGIN IMMEDIATE")
        other.execute(
            "INSERT INTO bookings (room_id, starts_at, ends_at) VALUES (?, ?, ?)",
            (room, "2027-03-01T10:00:00Z", "2027-03-01T11:00:00Z"),
        )
        pending = pool.submit(bookings.add, _new(room, _slot(10, 11)), NOW)
        # The trace fires as the concurrent request starts its first statement, before it takes
        # or waits for a lock, so it reaches the database while the first one still writes.
        assert signalling.reached.wait(timeout=5)
        other.commit()

        with pytest.raises(BookingOverlapError):
            pending.result()


def test_finds_a_booking_of_a_room(
    rooms: SqliteRoomRepository, bookings: SqliteBookingRepository
) -> None:
    room = rooms.add(NewRoom(name="Room A", capacity=8)).id
    booking = bookings.add(_new(room, _slot(10, 11)), NOW)

    assert bookings.find(room, booking.id, NOW) == booking


def test_finds_no_booking_through_another_room_or_an_unknown_id(
    rooms: SqliteRoomRepository, bookings: SqliteBookingRepository
) -> None:
    room_a = rooms.add(NewRoom(name="Room A", capacity=8)).id
    room_b = rooms.add(NewRoom(name="Room B", capacity=4)).id
    booking = bookings.add(_new(room_a, _slot(10, 11)), NOW)

    assert bookings.find(room_b, booking.id, NOW) is None
    assert bookings.find(room_a, booking.id + 1, NOW) is None


@pytest.mark.parametrize("booking_id", [2**63, -(2**63) - 1])
def test_a_booking_id_beyond_the_integer_range_is_not_found(
    rooms: SqliteRoomRepository, bookings: SqliteBookingRepository, booking_id: int
) -> None:
    room = rooms.add(NewRoom(name="Room A", capacity=8)).id

    assert bookings.find(room, booking_id, NOW) is None


def test_removes_only_the_given_booking(
    rooms: SqliteRoomRepository, bookings: SqliteBookingRepository
) -> None:
    room = rooms.add(NewRoom(name="Room A", capacity=8)).id
    removed = bookings.add(_new(room, _slot(10, 11)), NOW)
    kept = bookings.add(_new(room, _slot(12, 13)), NOW)

    bookings.remove(removed.id, NOW)

    assert bookings.of_room(room, NOW) == [kept]


def test_never_gives_the_id_of_a_removed_booking_to_a_new_one(
    rooms: SqliteRoomRepository, bookings: SqliteBookingRepository
) -> None:
    room = rooms.add(NewRoom(name="Room A", capacity=8)).id
    removed = bookings.add(_new(room, _slot(10, 11)), NOW)
    bookings.remove(removed.id, NOW)

    assert bookings.add(_new(room, _slot(10, 11)), NOW).id != removed.id


def test_removing_a_booking_already_removed_finds_none(
    rooms: SqliteRoomRepository, bookings: SqliteBookingRepository
) -> None:
    room = rooms.add(NewRoom(name="Room A", capacity=8)).id
    booking = bookings.add(_new(room, _slot(10, 11)), NOW)
    bookings.remove(booking.id, NOW)

    with pytest.raises(BookingNotFoundError):
        bookings.remove(booking.id, NOW)


def test_a_booking_is_absent_from_its_expiry_time_on(
    rooms: SqliteRoomRepository, bookings: SqliteBookingRepository
) -> None:
    room = rooms.add(NewRoom(name="Room A", capacity=8)).id
    booking = bookings.add(_new(room, _slot(10, 11)), NOW)

    assert bookings.of_room(room, EXPIRES - SECOND) == [booking]
    assert bookings.find(room, booking.id, EXPIRES - SECOND) == booking
    assert bookings.of_room(room, EXPIRES) == []
    assert bookings.find(room, booking.id, EXPIRES) is None
    assert bookings.confirm(room, booking.id, EXPIRES) is None
    with pytest.raises(BookingNotFoundError):
        bookings.remove(booking.id, EXPIRES)


def test_a_new_booking_takes_the_slot_of_an_expired_one_and_deletes_it(
    database: Database, rooms: SqliteRoomRepository, bookings: SqliteBookingRepository
) -> None:
    room_a = rooms.add(NewRoom(name="Room A", capacity=8)).id
    room_b = rooms.add(NewRoom(name="Room B", capacity=4)).id
    bookings.add(_new(room_a, _slot(10, 11)), NOW)
    bookings.add(_new(room_b, _slot(10, 11)), NOW)
    kept = bookings.add(_new(room_a, _slot(12, 13), EXPIRES + SECOND), NOW)

    new = bookings.add(_new(room_a, _slot(10, 11), EXPIRES + timedelta(minutes=15)), EXPIRES)

    assert bookings.of_room(room_a, EXPIRES) == [new, kept]
    with database.connect() as connection:
        stored = connection.execute("SELECT room_id FROM bookings ORDER BY id").fetchall()
    assert stored == [(room_b,), (room_a,), (room_a,)]


def test_confirms_a_booking_so_it_never_expires(
    rooms: SqliteRoomRepository, bookings: SqliteBookingRepository
) -> None:
    room = rooms.add(NewRoom(name="Room A", capacity=8)).id
    booking = bookings.add(_new(room, _slot(10, 11)), NOW)

    confirmed = bookings.confirm(room, booking.id, EXPIRES - SECOND)

    assert confirmed == Booking(id=booking.id, room_id=room, slot=_slot(10, 11), expires_at=None)
    assert bookings.of_room(room, NOW + timedelta(days=1)) == [confirmed]
    assert bookings.confirm(room, booking.id, NOW + timedelta(days=1)) == confirmed


def test_confirms_no_booking_through_another_room_or_an_unknown_id(
    rooms: SqliteRoomRepository, bookings: SqliteBookingRepository
) -> None:
    room_a = rooms.add(NewRoom(name="Room A", capacity=8)).id
    room_b = rooms.add(NewRoom(name="Room B", capacity=4)).id
    booking = bookings.add(_new(room_a, _slot(10, 11)), NOW)

    assert bookings.confirm(room_b, booking.id, NOW) is None
    assert bookings.confirm(room_a, booking.id + 1, NOW) is None
    assert bookings.of_room(room_a, NOW) == [booking]


@pytest.mark.parametrize("booking_id", [2**63, -(2**63) - 1])
def test_confirms_no_booking_with_an_id_beyond_the_integer_range(
    rooms: SqliteRoomRepository, bookings: SqliteBookingRepository, booking_id: int
) -> None:
    room = rooms.add(NewRoom(name="Room A", capacity=8)).id

    assert bookings.confirm(room, booking_id, NOW) is None
