from dataclasses import dataclass

from rooms_api.domain.times import TimeSlot


@dataclass(frozen=True)
class Booking:
    id: int
    room_id: int
    slot: TimeSlot
