# QA · Rooms and bookings

Start the app as `CLAUDE.md` says, on port 8000, over an empty database. Every time is UTC.

1. `curl -si -X POST localhost:8000/rooms -H 'Content-Type: application/json' -d '{"name": "  Room A  ", "capacity": 8}'`
   → `201` and `{"id": <id>, "name": "Room A", "capacity": 8}`. Note the id as `<A>`.
2. `curl -si -X POST localhost:8000/rooms -H 'Content-Type: application/json' -d '{"name": "room a", "capacity": 4}'`
   → `409` and `{"detail": "A room with this name already exists"}`.
3. `curl -si -X POST localhost:8000/rooms -H 'Content-Type: application/json' -d '{"name": "Room B", "capacity": 0}'`
   → `422`.
4. `curl -si -X POST localhost:8000/rooms/<A>/bookings -H 'Content-Type: application/json' -d '{"start": "2027-03-01T14:00:00Z", "end": "2027-03-01T15:00:00Z"}'`
   → `201` and `{"id": <id>, "room_id": <A>, "start": "2027-03-01T14:00:00Z", "end": "2027-03-01T15:00:00Z"}`.
5. Book `<A>` the same way from `2027-03-01T09:00:00+00:00` to `2027-03-01T10:00:00+00:00`
   → `201`, with `start` `2027-03-01T09:00:00Z` and `end` `2027-03-01T10:00:00Z`.
6. Book `<A>` from `2027-03-01T10:00:00+02:00` to `2027-03-01T11:00:00+02:00` → `422`. Book it from
   `2027-03-01T10:00:00` to `2027-03-01T11:00:00` → `422`. Book it from `2027-03-01T11:00:00Z` to
   `2027-03-01T10:00:00Z` → `422`.
7. Book `<A>` from `2027-03-01T16:00:00.000Z` to `2027-03-01T17:00:00.750Z`
   → `201`, with `start` `2027-03-01T16:00:00Z` and `end` `2027-03-01T17:00:00Z`.
8. Book room `999999` from `2027-03-01T10:00:00Z` to `2027-03-01T11:00:00Z`
   → `404` and `{"detail": "Room not found"}`.
9. `curl -si localhost:8000/rooms/<A>/bookings`
   → `200` and exactly the three bookings of steps 4, 5 and 7, in the order 09:00, 14:00, 16:00.
10. `curl -si localhost:8000/rooms/999999/bookings` → `404` and `{"detail": "Room not found"}`.
