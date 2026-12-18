"""Fail a build when comparable perception runs have recall regressions.

Examples:
    uv run python scripts/regression_gate.py \
      --baseline <uuid> --candidate <uuid> --threshold-pp 3 \
      --min-scenes-per-condition 20

    uv run python scripts/regression_gate.py --comparison-file comparison.json

Exit codes: 0=pass, 1=regression or insufficient coverage, 2=API/input error.
All evaluation data in this portfolio demo is synthetic.
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import httpx


def findings(
    comparison: dict[str, Any],
    *,
    min_scenes_per_condition: int = 20,
    required_conditions: tuple[str, ...] = (),
) -> list[str]:
    """Evaluate the server's regression flags plus coverage requirements."""
    if min_scenes_per_condition < 1:
        raise ValueError("min_scenes_per_condition must be >= 1")
    if "overall" not in comparison or "by_condition" not in comparison:
        raise ValueError("Not a comparison response: missing overall/by_condition")

    result: list[str] = []
    if comparison["overall"]["recall_regression"]:
        result.append(
            f"Overall recall regression: {comparison['overall']['recall_delta_pp']} pp"
        )

    groups = {entry["condition"]: entry for entry in comparison["by_condition"]}
    for condition in required_conditions:
        if condition not in groups:
            result.append(f"Missing required condition: {condition}")

    for condition, entry in sorted(groups.items()):
        baseline_scenes = int(entry["baseline"]["scenes"])
        candidate_scenes = int(entry["candidate"]["scenes"])
        if min(baseline_scenes, candidate_scenes) < min_scenes_per_condition:
            result.append(
                f"Insufficient {condition} scenes: baseline={baseline_scenes}, "
                f"candidate={candidate_scenes}, required={min_scenes_per_condition}"
            )
        if entry["recall_regression"]:
            result.append(f"{condition} recall regression: {entry['recall_delta_pp']} pp")
    if not groups:
        result.append("Comparison has no condition data")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--comparison-file", type=Path, help="Saved Day 3 comparison JSON")
    source.add_argument("--baseline", help="Baseline run UUID (requires --candidate)")
    parser.add_argument("--candidate", help="Candidate run UUID")
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--threshold-pp", type=float, default=3.0)
    parser.add_argument("--min-scenes-per-condition", type=int, default=20)
    parser.add_argument(
        "--required-conditions", default="daylight,night,rain,fog",
        help="Comma-separated conditions; use '' to disable the requirement",
    )
    args = parser.parse_args()

    if not 0 < args.threshold_pp <= 100 or args.min_scenes_per_condition < 1:
        parser.error("threshold must be within (0,100] and min scenes must be >= 1")
    if args.baseline and not args.candidate:
        parser.error("--candidate is required with --baseline")
    if args.comparison_file and args.candidate:
        parser.error("--candidate is only valid with --baseline")

    try:
        if args.comparison_file:
            comparison = json.loads(args.comparison_file.read_text(encoding="utf-8"))
        else:
            with httpx.Client(base_url=args.base_url, timeout=30.0) as client:
                response = client.get(
                    "/api/comparisons",
                    params={
                        "baseline": args.baseline,
                        "candidate": args.candidate,
                        "threshold_pp": args.threshold_pp,
                    },
                )
                response.raise_for_status()
                comparison = response.json()
        required_conditions = tuple(
            name.strip() for name in args.required_conditions.split(",") if name.strip()
        )
        issues = findings(
            comparison,
            min_scenes_per_condition=args.min_scenes_per_condition,
            required_conditions=required_conditions,
        )
    except (ValueError, KeyError, TypeError, OSError, httpx.HTTPError) as exc:
        print(f"Regression gate error: {exc}", file=sys.stderr)
        return 2

    if issues:
        print("FAIL — evaluation regression gate:\n" + "\n".join(f" - {x}" for x in issues))
        return 1
    print("PASS — no recall regression and required scene coverage satisfied")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
