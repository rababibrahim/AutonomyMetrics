# Day 7 — Benchmark, optional PySpark validation, and portfolio polish

This milestone adds **read-only performance measurements**, an optional offline
PySpark aggregation workflow, architecture notes, and interview-oriented
portfolio guidance. **All evaluation data is synthetic**. Nothing here is a
vehicle-safety validation or a production model certification tool.

## Before you start

- Use your existing Day 6 repository, which should already have the deployed demo.
- Apply the Day 7 patch after checking for conflicts; Day 7 adds new files only.
- FastAPI, PostgreSQL, and the Day 2/5 synthetic observation data should work.
- This patch does not replace your Day 6 README, hosting setup, or secrets.

## 1. Check the current build

```bash
uv run pytest -q
cd frontend && npm ci && npm test && npm run build && cd ..
```

If `npm ci` reports that no `package-lock.json` is committed, run `npm install`
locally, verify the build, and commit the lockfile.

## 2. Find run IDs and make a repeatable benchmark

Start your backend if necessary (or use your **own local** service):

```bash
docker compose up -d db
uv run alembic upgrade head
uv run uvicorn app.main:app --app-dir backend --reload
```

List saved runs in a second terminal:

```bash
curl -sS http://127.0.0.1:8000/api/runs | python3 -m json.tool
```

Choose a **baseline** UUID (v1.0) and compatible candidate UUID (v2.0) from
matching model/dataset scene IDs. For clean comparisons, seed a new pair with:

```bash
uv run python scripts/seed_evaluations.py --scenes 3000
```

Set variables with your actual IDs:

```bash
BASELINE='<your-baseline-run-uuid>'
CANDIDATE='<your-candidate-run-uuid>'
uv run python scripts/benchmark_day7.py \
  --run-id "$BASELINE" --candidate-id "$CANDIDATE" \
  --warmup 3 --iterations 20 \
  --output demo_data/day7_benchmark.json
```

The output includes HTTP mean, p50, p95, and max response time. Save the
benchmark methodology and actual results in a README. Do **not** invent
numbers or interpret them as server capacity/SLA measurements. Run benchmarks
against your local development environment, not your public demo.

### Inspect PostgreSQL's actual query plan

```bash
uv run python scripts/benchmark_day7.py \
  --run-id "$BASELINE" --candidate-id "$CANDIDATE" \
  --explain --output demo_data/day7_db_plan.json
```

This executes a **read-only** `EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)` for the
condition aggregation. It summarizes plan nodes, index usage, buffer hits,
and planning/execution duration. You may see `Seq Scan` on tiny datasets; that
is normal when the database optimizer estimates it cheaper than index lookup.

The database already has an index on `(run_id, condition)`. Only propose a new
index/materialized summary if the measured workload justifies it. Do not claim
performance improvements without before/after measurements at comparable
sizes. The EXPLAIN instrumented time is not equivalent to end-to-end HTTP time.

## 3. Optional: batch aggregation with PySpark

This is **optional** because a few thousand records do not warrant Spark.
The exercise demonstrates an alternative architecture for much larger offline
inputs: batch files -> Spark aggregation -> precomputed summaries -> API.
Our MVP still uses PostgreSQL to answer API requests; PySpark does not change
production request flow.

Prerequisites: Java 17+ and PySpark 4.1+ compatible with your Python version.
For macOS you can use `brew install openjdk@17` and configure `JAVA_HOME`,
then verify with `java -version`. If a newer compatible Java is already
installed, you can use it.

Generate a fresh synthetic input file:

```bash
uv run python scripts/export_synthetic_jsonl.py --scenes 3000
```

Use the **same JSONL file** that you ingested into the `BASELINE` run:

```bash
uv run --with 'pyspark>=4.1,<5' python scripts/spark_batch_metrics.py \
  --input demo_data/baseline.jsonl \
  --output demo_data/spark_baseline.json
```

If you created a fresh run from this exact JSONL input (use Day 5 ingestion
steps), you can verify Spark-to-PostgreSQL parity as well:

```bash
uv run --with 'pyspark>=4.1,<5' python scripts/spark_batch_metrics.py \
  --input demo_data/baseline.jsonl \
  --verify-run "$BASELINE" \
  --output demo_data/spark_baseline.json
```

**Warning:** `seed_evaluations.py` and `export_synthetic_jsonl.py` may generate
the same records with a shared seed, but make sure the run you compare against
actually contains that file's data. Otherwise a parity failure is expected.

Spark is not in the core dependency list to keep the application easy to build
and deploy. Use local mode only; don't claim distributed cluster scale.

## 4. Verify release readiness

- `uv run pytest -q` passes; run optional PostgreSQL integration tests with
  the dedicated test DB described in Day 5.
- `cd frontend && npm test && npm run build` passes.
- Your public demo displays **only synthetic data** and can recover from
  an unavailable backend with a useful error state.
- No `.env`, tokens, database passwords, personal data, or generated local
  large-data files are committed.
- If any API accepts writes and is publicly reachable, protect it with
  authentication/authorization and rate limiting, or make the public demo
  read-only. Do not assume your Day 6 deployment provides this automatically.
- Capture an actual frontend screenshot and link your deployed demo/GitHub
  repository in the README.

## 5. Complete the project README

See [docs/PORTFOLIO_NOTES.md](docs/PORTFOLIO_NOTES.md) for a project pitch,
resume bullet examples, and an honest checklist of what you can claim.
See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the architecture and
trade-offs.

Add short sections to the existing README for:
1. What the system does and *why* (synthetic perception regression detection).
2. A screenshot of the deployed dashboard (only after capturing one).
3. Links to your own deployed demo and repository.
4. 3-step local run instructions, plus tests and benchmark commands.
5. Architecture decisions and limitations (no genuine sensor/video data).
6. Actual benchmark results, hardware/data size, and measurement conditions.

## 6. Commit Day 7

```bash
git status
git add scripts/benchmark_day7.py scripts/spark_batch_metrics.py \
  tests/test_day7_benchmark.py tests/test_day7_spark_contract.py \
  docs/ARCHITECTURE.md docs/PORTFOLIO_NOTES.md DAY7_GUIDE.md
git commit -m "Add benchmark tooling, optional Spark validation, and portfolio docs"
git push
```

For a new branch, first run `git push -u origin feature/day7-portfolio`.

## What success looks like

You can now explain: batch ingestion + idempotency and recovery, relational
modeling, SQL micro-averages, version comparisons, regression gates, API latency
measurement, optional Spark parity, deployed UX, and security trade-offs.

**Resume-ready once you've confirmed a working deployment, verified builds,
consistent data, and security of public write endpoints.**
