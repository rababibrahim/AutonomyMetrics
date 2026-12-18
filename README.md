# AutonomyMetrics — Perception model evaluation platform

An API for comparing synthetic autonomous-driving perception evaluation runs.
**Data is simulated; this is a portfolio project, not an actual autonomous-driving system.**

## Day-1 deliverable

- FastAPI API with live `/docs` documentation
- PostgreSQL 17 running locally in Docker
- SQLAlchemy models and an explicit Alembic migration
- `POST /api/runs`, `GET /api/runs`, `GET /api/runs/{id}`
- `/healthz` (app liveness), `/readyz` (database connectivity)
- API tests using a lightweight SQLite test database

Day 2 adds validated atomic batch ingestion and a reproducible synthetic-data generator. See [DAY2_GUIDE.md](DAY2_GUIDE.md).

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

## Day 2: ingestion

- `POST /api/runs/{run_id}/observations` accepts 1–500 scene observations atomically.
- `GET /api/runs/{run_id}/observations?limit=100&offset=0` lists ingested scenes.
- Repeated `(run_id, scene_id)` values return HTTP 409 (no partial writes).
- Run `uv run python scripts/seed_evaluations.py --scenes 300` for synthetic data.
- `uv run pytest -q` runs API tests and synthetic-data checks; the PostgreSQL integration test is opt-in.

Day 3 added SQL aggregation (`SUM(tp)`, `SUM(fp)`, `SUM(fn)`) and precision/recall/F1 comparisons.

## Local development notes

- `.env` is deliberately excluded from git.
- Docker only exposes the database on loopback, port 5433; credentials are for local dev only.
- Do not deploy this API publicly as-is: add authentication, least-privilege DB credentials,
  rate limiting, CI, real monitoring, and a safe read-only demo before public hosting.
- Change tables using Alembic migrations, not `Base.metadata.create_all` on app startup.
- For a new model change, use `uv run alembic revision --autogenerate -m 'description'`,
  **review the generated migration**, and then `uv run alembic upgrade head`.

## Day 3 — Metrics and model comparisons

After generating synthetic evaluation observations using `scripts/seed_evaluations.py`, the backend exposes:

- `GET /api/runs/{run_id}/metrics`: micro-averaged precision, recall and F1, overall and by condition.
- `GET /api/comparisons?baseline=<UUID>&candidate=<UUID>&threshold_pp=3`: compare matching scenes and report per-condition recall regressions (threshold in percentage points).

Metrics are fractions between `0` and `1`. Zero-denominator values return `0.0` by convention. Comparisons require matched scene IDs, conditions and ground-truth counts; mismatches return `422`.

See [DAY3_GUIDE.md](DAY3_GUIDE.md) for detailed commands and explanations.

## Day 4 — React dashboard

The `frontend/` directory adds a responsive React + TypeScript dashboard for choosing two compatible model runs, comparing precision/recall/F1, and inspecting condition-level recall regressions.

Start the FastAPI backend, generate synthetic sample data, then run:

```bash
cd frontend
npm install
npm run dev
```

Open http://127.0.0.1:5173. See [DAY4_GUIDE.md](DAY4_GUIDE.md) for setup, tests, and a walkthrough.

**All data is synthetic.** This portfolio demo is not a vehicle safety or model certification tool.

## Day 5 — Regression gate and ingestion reliability

See [DAY5_GUIDE.md](DAY5_GUIDE.md) for a reproducible workflow using synthetic JSONL evaluation datasets, Pydantic prevalidation, safe `--resume` behavior, and a command-line recall regression gate with nonzero exit codes. Backend CI runs the tests against PostgreSQL in GitHub Actions. The public-hosted demo and production safeguards are future work.
