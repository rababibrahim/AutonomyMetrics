"""Optional local PySpark batch aggregation of synthetic JSONL observations.

Requires Java 17+ and PySpark (installed separately; not a core dependency).
Run from the repository root, e.g.:
  uv run --with 'pyspark>=4.1,<5' python scripts/spark_batch_metrics.py \\
    --input demo_data/baseline.jsonl --output demo_data/spark_baseline.json

For meaningful results compare against the same data already ingested to
PostgreSQL with --verify-run UUID (checks API metric parity).
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from uuid import UUID


def ratios(tp: int, fp: int, fn: int) -> tuple[float, float, float]:
    return (
        tp / (tp + fp) if tp + fp else 0.0,
        tp / (tp + fn) if tp + fn else 0.0,
        2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else 0.0,
    )


def build_metrics(scenes: int, tp: int, fp: int, fn: int) -> dict:
    precision, recall, f1 = ratios(tp, fp, fn)
    return {
        "scenes": int(scenes),
        "true_positives": int(tp),
        "false_positives": int(fp),
        "false_negatives": int(fn),
        "precision": precision,
        "recall": recall,
        "f1": f1,
    }


def check_api_parity(summary: dict, api_response: dict) -> None:
    """Raise for any count/condition mismatch, with tight float tolerance."""
    for part in ("overall",):
        compare_part(summary[part], api_response[part], part)
    expected = {record["condition"]: record for record in summary["by_condition"]}
    actual = {record["condition"]: record for record in api_response["by_condition"]}
    if expected.keys() != actual.keys():
        raise ValueError(f"Condition mismatch: Spark={sorted(expected)}, API={sorted(actual)}")
    for condition in expected:
        compare_part(expected[condition], actual[condition], condition)


def compare_part(expected: dict, actual: dict, part_name: str) -> None:
    for key, value in expected.items():
        if key == "condition":
            continue
        if key not in actual:
            raise ValueError(f"{part_name}: missing {key} in API response")
        if isinstance(value, float):
            if not math.isclose(value, actual[key], rel_tol=1e-9, abs_tol=1e-12):
                raise ValueError(f"{part_name}.{key}: Spark={value}, API={actual[key]}")
        elif actual[key] != value:
            raise ValueError(f"{part_name}.{key}: Spark={value}, API={actual[key]}")


def compute_with_spark(input_path: Path) -> dict:
    try:
        from pyspark.sql import SparkSession, functions as F, types as T
    except ImportError as exc:
        raise RuntimeError("PySpark is optional. Install with: uv run --with 'pyspark>=4.1,<5' ...") from exc
    if not input_path.is_file():
        raise ValueError(f"Input not found: {input_path}")

    schema = T.StructType([
        T.StructField("scene_id", T.StringType(), True),
        T.StructField("condition", T.StringType(), True),
        T.StructField("true_positives", T.LongType(), True),
        T.StructField("false_positives", T.LongType(), True),
        T.StructField("false_negatives", T.LongType(), True),
    ])
    spark = SparkSession.builder.master("local[2]").appName("AutonomyMetrics-Day7").getOrCreate()
    spark.sparkContext.setLogLevel("ERROR")
    try:
        df = spark.read.option("mode", "FAILFAST").schema(schema).json(str(input_path.resolve())).cache()
        if not df.limit(1).count():
            raise ValueError("Input file is empty")
        required = ["scene_id", "condition", "true_positives", "false_positives", "false_negatives"]
        invalid = F.lit(False)
        for name in required:
            invalid = invalid | F.col(name).isNull()
        for name in ["true_positives", "false_positives", "false_negatives"]:
            invalid = invalid | (F.col(name) < 0)
        invalid = invalid | (F.length(F.trim(F.col("scene_id"))) == 0)
        invalid = invalid | (F.length(F.trim(F.col("condition"))) == 0)
        if df.filter(invalid).limit(1).count():
            raise ValueError("Missing, empty, negative or invalid observation field")
        if df.groupBy("scene_id").count().filter(F.col("count") > 1).limit(1).count():
            raise ValueError("Duplicate scene_id in input")

        totals = [
            F.count("*").alias("scenes"),
            F.sum("true_positives").alias("tp"),
            F.sum("false_positives").alias("fp"),
            F.sum("false_negatives").alias("fn"),
        ]
        all_row = df.agg(*totals).first()
        by_condition = df.groupBy("condition").agg(*totals).orderBy("condition").collect()
        return {
            "source": str(input_path),
            "engine": "pyspark-local",
            "overall": build_metrics(all_row["scenes"], all_row["tp"], all_row["fp"], all_row["fn"]),
            "by_condition": [
                {"condition": row["condition"], **build_metrics(row["scenes"], row["tp"], row["fp"], row["fn"])}
                for row in by_condition
            ],
        }
    finally:
        spark.stop()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=Path("demo_data/spark_summary.json"))
    parser.add_argument("--verify-run", type=UUID, help="Compare Spark results to FastAPI metrics")
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    args = parser.parse_args()
    try:
        summary = compute_with_spark(args.input)
        if args.verify_run:
            import httpx
            response = httpx.get(f"{args.base_url.rstrip('/')}/api/runs/{args.verify_run}/metrics", timeout=30)
            response.raise_for_status()
            check_api_parity(summary, response.json())
            summary["api_parity_verified"] = str(args.verify_run)
    except (ValueError, RuntimeError, ImportError) as exc:
        parser.exit(1, f"Spark batch validation failed: {exc}\n")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {args.output}")
    if args.verify_run:
        print("PASS: PySpark metrics match the API's PostgreSQL results")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
