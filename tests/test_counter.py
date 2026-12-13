import asyncio
import sqlite3
from datetime import datetime, timezone

from fastapi.testclient import TestClient
import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from main import _detect_browser, _get_stats, create_app
from models import Base, Visit


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(tmp_path / "test.sqlite3")) as test_client:
        yield test_client


def test_stats_are_zero_before_any_visits(client):
    response = client.get("/stats")

    assert response.status_code == 200
    stats = response.json()
    assert stats["visits"] == {"day": 0, "month": 0, "year": 0, "total": 0}
    assert stats["unique_visits"] == {
        "day": 0,
        "month": 0,
        "year": 0,
        "total": 0,
    }
    assert len(stats["by_month"]) == 12
    assert set(stats["by_weekday"].values()) == {0}
    assert set(stats["by_hour"].values()) == {0}
    assert set(stats["by_browser"].values()) == {0}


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
    assert stats["by_browser"]["Other"] == 2
    assert client.cookies.get("visitor_id") is not None


def test_invalid_visitor_cookie_is_replaced_with_new_id(client):
    client.cookies.set("visitor_id", "not-a-valid-uuid")

    response = client.post("/visit")

    assert response.status_code == 200
    assert response.json()["visits"]["total"] == 1
    assert response.cookies.get("visitor_id") != "not-a-valid-uuid"


def test_stats_group_visits_by_browser(client):
    response = client.post(
        "/visit",
        headers={
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 Chrome/131.0.0.0 "
                "Safari/537.36 Edg/131.0.0.0"
            )
        },
    )

    assert response.status_code == 200
    assert response.json()["by_browser"]["Edge"] == 1
    assert sum(response.json()["by_browser"].values()) == 1


@pytest.mark.parametrize(
    ("user_agent", "expected_browser"),
    [
        (None, "Other"),
        ("OPR/100.0.0.0", "Opera"),
        ("Mozilla/5.0 YaBrowser/24.0", "Yandex"),
        ("Mozilla/5.0 Chrome/131.0.0.0", "Chrome"),
        ("Mozilla/5.0 Version/17.0 Safari/605.1.15", "Safari"),
    ],
)
def test_detect_browser_for_supported_user_agents(
    user_agent,
    expected_browser,
):
    assert _detect_browser(user_agent) == expected_browser


def test_stats_group_visits_by_utc_calendar_buckets(client):
    response = client.post("/visit")
    stats = response.json()

    assert sum(stats["by_month"].values()) == 1
    assert sum(stats["by_weekday"].values()) == 1
    assert sum(stats["by_hour"].values()) == 1


def test_get_stats_groups_stored_visits_by_date_and_browser():
    async def run_test():
        engine = create_async_engine("sqlite+aiosqlite://")
        try:
            async with engine.begin() as connection:
                await connection.run_sync(Base.metadata.create_all)

            session_factory = async_sessionmaker(
                engine,
                expire_on_commit=False,
            )
            async with session_factory() as session:
                visited_at = int(
                    datetime(
                        2024,
                        4,
                        3,
                        10,
                        30,
                        tzinfo=timezone.utc,
                    ).timestamp()
                )
                session.add(
                    Visit(
                        visitor_id="11111111-1111-4111-8111-111111111111",
                        visited_at=visited_at,
                        browser="Yandex",
                    )
                )
                await session.commit()

                stats = await _get_stats(session)

                assert stats.visits["total"] == 1
                assert stats.by_month["04"] == 1
                assert stats.by_weekday["Wed"] == 1
                assert stats.by_hour["10"] == 1
                assert stats.by_browser["Yandex"] == 1
        finally:
            await engine.dispose()

    asyncio.run(run_test())


def test_badge_png_displays_visit_stats(client):
    client.post("/visit")

    response = client.get("/badge.png")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("image/png")
    assert response.content.startswith(b"\x89PNG\r\n\x1a\n")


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


def test_startup_adds_browser_column_to_existing_database(tmp_path):
    database_path = tmp_path / "legacy.sqlite3"
    with sqlite3.connect(database_path) as connection:
        connection.execute(
            "CREATE TABLE visit ("
            "id INTEGER PRIMARY KEY, visitor_id VARCHAR(36) NOT NULL, "
            "visited_at BIGINT NOT NULL)"
        )

    with TestClient(create_app(database_path)) as client:
        response = client.post("/visit", headers={"User-Agent": "Firefox/120"})

    assert response.status_code == 200
    assert response.json()["by_browser"]["Firefox"] == 1
