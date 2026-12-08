import sqlite3

from rooms_api.domain.rooms import DuplicateRoomNameError, NewRoom, Room
from rooms_api.storage.database import Database


class SqliteRoomRepository:
    def __init__(self, database: Database) -> None:
        self._database = database

    def add(self, room: NewRoom) -> Room:
        try:
            with self._database.connect() as connection, connection:
                (room_id,) = connection.execute(
                    "INSERT INTO rooms (name, name_key, capacity) VALUES (?, ?, ?) RETURNING id",
                    (room.name, room.name_key, room.capacity),
                ).fetchone()
        except sqlite3.IntegrityError as error:
            # The unique name_key is the only constraint a valid room can break.
            raise DuplicateRoomNameError from error
        return Room(id=room_id, name=room.name, capacity=room.capacity)

    def exists(self, room_id: int) -> bool:
        with self._database.connect() as connection:
            try:
                row = connection.execute("SELECT 1 FROM rooms WHERE id = ?", (room_id,)).fetchone()
            except OverflowError:
                # SQLite cannot hold the id, so no room has it.
                return False
        return row is not None
