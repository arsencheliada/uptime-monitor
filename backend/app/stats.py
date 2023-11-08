from datetime import datetime, timedelta

from sqlalchemy import func, select

from .models import Check, Incident, Monitor, db


def uptime(monitor_id: int, since: datetime) -> float | None:
    total, ok = db.session.execute(
        select(func.count(Check.id), func.count(Check.id).filter(Check.ok.is_(True)))
        .where(Check.monitor_id == monitor_id, Check.checked_at >= since)
    ).one()
    return round(ok * 100 / total, 2) if total else None


def avg_response(monitor_id: int, since: datetime) -> int | None:
    value = db.session.scalar(
        select(func.avg(Check.response_ms)).where(
            Check.monitor_id == monitor_id, Check.checked_at >= since, Check.ok.is_(True)
        )
    )
    return round(value) if value is not None else None


def recent_checks(monitor_id: int, limit: int = 50) -> list[Check]:
    rows = db.session.scalars(
        select(Check).where(Check.monitor_id == monitor_id).order_by(Check.checked_at.desc(), Check.id.desc()).limit(limit)
    ).all()
    return list(reversed(rows))


def monitor_summary(m: Monitor, now: datetime) -> dict:
    day = now - timedelta(days=1)
    return {
        "id": m.id, "name": m.name, "url": m.url, "interval_seconds": m.interval_seconds,
        "timeout_seconds": m.timeout_seconds, "keyword": m.keyword, "active": m.active,
        "state": m.state if m.active else "paused",
        "last_checked_at": m.last_checked_at.isoformat() if m.last_checked_at else None,
        "uptime_24h": uptime(m.id, day),
        "uptime_7d": uptime(m.id, now - timedelta(days=7)),
        "avg_response_ms_24h": avg_response(m.id, day),
        "sparkline": [c.response_ms if c.ok else None for c in recent_checks(m.id, 30)],
    }


def incident_dict(i: Incident, now: datetime) -> dict:
    end = i.resolved_at or now
    return {
        "id": i.id, "monitor_id": i.monitor_id, "monitor_name": i.monitor.name, "cause": i.cause,
        "started_at": i.started_at.isoformat(), "resolved_at": i.resolved_at.isoformat() if i.resolved_at else None,
        "duration_seconds": int((end - i.started_at).total_seconds()),
    }
