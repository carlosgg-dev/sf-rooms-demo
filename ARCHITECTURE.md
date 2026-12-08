# Architecture

## Product

An HTTP API to book the meeting rooms of an office. It has no user interface: internal integrations
of the office call it, and a frontend will come later, outside this project. It is a demo of the
software factory, built as a real product.

- Interface language: English only.
- Out of scope: user interface, authentication, users or owners of bookings, recurring bookings,
  notifications and time zones.

## Stack

Python 3.14 with FastAPI, served by uvicorn. SQLite through the `sqlite3` module of the standard
library, with explicit SQL. Dependencies managed with uv.

## Structure

```
src/rooms_api/
  domain/    entities and pure business rules; imports nothing else of the app
  services/  use cases: combine domain rules and storage
  storage/   SQLite repositories
  api/       FastAPI routers, request and response schemas, error handling
  main.py    composition: builds the app and wires its dependencies
```

Allowed dependencies: `api → services → domain`, `storage → domain`. Services receive the
repositories `main.py` injects; `api` never imports `storage`.

Acceptance scenarios (`features/`, pytest-bdd) enter through the HTTP API, over a fresh database per
scenario. Business rules are also tested below it, with unit tests of `domain/`, and storage with
integration tests against a real SQLite file.

## Decisions

- **All times are UTC.** Stored as ISO-8601 text; requests without an explicit offset are rejected.
- **Injected clock.** Code reads the current time from a clock it receives, never from
  `datetime.now()`, so tests control expiry and cancellation deadlines.
- **No ORM.** The model is two tables; plain SQL costs less than an ORM. Revisit if it grows.
- **Generic internal errors.** An unexpected failure answers `500 {"detail": "Internal server error"}`;
  the cause stays in the server log.
