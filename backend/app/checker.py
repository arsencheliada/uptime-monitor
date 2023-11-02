"""One HTTP check and what it means for the monitor's state. Runs inside an RQ worker."""

import time
from datetime import datetime

import requests
from sqlalchemy import select

from .models import Check, Incident, Monitor, db

FAILURES_TO_ALERT = 2
USER_AGENT = "UptimeMonitor/1.0"


def probe(monitor: Monitor) -> tuple[bool, int | None, int | None, str | None]:
    started = time.perf_counter()
    try:
        response = requests.get(
            monitor.url, timeout=monitor.timeout_seconds, allow_redirects=True, headers={"User-Agent": USER_AGENT}
        )
    except requests.Timeout:
        return False, None, None, f"Timed out after {monitor.timeout_seconds}s"
    except requests.RequestException as exc:
        return False, None, None, type(exc).__name__
    elapsed = int((time.perf_counter() - started) * 1000)
    if response.status_code >= 400:
        return False, response.status_code, elapsed, f"HTTP {response.status_code}"
    if monitor.keyword and monitor.keyword not in response.text:
        return False, response.status_code, elapsed, f"Keyword “{monitor.keyword}” not found"
    return True, response.status_code, elapsed, None


def record(monitor: Monitor, ok: bool, status: int | None, ms: int | None, error: str | None, now: datetime) -> Check:
    check = Check(monitor=monitor, checked_at=now, ok=ok, status_code=status, response_ms=ms, error=error)
    db.session.add(check)
    monitor.last_checked_at = now
    open_incident = db.session.scalars(
        select(Incident).where(Incident.monitor_id == monitor.id, Incident.resolved_at.is_(None))
    ).first()

    if ok:
        monitor.consecutive_failures = 0
        monitor.state = "up"
        if open_incident:
            open_incident.resolved_at = now
    else:
        monitor.consecutive_failures += 1
        if monitor.consecutive_failures >= FAILURES_TO_ALERT:
            monitor.state = "down"
            if not open_incident:
                db.session.add(Incident(monitor=monitor, started_at=now, cause=error or "Unknown error"))
    db.session.commit()
    return check


def run_check(monitor_id: int) -> dict | None:
    """RQ job. Builds an app context when running in a worker process."""
    from flask import current_app, has_app_context

    if not has_app_context():
        from . import create_app

        with create_app().app_context():
            return run_check(monitor_id)

    monitor = db.session.get(Monitor, monitor_id)
    if monitor is None or not monitor.active:
        return None
    now = current_app.config["CLOCK"]()
    check = record(monitor, *probe(monitor), now)
    return {"monitor_id": monitor_id, "ok": check.ok, "error": check.error}
