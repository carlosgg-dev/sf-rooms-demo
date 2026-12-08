import pytest

from rooms_api.domain.rooms import InvalidRoomError, NewRoom


def test_keeps_the_name_without_its_surrounding_spaces() -> None:
    room = NewRoom.create("  Room B  ", 4)

    assert room == NewRoom(name="Room B", capacity=4)


@pytest.mark.parametrize("name", ["", "   ", "\t\n"])
def test_rejects_a_blank_name(name: str) -> None:
    with pytest.raises(InvalidRoomError, match=r"^A room name cannot be blank$"):
        NewRoom.create(name, 8)


@pytest.mark.parametrize("capacity", [0, -3])
def test_rejects_a_capacity_below_one(capacity: int) -> None:
    with pytest.raises(InvalidRoomError, match=r"^A room capacity must be at least 1$"):
        NewRoom.create("Room A", capacity)


def test_accepts_a_capacity_of_one() -> None:
    assert NewRoom.create("Room A", 1).capacity == 1


def test_names_that_differ_only_in_case_share_a_key() -> None:
    assert NewRoom.create(" ROOM A ", 8).name_key == NewRoom.create("room a", 4).name_key


def test_the_name_key_is_the_case_folded_name() -> None:
    assert NewRoom.create("Straße", 8).name_key == "strasse"


def test_accepts_a_name_of_the_maximum_length() -> None:
    name = "A" * 100

    assert NewRoom.create(f" {name} ", 8).name == name


def test_rejects_a_name_longer_than_the_maximum() -> None:
    with pytest.raises(
        InvalidRoomError, match=r"^A room name cannot be longer than 100 characters$"
    ):
        NewRoom.create("A" * 101, 8)
