from collections.abc import Mapping
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path


class MissingSettingError(Exception):
    def __init__(self, name: str) -> None:
        super().__init__(f"Missing required setting: {name}")


class InvalidSettingError(Exception):
    def __init__(self, name: str, requirement: str) -> None:
        super().__init__(f"Invalid setting: {name} must be {requirement}")


def _required(env: Mapping[str, str], name: str) -> str:
    value = env.get(name, "").strip()
    if not value:
        raise MissingSettingError(name)
    return value


def _minutes(env: Mapping[str, str], name: str) -> timedelta:
    value = _required(env, name)
    if not value.isdecimal() or int(value) < 1:
        raise InvalidSettingError(name, "a whole number of at least 1")
    try:
        return timedelta(minutes=int(value))
    except OverflowError:
        # Longer than any duration: a booking made with it already expires at the latest time.
        return timedelta.max


@dataclass(frozen=True)
class Settings:
    database_path: Path
    booking_expiry: timedelta

    @classmethod
    def from_env(cls, env: Mapping[str, str]) -> Settings:
        return cls(
            database_path=Path(_required(env, "DATABASE_PATH")),
            booking_expiry=_minutes(env, "BOOKING_EXPIRY_MINUTES"),
        )
