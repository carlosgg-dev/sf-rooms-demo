"""No request the OpenAPI schema allows makes the app answer a server error.

Schemathesis generates the requests of every route from the schema, so a route added later is
covered too. The requests run on a new, healthy database inside the worktree, with a fixed seed so
the gate and the mutants it judges see the same requests on every run.
"""

from pathlib import Path
from typing import Any

import pytest
import schemathesis
from hypothesis import HealthCheck, settings
from schemathesis import BaseSchema

from rooms_api.main import app_from_env


@pytest.fixture
def api_schema(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> BaseSchema:
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "rooms.db"))
    monkeypatch.setenv("BOOKING_EXPIRY_MINUTES", "15")
    app = app_from_env()
    assert app.openapi()["paths"], "the API registers no route"
    return schemathesis.openapi.from_asgi("/openapi.json", app)


schema = schemathesis.pytest.from_fixture("api_schema")


@schema.parametrize()
@settings(
    max_examples=50,
    derandomize=True,
    deadline=None,
    suppress_health_check=[HealthCheck.function_scoped_fixture, HealthCheck.too_slow],
)
def test_no_request_answers_a_server_error(case: schemathesis.Case[Any]) -> None:
    response = case.call()
    assert response.status_code < 500, f"{case.method} {case.formatted_path}: {response.text}"
