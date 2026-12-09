from datetime import timedelta
from pathlib import Path

import pytest

from rooms_api.config import InvalidSettingError, MissingSettingError, Settings

VALID = {"DATABASE_PATH": "data/rooms.db", "BOOKING_EXPIRY_MINUTES": "15"}


def test_reads_the_database_path_and_the_booking_expiry() -> None:
    settings = Settings.from_env(VALID)

    assert settings == Settings(
        database_path=Path("data/rooms.db"), booking_expiry=timedelta(minutes=15)
    )


@pytest.mark.parametrize("value", ["1", " 30 ", "015"])
def test_reads_a_booking_expiry_of_a_whole_number_of_minutes(value: str) -> None:
    settings = Settings.from_env({**VALID, "BOOKING_EXPIRY_MINUTES": value})

    assert settings.booking_expiry == timedelta(minutes=int(value))


def test_reads_a_booking_expiry_of_the_longest_whole_number_of_minutes() -> None:
    longest = timedelta.max // timedelta(minutes=1)

    settings = Settings.from_env({**VALID, "BOOKING_EXPIRY_MINUTES": str(longest)})

    assert settings.booking_expiry == timedelta(minutes=longest)


def test_reads_a_booking_expiry_with_more_digits_than_int_reads() -> None:
    settings = Settings.from_env({**VALID, "BOOKING_EXPIRY_MINUTES": "0" * 4301 + "15"})

    assert settings.booking_expiry == timedelta(minutes=15)


@pytest.mark.parametrize("value", ["1440000000000", "2000000000000", "9" * 4301])
def test_reads_a_booking_expiry_longer_than_any_duration_as_the_longest_one(value: str) -> None:
    settings = Settings.from_env({**VALID, "BOOKING_EXPIRY_MINUTES": value})

    assert settings.booking_expiry == timedelta.max


@pytest.mark.parametrize("value", ["", "   "])
def test_rejects_a_missing_database_path(value: str) -> None:
    with pytest.raises(MissingSettingError, match=r"^Missing required setting: DATABASE_PATH$"):
        Settings.from_env({**VALID, "DATABASE_PATH": value})


def test_rejects_an_unset_database_path() -> None:
    with pytest.raises(MissingSettingError, match=r"^Missing required setting: DATABASE_PATH$"):
        Settings.from_env({"BOOKING_EXPIRY_MINUTES": "15"})


@pytest.mark.parametrize(
    "env", [{"DATABASE_PATH": "data/rooms.db"}, {**VALID, "BOOKING_EXPIRY_MINUTES": " "}]
)
def test_rejects_a_missing_booking_expiry(env: dict[str, str]) -> None:
    with pytest.raises(
        MissingSettingError, match=r"^Missing required setting: BOOKING_EXPIRY_MINUTES$"
    ):
        Settings.from_env(env)


@pytest.mark.parametrize("value", ["0", "0" * 4301, "-5", "+5", "1.5", "fifteen", "1_000", "²"])
def test_rejects_a_booking_expiry_that_is_not_a_whole_number_of_at_least_one(value: str) -> None:
    with pytest.raises(
        InvalidSettingError,
        match=r"^Invalid setting: BOOKING_EXPIRY_MINUTES must be a whole number of at least 1$",
    ):
        Settings.from_env({**VALID, "BOOKING_EXPIRY_MINUTES": value})
