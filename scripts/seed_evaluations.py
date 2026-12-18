"""Seed two comparable evaluation runs with *synthetic* scene observations.

Usage:
    uv run python scripts/seed_evaluations.py --scenes 300

The same scene IDs, conditions and object counts are used for each model.
Version v2 is intentionally worse on rain scenes for a future demo.
"""

import argparse
import random

import httpx

CONDITIONS = ("daylight", "night", "rain", "fog")
RECALL = {
    "v1.0": {"daylight": 0.94, "night": 0.87, "rain": 0.89, "fog": 0.86},
    "v2.0": {"daylight": 0.97, "night": 0.91, "rain": 0.82, "fog": 0.89},
}


def create_scenes(count: int, seed: int) -> list[dict[str, object]]:
    rng = random.Random(seed)
    scenes = []
    for index in range(count):
        scenes.append(
            {
                "scene_id": f"synthetic-scene-{index:05d}",
                "condition": CONDITIONS[index % len(CONDITIONS)],
                "object_count": rng.randint(6, 20),
            }
        )
    return scenes


def make_observations(
    scenes: list[dict[str, object]], version: str, seed: int
) -> list[dict[str, object]]:
    rng = random.Random(seed)
    observations = []
    for scene in scenes:
        condition = str(scene["condition"])
        object_count = int(scene["object_count"])
        recall = RECALL[version][condition]
        true_positives = sum(rng.random() < recall for _ in range(object_count))
        # Simulate occasional false detections independently of missed objects.
        false_positives = sum(rng.random() < 0.12 for _ in range(6))
        observations.append(
            {
                "scene_id": scene["scene_id"],
                "condition": condition,
                "true_positives": true_positives,
                "false_positives": false_positives,
                "false_negatives": object_count - true_positives,
            }
        )
    return observations


def seed(base_url: str, scene_count: int, seed_value: int) -> None:
    scenes = create_scenes(scene_count, seed_value)
    with httpx.Client(base_url=base_url, timeout=30.0) as client:
        for version in RECALL:
            result = client.post(
                "/api/runs",
                json={
                    "model_name": "pedestrian-detector",
                    "model_version": version,
                    "dataset_name": "synthetic-city-scenes",
                },
            )
            result.raise_for_status()
            run_id = result.json()["id"]
            observations = make_observations(
                scenes, version, seed_value + (1 if version == "v1.0" else 2)
            )
            for start in range(0, len(observations), 200):
                chunk = observations[start : start + 200]
                response = client.post(
                    f"/api/runs/{run_id}/observations",
                    json={"observations": chunk},
                )
                response.raise_for_status()
            print(f"Created {version}: run={run_id}, observations={len(observations)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed simulated perception evaluation data")
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--scenes", type=int, default=300)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    if not (1 <= args.scenes <= 100_000):
        parser.error("--scenes must be between 1 and 100000")
    seed(args.base_url, args.scenes, args.seed)
