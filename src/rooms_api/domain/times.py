from dataclasses import dataclass
from datetime import datetime, timedelta

UTC_SUFFIXES = ("Z", "+00:00")


class InvalidTimeError(ValueError):
    pass


class InvalidTimeSlotError(ValueError):
    pass


def parse_utc_time(text: str) -> datetime:
    """Reads an ISO-8601 time that is explicitly UTC, truncated to the second."""
    if not text.endswith(UTC_SUFFIXES):
        raise InvalidTimeError("A time must end in Z or +00:00")
    try:
        moment = datetime.fromisoformat(text)
    except ValueError as error:
        raise InvalidTimeError("A time must be ISO-8601") from error
    if moment.tzinfo is None:
        # A date alone, such as 2027-03-01+00:00, parses with no time of day and drops its offset.
        raise InvalidTimeError("A time must be ISO-8601")
    return moment.replace(microsecond=0)


def format_utc_time(moment: datetime) -> str:
    """The one text form of a time: stored, returned and sorted as YYYY-MM-DDTHH:MM:SSZ."""
    return moment.replace(tzinfo=None).isoformat(timespec="seconds") + "Z"


@dataclass(frozen=True)
class TimeSlot:
    start: datetime
    end: datetime

    def __post_init__(self) -> None:
        if self.end <= self.start:
            raise InvalidTimeSlotError("A time slot must end after it starts")

    @classmethod
    def from_text(cls, start: str, end: str) -> TimeSlot:
        return cls(start=parse_utc_time(start), end=parse_utc_time(end))

    @property
    def duration(self) -> timedelta:
        return self.end - self.start

    def overlaps(self, other: TimeSlot) -> bool:
        """The end of a slot is exclusive: a slot may start exactly when another ends."""
        return self.start < other.end and other.start < self.end
