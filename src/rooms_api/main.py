import os
from datetime import UTC, datetime

from fastapi import FastAPI

from rooms_api.api.app import create_app
from rooms_api.config import Settings
from rooms_api.services.rooms import Clock, RoomService
from rooms_api.storage.bookings import SqliteBookingRepository
from rooms_api.storage.database import Database
from rooms_api.storage.rooms import SqliteRoomRepository


def system_clock() -> datetime:
    return datetime.now(UTC)


def app_from_env(clock: Clock = system_clock) -> FastAPI:
    return app_from_settings(Settings.from_env(os.environ), clock)


def app_from_settings(settings: Settings, clock: Clock) -> FastAPI:
    database = Database(settings.database_path)
    database.create_schema()
    rooms = RoomService(
        SqliteRoomRepository(database),
        SqliteBookingRepository(database),
        clock,
        settings.booking_expiry,
    )
    return create_app(check_database=database.ping, rooms=rooms)
