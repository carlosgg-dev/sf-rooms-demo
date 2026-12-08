from typing import Protocol

from rooms_api.domain.bookings import Booking
from rooms_api.domain.rooms import NewRoom, Room, RoomNotFoundError
from rooms_api.domain.times import TimeSlot


class RoomRepository(Protocol):
    def add(self, room: NewRoom) -> Room: ...

    def exists(self, room_id: int) -> bool: ...


class BookingRepository(Protocol):
    def add(self, room_id: int, slot: TimeSlot) -> Booking: ...

    def of_room(self, room_id: int) -> list[Booking]: ...


class RoomService:
    def __init__(self, rooms: RoomRepository, bookings: BookingRepository) -> None:
        self._rooms = rooms
        self._bookings = bookings

    def create_room(self, room: NewRoom) -> Room:
        return self._rooms.add(room)

    def book(self, room_id: int, slot: TimeSlot) -> Booking:
        self._require_room(room_id)
        return self._bookings.add(room_id, slot)

    def bookings_of(self, room_id: int) -> list[Booking]:
        self._require_room(room_id)
        return self._bookings.of_room(room_id)

    def _require_room(self, room_id: int) -> None:
        if not self._rooms.exists(room_id):
            raise RoomNotFoundError
