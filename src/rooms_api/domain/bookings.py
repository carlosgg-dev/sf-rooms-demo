from dataclasses import dataclass
from datetime import datetime, timedelta

from rooms_api.domain.times import TimeSlot

MAX_DURATION = timedelta(hours=8)


class InvalidBookingError(Exception):
    pass


class BookingOverlapError(Exception):
    pass


class BookingNotFoundError(Exception):
    pass


class BookingStartedError(Exception):
    pass


def require_bookable(slot: TimeSlot, now: datetime) -> None:
    if slot.duration > MAX_DURATION:
        raise InvalidBookingError("A booking cannot last longer than 8 hours")
    if slot.start < now:
        raise InvalidBookingError("A booking cannot start before the current time")


@dataclass(frozen=True)
class Booking:
    id: int
    room_id: int
    slot: TimeSlot

    def require_cancellable(self, now: datetime) -> None:
        if now >= self.slot.start:
            raise BookingStartedError
