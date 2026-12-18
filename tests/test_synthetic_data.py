import importlib.util
from pathlib import Path


def test_synthetic_models_share_scenes_and_rain_regression():
    script = Path(__file__).parents[1] / "scripts" / "seed_evaluations.py"
    spec = importlib.util.spec_from_file_location("seed_evaluations", script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    scenes = module.create_scenes(4000, seed=42)
    baseline = module.make_observations(scenes, "v1.0", seed=43)
    candidate = module.make_observations(scenes, "v2.0", seed=44)
    assert [o["scene_id"] for o in baseline] == [o["scene_id"] for o in candidate]
    assert [o["condition"] for o in baseline] == [o["condition"] for o in candidate]
    for original, left, right in zip(scenes, baseline, candidate):
        assert left["true_positives"] + left["false_negatives"] == original["object_count"]
        assert right["true_positives"] + right["false_negatives"] == original["object_count"]

    def recall(observations, condition):
        selected = [o for o in observations if o["condition"] == condition]
        tp = sum(o["true_positives"] for o in selected)
        fn = sum(o["false_negatives"] for o in selected)
        return tp / (tp + fn)

    assert recall(candidate, "rain") < recall(baseline, "rain")
    assert recall(candidate, "daylight") > recall(baseline, "daylight")
