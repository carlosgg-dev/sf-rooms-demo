from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from rooms_api.domain.times import TimeSlot

MAX_DURATION = timedelta(hours=8)
LATEST_TIME = datetime.max.replace(microsecond=0, tzinfo=UTC)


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
class NewBooking:
    """A booking not stored yet: it is unconfirmed until its expiry time."""

    room_id: int
    slot: TimeSlot
    expires_at: datetime

    @classmethod
    def create(
        cls, room_id: int, slot: TimeSlot, made_at: datetime, expiry: timedelta
    ) -> NewBooking:
        """Expires `expiry` after it is made, or at its start if that comes first.

        A booking that starts when it is made keeps the whole `expiry` to be confirmed. An
        `expiry` that reaches past the latest time a datetime holds stops at that time.
        """
        deadline = made_at + min(expiry, LATEST_TIME - made_at)
        if slot.start != made_at:
            deadline = min(deadline, slot.start)
        return cls(room_id=room_id, slot=slot, expires_at=deadline)


@dataclass(frozen=True)
class Booking:
    id: int
    room_id: int
    slot: TimeSlot
    expires_at: datetime | None

    @property
    def confirmed(self) -> bool:
        """A confirmed booking has no expiry time: it never expires."""
        return self.expires_at is None

    def require_cancellable(self, now: datetime) -> None:
        if now >= self.slot.start:
            raise BookingStartedError
