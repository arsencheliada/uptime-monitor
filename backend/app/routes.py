from flask import Blueprint, current_app, request
from sqlalchemy import select

from . import stats
from .checker import run_check
from .models import Incident, Monitor, db
from .schemas import MonitorIn, MonitorPatch

api = Blueprint("api", __name__)


class NotFound(Exception):
    pass


def now():
    return current_app.config["CLOCK"]()


def body() -> dict:
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


def get_monitor(monitor_id: int) -> Monitor:
    monitor = db.session.get(Monitor, monitor_id)
    if monitor is None:
        raise NotFound()
    return monitor


@api.get("/monitors")
def list_monitors():
    t = now()
    return [stats.monitor_summary(m, t) for m in db.session.scalars(select(Monitor).order_by(Monitor.name))]


@api.post("/monitors")
def create_monitor():
    data = MonitorIn.model_validate(body())
    monitor = Monitor(**data.model_dump(), created_at=now())
    db.session.add(monitor)
    db.session.commit()
    current_app.extensions["queue"].enqueue(run_check, monitor.id)  # first check right away
    return stats.monitor_summary(monitor, now()), 201


@api.get("/monitors/<int:monitor_id>")
def monitor_detail(monitor_id: int):
    m = get_monitor(monitor_id)
    t = now()
    checks = stats.recent_checks(m.id, 50)
    incidents = db.session.scalars(
        select(Incident).where(Incident.monitor_id == m.id).order_by(Incident.started_at.desc()).limit(20)
    ).all()
    return {
        **stats.monitor_summary(m, t),
        "checks": [
            {"checked_at": c.checked_at.isoformat(), "ok": c.ok, "status_code": c.status_code,
             "response_ms": c.response_ms, "error": c.error}
            for c in reversed(checks)
        ],
        "incidents": [stats.incident_dict(i, t) for i in incidents],
    }


@api.patch("/monitors/<int:monitor_id>")
def update_monitor(monitor_id: int):
    m = get_monitor(monitor_id)
    for key, value in MonitorPatch.model_validate(body()).model_dump(exclude_unset=True).items():
        setattr(m, key, value)
    if not m.active:
        m.state = "unknown"
        m.consecutive_failures = 0
    db.session.commit()
    return stats.monitor_summary(m, now())


@api.delete("/monitors/<int:monitor_id>")
def delete_monitor(monitor_id: int):
    db.session.delete(get_monitor(monitor_id))
    db.session.commit()
    return "", 204


@api.post("/monitors/<int:monitor_id>/check")
def check_now(monitor_id: int):
    m = get_monitor(monitor_id)
    job = current_app.extensions["queue"].enqueue(run_check, m.id)
    return {"job_id": job.id, "status": job.get_status(refresh=False)}, 202


@api.get("/incidents")
def incidents():
    stmt = select(Incident).order_by(Incident.started_at.desc()).limit(50)
    if request.args.get("open") == "true":
        stmt = stmt.where(Incident.resolved_at.is_(None))
    t = now()
    return [stats.incident_dict(i, t) for i in db.session.scalars(stmt)]


@api.get("/summary")
def summary():
    monitors = db.session.scalars(select(Monitor)).all()
    queue = current_app.extensions["queue"]
    return {
        "total": len(monitors),
        "up": sum(m.active and m.state == "up" for m in monitors),
        "down": sum(m.active and m.state == "down" for m in monitors),
        "paused": sum(not m.active for m in monitors),
        "queued_jobs": queue.count,
    }
