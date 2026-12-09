import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from typing import Any

from rooms_api.domain.bookings import (
    Booking,
    BookingNotFoundError,
    BookingOverlapError,
    NewBooking,
)
from rooms_api.domain.times import TimeSlot, format_utc_time, parse_utc_time
from rooms_api.storage.database import Database


def _is_live(expires_at: str | None, now: str) -> bool:
    """The one form of the rule: a booking is live while it is confirmed or before its expiry."""
    return expires_at is None or expires_at > now


def _booking(row: tuple[Any, ...]) -> Booking:
    booking_id, room_id, start, end, expires_at = row
    return Booking(
        id=booking_id,
        room_id=room_id,
        slot=TimeSlot.from_text(start, end),
        expires_at=None if expires_at is None else parse_utc_time(expires_at),
    )


def _fetch_one(connection: sqlite3.Connection, query: str, parameters: tuple[Any, ...]) -> Any:
    try:
        return connection.execute(query, parameters).fetchone()
    except OverflowError:
        # SQLite cannot hold the id, so no booking has it.
        return None


class SqliteBookingRepository:
    """Treats a booking whose expiry time is not after the current time as absent.

    The fixed text form of the times compares in time order.
    """

    def __init__(self, database: Database) -> None:
        self._database = database

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        """A connection whose queries call `is_live(expires_at, now)`."""
        with self._database.connect() as connection:
            connection.create_function("is_live", 2, _is_live)
            yield connection

    def add(self, booking: NewBooking, now: datetime) -> Booking:
        """Stores the booking unless it overlaps another booking of its room.

        Deletes the expired bookings of the room first, so they do not count as overlapping.
        """
        with self._connect() as connection, connection:
            # Holds the write lock from the overlap check to the insert, so two concurrent
            # requests for overlapping slots cannot both pass the check.
            connection.execute("BEGIN IMMEDIATE")
            connection.execute(
                "DELETE FROM bookings WHERE room_id = ? AND NOT is_live(expires_at, ?)",
                (booking.room_id, format_utc_time(now)),
            )
            rows = connection.execute(
                "SELECT starts_at, ends_at FROM bookings WHERE room_id = ?", (booking.room_id,)
            ).fetchall()
            if any(booking.slot.overlaps(TimeSlot.from_text(start, end)) for start, end in rows):
                raise BookingOverlapError
            row = connection.execute(
                "INSERT INTO bookings (room_id, starts_at, ends_at, expires_at)"
                " VALUES (?, ?, ?, ?) RETURNING id, room_id, starts_at, ends_at, expires_at",
                (
                    booking.room_id,
                    format_utc_time(booking.slot.start),
                    format_utc_time(booking.slot.end),
                    format_utc_time(booking.expires_at),
                ),
            ).fetchone()
        return _booking(row)

    def of_room(self, room_id: int, now: datetime) -> list[Booking]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT id, room_id, starts_at, ends_at, expires_at FROM bookings"
                " WHERE room_id = ? AND is_live(expires_at, ?) ORDER BY starts_at",
                (room_id, format_utc_time(now)),
            ).fetchall()
        return [_booking(row) for row in rows]

    def find(self, room_id: int, booking_id: int, now: datetime) -> Booking | None:
        with self._connect() as connection:
            row = _fetch_one(
                connection,
                "SELECT id, room_id, starts_at, ends_at, expires_at FROM bookings"
                " WHERE id = ? AND room_id = ? AND is_live(expires_at, ?)",
                (booking_id, room_id, format_utc_time(now)),
            )
        return None if row is None else _booking(row)

    def confirm(self, room_id: int, booking_id: int, now: datetime) -> Booking | None:
        """Confirms the booking in one statement, so it cannot expire or be cancelled meanwhile."""
        with self._connect() as connection, connection:
            row = _fetch_one(
                connection,
                "UPDATE bookings SET expires_at = NULL"
                " WHERE id = ? AND room_id = ? AND is_live(expires_at, ?)"
                " RETURNING id, room_id, starts_at, ends_at, expires_at",
                (booking_id, room_id, format_utc_time(now)),
            )
        return None if row is None else _booking(row)

    def remove(self, booking_id: int, now: datetime) -> None:
        """Deletes the booking unless a concurrent request deleted it or it expired meanwhile."""
        with self._connect() as connection, connection:
            deleted = connection.execute(
                "DELETE FROM bookings WHERE id = ? AND is_live(expires_at, ?)",
                (booking_id, format_utc_time(now)),
            )
        if deleted.rowcount == 0:
            raise BookingNotFoundError
