from datetime import datetime, timedelta

import fakeredis
import pytest
import responses

from app import create_app
from app.models import db


class Clock:
    def __init__(self):
        self.now = datetime(2030, 7, 1, 12, 0)

    def advance(self, **kwargs):
        self.now += timedelta(**kwargs)

    def __call__(self):
        return self.now


@pytest.fixture()
def clock():
    return Clock()


@pytest.fixture()
def app(clock):
    app = create_app({
        "SQLALCHEMY_DATABASE_URI": "sqlite://", "CLOCK": clock, "TESTING": True,
        "REDIS_CLIENT": fakeredis.FakeRedis(), "RQ_ASYNC": False,
    })
    with app.app_context():
        db.create_all()
        yield app


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def http():
    """No real network in tests: every outgoing request must be registered here."""
    with responses.RequestsMock(assert_all_requests_are_fired=False) as mock:
        yield mock


@pytest.fixture()
def monitor(client, http):
    def _monitor(url="https://shop.example.com/", status=200, body="Welcome to the shop", **extra):
        http.add(responses.GET, url, status=status, body=body)
        r = client.post("/api/monitors", json={"name": "Shop", "url": url, **extra})
        assert r.status_code == 201, r.json
        return r.json["id"]

    return _monitor
