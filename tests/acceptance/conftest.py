import re
from collections.abc import Callable, Iterator
from datetime import datetime, timedelta
from pathlib import Path

import httpx2
import pytest
from fastapi.testclient import TestClient
from pytest_bdd import given, parsers, then, when

from rooms_api.config import Settings
from rooms_api.main import app_from_settings

FEATURES = Path(__file__).parents[2] / "features"
ISSUE_TAG = re.compile(r"@(issue-\d+)\b")
UTC_TIME = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z")

type RoomIds = dict[str, int]
type BookingAction = Callable[[TestClient, int, int], httpx2.Response]
type BookingKey = tuple[str, str, str]


def pytest_configure(config: pytest.Config) -> None:
    # pytest-bdd turns each tag into a marker, and --strict-markers rejects one not registered.
    tags = {
        tag for path in FEATURES.rglob("*.feature") for tag in ISSUE_TAG.findall(path.read_text())
    }
    for tag in sorted(tags):
        config.addinivalue_line(
            "markers", f"{tag}: scenarios of issue #{tag.removeprefix('issue-')}"
        )


class ScenarioClock:
    """The clock of the app under test: the scenario sets the current time and may move it."""

    def __init__(self) -> None:
        self.now: datetime | None = None

    def __call__(self) -> datetime:
        assert self.now is not None, "the scenario reads the current time before setting it"
        return self.now


@pytest.fixture
def clock() -> ScenarioClock:
    return ScenarioClock()


@pytest.fixture
def booking_expiry() -> timedelta:
    """The expiry of a scenario that does not set it: none of them moves the clock past it."""
    return timedelta(minutes=15)


@pytest.fixture
def client(tmp_path: Path, clock: ScenarioClock, booking_expiry: timedelta) -> Iterator[TestClient]:
    """The real app over a fresh database of its own, one per scenario."""
    settings = Settings(database_path=tmp_path / "rooms.db", booking_expiry=booking_expiry)
    with TestClient(app_from_settings(settings, clock)) as test_client:
        yield test_client


@pytest.fixture
def room_ids() -> RoomIds:
    """The id of each room the scenario created, by the name it was created with."""
    return {}


class ScenarioBookings:
    """The bookings the scenario made, known by their room name, start and end."""

    def __init__(self, client: TestClient, room_ids: RoomIds) -> None:
        self._client = client
        self._room_ids = room_ids
        self._ids: dict[BookingKey, int] = {}

    def book(self, name: str, start: str, end: str) -> None:
        response = _book(self._client, self._room_ids[name], start, end)
        assert response.status_code == 201, response.text
        self._ids[name, start, end] = response.json()["id"]

    def id_of(self, booking: BookingKey) -> int:
        return self._ids[booking]

    def act(
        self,
        action: BookingAction,
        booking: BookingKey,
        *,
        through: str | None = None,
    ) -> httpx2.Response:
        """Acts on a booking, known by its room name, start and end, through the room of the
        booking or through the room named `through`."""
        name = booking[0]
        return action(self._client, self._room_ids[through or name], self._ids[booking])

    def act_through_missing_room(
        self, action: BookingAction, booking: BookingKey
    ) -> httpx2.Response:
        return action(self._client, _missing_room_id(self._room_ids), self._ids[booking])

    def act_on_missing(self, action: BookingAction, name: str) -> httpx2.Response:
        missing_id = max(self._ids.values(), default=0) + 1
        return action(self._client, self._room_ids[name], missing_id)


@pytest.fixture
def bookings(client: TestClient, room_ids: RoomIds) -> ScenarioBookings:
    return ScenarioBookings(client, room_ids)


def _missing_room_id(room_ids: RoomIds) -> int:
    return max(room_ids.values(), default=0) + 1


def _cancel(client: TestClient, room_id: int, booking_id: int) -> httpx2.Response:
    return client.delete(f"/rooms/{room_id}/bookings/{booking_id}")


