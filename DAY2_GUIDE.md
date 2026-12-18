# Day 2 — Observation ingestion and synthetic evaluation data

## Your goal

By the end of Day 2, each model evaluation run should accept scene-level counts,
reject invalid or duplicate data, and expose ingested observations via a read API.
You should be able to generate synthetic observations for **two comparable model versions**.

The seed data is simulated and is **not** real vehicle sensor or perception-model output.

## Why the existing database schema is enough

Day 1 already created the `observations` table and its Alembic migration with:

- Foreign key `run_id -> evaluation_runs.id`
- Unique `(run_id, scene_id)` constraint
- Nonnegative count `CHECK` constraints
- Index on `(run_id, condition)` for future analytics

No new database migration is needed today.

## API contract

### `POST /api/runs/{run_id}/observations`

Request:

```json
{
  "observations": [
    {
      "scene_id": "scene-001",
      "condition": "rain",
      "true_positives": 8,
      "false_positives": 1,
      "false_negatives": 2
    }
  ]
}
```

Response `201 Created`:

```json
{"run_id": "<uuid>", "inserted": 1}
```

Rules:
- One batch contains 1–500 observations.
- IDs and conditions must be non-empty strings; counts must be nonnegative integers.
- Scene IDs must be distinct within a batch and unique per run.
- Requesting an unknown run returns `404`.
- Duplicates already in the database return `409` and roll back **the entire batch**.
- Invalid requests return `422` and don't write anything.

### `GET /api/runs/{run_id}/observations?limit=10&offset=0`

Returns a JSON list ordered by `scene_id`, with each observation's database ID,
run ID, scene ID, condition, and counts.

## Run locally

From the root of your checked-out repository:

```bash
uv sync
# Your .env and DB should still exist from Day 1.
docker compose up -d db
uv run alembic upgrade head
uv run uvicorn app.main:app --app-dir backend --reload
```

In a second terminal:

```bash
curl -sS http://localhost:8000/readyz
uv run pytest -q
```

## Manual test with curl

Create one run:

```bash
curl -sS -X POST http://localhost:8000/api/runs \
  -H 'Content-Type: application/json' \
  -d '{"model_name":"pedestrian-detector", "model_version":"v1.0", "dataset_name":"synthetic-city-scenes"}'
```

Copy the `id` value from the JSON response, then:

```bash
RUN_ID='<paste-the-run-id>'
curl -i -X POST "http://localhost:8000/api/runs/$RUN_ID/observations" \
  -H 'Content-Type: application/json' \
  -d '{"observations":[{"scene_id":"scene-001","condition":"rain","true_positives":8,"false_positives":1,"false_negatives":2}]}'

curl -sS "http://localhost:8000/api/runs/$RUN_ID/observations"
```

Re-run the POST: you should see `409 Conflict`, confirming duplicate protection.

## Generate realistic *synthetic* data

```bash
uv run python scripts/seed_evaluations.py --scenes 300
```

The script creates two runs (`v1.0` and `v2.0`) using the same scene IDs and
conditions, with 300 observations each. It generates one primary condition
label per scene (`daylight`, `night`, `rain`, or `fog`). The candidate model is
intentionally worse in rain and stronger in daylight so Day 3 can demonstrate
regression detection. Use `--scenes 2000` for a bigger dataset.

Inspect the data:

```bash
curl -sS http://localhost:8000/api/runs
# Use one of the returned run IDs:
curl -sS "http://localhost:8000/api/runs/$RUN_ID/observations?limit=5"
```

## Optional PostgreSQL integration test

The default pytest suite uses SQLite for fast feedback. To prove that the
constraints behave correctly in **PostgreSQL**, create a separate test DB:

```bash
docker compose exec db psql -U autonomy -d postgres -c 'CREATE DATABASE autonomymetrics_test;'
```

Run:

```bash
POSTGRES_TEST_DATABASE_URL='postgresql+psycopg://autonomy:autonomy_dev@localhost:5433/autonomymetrics_test' \
  uv run pytest tests/test_postgres_integration.py -q
```

The test **creates and drops tables**, so it refuses to run unless the database
name is exactly `autonomymetrics_test`. If the database already exists, skip
creating it again.

## Why this is backend-engineering work

- Pydantic enforces an explicit HTTP request contract.
- FastAPI handles routing, dependency injection, and structured responses.
- SQLAlchemy owns transaction boundaries and persistence.
- PostgreSQL enforces correctness under concurrent writes through its unique
  constraint; an application-only duplicate check would be race-prone.
- The transaction is atomic, so a conflict can't leave half the batch written.
- The synthetic generator produces reproducible input data that is useful for
  benchmarking future query and data-pipeline work.

## Next: Day 3

Build grouped count queries and model comparisons. For each run and condition:

`precision = TP/(TP+FP)`, `recall = TP/(TP+FN)`, and
`F1 = 2*precision*recall/(precision+recall)`.

Be deliberate about zero-denominator behavior and SQL aggregation semantics.
