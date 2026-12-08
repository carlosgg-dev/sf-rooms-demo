import re
from collections.abc import Iterator
from pathlib import Path

import httpx2
import pytest
from fastapi.testclient import TestClient
from pytest_bdd import given, parsers, then, when

from rooms_api.main import app_from_env

FEATURES = Path(__file__).parents[2] / "features"
ISSUE_TAG = re.compile(r"@(issue-\d+)\b")

type RoomIds = dict[str, int]


def pytest_configure(config: pytest.Config) -> None:
    # pytest-bdd turns each tag into a marker, and --strict-markers rejects one not registered.
    tags = {
        tag for path in FEATURES.rglob("*.feature") for tag in ISSUE_TAG.findall(path.read_text())
    }
    for tag in sorted(tags):
        config.addinivalue_line(
            "markers", f"{tag}: scenarios of issue #{tag.removeprefix('issue-')}"
        )


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    """The real app over a fresh database of its own, one per scenario."""
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "rooms.db"))
    with TestClient(app_from_env()) as test_client:
        yield test_client


@pytest.fixture
def room_ids() -> RoomIds:
    """The id of each room the scenario created, by the name it was created with."""
    return {}


def _missing_room_id(room_ids: RoomIds) -> int:
    return max(room_ids.values(), default=0) + 1


def _create_room(client: TestClient, name: str, capacity: int) -> httpx2.Response:
    return client.post("/rooms", json={"name": name, "capacity": capacity})


def _book(client: TestClient, room_id: int, start: str, end: str) -> httpx2.Response:
    return client.post(f"/rooms/{room_id}/bookings", json={"start": start, "end": end})


@given(parsers.parse('a room with name "{name}" and capacity {capacity:d} exists'))
def room_exists(client: TestClient, room_ids: RoomIds, name: str, capacity: int) -> None:
    response = _create_room(client, name, capacity)
    assert response.status_code == 201, response.text
    room_ids[name] = response.json()["id"]


@given(parsers.parse('"{name}" is booked from "{start}" to "{end}"'))
def room_is_booked(client: TestClient, room_ids: RoomIds, name: str, start: str, end: str) -> None:
    response = _book(client, room_ids[name], start, end)
    assert response.status_code == 201, response.text


@when(
    parsers.re(
        r'an integration creates a room with name "(?P<name>[^"]*)"'
        r" and capacity (?P<capacity>-?\d+)"
    ),
    converters={"capacity": int},
    target_fixture="response",
)
def create_room(client: TestClient, name: str, capacity: int) -> httpx2.Response:
    return _create_room(client, name, capacity)


@when(
    parsers.re(
        r'an integration books "(?P<name>[^"]+)" from "(?P<start>[^"]*)" to "(?P<end>[^"]*)"'
    ),
    target_fixture="response",
)
def book_room(
    client: TestClient, room_ids: RoomIds, name: str, start: str, end: str
) -> httpx2.Response:
    return _book(client, room_ids[name], start, end)


@when(
    parsers.parse(
        'an integration books a room with an id that does not exist from "{start}" to "{end}"'
    ),
    target_fixture="response",
)
def book_missing_room(
    client: TestClient, room_ids: RoomIds, start: str, end: str
) -> httpx2.Response:
    return _book(client, _missing_room_id(room_ids), start, end)


@when(parsers.parse('an integration lists the bookings of "{name}"'), target_fixture="response")
def list_bookings(client: TestClient, room_ids: RoomIds, name: str) -> httpx2.Response:
    return client.get(f"/rooms/{room_ids[name]}/bookings")


@when(
    "an integration lists the bookings of a room with an id that does not exist",
    target_fixture="response",
)
def list_bookings_of_missing_room(client: TestClient, room_ids: RoomIds) -> httpx2.Response:
    return client.get(f"/rooms/{_missing_room_id(room_ids)}/bookings")


@then(parsers.parse("the response status is {status:d}"))
def response_status(response: httpx2.Response, status: int) -> None:
    assert response.status_code == status, response.text


@then(parsers.parse('the response detail is "{detail}"'))
def response_detail(response: httpx2.Response, detail: str) -> None:
    assert response.json() == {"detail": detail}


@then(
    parsers.parse('the response holds a room with an id, name "{name}" and capacity {capacity:d}')
)
def response_holds_room(response: httpx2.Response, name: str, capacity: int) -> None:
    room = response.json()
    assert isinstance(room["id"], int)
    assert room == {"id": room["id"], "name": name, "capacity": capacity}


@then(
    parsers.parse(
        'the response holds a booking with an id, the id of "{name}",'
        ' start "{start}" and end "{end}"'
    )
)
def response_holds_booking(
    response: httpx2.Response, room_ids: RoomIds, name: str, start: str, end: str
) -> None:
    booking = response.json()
    assert isinstance(booking["id"], int)
    assert booking == {"id": booking["id"], "room_id": room_ids[name], "start": start, "end": end}


@then(parsers.parse('the response holds these bookings of "{name}", in this order:'))
def response_holds_bookings(
    response: httpx2.Response, room_ids: RoomIds, name: str, datatable: list[list[str]]
) -> None:
    header, *rows = datatable
    expected = [dict(zip(header, row, strict=True)) for row in rows]
    bookings = response.json()
    assert all(isinstance(booking["id"], int) for booking in bookings)
    assert [
        {"room_id": booking["room_id"], "start": booking["start"], "end": booking["end"]}
        for booking in bookings
    ] == [{"room_id": room_ids[name], **row} for row in expected]


@then(parsers.parse('the bookings of "{name}" are empty'))
def bookings_are_empty(client: TestClient, room_ids: RoomIds, name: str) -> None:
    response = client.get(f"/rooms/{room_ids[name]}/bookings")
    assert response.status_code == 200, response.text
    assert response.json() == []


@then("the response holds an empty list")
def response_holds_empty_list(response: httpx2.Response) -> None:
    assert response.json() == []
