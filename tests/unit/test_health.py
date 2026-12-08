from fastapi.testclient import TestClient

from rooms_api.api.app import create_app


def _healthy_database() -> None:
    return None


def _failing_database() -> None:
    raise RuntimeError("disk I/O error at /secret/path")


def test_health_answers_ok_when_the_database_answers() -> None:
    client = TestClient(create_app(check_database=_healthy_database))

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_health_hides_the_cause_when_the_database_fails() -> None:
    client = TestClient(create_app(check_database=_failing_database), raise_server_exceptions=False)

    response = client.get("/health")

    assert response.status_code == 500
    assert response.json() == {"detail": "Internal server error"}


def test_names_the_api_in_its_schema() -> None:
    client = TestClient(create_app(check_database=_healthy_database))

    assert client.get("/openapi.json").json()["info"]["title"] == "Rooms API"
