# Booking expiry and confirmation: API contract, setting and data model

Extends `decisions/1-rooms-bookings-api.md` and `decisions/2-booking-rules.md`; everything there
still holds unless this file says otherwise.

## Rules

- **Current time to the second:** the current time is truncated to the second, as every time of #1
  is, before any use in #2 and #3: the check of a `start` in the past, the cancellation window, the
  creation time, the comparison of `start` with the creation time, the expiry time and whether a
  booking is expired. At `12:00:00.400` the current time is `12:00:00`: a booking from `12:00:00`
  starts at the current time and is accepted, and it starts when it is made.
- **Expiry time (owner's answers, Q1 and Q2):** a new booking is unconfirmed. Its expiry time is
  whichever comes first: its creation time plus the minutes of `BOOKING_EXPIRY_MINUTES`, or its
  `start`. The creation time is the current time of the clock when the booking is accepted.
- **Booking that starts when it is made (owner's answer, Q5):** a booking whose `start` equals its
  creation time (accepted with `201` under #2) expires at its creation time plus the minutes of
  `BOOKING_EXPIRY_MINUTES`: the cap at its `start` does not apply to it. It holds its slot and can
  be confirmed until then, although it has already started. A `start` even one second after the
  creation time keeps the cap.
- **Expired:** an unconfirmed booking is expired from its expiry time on: at that exact second it is
  already expired.
- **Expired booking (owner's answer, Q3):** treated as removed, like a cancelled one. It leaves the
  list of its room, frees its time slot for any new booking, and confirming or cancelling it →
  `404` `{"detail": "Booking not found"}`.
- **Confirmation window (owner's answer, Q4):** a booking can be confirmed while it is not expired.
  A confirmed booking never expires; it is kept until it is cancelled, under the rules of #2.
- **Confirming twice:** confirming a booking already confirmed answers `200` with the booking, as
  the first time, and changes nothing. A retried confirmation is then safe.

Reason for the current time to the second: `start` is truncated (#1) and the system clock returns
fractions of a second, so an untruncated comparison would reject almost every booking that starts
at the current second, against the owner's answer Q3 of #2 and Q5 of #3.

## API contract

| Request | Success | Errors |
|---|---|---|
| `POST /rooms/{room_id}/bookings/{booking_id}/confirmation`, no body | `200` the booking | `404` unknown room · `404` unknown, expired or of another room booking |

- **Booking body:** every response that holds a booking, when booking, confirming and listing, adds
  two fields to those of #1:
  `{"id", "room_id", "start", "end", "confirmed": bool, "expires_at": str | null}`.
  `expires_at` is the expiry time in the format of every time, `YYYY-MM-DDTHH:MM:SSZ`, while the
  booking is unconfirmed, and `null` once it is confirmed.
- **Order of the checks when confirming:** the room (`404` `{"detail": "Room not found"}`) before the
  booking (`404` `{"detail": "Booking not found"}`), as when cancelling.
- **Cancelling:** unchanged for a booking that is not expired. The `409` of a started booking
  applies to a confirmed booking and to an unconfirmed one that started when it was made: no other
  unconfirmed booking reaches its `start`.
- **Invalid ids in the path:** as in #2, `422` as FastAPI answers it.

Reason: the integration needs to know, from the booking it just made, until when it may confirm it,
since the expiry depends on a setting it cannot read. A sub-resource `confirmation` keeps the booking
resource as it is and names the action; `POST` with no body because the request carries no data.
`200` with the booking, instead of `204`, lets the integration see the new state.

## Setting

- `BOOKING_EXPIRY_MINUTES` in `.env` (owner's answer, Q1): a whole number of minutes, at least 1.
  It is required, like `DATABASE_PATH`: if it is missing, or not a whole number of at least 1, the
  app does not start and the error names the setting.
- `.env.example` holds the synthetic value `BOOKING_EXPIRY_MINUTES=15`. The real value is the one
  of the owner's `.env`.
- A change of the setting applies to bookings created after the restart: the expiry time of a
  booking is fixed when it is created.

Reason: the owner chose a value set in `.env`. A default in the code would be a value the owner did
not set.

## Acceptance scenarios

The step `unconfirmed bookings expire <N> minutes after they are created` sets the expiry of the app
the scenario builds, without an environment variable, as the clock of #2 does. A scenario that does
not use it runs with 15 minutes; none of those moves the clock past an expiry. The step
`the current time is "<time>"` of #2 also takes a time with fractions of a second, as the clock of
the running app returns it.

## Data model

- `bookings` gains `expires_at TEXT NULL`: the expiry time, in the text format of every time, while
  the booking is unconfirmed; `NULL` once it is confirmed. Set when the booking is created.
- Every read and write of bookings treats a row whose `expires_at` is not `NULL` and not after the
  current time as absent: the list, the overlap check, the confirmation and the cancellation. No
  background job deletes rows; the booking transaction of #2 deletes the expired rows of its room
  before its overlap check.
- The schema is still created at startup only if it does not exist: a database file created before
  this issue lacks the column and must be deleted, as in #2.

Reason: an expiry computed from stored times needs no job or timer, and the injected clock keeps it
testable. Comparing the fixed text format orders the times correctly, as in #1.

## Concurrency

The confirmation checks that the booking is not expired and marks it confirmed in one statement
(`UPDATE … WHERE … AND (expires_at IS NULL OR expires_at > <now>)`), so a confirmation and the expiry, or a confirmation and
a cancellation, cannot both win: a confirmation that finds no row answers `404`.
