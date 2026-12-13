from sqlalchemy import BigInteger, Index, Integer, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Visit(Base):
    __tablename__ = "visit"
    __table_args__ = (Index("ix_visit_visited_at", "visited_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    visitor_id: Mapped[str] = mapped_column(String(36), nullable=False)
    visited_at: Mapped[int] = mapped_column(BigInteger, nullable=False)
    browser: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="Other",
        server_default="Other",
    )
