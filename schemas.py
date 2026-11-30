from pydantic import BaseModel


class VisitStats(BaseModel):
    visits: dict[str, int]
    unique_visits: dict[str, int]
