# sf-rooms-demo

HTTP API to book the meeting rooms of an office. Python 3.14, FastAPI, SQLite.

## Install

```sh
uv sync
cp .env.example .env
```

## Run

```sh
uv run --env-file .env uvicorn --factory rooms_api.main:app_from_env --port 8000
```

## Test

- Every gate: `./scripts/verify.sh`
- Final verification (whole-project mutation): `./scripts/verify.sh --final`
- Unit tests only: `uv run pytest tests/unit`

## Test data

There is no shared dataset: each test and each acceptance scenario creates its own SQLite file in a
temporary folder.

## software-factory

- Product and structure: `ARCHITECTURE.md`. Configuration: `.software-factory/config.yml`.
- `.env.example` holds synthetic values only. Each worktree copies it to `.env`.
- Each worktree has its own database: `data/rooms.db` inside the worktree, set by `DATABASE_PATH`.
- Files in `.software-factory/protected-files` change only through a pull request of the owner.

## Commits

These rules override any general commit rule of the user or the tools for this project.

Conventional Commits in English, with an optional scope. A commit written by an agent names it in
an `Agent:` trailer, and every commit names its issue in a `Refs:` trailer:

```sh
git -C "<worktree>" commit -m "<type>[(<scope>)]: <description>" \
  --trailer "Agent: <agent>" --trailer "Refs: #<issue>"
```

A commit without `Agent:` was made by a person. The git identity is the owner's for every commit.

Types: `feat`, `fix`, `docs`, `style`, `refactor`, `perf`, `test`, `build`, `ci`, `chore`, `revert`.
The scope is a noun naming a part of the codebase. A breaking change adds `!` before the colon:
`<type>[(<scope>)]!: <description>`. Pull request titles follow the same format.
