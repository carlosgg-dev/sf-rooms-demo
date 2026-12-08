from dataclasses import dataclass

MIN_CAPACITY = 1
MAX_NAME_LENGTH = 100


class InvalidRoomError(ValueError):
    pass


class DuplicateRoomNameError(Exception):
    pass


class RoomNotFoundError(Exception):
    pass


@dataclass(frozen=True)
class NewRoom:
    name: str
    capacity: int

    @classmethod
    def create(cls, name: str, capacity: int) -> NewRoom:
        trimmed = name.strip()
        if not trimmed:
            raise InvalidRoomError("A room name cannot be blank")
        if len(trimmed) > MAX_NAME_LENGTH:
            raise InvalidRoomError(
                f"A room name cannot be longer than {MAX_NAME_LENGTH} characters"
            )
        if capacity < MIN_CAPACITY:
            raise InvalidRoomError(f"A room capacity must be at least {MIN_CAPACITY}")
        return cls(name=trimmed, capacity=capacity)

    @property
    def name_key(self) -> str:
        """Two rooms whose names share this key clash: case and surrounding spaces do not count."""
        return self.name.casefold()


@dataclass(frozen=True)
class Room:
    id: int
    name: str
    capacity: int
