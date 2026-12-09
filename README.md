# sf-rooms-demo

An HTTP API to book the meeting rooms of an office, for the office's internal integrations. It has
no user interface and no authentication; all times are UTC. See `ARCHITECTURE.md` for the product
scope, the structure and the decisions behind it.

Stack: Python 3.14, FastAPI, SQLite, managed with [uv](https://docs.astral.sh/uv/).

## Install

```sh
uv sync
cp .env.example .env
```

`.env` sets `DATABASE_PATH`, the SQLite file the app uses (`data/rooms.db` by default). It is
created on first use.

## Run

```sh
uv run --env-file .env uvicorn --factory rooms_api.main:app_from_env --port 8000
```

The interactive API documentation is served at <http://localhost:8000/docs>, and
`GET /health` answers `{"status": "ok"}` when the database answers.

## Test

```sh
./scripts/verify.sh           # every quality gate
./scripts/verify.sh --final   # mutation testing of the whole project
uv run pytest                 # only the tests
```

| Gate | Tool | Checks |
|---|---|---|
| `format`, `lint` | ruff | One code style; no lint warnings |
| `complexity` | ruff (C901) | Cyclomatic complexity of 8 at most per function |
| `size` | `scripts/check_size.py` | 300 lines per file and 40 per function in `src/` |
| `types` | mypy `--strict` | No type errors |
| `architecture` | import-linter | `api → services → domain`, `storage → domain`; `api` never imports `storage` |
| `unit`, `integration` | pytest | `tests/unit`; `tests/integration` against a real SQLite file |
| `internal-errors` | pytest | Every route answers only a generic 500 when the database fails |
| `no-server-errors` | schemathesis | No request the OpenAPI schema allows answers a 5xx on a healthy database |
| `acceptance` | pytest-bdd | Every Gherkin scenario in `features/`, through the HTTP API |
| `coverage` | coverage.py | 90 % of lines and branches of `src/rooms_api` |
| `mutation` | mutmut | Every mutant of the changed code killed; the whole project with `--final` |
| `no-test-evasion`, `no-secrets` | `scripts/verify.sh` | No skipped tests or tool exclusions, no credentials, in the changes against `main` |

## Software factory

This project is built with the software-factory Claude Code plugin, which turns GitHub issues into
specs, code and pull requests:

- `.software-factory/` holds its configuration, the list of protected files (the rules of the
  project, which change only through a pull request of the owner) and the retrospectives.
- `scripts/verify.sh` runs every quality gate. People, agents and CI run the same script.
- `.github/workflows/ci.yml` runs `scripts/verify.sh` on every pull request and on `main`; its
  `verify` job is the check required to merge.

The project does not depend on the factory: it installs, runs and tests with the commands above.
