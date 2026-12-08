from rooms_api.domain.bookings import Booking
from rooms_api.domain.times import TimeSlot, format_utc_time
from rooms_api.storage.database import Database


class SqliteBookingRepository:
    def __init__(self, database: Database) -> None:
        self._database = database

    def add(self, room_id: int, slot: TimeSlot) -> Booking:
        with self._database.connect() as connection, connection:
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
