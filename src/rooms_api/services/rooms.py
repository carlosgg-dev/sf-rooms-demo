from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Protocol

from rooms_api.domain.bookings import Booking, BookingNotFoundError, NewBooking, require_bookable
from rooms_api.domain.rooms import NewRoom, Room, RoomNotFoundError
from rooms_api.domain.times import TimeSlot

type Clock = Callable[[], datetime]


class RoomRepository(Protocol):
    def add(self, room: NewRoom) -> Room: ...

    def exists(self, room_id: int) -> bool: ...


class BookingRepository(Protocol):
    """Every method treats a booking expired at `now` as absent."""

    def add(self, booking: NewBooking, now: datetime) -> Booking:
        """Raises BookingOverlapError when the slot overlaps another booking of the room.

        Deletes the bookings of the room expired at `now`: the one method that removes them.
        """
        ...

    def of_room(self, room_id: int, now: datetime) -> list[Booking]: ...

    def find(self, room_id: int, booking_id: int, now: datetime) -> Booking | None: ...

    def confirm(self, room_id: int, booking_id: int, now: datetime) -> Booking | None: ...

    def remove(self, booking_id: int, now: datetime) -> None:
        """Raises BookingNotFoundError when no booking has the id."""
        ...


class RoomService:
    def __init__(
        self,
        rooms: RoomRepository,
        bookings: BookingRepository,
        clock: Clock,
        booking_expiry: timedelta,
    ) -> None:
        self._rooms = rooms
        self._bookings = bookings
        self._clock = clock
        self._booking_expiry = booking_expiry

    def create_room(self, room: NewRoom) -> Room:
        return self._rooms.add(room)

    def book(self, room_id: int, slot: TimeSlot) -> Booking:
        now = self._now()
        require_bookable(slot, now)
        self._require_room(room_id)
        booking = NewBooking.create(room_id, slot, now, self._booking_expiry)
        return self._bookings.add(booking, now)

    def bookings_of(self, room_id: int) -> list[Booking]:
        self._require_room(room_id)
        return self._bookings.of_room(room_id, self._now())

    def confirm(self, room_id: int, booking_id: int) -> Booking:
        self._require_room(room_id)
        booking = self._bookings.confirm(room_id, booking_id, self._now())
        if booking is None:
            raise BookingNotFoundError
        return booking

    def cancel(self, room_id: int, booking_id: int) -> None:
        self._require_room(room_id)
        now = self._now()
        booking = self._bookings.find(room_id, booking_id, now)
        if booking is None:
            raise BookingNotFoundError
        booking.require_cancellable(now)
        self._bookings.remove(booking.id, now)

    def _now(self) -> datetime:
        # Every time of the API counts to the second, and so does the current time.
        return self._clock().replace(microsecond=0)

    def _require_room(self, room_id: int) -> None:
        if not self._rooms.exists(room_id):
            raise RoomNotFoundError
