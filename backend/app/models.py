from datetime import datetime

from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


db = SQLAlchemy(model_class=Base)


class Monitor(db.Model):
    __tablename__ = "monitors"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    url: Mapped[str] = mapped_column(String(500))
    interval_seconds: Mapped[int] = mapped_column(default=60)
    timeout_seconds: Mapped[int] = mapped_column(default=10)
    keyword: Mapped[str | None] = mapped_column(String(100), default=None)  # must appear in the body
    active: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[datetime]
    last_checked_at: Mapped[datetime | None] = mapped_column(default=None)
    # up | down | unknown. "down" only after FAILURES_TO_ALERT failures in a row, to ignore one-off blips.
    state: Mapped[str] = mapped_column(String(8), default="unknown")
    consecutive_failures: Mapped[int] = mapped_column(default=0)

    checks: Mapped[list["Check"]] = relationship(back_populates="monitor", cascade="all, delete-orphan")
    incidents: Mapped[list["Incident"]] = relationship(back_populates="monitor", cascade="all, delete-orphan")


class Check(db.Model):
    __tablename__ = "checks"

    id: Mapped[int] = mapped_column(primary_key=True)
    monitor_id: Mapped[int] = mapped_column(ForeignKey("monitors.id"), index=True)
    checked_at: Mapped[datetime] = mapped_column(index=True)
    ok: Mapped[bool]
    status_code: Mapped[int | None] = mapped_column(default=None)
    response_ms: Mapped[int | None] = mapped_column(default=None)
    error: Mapped[str | None] = mapped_column(String(200), default=None)

    monitor: Mapped[Monitor] = relationship(back_populates="checks")


class Incident(db.Model):
    __tablename__ = "incidents"

    id: Mapped[int] = mapped_column(primary_key=True)
    monitor_id: Mapped[int] = mapped_column(ForeignKey("monitors.id"), index=True)
    started_at: Mapped[datetime]
    resolved_at: Mapped[datetime | None] = mapped_column(default=None)
    cause: Mapped[str] = mapped_column(String(200))

    monitor: Mapped[Monitor] = relationship(back_populates="incidents")
