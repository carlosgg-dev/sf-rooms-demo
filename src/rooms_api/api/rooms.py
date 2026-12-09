from typing import Annotated, Self

from fastapi import APIRouter, status
from pydantic import BaseModel, ConfigDict, Field, PrivateAttr, model_validator

from rooms_api.domain.bookings import Booking
from rooms_api.domain.rooms import NewRoom, Room
from rooms_api.domain.times import TimeSlot, format_utc_time
from rooms_api.services.rooms import RoomService

# The largest integer SQLite stores: a larger one would fail the request with a 500.
LARGEST_STORED_INTEGER = 2**63 - 1


class RoomRequest(BaseModel):
    model_config = ConfigDict(json_schema_extra={"examples": [{"name": "Room A", "capacity": 8}]})

    name: str
    capacity: Annotated[int, Field(le=LARGEST_STORED_INTEGER)]
    _room: NewRoom = PrivateAttr()

    @model_validator(mode="after")
    def _apply_room_rules(self) -> Self:
        # A broken rule raises a ValueError, which FastAPI answers as a 422.
        self._room = NewRoom.create(self.name, self.capacity)
        return self

    @property
    def room(self) -> NewRoom:
        return self._room


class RoomResponse(BaseModel):
    id: int
    name: str
    capacity: int

    @classmethod
    def of(cls, room: Room) -> RoomResponse:
        return cls(id=room.id, name=room.name, capacity=room.capacity)


class BookingRequest(BaseModel):
    # Far in the future: a request built from it, such as the internal-errors gate sends, must not
    # be rejected as a booking in the past.
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [{"start": "2099-03-01T10:00:00Z", "end": "2099-03-01T11:00:00Z"}]
        }
    )

    start: str
    end: str
    _slot: TimeSlot = PrivateAttr()

    @model_validator(mode="after")
    def _apply_slot_rules(self) -> Self:
        self._slot = TimeSlot.from_text(self.start, self.end)
        return self

    @property
    def slot(self) -> TimeSlot:
        return self._slot


class BookingResponse(BaseModel):
    id: int
    room_id: int
    start: str
    end: str
    confirmed: bool
    expires_at: str | None

    @classmethod
    def of(cls, booking: Booking) -> BookingResponse:
        return cls(
            id=booking.id,
            room_id=booking.room_id,
            start=format_utc_time(booking.slot.start),
            end=format_utc_time(booking.slot.end),
            confirmed=booking.confirmed,
            expires_at=None if booking.expires_at is None else format_utc_time(booking.expires_at),
        )


def rooms_router(service: RoomService) -> APIRouter:
    router = APIRouter(prefix="/rooms")

    @router.post("", status_code=status.HTTP_201_CREATED)
    def create_room(request: RoomRequest) -> RoomResponse:
        return RoomResponse.of(service.create_room(request.room))

    @router.post("/{room_id}/bookings", status_code=status.HTTP_201_CREATED)
    def book_room(room_id: int, request: BookingRequest) -> BookingResponse:
        return BookingResponse.of(service.book(room_id, request.slot))

    @router.get("/{room_id}/bookings")
    def list_bookings(room_id: int) -> list[BookingResponse]:
        return [BookingResponse.of(booking) for booking in service.bookings_of(room_id)]

    @router.post("/{room_id}/bookings/{booking_id}/confirmation")
    def confirm_booking(room_id: int, booking_id: int) -> BookingResponse:
        return BookingResponse.of(service.confirm(room_id, booking_id))

    @router.delete("/{room_id}/bookings/{booking_id}", status_code=status.HTTP_204_NO_CONTENT)
    def cancel_booking(room_id: int, booking_id: int) -> None:
        service.cancel(room_id, booking_id)

    return router
