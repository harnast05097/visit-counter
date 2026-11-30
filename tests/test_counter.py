from fastapi.testclient import TestClient
import pytest

from main import create_app


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(tmp_path / "test.sqlite3")) as test_client:
        yield test_client


def test_stats_are_zero_before_any_visits(client):
    response = client.get("/stats")

    assert response.status_code == 200
    assert response.json() == {
        "visits": {"day": 0, "month": 0, "year": 0, "total": 0},
        "unique_visits": {"day": 0, "month": 0, "year": 0, "total": 0},
    }


def test_repeated_visits_count_once_as_unique_per_browser(client):
    first = client.post("/visit")
    second = client.post("/visit")

    assert first.status_code == 200
    assert second.status_code == 200
    stats = second.json()
    assert stats["visits"] == {"day": 2, "month": 2, "year": 2, "total": 2}
    assert stats["unique_visits"] == {
        "day": 1,
        "month": 1,
        "year": 1,
        "total": 1,
    }
    assert client.cookies.get("visitor_id") is not None


def test_stats_persist_after_application_restart(tmp_path):
    database_path = tmp_path / "persistent.sqlite3"
    with TestClient(create_app(database_path)) as first_client:
        first_client.post("/visit")
        visitor_cookie = first_client.cookies.get("visitor_id")

    with TestClient(create_app(database_path)) as second_client:
        second_client.cookies.set("visitor_id", visitor_cookie)
        response = second_client.post("/visit")

    assert response.json()["visits"]["total"] == 2
    assert response.json()["unique_visits"]["total"] == 1