def _confirm(client: TestClient, room_id: int, booking_id: int) -> httpx2.Response:
    return client.post(f"/rooms/{room_id}/bookings/{booking_id}/confirmation")


def _booking_key(text: str) -> BookingKey:
    parts = BOOKING_PARTS.fullmatch(text)
    assert parts is not None, text
    name, start, end = parts.groups()
    return name, start, end


ACTION = "an integration (?P<action>cancels|confirms)"
# A booking the scenario made, known by its room name, start and end.
BOOKING = 'the booking of (?P<booking>"[^"]+" from "[^"]+" to "[^"]+")'
BOOKING_PARTS = re.compile('"([^"]+)" from "([^"]+)" to "([^"]+)"')
CONVERTERS: dict[str, Callable[[str], object]] = {
    "action": {"cancels": _cancel, "confirms": _confirm}.__getitem__,
    "booking": _booking_key,
}


def _create_room(client: TestClient, name: str, capacity: int) -> httpx2.Response:
    return client.post("/rooms", json={"name": name, "capacity": capacity})


def _book(client: TestClient, room_id: int, start: str, end: str) -> httpx2.Response:
    return client.post(f"/rooms/{room_id}/bookings", json={"start": start, "end": end})


@given(parsers.parse('a room with name "{name}" and capacity {capacity:d} exists'))
def room_exists(client: TestClient, room_ids: RoomIds, name: str, capacity: int) -> None:
    response = _create_room(client, name, capacity)
    assert response.status_code == 201, response.text
    room_ids[name] = response.json()["id"]


@given(parsers.parse('the current time is "{now}"'))
def current_time_is(clock: ScenarioClock, now: str) -> None:
    clock.now = datetime.fromisoformat(now)


@given(parsers.parse('"{name}" is booked from "{start}" to "{end}"'))
def room_is_booked(bookings: ScenarioBookings, name: str, start: str, end: str) -> None:
    bookings.book(name, start, end)


@given(
    parsers.parse("unconfirmed bookings expire {minutes:d} minutes after they are created"),
    target_fixture="booking_expiry",
)
def bookings_expire_after(minutes: int) -> timedelta:
    return timedelta(minutes=minutes)


@given(parsers.parse('the booking of "{name}" from "{start}" to "{end}" is cancelled'))
def booking_is_cancelled(bookings: ScenarioBookings, name: str, start: str, end: str) -> None:
    response = bookings.act(_cancel, (name, start, end))
    assert response.status_code == 204, response.text


@given(parsers.parse('the booking of "{name}" from "{start}" to "{end}" is confirmed'))
def booking_is_confirmed(bookings: ScenarioBookings, name: str, start: str, end: str) -> None:
    response = bookings.act(_confirm, (name, start, end))
    assert response.status_code == 200, response.text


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


@when(
    parsers.re(ACTION + " " + BOOKING + "(?: again)?"),
    converters=CONVERTERS,
    target_fixture="response",
)
def act_on_booking(
    bookings: ScenarioBookings, action: BookingAction, booking: BookingKey
) -> httpx2.Response:
    return bookings.act(action, booking)


@when(
    parsers.re(ACTION + " " + BOOKING + r' through "(?P<other>[^"]+)"'),
    converters=CONVERTERS,
    target_fixture="response",
)
def act_on_booking_through_another_room(
    bookings: ScenarioBookings, action: BookingAction, booking: BookingKey, other: str
) -> httpx2.Response:
    return bookings.act(action, booking, through=other)


@when(
    parsers.re(ACTION + " " + BOOKING + " through a room with an id that does not exist"),
    converters=CONVERTERS,
    target_fixture="response",
)
def act_on_booking_through_missing_room(
    bookings: ScenarioBookings, action: BookingAction, booking: BookingKey
) -> httpx2.Response:
    return bookings.act_through_missing_room(action, booking)


