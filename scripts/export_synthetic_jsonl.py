"""Write two comparable *synthetic* model-evaluation JSONL files.

    uv run python scripts/export_synthetic_jsonl.py --scenes 300

The output can be inspected, validated, and uploaded independently using
scripts/ingest_observations.py. Never interpret these counts as real AV results.
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from seed_evaluations import create_scenes, make_observations  # noqa: E402


def export(out_dir: Path, count: int, seed: int) -> list[Path]:
    if not 1 <= count <= 100_000:
        raise ValueError("scenes must be between 1 and 100000")
    out_dir.mkdir(parents=True, exist_ok=True)
    scenes = create_scenes(count, seed)
    paths = []
    for version, filename, sub_seed in (
        ("v1.0", "baseline.jsonl", seed + 1),
        ("v2.0", "candidate.jsonl", seed + 2),
    ):
        path = out_dir / filename
        observations = make_observations(scenes, version, sub_seed)
        with path.open("w", encoding="utf-8") as output:
            for record in observations:
                output.write(json.dumps(record, separators=(",", ":")) + "\n")
        paths.append(path)
    return paths


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=Path("demo_data"))
    parser.add_argument("--scenes", type=int, default=300)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    for path in export(args.out_dir, args.scenes, args.seed):
        print(f"Created {path}")
