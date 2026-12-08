# Rooms and bookings: API contract and data model

## API contract

JSON in and out. Ids are integers assigned by the API.

| Request | Success | Errors |
|---|---|---|
| `POST /rooms` `{"name": str, "capacity": int}` | `201` `{"id", "name", "capacity"}` | `409` duplicate name · `422` invalid body |
| `POST /rooms/{room_id}/bookings` `{"start": str, "end": str}` | `201` `{"id", "room_id", "start", "end"}` | `404` unknown room · `422` invalid body |
| `GET /rooms/{room_id}/bookings` | `200` list of bookings, in ascending order of `start` | `404` unknown room |

- **Room name:** stored and returned without its surrounding spaces; empty once trimmed → `422`.
  Unique ignoring case and surrounding spaces (owner's answer, Q1): a clash → `409`
  `{"detail": "A room with this name already exists"}`.
- **Capacity:** an integer of at least 1; otherwise `422`.
- **Times:** ISO-8601 with an explicit UTC offset, `Z` or `+00:00` only (owner's answer, Q2). Any
  other offset, or none, → `422`. Times are to the second: a time with fractions of a second is
  accepted and truncated to the second (owner's answer, Q3), so `2027-03-01T10:00:00.000Z` is
  `2027-03-01T10:00:00Z`. Returned always as `YYYY-MM-DDTHH:MM:SSZ`.
- **Time slot:** `end` must be after `start`, compared once both are truncated; otherwise `422`.
- **Unknown room:** `404` `{"detail": "Room not found"}`, both when booking and when listing.
- **422 body:** the FastAPI validation format (`{"detail": [...]}`); its content is not part of the
  contract.

Reason: integrations need stable status codes and messages to react to each mistake; bookings nest
under their room because a booking never exists without one, and #2 and #3 extend the same
resource.

## Data model

- `rooms(id INTEGER PRIMARY KEY, name TEXT NOT NULL, name_key TEXT NOT NULL UNIQUE, capacity INTEGER NOT NULL)`.
  `name_key` is the trimmed name, case-folded. The unique index enforces Q1 also between two
  concurrent requests, which a check-then-insert would not.
- `bookings(id INTEGER PRIMARY KEY, room_id INTEGER NOT NULL REFERENCES rooms(id), starts_at TEXT NOT NULL, ends_at TEXT NOT NULL)`.
  Times are stored as `YYYY-MM-DDTHH:MM:SSZ` text, so their text order is their time order and
  the list sorts in SQL.
- The schema is created when the app starts, if it does not exist yet.

Reason: `ARCHITECTURE.md` stores times as ISO-8601 text and uses plain SQL; a fixed text format keeps
ordering and the comparisons of #2 correct without parsing.
