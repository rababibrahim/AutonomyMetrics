# Day 3 — Metrics and model comparisons

## Goal

Turn Day 2's raw scene observations into **micro-averaged precision, recall and F1** (overall and by driving condition). Compare two versions of the same model using the **same scene IDs, condition labels, and ground-truth object counts**, and flag any recall regression larger than a configurable threshold.

The seed script uses **synthetic simulated** evaluation data, not real autonomous-vehicle perception data.

## What's new

| File | Responsibility |
|---|---|
| `backend/app/services/metrics.py` | SQL `COUNT`/`SUM` and precision/recall/F1 computation |
| `backend/app/api/metrics.py` | GET endpoint for one run's metrics |
| `backend/app/api/comparisons.py` | Fair model comparisons and regression flags |
| `backend/app/schemas.py` | Typed JSON responses |
| `backend/app/main.py` | Register new routers |
| `tests/test_metrics.py` | Unit/API tests, including edge cases |
| `tests/test_postgres_integration.py` | Optional PostgreSQL integration tests |

There is **no new migration**. Day 2 already added the `observations` table and the indexes we need.

## 1. Run the project

From your existing `autonomymetrics-day1` checkout:

```bash
docker compose up -d db
uv run alembic upgrade head
uv run uvicorn app.main:app --app-dir backend --reload
```

Then, in another terminal:

```bash
curl -sS http://localhost:8000/readyz
uv run pytest -q
```

Run the Day 2 generator if you haven't already:

```bash
uv run python scripts/seed_evaluations.py --scenes 300
```

The output prints UUIDs for the `v1.0` baseline and `v2.0` candidate. Copy them into environment variables:

```bash
BASELINE='<UUID-printed-for-v1.0>'
CANDIDATE='<UUID-printed-for-v2.0>'
```

The script deliberately creates rain regressions in `v2.0`. For small datasets, random variation may cause noisy results; use at least 300 scenes to demonstrate trends. It creates new runs each time it is invoked, so select the matching pair from the same execution.

## 2. Metrics for one run

```bash
curl -sS "http://localhost:8000/api/runs/$BASELINE/metrics" | python3 -m json.tool
```

Response shape (numbers depend on generated data):

```json
{
  "run_id": "<baseline-UUID>",
  "overall": {
    "scenes": 300,
    "true_positives": 3600,
    "false_positives": 240,
    "false_negatives": 450,
    "precision": 0.9375,
    "recall": 0.8888888889,
    "f1": 0.9125475285
  },
  "by_condition": [
    {"condition": "daylight", "scenes": 75, "true_positives": 900, "false_positives": 60, "false_negatives": 60, "precision": 0.9375, "recall": 0.9375, "f1": 0.9375}
  ]
}
```

The JSON above is **illustrative**, including the abbreviated `by_condition` list. Your response will include all observed conditions and actual computed totals.

### Correct aggregation

If you have scenes with different object counts, do **not** average their per-scene precision or recall. Instead, sum TP/FP/FN across scenes, then calculate:

```text
precision = TP / (TP + FP)
recall    = TP / (TP + FN)
F1        = (2 * TP) / (2 * TP + FP + FN)
```

These are **micro-averaged metrics**. The API returns ratios from `0.0` to `1.0`, not percentages. If a denominator is zero, this MVP returns `0.0` rather than NaN or null; document this convention in any future dashboard.

The backend aggregates in SQL using `COUNT`, `SUM` and `GROUP BY condition`, so it does not fetch every observation into Python for calculation.

## 3. Compare two model versions

```bash
curl -sS "http://localhost:8000/api/comparisons?baseline=$BASELINE&candidate=$CANDIDATE&threshold_pp=3" | python3 -m json.tool
```

The response includes:
- `overall`: baseline metrics, candidate metrics, and metric deltas.
- `by_condition`: the same values separated by daylight, night, rain and fog.
- `recall_regression`: `true` when candidate recall decreases by **at least 3 percentage points** (`threshold_pp=3`).

`precision_delta_pp`, `recall_delta_pp` and `f1_delta_pp` are **percentage-point differences**, not relative percentage changes. Example: 90% -> 84% is **-6 pp**.

### Fair-comparison guardrails

The comparison endpoint requires:
1. Two distinct existing runs.
2. Identical model names and dataset names.
3. Both runs have observations.
4. Exactly the same scene IDs, condition labels and ground-truth `TP + FN` count per scene.

Mismatched datasets return `422`. This prevents misleading results if one run accidentally contains fewer scenes or different ground-truth labels. The check is performed with an indexed SQL join, not by bringing all observations into memory.

The `threshold_pp` query parameter must be greater than zero and no more than 100. The default is 3.

## 4. Test edge cases

```bash
uv run pytest tests/test_metrics.py -q
uv run pytest -q
```

Tests check micro averages, zero counts, missing runs, mismatched datasets/scenes/ground truth, and threshold decisions.

For **actual PostgreSQL** validation, use your separate `autonomymetrics_test` database as explained in `DAY2_GUIDE.md`. The optional test creates/drops schema tables: **never run it on your development or production database.**

```bash
POSTGRES_TEST_DATABASE_URL='postgresql+psycopg://autonomy:autonomy_dev@localhost:5433/autonomymetrics_test' \
  uv run pytest tests/test_postgres_integration.py -q
```

## 5. Why this matters for your resume

This is a demonstrable backend analytics system with:
- PostgreSQL grouped aggregation and indexing.
- Typed API response models.
- Domain-appropriate, comparable model-evaluation results.
- Automated tests for correctness and failure modes.

On Day 4 we'll use these APIs to populate React charts and comparison tables. Later, we can benchmark SQL queries, add CI, and deploy the app.

**Do not describe it as production-deployed or claim measured performance gains until those milestones are actually completed.**
