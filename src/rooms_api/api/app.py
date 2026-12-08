from collections.abc import Callable

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from rooms_api.api.health import health_router
from rooms_api.api.rooms import rooms_router
from rooms_api.domain.bookings import (
    BookingNotFoundError,
    BookingOverlapError,
    BookingStartedError,
    InvalidBookingError,
)
from rooms_api.domain.rooms import DuplicateRoomNameError, RoomNotFoundError
from rooms_api.services.rooms import RoomService

INTERNAL_ERROR_BODY = {"detail": "Internal server error"}


async def _internal_error(_request: Request, _error: Exception) -> JSONResponse:
    # The client never sees the cause: the server log already records the traceback.
    return JSONResponse(status_code=500, content=INTERNAL_ERROR_BODY)


async def _room_not_found(_request: Request, _error: Exception) -> JSONResponse:
    return JSONResponse(status_code=404, content={"detail": "Room not found"})


async def _duplicate_room_name(_request: Request, _error: Exception) -> JSONResponse:
    return JSONResponse(status_code=409, content={"detail": "A room with this name already exists"})


async def _invalid_booking(_request: Request, error: Exception) -> JSONResponse:
    # Answered in the format of every other 422 of the API.
    return JSONResponse(
        status_code=422,
        content={"detail": [{"type": "value_error", "loc": ["body"], "msg": str(error)}]},
    )


async def _booking_overlap(_request: Request, _error: Exception) -> JSONResponse:
    return JSONResponse(
        status_code=409, content={"detail": "The room is already booked for this time slot"}
    )


async def _booking_not_found(_request: Request, _error: Exception) -> JSONResponse:
    return JSONResponse(status_code=404, content={"detail": "Booking not found"})


async def _booking_started(_request: Request, _error: Exception) -> JSONResponse:
    return JSONResponse(
        status_code=409,
        content={"detail": "A booking cannot be cancelled once it has started"},
    )


def create_app(check_database: Callable[[], None], rooms: RoomService) -> FastAPI:
    app = FastAPI(title="Rooms API")
    app.add_exception_handler(Exception, _internal_error)
    app.add_exception_handler(RoomNotFoundError, _room_not_found)
    app.add_exception_handler(DuplicateRoomNameError, _duplicate_room_name)
    app.add_exception_handler(InvalidBookingError, _invalid_booking)
    app.add_exception_handler(BookingOverlapError, _booking_overlap)
    app.add_exception_handler(BookingNotFoundError, _booking_not_found)
    app.add_exception_handler(BookingStartedError, _booking_started)
    app.include_router(health_router(check_database))
    app.include_router(rooms_router(rooms))
    return app
