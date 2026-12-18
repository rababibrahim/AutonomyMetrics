"""Read-only Day 7 HTTP + PostgreSQL query-plan benchmark.

Run from repository root:
  uv run python scripts/benchmark_day7.py --run-id UUID --candidate-id UUID
  uv run python scripts/benchmark_day7.py --run-id UUID --candidate-id UUID --explain

Benchmark your local/dev environment, not a public production service.
Results depend on data volume, machine load, caching, and network location.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import statistics
import sys
from time import perf_counter
from uuid import UUID

import httpx


def percentile(values: list[float], percentile_value: float) -> float:
    """Linearly interpolated percentile for positive durations in milliseconds."""
    if not values:
        raise ValueError("No samples to summarize")
    if not 0 <= percentile_value <= 100:
        raise ValueError("percentile must be in [0, 100]")
    ordered = sorted(values)
    index = (len(ordered) - 1) * percentile_value / 100
    low = math.floor(index)
    high = math.ceil(index)
    weight = index - low
    return ordered[low] * (1 - weight) + ordered[high] * weight


def summarize_samples(samples: list[float]) -> dict:
    return {
        "requests": len(samples),
        "mean_ms": round(statistics.mean(samples), 3),
        "p50_ms": round(percentile(samples, 50), 3),
        "p95_ms": round(percentile(samples, 95), 3),
        "max_ms": round(max(samples), 3),
    }


def timed_endpoint(client: httpx.Client, path: str, warmup: int, iterations: int) -> dict:
    samples = []
    for index in range(warmup + iterations):
        start = perf_counter()
        response = client.get(path)
        elapsed_ms = (perf_counter() - start) * 1000
        response.raise_for_status()
        # Ensures we're measuring a valid application response, not a cached 204.
        payload = response.json()
        if not isinstance(payload, dict):
            raise ValueError(f"Expected JSON object from {path}")
        if index >= warmup:
            samples.append(elapsed_ms)
    return summarize_samples(samples)


def postgres_explain(run_id: UUID) -> dict:
    """Run EXPLAIN on the read-only condition aggregation used by metrics.py."""
    # Delay imports until requested so HTTP benchmarks also work against a
    # remote demo without having database access on the local laptop.
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root / "backend"))
    from sqlalchemy import create_engine, text
    from app.core.config import get_settings

    url = get_settings().database_url
    engine = create_engine(url, pool_pre_ping=True)
    if engine.dialect.name != "postgresql":
        raise ValueError("--explain requires a PostgreSQL DATABASE_URL")
    stmt = text("""
        EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)
        SELECT condition, count(*) AS scenes,
               sum(true_positives) AS tp, sum(false_positives) AS fp,
               sum(false_negatives) AS fn
        FROM observations
        WHERE run_id = CAST(:run_id AS uuid)
        GROUP BY condition ORDER BY condition
    """)
    try:
        with engine.connect() as conn:
            plan_doc = conn.execute(stmt, {"run_id": str(run_id)}).scalar_one()
            plan_doc = plan_doc if isinstance(plan_doc, list) else json.loads(plan_doc)
            info = plan_doc[0]
            # Collect some useful plan nodes without dumping every potentially
            # sensitive query-plan detail into the benchmark artifact.
            def collect_nodes(node):
                result = [{
                    "node_type": node.get("Node Type"),
                    "relation": node.get("Relation Name"),
                    "index": node.get("Index Name"),
                    "actual_rows": node.get("Actual Rows"),
                    "shared_hit_blocks": node.get("Shared Hit Blocks", 0),
                    "shared_read_blocks": node.get("Shared Read Blocks", 0),
                }]
                for child in node.get("Plans", []):
                    result.extend(collect_nodes(child))
                return result
            return {
                "planning_ms": round(float(info.get("Planning Time", 0)), 3),
                "execution_ms": round(float(info.get("Execution Time", 0)), 3),
                "nodes": collect_nodes(info["Plan"]),
            }
    finally:
        engine.dispose()


def run_benchmark(
    base_url: str, run_id: UUID, candidate_id: UUID | None,
    warmup: int, iterations: int, explain: bool = False,
) -> dict:
    result = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "base_url": base_url,
        "run_id": str(run_id),
        "candidate_id": str(candidate_id) if candidate_id else None,
        "warmup": warmup,
        "iterations": iterations,
        "note": "Local measurements only; not a load test or production SLA.",
    }
    with httpx.Client(base_url=base_url, timeout=30.0) as client:
        result["metrics_http"] = timed_endpoint(
            client, f"/api/runs/{run_id}/metrics", warmup, iterations
        )
        if candidate_id:
            result["comparison_http"] = timed_endpoint(
                client,
                f"/api/comparisons?baseline={run_id}&candidate={candidate_id}&threshold_pp=3",
                warmup, iterations,
            )
    if explain:
        result["postgres_plan"] = postgres_explain(run_id)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", required=True, type=UUID)
    parser.add_argument("--candidate-id", type=UUID)
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--warmup", type=int, default=3)
    parser.add_argument("--iterations", type=int, default=20)
    parser.add_argument("--explain", action="store_true", help="Inspect PostgreSQL SQL aggregation plan")
    parser.add_argument("--output", type=Path, default=Path("demo_data/day7_benchmark.json"))
    args = parser.parse_args()
    if not 1 <= args.iterations <= 200:
        parser.error("--iterations must be between 1 and 200")
    if not 0 <= args.warmup <= 20:
        parser.error("--warmup must be between 0 and 20")
    if args.candidate_id and args.candidate_id == args.run_id:
        parser.error("Candidate must be a different run")
    try:
        report = run_benchmark(
            args.base_url, args.run_id, args.candidate_id,
            args.warmup, args.iterations, args.explain,
        )
    except (httpx.HTTPError, ValueError, RuntimeError) as exc:
        parser.exit(1, f"Benchmark failed: {exc}\n")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    print(f"Saved {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
