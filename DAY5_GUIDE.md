# Day 5 — Reliable ingestion, automated regression gates, and backend CI

**Goal:** Make the existing FastAPI/PostgreSQL evaluation platform safer to use and easier to verify. This day does not change the database schema or React UI. All data in the demo is synthetic.

## What's added

| File | Purpose |
| --- | --- |
| `scripts/export_synthetic_jsonl.py` | Export reproducible baseline/candidate input files for an explicit ingestion workflow. |
| `scripts/ingest_observations.py` | Validate an entire JSONL file before writing, batch uploads, and safely resume without overwriting conflicting scenes. |
| `scripts/regression_gate.py` | Non-zero exit code for recall regressions, insufficient scene counts, or missing required conditions. |
| `tests/test_day5_ingestion.py` | Validations, duplicate detection, multi-batch resumption, mismatched-data protection. |
| `tests/test_day5_regression_gate.py` | Release gate decisions from actual comparison API responses. |
| `tests/test_postgres_integration.py` | Additional PostgreSQL integration test for import + comparison. |
| `.github/workflows/backend-ci.yml` | Run unit/API tests and PostgreSQL integration tests on pushes and PRs. |

## 1. Start backend and PostgreSQL

From the repository root:

```bash
docker compose up -d db
uv sync --python 3.12
uv run alembic upgrade head
uv run uvicorn app.main:app --app-dir backend --reload
```

The API should be available at http://127.0.0.1:8000/docs. A separate React terminal can continue running `npm run dev` from `frontend/`.

## 2. Export two comparable synthetic datasets

In a *second* terminal at repository root:

```bash
uv run python scripts/export_synthetic_jsonl.py --scenes 300
```

This creates `demo_data/baseline.jsonl` and `demo_data/candidate.jsonl`. They have identical scene IDs, conditions, and ground-truth object counts but different simulated detections. `demo_data/` is ignored by Git; these are generated files, not real vehicle sensor recordings.

## 3. Create the two runs

In the second terminal:

```bash
curl -sS -X POST http://127.0.0.1:8000/api/runs \
  -H 'Content-Type: application/json' \
  -d '{"model_name":"pedestrian-detector","model_version":"v1.0","dataset_name":"day5-synthetic"}'

curl -sS -X POST http://127.0.0.1:8000/api/runs \
  -H 'Content-Type: application/json' \
  -d '{"model_name":"pedestrian-detector","model_version":"v2.0","dataset_name":"day5-synthetic"}'
```

Copy each returned `id` into these shell variables (without angle brackets):

```bash
BASELINE='<baseline-uuid>'
CANDIDATE='<candidate-uuid>'
```

## 4. Validate first, then ingest

```bash
# No writes: validates every row with the same Pydantic schema as FastAPI.
uv run python scripts/ingest_observations.py --file demo_data/baseline.jsonl --run-id "$BASELINE" --dry-run

# Inserts in 200-row batches, each atomic.
uv run python scripts/ingest_observations.py --file demo_data/baseline.jsonl --run-id "$BASELINE"
uv run python scripts/ingest_observations.py --file demo_data/candidate.jsonl --run-id "$CANDIDATE"
```

Expected: 300 uploaded for each run. No need to run the Day 2 seeder as well; doing so creates extra runs, and the new JSONL workflow is intended to demonstrate an independent data-ingestion pipeline.

Re-running the same upload **without** `--resume` will fail on duplicate scenes. That's intentional. To safely recover from an interrupted upload, use:

```bash
uv run python scripts/ingest_observations.py --file demo_data/baseline.jsonl --run-id "$BASELINE" --resume
```

If the 300 records are already present and identical, expected output: `uploaded=0 already_present=300`. If an existing scene's counts or condition differ, the tool refuses to overwrite it. Uploading a file is not one global transaction; only each batch is atomic. After an ambiguous network failure, re-run with `--resume` instead of blindly retrying a POST.

**Security:** These write endpoints are still unprotected dev endpoints. Do not expose this demo publicly with write access until Day 6 adds authentication/rate limits or uses a read-only public demo.

## 5. Run the automated regression gate

```bash
uv run python scripts/regression_gate.py \
  --baseline "$BASELINE" \
  --candidate "$CANDIDATE" \
  --threshold-pp 3 \
  --min-scenes-per-condition 20
```

The candidate data intentionally regresses on rain recall. Expect `FAIL` and **exit code 1**. That is successful behavior for a working regression gate.

To inspect the exit code without stopping your shell session:

```bash
echo $?
```

The gate checks condition-level and overall recall regressions as reported by the existing comparison endpoint, along with minimum sample counts and the presence of `daylight,night,rain,fog`. The threshold is in *percentage points* (not percent). Increase the threshold to explore how the release decision changes:

```bash
uv run python scripts/regression_gate.py --baseline "$BASELINE" --candidate "$CANDIDATE" --threshold-pp 10
```

This demonstration is a fixed-threshold quality gate, **not** statistical-significance testing. Real autonomy safety evaluation needs confidence intervals, dataset provenance, coverage by scenario, and an independently validated ground truth.

## 6. Run the tests

```bash
uv run pytest -q
```

Standard tests use SQLite for fast execution. To run actual PostgreSQL tests locally, create a **dedicated test database** using the running Docker container:

```bash
docker compose exec db psql -U autonomy -d postgres -c 'CREATE DATABASE autonomymetrics_test;'
```

Then:

```bash
POSTGRES_TEST_DATABASE_URL='postgresql+psycopg://autonomy:autonomy_dev@localhost:5433/autonomymetrics_test' \
  uv run pytest -q
```

If that database already exists, the CREATE DATABASE command can be skipped. PostgreSQL integration tests create and DROP their own schema tables—**never point them at your development database**.

The added GitHub Actions workflow creates an ephemeral PostgreSQL test database, checks the Alembic upgrade/downgrade, and runs the backend tests automatically on push/PR. It does **not** yet run the frontend build; continue running `cd frontend && npm test && npm run build` locally. For fully repeatable frontend CI, make sure `frontend/package-lock.json` is committed (you created it with `npm install` on Day 4).

## 7. Commit and push

```bash
git add .
git commit -m "Add resumable evaluation ingestion and regression quality gate"
git push -u origin feature/day5-reliability
```

Create a PR in GitHub and confirm the backend CI check passes before merging.

## Day 6 preview

Prepare a safely deployed read-only demo, add monitoring and run an `EXPLAIN ANALYZE` benchmark on PostgreSQL. Do not claim actual model performance or production service reliability from this synthetic portfolio dataset.
