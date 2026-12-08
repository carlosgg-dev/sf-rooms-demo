from datetime import UTC, datetime, timedelta

import pytest

from rooms_api.domain.bookings import (
    Booking,
    BookingStartedError,
    InvalidBookingError,
    require_bookable,
)
from rooms_api.domain.times import TimeSlot

NOW = datetime(2027, 3, 1, 8, tzinfo=UTC)
TEN = datetime(2027, 3, 1, 10, tzinfo=UTC)
SECOND = timedelta(seconds=1)


def _slot(start: datetime, duration: timedelta) -> TimeSlot:
    return TimeSlot(start=start, end=start + duration)


@pytest.mark.parametrize(
    "slot",
    [_slot(TEN, timedelta(hours=8)), _slot(NOW, timedelta(hours=1))],
    ids=["exactly 8 hours", "starts at the current time"],
)
def test_accepts_a_slot_of_up_to_8_hours_from_the_current_time(slot: TimeSlot) -> None:
    require_bookable(slot, NOW)


@pytest.mark.parametrize("duration", [timedelta(hours=8) + SECOND, timedelta(days=1)])
def test_rejects_a_slot_longer_than_8_hours(duration: timedelta) -> None:
    with pytest.raises(InvalidBookingError, match=r"^A booking cannot last longer than 8 hours$"):
        require_bookable(_slot(TEN, duration), NOW)


@pytest.mark.parametrize("start", [NOW - SECOND, NOW - timedelta(days=1)])
def test_rejects_a_slot_that_starts_before_the_current_time(start: datetime) -> None:
    with pytest.raises(
        InvalidBookingError, match=r"^A booking cannot start before the current time$"
    ):
        require_bookable(_slot(start, timedelta(hours=1)), NOW)


def _booking() -> Booking:
    return Booking(id=1, room_id=1, slot=_slot(TEN, timedelta(hours=1)))


def test_a_booking_that_has_not_started_can_be_cancelled() -> None:
    _booking().require_cancellable(TEN - SECOND)


@pytest.mark.parametrize("now", [TEN, TEN + timedelta(minutes=30), TEN + timedelta(hours=2)])
def test_a_booking_that_has_started_cannot_be_cancelled(now: datetime) -> None:
    with pytest.raises(BookingStartedError):
        _booking().require_cancellable(now)
