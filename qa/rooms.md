# QA · Rooms and bookings

Start the app as `CLAUDE.md` says, on port 8000, over an empty database. Every time is UTC.

1. `curl -si -X POST localhost:8000/rooms -H 'Content-Type: application/json' -d '{"name": "  Room A  ", "capacity": 8}'`
   → `201` and `{"id": <id>, "name": "Room A", "capacity": 8}`. Note the id as `<A>`.
2. `curl -si -X POST localhost:8000/rooms -H 'Content-Type: application/json' -d '{"name": "room a", "capacity": 4}'`
   → `409` and `{"detail": "A room with this name already exists"}`.
3. `curl -si -X POST localhost:8000/rooms -H 'Content-Type: application/json' -d '{"name": "Room B", "capacity": 0}'`
   → `422`.
4. `curl -si -X POST localhost:8000/rooms/<A>/bookings -H 'Content-Type: application/json' -d '{"start": "2030-03-01T14:00:00Z", "end": "2030-03-01T15:00:00Z"}'`
   → `201` and `{"id": <id>, "room_id": <A>, "start": "2030-03-01T14:00:00Z", "end": "2030-03-01T15:00:00Z"}`.
5. Book `<A>` the same way from `2030-03-01T09:00:00+00:00` to `2030-03-01T10:00:00+00:00`
   → `201`, with `start` `2030-03-01T09:00:00Z` and `end` `2030-03-01T10:00:00Z`.
6. Book `<A>` from `2030-03-01T10:00:00+02:00` to `2030-03-01T11:00:00+02:00` → `422`. Book it from
   `2030-03-01T10:00:00` to `2030-03-01T11:00:00` → `422`. Book it from `2030-03-01T11:00:00Z` to
   `2030-03-01T10:00:00Z` → `422`.
7. Book `<A>` from `2030-03-01T16:00:00.000Z` to `2030-03-01T17:00:00.750Z`
   → `201`, with `start` `2030-03-01T16:00:00Z` and `end` `2030-03-01T17:00:00Z`.
8. Book room `999999` from `2030-03-01T10:00:00Z` to `2030-03-01T11:00:00Z`
   → `404` and `{"detail": "Room not found"}`.
9. `curl -si localhost:8000/rooms/<A>/bookings`
   → `200` and exactly the three bookings of steps 4, 5 and 7, in the order 09:00, 14:00, 16:00.
10. `curl -si localhost:8000/rooms/999999/bookings` → `404` and `{"detail": "Room not found"}`.

## Booking rules and cancellation

Continue on the same app and database, with the room `<A>` of step 1.

11. Book `<A>` from `2030-03-01T16:30:00Z` to `2030-03-01T17:30:00Z` → `409` and
    `{"detail": "The room is already booked for this time slot"}`. Book it from
    `2030-03-01T15:00:00Z` to `2030-03-01T16:00:00Z`, which ends when the booking of step 7 starts
    → `201`. Note its id as `<B>`.
12. Create a room `{"name": "Room C", "capacity": 4}` and book it from `2030-03-01T14:00:00Z` to
    `2030-03-01T15:00:00Z`, the slot of step 4 in another room → `201`.
13. Book `<A>` from `2030-03-02T08:00:00Z` to `2030-03-02T16:00:00Z` → `201`. Book it from
    `2030-03-03T08:00:00Z` to `2030-03-03T16:00:01Z` → `422`.
14. Book `<A>` from `2020-03-01T10:00:00Z` to `2020-03-01T11:00:00Z` → `422`.
15. `curl -si -X DELETE localhost:8000/rooms/<A>/bookings/<B>` → `204` with an empty body. List the
    bookings of `<A>`: the 15:00 booking is gone. Book `<A>` again from `2030-03-01T15:00:00Z` to
    `2030-03-01T16:00:00Z` → `201`.
16. Repeat the `DELETE` of step 15 → `404` and `{"detail": "Booking not found"}`.
    `curl -si -X DELETE localhost:8000/rooms/999999/bookings/<B>` → `404` and
    `{"detail": "Room not found"}`.
17. Book `<A>` for a slot that starts within two minutes:
    `S=$(date -u -v+2M +%Y-%m-%dT%H:%M:00Z); E=$(date -u -v+1H -v+2M +%Y-%m-%dT%H:%M:00Z)`, then
    POST `{"start": "'$S'", "end": "'$E'"}` → `201`; note its id as `<D>`. Confirm it at once:
    `curl -si -X POST localhost:8000/rooms/<A>/bookings/<D>/confirmation` → `200`. Wait until `$S`
    has passed and `DELETE /rooms/<A>/bookings/<D>` → `409` and
    `{"detail": "A booking cannot be cancelled once it has started"}`; the booking is still listed.

## Expiry and confirmation

Stop the app, set `BOOKING_EXPIRY_MINUTES=1` in `.env`, delete `data/rooms.db` and start the app
again, as `CLAUDE.md` says. Restore the value of `.env` when done.

18. Create a room `{"name": "Room E", "capacity": 4}` and note its id as `<E>`. Book `<E>` from
    `2030-03-01T10:00:00Z` to `2030-03-01T11:00:00Z` → `201`, with `"confirmed": false` and
    `expires_at` one minute after now, to the second. Note its id as `<F>`.
19. Book `<E>` from `2030-03-01T12:00:00Z` to `2030-03-01T13:00:00Z` → `201`; note its id as `<G>`.
    `curl -si -X POST localhost:8000/rooms/<E>/bookings/<G>/confirmation` → `200`, with
    `"confirmed": true` and `"expires_at": null`. Repeat it → `200` and the same body.
20. `curl -si -X POST localhost:8000/rooms/999999/bookings/<G>/confirmation` → `404` and
    `{"detail": "Room not found"}`.
21. Wait until the `expires_at` of step 18 has passed. List the bookings of `<E>` → `200` and only the
    booking `<G>`. Confirm `<F>` → `404` and `{"detail": "Booking not found"}`;
    `DELETE /rooms/<E>/bookings/<F>` → the same `404`.
22. Book `<E>` again from `2030-03-01T10:00:00Z` to `2030-03-01T11:00:00Z`, the slot `<F>` held
    → `201`.
23. Book `<E>` for a slot that starts within the next 30 seconds, for example
    `S=$(date -u -v+30S +%Y-%m-%dT%H:%M:%SZ); E=$(date -u -v+1H +%Y-%m-%dT%H:%M:%SZ)` → `201`, with
    `expires_at` equal to `$S`. Wait until `$S` has passed: the booking is no longer listed.
24. Book `<E>` from now, in one command line so the second does not change:
    `S=$(date -u +%Y-%m-%dT%H:%M:%SZ); E=$(date -u -v+1H +%Y-%m-%dT%H:%M:%SZ)`, then POST
    `{"start": "'$S'", "end": "'$E'"}` → `201`, with `expires_at` one minute after `$S`; note its id
    as `<H>`. The app clock has fractions of a second, and the booking is still accepted within its
    start second; a `422` only means the second changed before the request: repeat. Within that minute,
    confirm `<H>` → `200`, with `"confirmed": true`; it is still listed after its `expires_at`.
