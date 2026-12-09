"""Every route answers only the generic error when the database fails under it.

The routes come from the OpenAPI schema, so a route added later is covered too. Request bodies take
the example their schema declares; a route whose body has none fails here until it declares one.
"""

from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from rooms_api.main import app_from_env

GENERIC_ERROR = {"detail": "Internal server error"}
VALUES_BY_TYPE: dict[str, Any] = {"integer": 1, "number": 1, "string": "example", "boolean": True}

type Schema = dict[str, Any]


def _resolve(schema: Schema, openapi: Schema) -> Schema:
    reference = schema.get("$ref")
    if reference is None:
        return schema
    resolved: Schema = openapi
    for key in reference.removeprefix("#/").split("/"):
        resolved = resolved[key]
    return resolved


def _example(schema: Schema) -> Any:
    if "example" in schema:
        return schema["example"]
    if schema.get("examples"):
        return schema["examples"][0]
    return VALUES_BY_TYPE.get(schema.get("type", ""))


def _parameter_value(parameter: Schema, openapi: Schema) -> Any:
    return _example(parameter) or _example(_resolve(parameter.get("schema", {}), openapi))


def _request(method: str, path: str, operation: Schema, openapi: Schema) -> dict[str, Any]:
    url, query = path, {}
    for parameter in operation.get("parameters", []):
        value = _parameter_value(parameter, openapi)
        if parameter["in"] == "path":
            url = url.replace("{" + parameter["name"] + "}", str(value))
        elif parameter["in"] == "query" and parameter.get("required"):
            query[parameter["name"]] = value
    request: dict[str, Any] = {"method": method, "url": url, "params": query}
    body = operation.get("requestBody", {}).get("content", {}).get("application/json")
    if body is not None:
        schema = _resolve(body["schema"], openapi)
        if "example" not in schema and not schema.get("examples"):
            pytest.fail(f"{method.upper()} {path}: its request schema declares no example")
        request["json"] = _example(schema)
    return request


def _break_database(path: Path) -> None:
    for leftover in path.parent.glob(path.name + "-*"):
        leftover.unlink()
    path.write_bytes(b"not a SQLite database" * 64)


def test_every_route_hides_internal_errors(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    database_path = tmp_path / "rooms.db"
    monkeypatch.setenv("DATABASE_PATH", str(database_path))
    monkeypatch.setenv("BOOKING_EXPIRY_MINUTES", "15")
    app = app_from_env()

    with TestClient(app, raise_server_exceptions=False) as client:
        _break_database(database_path)
        openapi = app.openapi()
        requests = [
            _request(method, path, operation, openapi)
            for path, operations in openapi["paths"].items()
            for method, operation in operations.items()
        ]
        assert requests, "the API registers no route"
        failures = [
            f"{request['method'].upper()} {request['url']}: {response.status_code} {response.text}"
            for request in requests
            if (response := client.request(**request)).status_code != 500
            or response.json() != GENERIC_ERROR
        ]

    assert not failures, "\n".join(failures)
