import fakeredis
import pytest
import requests
import responses
from rq import Queue

from app.models import Check, Incident, Monitor, db
from app.scheduler import enqueue_due

URL = "https://shop.example.com/"


def set_response(http, status=200, body="Welcome to the shop", exc=None):
    http.replace(responses.GET, URL, status=status, body=exc or body)


def test_create_runs_first_check(client, monitor):
    mid = monitor()
    m = client.get(f"/api/monitors/{mid}").json
    assert m["state"] == "up" and m["uptime_24h"] == 100.0
    assert m["checks"][0]["status_code"] == 200 and m["checks"][0]["response_ms"] is not None


@pytest.mark.parametrize(
    "payload,field",
    [
        ({"name": "x", "url": "ftp://example.com"}, "url"),
        ({"name": "x", "url": "http://localhost:8000"}, "url"),
        ({"name": "x", "url": "http://192.168.1.10/"}, "url"),
        ({"name": "x", "url": "http://169.254.169.254/latest/meta-data"}, "url"),  # cloud metadata
        ({"name": "x", "url": "https://example.com", "interval_seconds": 5}, "interval_seconds"),
        ({"name": "", "url": "https://example.com"}, "name"),
        ({"name": "x", "url": "https://example.com", "colour": "red"}, "colour"),
    ],
)
def test_validation(client, payload, field):
    r = client.post("/api/monitors", json=payload)
    assert r.status_code == 422 and field in r.json["errors"]


def test_one_failure_is_not_an_outage(client, monitor, http):
    mid = monitor()
    set_response(http, status=503)
    client.post(f"/api/monitors/{mid}/check")
    m = client.get(f"/api/monitors/{mid}").json
    assert m["state"] == "up" and m["incidents"] == []
    assert m["checks"][0]["error"] == "HTTP 503"


def test_two_failures_open_incident_success_closes_it(client, monitor, http, clock):
    mid = monitor()
    set_response(http, status=500)
    client.post(f"/api/monitors/{mid}/check")
    clock.advance(minutes=1)
    client.post(f"/api/monitors/{mid}/check")
    m = client.get(f"/api/monitors/{mid}").json
    assert m["state"] == "down"
    assert [i["cause"] for i in client.get("/api/incidents?open=true").json] == ["HTTP 500"]

    clock.advance(minutes=5)
    client.post(f"/api/monitors/{mid}/check")  # still down: no second incident
    assert Incident.query.count() == 1

    set_response(http)
    clock.advance(minutes=1)
    client.post(f"/api/monitors/{mid}/check")
    incident = client.get("/api/incidents").json[0]
    assert incident["resolved_at"] == "2030-07-01T12:07:00" and incident["duration_seconds"] == 360
    assert client.get(f"/api/monitors/{mid}").json["state"] == "up"


def test_timeout_and_connection_errors(client, monitor, http):
    mid = monitor()
    set_response(http, exc=requests.Timeout())
    client.post(f"/api/monitors/{mid}/check")
    set_response(http, exc=requests.ConnectionError())
    client.post(f"/api/monitors/{mid}/check")
    errors = [c["error"] for c in client.get(f"/api/monitors/{mid}").json["checks"][:2]]
    assert errors == ["ConnectionError", "Timed out after 10s"]


def test_keyword_check(client, monitor, http):
    mid = monitor(keyword="Welcome")
    set_response(http, body="Maintenance in progress")
    client.post(f"/api/monitors/{mid}/check")
    assert client.get(f"/api/monitors/{mid}").json["checks"][0]["error"] == "Keyword “Welcome” not found"


def test_uptime_percent(client, monitor, http, clock):
    mid = monitor()  # 1 ok
    for status in (200, 200, 500):
        set_response(http, status=status)
        clock.advance(minutes=1)
        client.post(f"/api/monitors/{mid}/check")
    assert client.get(f"/api/monitors/{mid}").json["uptime_24h"] == 75.0
    clock.advance(days=2)
    assert client.get(f"/api/monitors/{mid}").json["uptime_24h"] is None  # nothing in the last 24 h
    assert client.get(f"/api/monitors/{mid}").json["uptime_7d"] == 75.0


def test_pause_stops_checks(client, monitor, http):
    mid = monitor()
    client.patch(f"/api/monitors/{mid}", json={"active": False})
    client.post(f"/api/monitors/{mid}/check")
    assert Check.query.count() == 1
    assert client.get(f"/api/monitors/{mid}").json["state"] == "paused"


def test_scheduler_enqueues_only_due_monitors_once(app, client, monitor, clock):
    mid = monitor(interval_seconds=60)
    redis = fakeredis.FakeRedis()
    queue = Queue("checks", connection=redis)  # async queue: jobs wait for a worker
    assert enqueue_due(redis, queue, clock.now) == []  # just checked
    clock.advance(seconds=60)
    assert enqueue_due(redis, queue, clock.now) == [mid]
    assert enqueue_due(redis, queue, clock.now) == []  # a second scheduler does not enqueue it again
    assert queue.count == 1


def test_scheduler_skips_paused(app, clock):
    db.session.add(Monitor(name="Off", url="https://x.example", active=False, created_at=clock.now))
    db.session.commit()
    redis = fakeredis.FakeRedis()
    assert enqueue_due(redis, Queue("checks", connection=redis), clock.now) == []


def test_summary_and_delete(client, monitor, http, clock):
    a = monitor()
    http.add(responses.GET, "https://down.example.com/", status=500)
    b = client.post("/api/monitors", json={"name": "Down", "url": "https://down.example.com/"}).json["id"]
    clock.advance(minutes=1)
    client.post(f"/api/monitors/{b}/check")
    assert client.get("/api/summary").json == {"total": 2, "up": 1, "down": 1, "paused": 0, "queued_jobs": 0}
    assert client.delete(f"/api/monitors/{b}").status_code == 204
    assert client.get(f"/api/monitors/{b}").status_code == 404
    assert a


def test_sparkline_marks_failures(client, monitor, http, clock):
    mid = monitor()
    set_response(http, status=500)
    clock.advance(minutes=1)
    client.post(f"/api/monitors/{mid}/check")
    spark = client.get("/api/monitors").json[0]["sparkline"]
    assert len(spark) == 2 and spark[1] is None and isinstance(spark[0], int)


def test_init_db_command(clock):
    from app import create_app

    app = create_app({"SQLALCHEMY_DATABASE_URI": "sqlite://", "REDIS_CLIENT": fakeredis.FakeRedis(), "CLOCK": clock})
    runner = app.test_cli_runner()
    assert runner.invoke(args=["init-db"]).exit_code == 0
    assert runner.invoke(args=["init-db"]).exit_code == 0
    with app.app_context():
        assert db.session.query(Monitor).count() == 4


def test_check_interval_change(client, monitor):
    mid = monitor()
    r = client.patch(f"/api/monitors/{mid}", json={"interval_seconds": 300})
    assert r.json["interval_seconds"] == 300
    assert client.patch(f"/api/monitors/{mid}", json={"url": "http://127.0.0.1"}).status_code == 422
    assert client.patch("/api/monitors/99", json={"name": "x"}).status_code == 404
