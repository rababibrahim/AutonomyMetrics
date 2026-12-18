"""API-level tests. Use SQLite here; PostgreSQL validation is added separately."""

from uuid import uuid4


def create_run(client):
    result = client.post(
        "/api/runs",
        json={"model_name": "pedestrian-detector", "model_version": "v1", "dataset_name": "test"},
    )
    assert result.status_code == 201
    return result.json()["id"]


def sample(scene_id: str = "scene-1", **overrides):
    values = {
        "scene_id": scene_id,
        "condition": "rain",
        "true_positives": 8,
        "false_positives": 1,
        "false_negatives": 2,
    }
    values.update(overrides)
    return values


def test_batch_ingest_and_list(client):
    run_id = create_run(client)
    response = client.post(
        f"/api/runs/{run_id}/observations",
        json={"observations": [sample("scene-a"), sample("scene-b", condition="night")]},
    )
    assert response.status_code == 201, response.text
    assert response.json() == {"run_id": run_id, "inserted": 2}

    rows = client.get(f"/api/runs/{run_id}/observations").json()
    assert [r["scene_id"] for r in rows] == ["scene-a", "scene-b"]
    assert rows[0]["run_id"] == run_id
    assert rows[0]["true_positives"] == 8
    assert len(client.get(f"/api/runs/{run_id}/observations?limit=1").json()) == 1
    assert len(client.get(f"/api/runs/{run_id}/observations?offset=1").json()) == 1


def test_duplicate_in_same_batch_rejected_without_insert(client):
    run_id = create_run(client)
    response = client.post(
        f"/api/runs/{run_id}/observations",
        json={"observations": [sample("scene-a"), sample("scene-a")]},
    )
    assert response.status_code == 422
    assert client.get(f"/api/runs/{run_id}/observations").json() == []


def test_duplicate_against_database_is_atomic(client):
    run_id = create_run(client)
    endpoint = f"/api/runs/{run_id}/observations"
    assert client.post(endpoint, json={"observations": [sample("existing")]}).status_code == 201
    conflict = client.post(
        endpoint,
        json={"observations": [sample("new"), sample("existing")]},
    )
    assert conflict.status_code == 409, conflict.text
    rows = client.get(endpoint).json()
    assert [row["scene_id"] for row in rows] == ["existing"]


def test_validation_and_not_found(client):
    run_id = create_run(client)
    endpoint = f"/api/runs/{run_id}/observations"
    for observations in (
        [],
        [sample("bad", true_positives=-1)],
        [sample("bad", false_positives="three")],
        [sample("   ")],
        [sample(str(i)) for i in range(501)],
    ):
        response = client.post(endpoint, json={"observations": observations})
        assert response.status_code == 422, (observations[:1], response.text)
    assert client.get(endpoint).json() == []
    unknown = f"/api/runs/{uuid4()}/observations"
    assert client.post(unknown, json={"observations": [sample()]}).status_code == 404
    assert client.get(unknown).status_code == 404
    assert client.get(f"{endpoint}?limit=501").status_code == 422


def test_same_scene_id_is_allowed_in_different_runs(client):
    first, second = create_run(client), create_run(client)
    for run_id in (first, second):
        response = client.post(
            f"/api/runs/{run_id}/observations", json={"observations": [sample()]}
        )
        assert response.status_code == 201
