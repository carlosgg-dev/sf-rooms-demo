from datetime import UTC, datetime, timedelta

import pytest

from rooms_api.domain.bookings import (
    Booking,
    BookingStartedError,
    InvalidBookingError,
    NewBooking,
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
    return Booking(id=1, room_id=1, slot=_slot(TEN, timedelta(hours=1)), expires_at=None)


def test_a_booking_that_has_not_started_can_be_cancelled() -> None:
    _booking().require_cancellable(TEN - SECOND)


@pytest.mark.parametrize("now", [TEN, TEN + timedelta(minutes=30), TEN + timedelta(hours=2)])
def test_a_booking_that_has_started_cannot_be_cancelled(now: datetime) -> None:
    with pytest.raises(BookingStartedError):
        _booking().require_cancellable(now)


EXPIRY = timedelta(minutes=15)


def _expiry_time(start: datetime, made_at: datetime) -> datetime:
    return NewBooking.create(7, _slot(start, timedelta(hours=1)), made_at, EXPIRY).expires_at


def test_a_new_booking_expires_the_set_minutes_after_it_is_made() -> None:
    booking = NewBooking.create(7, _slot(TEN, timedelta(hours=1)), NOW, EXPIRY)

    assert booking == NewBooking(
        room_id=7, slot=_slot(TEN, timedelta(hours=1)), expires_at=NOW + EXPIRY
    )


@pytest.mark.parametrize("made_at", [TEN - EXPIRY, TEN - timedelta(minutes=10), TEN - SECOND])
def test_a_new_booking_expires_at_its_start_if_that_comes_first(made_at: datetime) -> None:
    assert _expiry_time(TEN, made_at) == TEN


def test_a_new_booking_that_starts_when_it_is_made_expires_the_set_minutes_after() -> None:
    assert _expiry_time(TEN, TEN) == TEN + EXPIRY


def _expiry_time_of_longest_expiry(start: datetime) -> datetime:
    return NewBooking.create(7, _slot(start, timedelta(hours=1)), TEN, timedelta.max).expires_at


def test_a_new_booking_expires_at_the_latest_time_if_its_expiry_reaches_past_it() -> None:
    assert _expiry_time_of_longest_expiry(TEN) == datetime(9999, 12, 31, 23, 59, 59, tzinfo=UTC)


def test_a_new_booking_with_an_expiry_past_the_latest_time_expires_at_its_start() -> None:
    assert _expiry_time_of_longest_expiry(TEN + SECOND) == TEN + SECOND


@pytest.mark.parametrize(
    ("expires_at", "confirmed"), [(None, True), (TEN, False)], ids=["no expiry", "expiry"]
)
def test_a_booking_without_an_expiry_time_is_confirmed(
    expires_at: datetime | None, confirmed: bool
) -> None:
    booking = Booking(id=1, room_id=1, slot=_slot(TEN, timedelta(hours=1)), expires_at=expires_at)

    assert booking.confirmed is confirmed
