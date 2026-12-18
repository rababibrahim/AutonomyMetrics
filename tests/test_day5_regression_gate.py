"""Day 5: release gate checks using real comparison API responses."""

from scripts.regression_gate import findings


def make_run(client, version):
    resp = client.post(
        "/api/runs",
        json={
            "model_name": "pedestrian-detector",
            "model_version": version,
            "dataset_name": "matching-scenes",
        },
    )
    assert resp.status_code == 201
    return resp.json()["id"]


def make_sample(scene, condition, tp):
    return {
        "scene_id": scene,
        "condition": condition,
        "true_positives": tp,
        "false_positives": 1,
        "false_negatives": 10 - tp,
    }


def make_comparison(client, *, rain_candidate_tp):
    baseline, candidate = make_run(client, "v1"), make_run(client, "v2")
    base = [make_sample("scene-1", "rain", 9), make_sample("scene-2", "daylight", 9)]
    new = [make_sample("scene-1", "rain", rain_candidate_tp), make_sample("scene-2", "daylight", 9)]
    for run_id, data in ((baseline, base), (candidate, new)):
        resp = client.post(f"/api/runs/{run_id}/observations", json={"observations": data})
        assert resp.status_code == 201
    response = client.get(
        "/api/comparisons",
        params={"baseline": baseline, "candidate": candidate, "threshold_pp": 3},
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_gate_fails_for_regression_even_if_overall_passes(client):
    comparison = make_comparison(client, rain_candidate_tp=6)
    issues = findings(comparison, min_scenes_per_condition=1, required_conditions=("rain", "daylight"))
    assert any("rain recall regression" in issue for issue in issues)


def test_gate_passes_with_no_regression(client):
    comparison = make_comparison(client, rain_candidate_tp=9)
    assert findings(comparison, min_scenes_per_condition=1, required_conditions=("rain", "daylight")) == []


def test_gate_rejects_low_coverage(client):
    comparison = make_comparison(client, rain_candidate_tp=9)
    issues = findings(comparison, min_scenes_per_condition=20, required_conditions=("rain", "daylight"))
    assert any("Insufficient rain scenes" in issue for issue in issues)
    assert any("Insufficient daylight scenes" in issue for issue in issues)


def test_gate_rejects_missing_required_condition(client):
    comparison = make_comparison(client, rain_candidate_tp=9)
    issues = findings(comparison, min_scenes_per_condition=1, required_conditions=("fog",))
    assert "Missing required condition: fog" in issues
