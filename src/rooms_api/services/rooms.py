from collections.abc import Callable
from datetime import datetime
from typing import Protocol

from rooms_api.domain.bookings import Booking, BookingNotFoundError, require_bookable
from rooms_api.domain.rooms import NewRoom, Room, RoomNotFoundError
from rooms_api.domain.times import TimeSlot

type Clock = Callable[[], datetime]


class RoomRepository(Protocol):
    def add(self, room: NewRoom) -> Room: ...

    def exists(self, room_id: int) -> bool: ...


class BookingRepository(Protocol):
    def add(self, room_id: int, slot: TimeSlot) -> Booking:
        """Raises BookingOverlapError when the slot overlaps another booking of the room."""
        ...

    def of_room(self, room_id: int) -> list[Booking]: ...

    def find(self, room_id: int, booking_id: int) -> Booking | None: ...

    def remove(self, booking_id: int) -> None:
        """Raises BookingNotFoundError when no booking has the id."""
        ...


class RoomService:
    def __init__(self, rooms: RoomRepository, bookings: BookingRepository, clock: Clock) -> None:
        self._rooms = rooms
        self._bookings = bookings
        self._clock = clock

    def create_room(self, room: NewRoom) -> Room:
        return self._rooms.add(room)

    def book(self, room_id: int, slot: TimeSlot) -> Booking:
        require_bookable(slot, self._clock())
        self._require_room(room_id)
        return self._bookings.add(room_id, slot)

    def bookings_of(self, room_id: int) -> list[Booking]:
        self._require_room(room_id)
        return self._bookings.of_room(room_id)

    def cancel(self, room_id: int, booking_id: int) -> None:
        self._require_room(room_id)
        booking = self._bookings.find(room_id, booking_id)
        if booking is None:
            raise BookingNotFoundError
        booking.require_cancellable(self._clock())
        self._bookings.remove(booking.id)

    def _require_room(self, room_id: int) -> None:
        if not self._rooms.exists(room_id):
            raise RoomNotFoundError
