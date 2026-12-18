# AutonomyMetrics — Day 1 starter

An API for comparing synthetic autonomous-driving perception evaluation runs.
**Data is simulated; this is a portfolio project, not an actual autonomous-driving system.**

## Day-1 deliverable

- FastAPI API with live `/docs` documentation
- PostgreSQL 17 running locally in Docker
- SQLAlchemy models and an explicit Alembic migration
- `POST /api/runs`, `GET /api/runs`, `GET /api/runs/{id}`
- `/healthz` (app liveness), `/readyz` (database connectivity)
- API tests using a lightweight SQLite test database

`observations` is intentionally modeled now but has no write endpoint yet; that's Day 2.

## Requirements

- Python 3.11+ (3.12 recommended)
- [uv](https://docs.astral.sh/uv/) Python project manager
- Docker Desktop / Docker Compose

## Start the app (macOS/Linux, from repository root)

```bash
cp .env.example .env
uv sync

docker compose up -d db
# If Docker is still initializing, wait for: docker compose ps
uv run alembic upgrade head
uv run uvicorn app.main:app --app-dir backend --reload
```

Open http://127.0.0.1:8000/docs

Test the database connectivity:

```bash
curl http://127.0.0.1:8000/readyz
```

Create your first evaluation run:

```bash
curl -X POST 'http://127.0.0.1:8000/api/runs' \
  -H 'Content-Type: application/json' \
  -d '{"model_name":"pedestrian-detector","model_version":"v1.0", "dataset_name":"synthetic-urban-scenes"}'

curl http://127.0.0.1:8000/api/runs
```

## Test

```bash
uv run pytest -q
```

The tests verify the HTTP layer and ORM using SQLite. For complete production-like
validation, add PostgreSQL-backed integration tests on Day 2/3.

## Inspect PostgreSQL

```bash
docker compose exec db psql -U autonomy -d autonomymetrics -c '\dt'
docker compose exec db psql -U autonomy -d autonomymetrics -c 'SELECT * FROM evaluation_runs;'
```

## Project layout

```text
backend/app/
  main.py           FastAPI app, liveness and readiness endpoints
  api/runs.py       Run creation and retrieval endpoints
  models.py         SQLAlchemy tables and constraints
  schemas.py        Pydantic request/response validation
  core/config.py    Environment settings
  db/session.py     SQLAlchemy engine and request-scoped sessions
alembic/
  env.py            Loads application models for migrations
  versions/         Versioned schema migrations
tests/              FastAPI endpoint and ORM checks
docker-compose.yml Local PostgreSQL (host port 5433)
```

## Data model rationale

`evaluation_runs` = one model version evaluated on a dataset.
`observations` = counts for a particular scene in a particular run.
Unique `(run_id, scene_id)` prevents duplicate scene ingestion in a run.
`(run_id, condition)` index supports condition-specific comparisons.

## Extend safely on Day 2

1. Add `POST /api/runs/{run_id}/observations` with batch input validation.
2. Return HTTP 409 (or idempotent 200) for duplicate `(run_id, scene_id)`.
3. Build a metrics query for `SUM(tp)`, `SUM(fp)`, `SUM(fn)` grouped by condition.
4. Add PostgreSQL integration tests, especially for uniqueness and transactions.

## Local development notes

- `.env` is deliberately excluded from git.
- Docker only exposes the database on loopback, port 5433; credentials are for local dev only.
- Do not deploy this API publicly as-is: add authentication, least-privilege DB credentials,
  rate limiting, CI, real monitoring, and a safe read-only demo before public hosting.
- Change tables using Alembic migrations, not `Base.metadata.create_all` on app startup.
- For a new model change, use `uv run alembic revision --autogenerate -m 'description'`,
  **review the generated migration**, and then `uv run alembic upgrade head`.
