# Uptime Monitor

Watches websites: checks each URL on its own schedule in background workers, records response times, opens an incident when a site goes down and closes it when it comes back.

**Stack:** Flask 3 · Redis + RQ (job queue and workers) · SQLAlchemy 2 + PostgreSQL · requests · React 19 + Zustand + TypeScript + Vite · Docker Compose · pytest

## Features

- Monitors with interval (30 s to 15 min), timeout and an optional "page must contain" text
- Dashboard: status dots, 24h uptime, average response time, sparkline of the last 30 checks with failures marked
- Incidents with cause and duration, ongoing ones highlighted in the header
- "Check now", pause / resume, delete
- Auto-refresh every 10 seconds

## Architecture

Three processes from the same image:

```
 scheduler ──every 5 s: which monitors are due?──► Redis queue "checks" ──► worker × N ──► HTTP check
     │                                                                          │
     └── SET monitor:{id}:scheduled NX EX interval                              └──► Postgres: checks, incidents
 api (Flask) ◄── React dashboard
```

- **API** only reads and writes the database and enqueues "check now" jobs. A slow website never blocks an HTTP request.
- **Scheduler** finds due monitors and enqueues one job each. The `SET … NX EX` key means a monitor is enqueued once per interval even if two schedulers run (for redundancy) or a check is slow.
- **Workers** (`rq worker checks`) run the checks in parallel. Scale them with `replicas`.

## What counts as "down"

- A check fails on a connection error, timeout, HTTP status ≥ 400, or missing keyword.
- **One failure is not an outage.** A monitor becomes `down` and an incident opens after 2 failures in a row, so a single network blip does not wake anyone up. One successful check closes the incident.
- Uptime % = successful checks / all checks in the period.

**SSRF guard:** monitors cannot point at `localhost`, private networks or the cloud metadata address (`169.254.169.254`), otherwise the service could be used to probe its own infrastructure. A production version would also re-check the resolved IP at request time.

## Run with Docker

```bash
docker compose up --build
```

- Frontend: http://localhost:5173
- API: http://localhost:8000/api/

Four demo monitors are created, one of them broken on purpose so an incident appears after two checks.

## Run locally

Needs Redis (`docker run -p 6379:6379 redis:7-alpine`). Without `DATABASE_URL` a local SQLite file is used.

```bash
cd backend
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
flask --app app:create_app init-db
flask --app app:create_app run --port 8000      # terminal 1: API
flask --app app:create_app scheduler            # terminal 2: scheduler
rq worker checks                                 # terminal 3: worker (on Windows use WSL, RQ needs fork)

cd frontend                                      # terminal 4
npm install
npm run dev
```

Checked by hand with a real Redis: scheduler → queue → worker → database works end to end, results show up in the API within seconds.

## Tests

```bash
cd backend
pytest
```

20 tests, no network and no Redis needed: outgoing HTTP is mocked with `responses`, Redis with `fakeredis`, and RQ runs jobs inline (`is_async=False`). Covered: first check on create, URL validation and SSRF cases, one failure vs. an outage, incident open and close with duration, timeouts and connection errors, keyword check, uptime maths, pause, scheduler due logic and the "enqueue once" guarantee, summary, delete, sparkline, the init command.

## API

| Method | Path | Description |
| --- | --- | --- |
| `GET/POST` | `/api/monitors` | List with stats / create `{ name, url, interval_seconds, timeout_seconds, keyword }` |
| `GET/PATCH/DELETE` | `/api/monitors/{id}` | Detail with last 50 checks and incidents / edit / delete |
| `POST` | `/api/monitors/{id}/check` | Enqueue a check now (`202`) |
| `GET` | `/api/incidents?open=true` | Incidents |
| `GET` | `/api/summary` | Up / down / paused counts and queue length |

## With more time

- Notifications (email, Telegram, Slack webhook) when an incident opens or closes
- Checks from several regions, "down" only when most regions agree
- Delete old checks after 30 days (or keep hourly aggregates)
