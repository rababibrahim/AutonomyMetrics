# Presenting AutonomyMetrics in an interview

## One-sentence pitch

"I built a deployed Python/FastAPI and PostgreSQL evaluation API with a React
UI that ingests synthetic perception-model results, computes condition-level
precision/recall/F1, and flags regressions between model versions."

Only say "deployed" after verifying that **your** deployment is reachable.

## 30-second walkthrough

"I wanted to strengthen my Python backend skills while building something
relevant to autonomy engineering. My application accepts scene-level test
results, validates and stores them in PostgreSQL, calculates micro-averaged
metrics with SQL aggregation, and exposes a REST API consumed by a React
comparison dashboard. I added transactional batch ingestion, a resumable
importer, an automated regression gate, and a measured performance benchmark.
I also explored local PySpark as an optional way to aggregate offline data,
checking its results against the backend."

Remove the PySpark sentence unless you actually ran the optional workflow.

## Interview-ready trade-off explanations

**Why PostgreSQL?** Real relational consistency for runs and observations,
unique scene keys, transactional writes, efficient grouped query operations.

**Why not Spark for each API request?** Spark is appropriate for large-scale
batch processing, not low-latency interactive SQL queries against thousands
of stored observations. A future offline pipeline could materialize summary
tables that FastAPI serves.

**What happens when ingestion is interrupted?** Day 5's resume CLI checks the
already stored scenes and only skips identical records. Different records for
the same scene cause an error. The database enforces per-batch atomicity.

**How did you verify performance?** Use your **actual** numbers from
`scripts/benchmark_day7.py`, with dataset sizes, warm-up, repetitions, and
machine environment. You shouldn't invent p95 figures.

**How is this different from a toy CRUD app?** You can explain correctness
invariants, comparable datasets, micro-averaged analytics, test coverage,
traceable regression gates, and measurement of SQL query plans.

## Resume bullet (use after confirming the features)

> Built a full-stack model-evaluation dashboard using **Python, FastAPI,
> PostgreSQL, and React**, supporting transactional batch ingestion, SQL-based
> precision/recall/F1 aggregation, and automated regression detection across
> synthetic driving conditions.

Optional second bullet **only if PySpark is running and parity-validated**:

> Built an optional **PySpark** batch-processing workflow for synthetic
> evaluation datasets and validated its aggregated metrics against PostgreSQL
> API results.

Do **not** state that you trained an autonomous-driving model or processed
production AV telemetry.

## Recruiter-facing repository checklist

- [ ] Working live link, with read-only demo safeguards.
- [ ] Screenshot of dashboard using demo data.
- [ ] Concise README: value proposition, architecture, features, local setup.
- [ ] CI badge after verifying green GitHub Actions runs.
- [ ] Tests and build verified on your machine.
- [ ] Real benchmark numbers (dataset size, p50/p95, environment).
- [ ] No credentials or personal/vehicle data.
- [ ] Optional Spark results clearly labeled local/offline.
