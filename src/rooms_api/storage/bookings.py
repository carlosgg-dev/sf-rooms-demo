from rooms_api.domain.bookings import Booking, BookingNotFoundError, BookingOverlapError
from rooms_api.domain.times import TimeSlot, format_utc_time
from rooms_api.storage.database import Database


class SqliteBookingRepository:
    def __init__(self, database: Database) -> None:
        self._database = database

    def add(self, room_id: int, slot: TimeSlot) -> Booking:
        """Stores the booking unless it overlaps another booking of its room."""
        with self._database.connect() as connection, connection:
            # Holds the write lock from the overlap check to the insert, so two concurrent
            # requests for overlapping slots cannot both pass the check.
            connection.execute("BEGIN IMMEDIATE")
            rows = connection.execute(
                "SELECT starts_at, ends_at FROM bookings WHERE room_id = ?", (room_id,)
            ).fetchall()
            if any(slot.overlaps(TimeSlot.from_text(start, end)) for start, end in rows):
                raise BookingOverlapError
            (booking_id,) = connection.execute(
                "INSERT INTO bookings (room_id, starts_at, ends_at) VALUES (?, ?, ?) RETURNING id",
                (room_id, format_utc_time(slot.start), format_utc_time(slot.end)),
            ).fetchone()
        return Booking(id=booking_id, room_id=room_id, slot=slot)

    def of_room(self, room_id: int) -> list[Booking]:
        with self._database.connect() as connection:
            rows = connection.execute(
                # The fixed text form of the times sorts in time order.
                "SELECT id, starts_at, ends_at FROM bookings WHERE room_id = ? ORDER BY starts_at",
                (room_id,),
            ).fetchall()
        return [
            Booking(id=booking_id, room_id=room_id, slot=TimeSlot.from_text(start, end))
            for booking_id, start, end in rows
        ]

    def find(self, room_id: int, booking_id: int) -> Booking | None:
        with self._database.connect() as connection:
            try:
                row = connection.execute(
                    "SELECT starts_at, ends_at FROM bookings WHERE id = ? AND room_id = ?",
                    (booking_id, room_id),
                ).fetchone()
            except OverflowError:
                # SQLite cannot hold the id, so no booking has it.
                return None
        if row is None:
            return None
        return Booking(id=booking_id, room_id=room_id, slot=TimeSlot.from_text(*row))

    def remove(self, booking_id: int) -> None:
        """Deletes the booking unless a concurrent cancellation already deleted it."""
        with self._database.connect() as connection, connection:
            deleted = connection.execute("DELETE FROM bookings WHERE id = ?", (booking_id,))
        if deleted.rowcount == 0:
            raise BookingNotFoundError
