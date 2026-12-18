"""Day 3: exact aggregation, comparison, and failure behavior."""

from uuid import uuid4

import pytest


def create_run(client, *, model_name="pedestrian-detector", version="v1", dataset="same-scenes"):
    resp = client.post(
        "/api/runs",
        json={"model_name": model_name, "model_version": version, "dataset_name": dataset},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


def observation(scene_id, condition="rain", tp=1, fp=0, fn=0):
    return {
        "scene_id": scene_id,
        "condition": condition,
        "true_positives": tp,
        "false_positives": fp,
        "false_negatives": fn,
    }


def ingest(client, run_id, data):
    result = client.post(f"/api/runs/{run_id}/observations", json={"observations": data})
    assert result.status_code == 201, result.text


def test_empty_run_returns_zero_metrics_and_no_groups(client):
    run_id = create_run(client)
    resp = client.get(f"/api/runs/{run_id}/metrics")
    assert resp.status_code == 200, resp.text
    metrics = resp.json()
    assert metrics["run_id"] == run_id
    assert metrics["by_condition"] == []
    assert metrics["overall"] == {
        "scenes": 0,
        "true_positives": 0,
        "false_positives": 0,
        "false_negatives": 0,
        "precision": 0.0,
        "recall": 0.0,
        "f1": 0.0,
    }


def test_metrics_are_micro_averaged_and_grouped(client):
    run_id = create_run(client)
    ingest(client, run_id, [
        observation("rain-1", tp=1, fp=0, fn=0),
        observation("rain-2", tp=9, fp=9, fn=1),
        observation("night-1", condition="night", tp=0, fp=0, fn=0),
    ])
    resp = client.get(f"/api/runs/{run_id}/metrics")
    assert resp.status_code == 200, resp.text
    payload = resp.json()
    assert [g["condition"] for g in payload["by_condition"]] == ["night", "rain"]
    overall = payload["overall"]
    assert (overall["scenes"], overall["true_positives"], overall["false_positives"], overall["false_negatives"]) == (3, 10, 9, 1)
    assert overall["precision"] == pytest.approx(10 / 19)
    assert overall["recall"] == pytest.approx(10 / 11)
    assert overall["f1"] == pytest.approx(20 / 30)
    # The average of 1.0 and 0.5 would be 0.75, which is incorrect.
    assert overall["precision"] != pytest.approx(0.75)
    night = payload["by_condition"][0]
    assert night["scenes"] == 1
    assert night["precision"] == night["recall"] == night["f1"] == 0.0
    rain = payload["by_condition"][1]
    assert rain["scenes"] == 2
    assert rain["precision"] == pytest.approx(10 / 19)


def test_metrics_unknown_run_returns_404(client):
    assert client.get(f"/api/runs/{uuid4()}/metrics").status_code == 404


def create_comparable_runs(client):
    a = create_run(client, version="v1")
    b = create_run(client, version="v2")
    ingest(client, a, [
        observation("rain-1", tp=1, fp=0, fn=0),
        observation("rain-2", tp=9, fp=9, fn=1),
        observation("night-1", condition="night", tp=0, fp=0, fn=0),
    ])
    ingest(client, b, [
        observation("rain-1", tp=1, fp=0, fn=0),
        observation("rain-2", tp=8, fp=10, fn=2),
        observation("night-1", condition="night", tp=0, fp=0, fn=0),
    ])
    return a, b


def test_compare_reports_condition_regressions_and_deltas(client):
    a, b = create_comparable_runs(client)
    resp = client.get("/api/comparisons", params={"baseline": a, "candidate": b, "threshold_pp": 3})
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["baseline_run_id"] == a
    assert body["candidate_run_id"] == b
    assert body["baseline_version"] == "v1"
    assert body["candidate_version"] == "v2"
    assert body["regression_threshold_pp"] == 3.0
    assert body["overall"]["recall_delta_pp"] == pytest.approx(round((9/11 - 10/11)*100, 2))
    by_condition = {r["condition"]: r for r in body["by_condition"]}
    assert list(sorted(by_condition)) == ["night", "rain"]
    assert by_condition["rain"]["recall_regression"] is True
    assert by_condition["rain"]["recall_delta_pp"] == pytest.approx(-9.09)
    assert by_condition["night"]["recall_regression"] is False
    assert by_condition["night"]["recall_delta_pp"] == 0.0


def test_threshold_controls_regression_flag(client):
    a, b = create_comparable_runs(client)
    resp = client.get("/api/comparisons", params={"baseline": a, "candidate": b, "threshold_pp": 10})
    assert resp.status_code == 200
    assert all(not part["recall_regression"] for part in resp.json()["by_condition"])


def test_compare_rejects_missing_identical_empty_and_different_dataset(client):
    a = create_run(client)
    b = create_run(client)
    bad_dataset = create_run(client, dataset="other-data")
    def compare(left, right, **extra):
        return client.get("/api/comparisons", params={"baseline": left, "candidate": right, **extra})
    assert compare(a, a).status_code == 422
    assert compare(a, str(uuid4())).status_code == 404
    assert compare(a, b).status_code == 422  # empty observations
    assert compare(a, bad_dataset).status_code == 422
    assert compare(a, b, threshold_pp=0).status_code == 422
    assert compare(a, b, threshold_pp=101).status_code == 422


def test_compare_rejects_scene_mismatch(client):
    a, b = create_run(client), create_run(client, version="v2")
    ingest(client, a, [observation("scene-a", tp=2, fn=0)])
    ingest(client, b, [observation("scene-b", tp=2, fn=0)])
    resp = client.get("/api/comparisons", params={"baseline": a, "candidate": b})
    assert resp.status_code == 422
    assert "matching scene IDs" in resp.json()["detail"]


@pytest.mark.parametrize("candidate_observation", [
    observation("s", condition="night", tp=2, fn=0),
    observation("s", condition="rain", tp=1, fn=0),
])
def test_compare_rejects_condition_or_ground_truth_mismatch(client, candidate_observation):
    a, b = create_run(client), create_run(client, version="v2")
    ingest(client, a, [observation("s", condition="rain", tp=2, fn=0)])
    ingest(client, b, [candidate_observation])
    resp = client.get("/api/comparisons", params={"baseline": a, "candidate": b})
    assert resp.status_code == 422


def test_compare_rejects_different_model_name(client):
    a, b = create_run(client), create_run(client, model_name="vehicle-detector", version="v2")
    resp = client.get("/api/comparisons", params={"baseline": a, "candidate": b})
    assert resp.status_code == 422