@when(
    parsers.re(ACTION + r' a booking of "(?P<name>[^"]+)" with an id that does not exist'),
    converters=CONVERTERS,
    target_fixture="response",
)
def act_on_missing_booking(
    bookings: ScenarioBookings, action: BookingAction, name: str
) -> httpx2.Response:
    return bookings.act_on_missing(action, name)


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
    # Its expiry time is checked by the scenarios of expiry, which set the clock and the expiry.
    assert UTC_TIME.fullmatch(booking["expires_at"])
    assert booking == {
        "id": booking["id"],
        "room_id": room_ids[name],
        "start": start,
        "end": end,
        "confirmed": False,
        "expires_at": booking["expires_at"],
    }


@then(
    parsers.re(
        "the response holds " + BOOKING + r', unconfirmed and expiring at "(?P<expires_at>[^"]+)"'
    ),
    converters=CONVERTERS,
)
def response_holds_unconfirmed_booking(
    response: httpx2.Response, room_ids: RoomIds, booking: BookingKey, expires_at: str
) -> None:
    name, start, end = booking
    body = response.json()
    assert isinstance(body["id"], int)
    assert body == {
        "id": body["id"],
        "room_id": room_ids[name],
        "start": start,
        "end": end,
        "confirmed": False,
        "expires_at": expires_at,
    }


@then(parsers.re("the response holds " + BOOKING + ", confirmed"), converters=CONVERTERS)
def response_holds_confirmed_booking(
    response: httpx2.Response, bookings: ScenarioBookings, room_ids: RoomIds, booking: BookingKey
) -> None:
    name, start, end = booking
    assert response.json() == {
        "id": bookings.id_of(booking),
        "room_id": room_ids[name],
        "start": start,
        "end": end,
        "confirmed": True,
        "expires_at": None,
    }


@then(parsers.parse('the response holds these bookings of "{name}", in this order:'))
def response_holds_bookings(
    response: httpx2.Response, room_ids: RoomIds, name: str, datatable: list[list[str]]
) -> None:
    bookings = response.json()
    assert all(isinstance(booking["id"], int) for booking in bookings)
    assert all(booking["room_id"] == room_ids[name] for booking in bookings)
    assert _columns_of(bookings, datatable[0]) == _rows_of(datatable)


@then(parsers.parse('the bookings of "{name}" are empty'))
def bookings_are_empty(client: TestClient, room_ids: RoomIds, name: str) -> None:
    response = client.get(f"/rooms/{room_ids[name]}/bookings")
    assert response.status_code == 200, response.text
    assert response.json() == []


@then(parsers.parse('the bookings of "{name}" are, in this order:'))
def bookings_are(
    client: TestClient, room_ids: RoomIds, name: str, datatable: list[list[str]]
) -> None:
    response = client.get(f"/rooms/{room_ids[name]}/bookings")
    assert response.status_code == 200, response.text
    assert _columns_of(response.json(), datatable[0]) == _rows_of(datatable)


@then("the response has no body")
def response_has_no_body(response: httpx2.Response) -> None:
    assert response.content == b""


@then("the response holds an empty list")
def response_holds_empty_list(response: httpx2.Response) -> None:
    assert response.json() == []


def _rows_of(datatable: list[list[str]]) -> list[dict[str, object]]:
    """The rows of a table of bookings, in the values of the API: `confirmed` is a boolean and an
    empty `expires_at` is null."""
    header, *rows = datatable
    values: dict[str, Callable[[str], object]] = {
        "confirmed": lambda cell: {"true": True, "false": False}[cell],
        "expires_at": lambda cell: cell or None,
    }
    return [
        {column: values.get(column, str)(cell) for column, cell in zip(header, row, strict=True)}
        for row in rows
    ]


def _columns_of(bookings: list[dict[str, object]], header: list[str]) -> list[dict[str, object]]:
    return [{column: booking[column] for column in header} for booking in bookings]
