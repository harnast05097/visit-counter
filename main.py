from contextlib import asynccontextmanager
from datetime import datetime, time, timezone
from io import BytesIO
from pathlib import Path
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import Cookie, Depends, FastAPI, Header, Response
from PIL import Image, ImageDraw
from sqlalchemy import URL, func, select, text
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from db import get_session
from models import Base, Visit
from schemas import VisitStats

COOKIE_NAME = "visitor_id"
COOKIE_MAX_AGE = 60 * 60 * 24 * 365 * 10
WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
BROWSERS = ("Chrome", "Firefox", "Safari", "Edge", "Opera", "Yandex", "Other")


def _detect_browser(user_agent: str | None) -> str:
    if not user_agent:
        return "Other"
    ua = user_agent.lower()
    if "edg/" in ua or "edge/" in ua:
        return "Edge"
    if "opr/" in ua or "opera" in ua:
        return "Opera"
    if "yabrowser" in ua:
        return "Yandex"
    if "chrome/" in ua or "crios/" in ua:
        return "Chrome"
    if "firefox/" in ua or "fxios/" in ua:
        return "Firefox"
    if "safari/" in ua and "chrome" not in ua:
        return "Safari"
    return "Other"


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

    by_month = {f"{m:02d}": 0 for m in range(1, 13)}
    by_weekday = {name: 0 for name in WEEKDAYS}
    by_hour = {f"{h:02d}": 0 for h in range(24)}
    by_browser = dict.fromkeys(BROWSERS, 0)

    rows = (
        await session.execute(select(Visit.visited_at, Visit.browser))
    ).all()
    for visited_at, browser in rows:
        dt = datetime.fromtimestamp(visited_at, tz=timezone.utc)
        by_month[f"{dt.month:02d}"] += 1
        by_weekday[WEEKDAYS[dt.weekday()]] += 1
        by_hour[f"{dt.hour:02d}"] += 1
        b_name = browser or "Other"
        by_browser[b_name] = by_browser.get(b_name, 0) + 1

    return VisitStats(
        visits=visits,
        unique_visits=unique_visits,
        by_month=by_month,
        by_weekday=by_weekday,
        by_hour=by_hour,
        by_browser=by_browser,
    )


def _render_badge(stats: VisitStats) -> bytes:
    total = stats.visits.get("total", 0)
    unique = stats.unique_visits.get("total", 0)
    img = Image.new("RGB", (260, 44), color=(30, 32, 38))
    draw = ImageDraw.Draw(img)
    draw.rectangle([0, 0, 259, 43], outline=(70, 75, 88), width=1)
    draw.text((12, 8), f"Visits: {total}", fill=(240, 244, 248))
    draw.text((12, 24), f"Unique: {unique}", fill=(130, 200, 255))
    buf = BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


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
            columns = await connection.execute(
                text("PRAGMA table_info(visit)")
            )
            if "browser" not in {row[1] for row in columns}:
                await connection.execute(
                    text(
                        "ALTER TABLE visit ADD COLUMN browser "
                        "VARCHAR(32) NOT NULL DEFAULT 'Other'"
                    )
                )
        try:
            yield
        finally:
            await engine.dispose()

    app = FastAPI(
        title="Счётчик посещений",
        description=(
            "Счётчик посещений с постоянным хранением статистики в SQLite."
        ),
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
        user_agent: Annotated[str | None, Header(alias="User-Agent")] = None,
    ):
        try:
            visitor_id_value = (
                str(UUID(visitor_id)) if visitor_id else str(uuid4())
            )
        except ValueError:
            visitor_id_value = str(uuid4())

        session.add(
            Visit(
                visitor_id=visitor_id_value,
                visited_at=int(datetime.now(timezone.utc).timestamp()),
                browser=_detect_browser(user_agent),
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

    @app.get("/badge.png", tags=["Виджет"])
    async def get_badge(
        session: Annotated[AsyncSession, Depends(get_session)],
    ):
        stats = await _get_stats(session)
        return Response(content=_render_badge(stats), media_type="image/png")

    return app


app = create_app()
