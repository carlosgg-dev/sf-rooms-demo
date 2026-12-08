# Booking rules and cancellation: API contract, clock and data model

Extends `decisions/1-rooms-bookings-api.md`; everything there still holds.

## API contract

| Request | Success | Errors |
|---|---|---|
| `POST /rooms/{room_id}/bookings` `{"start": str, "end": str}` | `201` as before | `404` unknown room · `409` overlap · `422` invalid body, too long or in the past |
| `DELETE /rooms/{room_id}/bookings/{booking_id}` | `204`, empty body | `404` unknown room or booking · `409` already started |

- **Overlap (owner's answer, Q1):** two bookings of the same room overlap when one starts before
  the other ends and ends after the other starts. The end of a slot is exclusive: a booking may
  start exactly when another ends. An overlap → `409`
  `{"detail": "The room is already booked for this time slot"}`. Bookings of different rooms never
  overlap.
- **Duration (owner's answer, Q2):** at most 8 hours from `start` to `end`, compared once both are
  truncated to the second. Exactly 8 hours is accepted; longer → `422`.
- **Past (owner's answer, Q3):** a `start` before the current time → `422`. A `start` equal to it is
  accepted. Only the start counts: a slot that has begun but not ended is in the past.
- **Order of the checks when booking:** the `422` rules (format, end after start, duration, past)
  before the room lookup and the overlap; the room lookup (`404`) before the overlap (`409`). A
  booking both too long and overlapping answers `422`.
- **Cancellation window (owner's answer, Q4):** a booking can be cancelled while the current time is
  before its `start`. From its `start` on → `409`
  `{"detail": "A booking cannot be cancelled once it has started"}`, and the booking is kept.
- **Cancelled booking (owner's answer, Q5):** removed. It leaves the list of its room, frees its time
  slot, and cancelling it again → `404` `{"detail": "Booking not found"}`.
- **Unknown room when cancelling:** `404` `{"detail": "Room not found"}`, checked before the booking.
  A booking id that does not exist, or that belongs to another room, → `404`
  `{"detail": "Booking not found"}`; the booking of the other room is kept.
- **Invalid ids in the path:** a `room_id` or `booking_id` that is not an integer → `422`, as FastAPI
  answers it.

Reason: `409` keeps the meaning it has for room names, a conflict with what is already stored, so an
integration can tell "pick another slot" apart from "the request is wrong" (`422`). The booking is
removed instead of marked because users and history are out of scope, and the booking response
stays as it is.

## Clock

The current time comes from a clock that `main.py` builds and injects into the service, as
`ARCHITECTURE.md` decides: in the running app it reads the system time in UTC. No setting is added
to `.env`. The acceptance scenarios fix it with the step `the current time is "<time>"`, which a
scenario may use more than once to move it; the step definitions replace the clock of the app they
build, without an environment variable.

Reason: the rules on the past and the cancellation window depend on the current time; a fixed clock
keeps the scenarios true on any date.

## Concurrency

The overlap check and the insert of a new booking run in one SQLite write transaction
(`BEGIN IMMEDIATE`), so two concurrent requests for overlapping slots of the same room cannot both
be accepted: the second waits and then sees the first.

Reason: a check-then-insert in separate statements lets both pass, which breaks Q1 under load.

## Data model

- `bookings.id` becomes `INTEGER PRIMARY KEY AUTOINCREMENT`, so the id of a cancelled booking is
  never given to a new one. Without it SQLite reuses the highest id once its row is deleted, and an
  integration that retries the cancellation of its booking would cancel someone else's.
- A cancellation deletes the row. No column is added.
- The schema is still created at startup only if it does not exist: a database file created before
  this issue keeps the old table and must be deleted. There is no migration; the project holds no
  real data.
