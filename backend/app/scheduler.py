"""Finds monitors that are due and puts a check job on the queue.

Run as its own process (`flask --app app:create_app scheduler`). Several schedulers may run for redundancy:
a Redis key with NX + expiry makes sure each monitor is enqueued once per interval, whoever gets there first.
"""

import time
from datetime import datetime, timedelta

from redis import Redis
from rq import Queue
from sqlalchemy import select

from .checker import run_check
from .models import Monitor, db


def due_monitors(now: datetime) -> list[Monitor]:
    monitors = db.session.scalars(select(Monitor).where(Monitor.active.is_(True))).all()
    return [m for m in monitors if m.last_checked_at is None or m.last_checked_at + timedelta(seconds=m.interval_seconds) <= now]


def enqueue_due(redis: Redis, queue: Queue, now: datetime) -> list[int]:
    enqueued = []
    for monitor in due_monitors(now):
        # Expires a bit before the next run is due, so a crashed worker cannot block a monitor forever.
        claimed = redis.set(f"monitor:{monitor.id}:scheduled", 1, nx=True, ex=max(1, monitor.interval_seconds - 1))
        if claimed:
            queue.enqueue(run_check, monitor.id, job_timeout=monitor.timeout_seconds + 30, result_ttl=60)
            enqueued.append(monitor.id)
    return enqueued


def loop(app, tick_seconds: int = 5) -> None:  # pragma: no cover - endless loop, the logic above is tested
    with app.app_context():
        while True:
            ids = enqueue_due(app.extensions["redis"], app.extensions["queue"], app.config["CLOCK"]())
            if ids:
                app.logger.info("Enqueued checks for monitors %s", ids)
            db.session.remove()
            time.sleep(tick_seconds)
