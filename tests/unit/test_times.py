from datetime import UTC, datetime

import pytest

from rooms_api.domain.times import (
    InvalidTimeError,
    InvalidTimeSlotError,
    TimeSlot,
    format_utc_time,
    parse_utc_time,
)

TEN = datetime(2027, 3, 1, 10, tzinfo=UTC)
ELEVEN = datetime(2027, 3, 1, 11, tzinfo=UTC)


@pytest.mark.parametrize("text", ["2027-03-01T10:00:00Z", "2027-03-01T10:00:00+00:00"])
def test_parses_a_time_with_a_utc_offset(text: str) -> None:
    assert parse_utc_time(text) == TEN


def test_truncates_fractions_of_a_second() -> None:
    assert parse_utc_time("2027-03-01T10:00:00.750Z") == TEN


@pytest.mark.parametrize(
    "text",
    [
        "2027-03-01T10:00:00",
        "2027-03-01T10:00:00+02:00",
        "2027-03-01T10:00:00-05:00",
        "2027-03-01T10:00:00-00:00",
        "2027-03-01T10:00:00+0000",
        "2027-03-01T10:00:00z",
    ],
)
def test_rejects_a_time_that_is_not_explicitly_utc(text: str) -> None:
    with pytest.raises(InvalidTimeError, match=r"^A time must end in Z or \+00:00$"):
        parse_utc_time(text)


@pytest.mark.parametrize(
    "text", ["tomorrow Z", "2027-13-01T10:00:00Z", "2027-03-01Z", "2027-03-01+00:00"]
)
def test_rejects_a_time_that_is_not_iso_8601(text: str) -> None:
    with pytest.raises(InvalidTimeError, match=r"^A time must be ISO-8601$"):
        parse_utc_time(text)


def test_formats_a_time_to_the_second_with_z() -> None:
    assert format_utc_time(TEN.replace(microsecond=750_000)) == "2027-03-01T10:00:00Z"


def test_formats_a_year_with_four_digits() -> None:
    assert format_utc_time(datetime(999, 1, 2, 3, 4, 5, tzinfo=UTC)) == "0999-01-02T03:04:05Z"


def test_a_slot_ends_after_it_starts() -> None:
    slot = TimeSlot(start=TEN, end=ELEVEN)

    assert (slot.start, slot.end) == (TEN, ELEVEN)


@pytest.mark.parametrize("end", [TEN, TEN.replace(hour=9)])
def test_rejects_a_slot_that_does_not_end_after_its_start(end: datetime) -> None:
    with pytest.raises(InvalidTimeSlotError, match=r"^A time slot must end after it starts$"):
        TimeSlot(start=TEN, end=end)


def test_reads_a_slot_from_text() -> None:
    slot = TimeSlot.from_text("2027-03-01T10:00:00Z", "2027-03-01T11:00:00+00:00")

    assert slot == TimeSlot(start=TEN, end=ELEVEN)


def test_compares_the_ends_of_a_slot_once_truncated() -> None:
    with pytest.raises(InvalidTimeSlotError):
        TimeSlot.from_text("2027-03-01T10:00:00.250Z", "2027-03-01T10:00:00.750Z")
