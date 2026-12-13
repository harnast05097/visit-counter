from pydantic import BaseModel, Field


class VisitStats(BaseModel):
    visits: dict[str, int]
    unique_visits: dict[str, int]
    by_month: dict[str, int] = Field(default_factory=dict)
    by_weekday: dict[str, int] = Field(default_factory=dict)
    by_hour: dict[str, int] = Field(default_factory=dict)
    by_browser: dict[str, int] = Field(default_factory=dict)
