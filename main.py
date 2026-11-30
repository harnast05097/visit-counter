from contextlib import asynccontextmanager
from datetime import datetime, time, timezone
from pathlib import Path
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import Cookie, Depends, FastAPI, Response
from sqlalchemy import URL, func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from db import get_session
from models import Base, Visit
from schemas import VisitStats

COOKIE_NAME = "visitor_id"
COOKIE_MAX_AGE = 60 * 60 * 24 * 365 * 10


def _period_starts(now: datetime) -> dict[str, int | None]:
    today = datetime.combine(now.date(), time.min, tzinfo=timezone.utc)
    month = today.replace(day=1)
    year = today.replace(month=1, day=1)
    return {
        "day": int(today.timestamp()),
        "month": int(month.timestamp()),
        "year": int(year.timestamp()),
        "total": None,
    }


async def _get_stats(session: AsyncSession) -> VisitStats:
    starts = _period_starts(datetime.now(timezone.utc))
    visits: dict[str, int] = {}
    unique_visits: dict[str, int] = {}

    for period, start in starts.items():
        statement = select(
            func.count(Visit.id),
            func.count(func.distinct(Visit.visitor_id)),
        )
        if start is not None:
            statement = statement.where(Visit.visited_at >= start)
        result = await session.execute(statement)
        visits[period], unique_visits[period] = result.one()

    return VisitStats(visits=visits, unique_visits=unique_visits)


def create_app(database_path: Path | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        url = URL.create(
            "sqlite+aiosqlite",
            database=str(app.state.database_path),
        )
        engine = create_async_engine(url)
        app.state.session_factory = async_sessionmaker(
            engine,
            expire_on_commit=False,
        )
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        try:
            yield
        finally:
            await engine.dispose()

    app = FastAPI(
        title="Счётчик посещений",
        description="Счётчик посещений с постоянным хранением статистики в SQLite.",
        lifespan=lifespan,
    )
    app.state.database_path = (
        database_path
        if database_path is not None
        else Path(__file__).with_name("visits.sqlite3")
    )

    @app.post("/visit", response_model=VisitStats, tags=["Посещения"])
    async def register_visit(
        response: Response,
        session: Annotated[AsyncSession, Depends(get_session)],
        visitor_id: Annotated[str | None, Cookie(alias=COOKIE_NAME)] = None,
    ):
        try:
            visitor_id_value = str(UUID(visitor_id)) if visitor_id else str(uuid4())
        except ValueError:
            visitor_id_value = str(uuid4())

        session.add(
            Visit(
                visitor_id=visitor_id_value,
                visited_at=int(datetime.now(timezone.utc).timestamp()),
            )
        )
        await session.commit()
        response.set_cookie(
            key=COOKIE_NAME,
            value=visitor_id_value,
            max_age=COOKIE_MAX_AGE,
            httponly=True,
            samesite="lax",
        )
        return await _get_stats(session)

    @app.get("/stats", response_model=VisitStats, tags=["Статистика"])
    async def get_stats(
        session: Annotated[AsyncSession, Depends(get_session)],
    ):
        return await _get_stats(session)

    return app


app = create_app()
