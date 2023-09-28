import os
from datetime import UTC, datetime

from flask import Flask, jsonify
from flask_cors import CORS
from pydantic import ValidationError
from redis import Redis
from rq import Queue

from .models import db
from .routes import NotFound, api


def utcnow() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def create_app(config: dict | None = None) -> Flask:
    app = Flask(__name__)
    app.config.update(
        SQLALCHEMY_DATABASE_URI=os.getenv("DATABASE_URL", "sqlite:///uptime.db"),
        SQLALCHEMY_ENGINE_OPTIONS={"pool_pre_ping": True},
        REDIS_URL=os.getenv("REDIS_URL", "redis://localhost:6379/0"),
        RQ_ASYNC=True,
        CLOCK=utcnow,
    )
    app.config.update(config or {})
    app.json.ensure_ascii = False
    CORS(app, origins=os.getenv("CORS_ORIGINS", "http://localhost:5173").split(","))
    db.init_app(app)

    redis = app.config.get("REDIS_CLIENT") or Redis.from_url(app.config["REDIS_URL"])
    app.extensions["redis"] = redis
    # In tests RQ_ASYNC=False runs jobs inline, in the same process and app context.
    app.extensions["queue"] = Queue("checks", connection=redis, is_async=app.config["RQ_ASYNC"])
    app.register_blueprint(api, url_prefix="/api")

    @app.errorhandler(ValidationError)
    def validation_error(exc: ValidationError):
        errors = {".".join(map(str, e["loc"])) or "body": e["msg"].removeprefix("Value error, ") for e in exc.errors()}
        return jsonify(detail="Please check the form.", errors=errors), 422

    @app.errorhandler(NotFound)
    def not_found(_):
        return jsonify(detail="Monitor not found."), 404

    @app.cli.command("init-db")
    def init_db():
        """Create tables and a few demo monitors on an empty database."""
        from .models import Monitor

        db.create_all()
        if not db.session.query(Monitor).first():
            now = app.config["CLOCK"]()
            for name, url, keyword in [
                ("GitHub", "https://github.com", None),
                ("PyPI", "https://pypi.org", "Python Package Index"),
                ("npm registry", "https://registry.npmjs.org", None),
                ("Broken on purpose", "https://httpbin.org/status/503", None),
            ]:
                db.session.add(Monitor(name=name, url=url, keyword=keyword, created_at=now))
            db.session.commit()

    @app.cli.command("scheduler")
    def scheduler():
        """Enqueue due checks every few seconds (runs forever)."""
        from .scheduler import loop

        loop(app)

    return app
