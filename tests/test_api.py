from uuid import uuid4


def test_health(client):
    assert client.get("/healthz").json() == {"status": "ok"}
    assert client.get("/readyz").json() == {"status": "ready"}


def test_create_and_list_runs(client):
    response = client.post(
        "/api/runs",
        json={
            "model_name": "pedestrian-detector",
            "model_version": "v1.0",
            "dataset_name": "synthetic-urban-scenes",
        },
    )
    assert response.status_code == 201
    run = response.json()
    assert run["model_name"] == "pedestrian-detector"
    assert run["id"]
    assert run["created_at"]

    assert client.get(f"/api/runs/{run['id']}").json()["id"] == run["id"]
    assert len(client.get("/api/runs").json()) == 1
    assert client.get("/api/runs?offset=1").json() == []


def test_bad_input_and_not_found(client):
    bad = client.post(
        "/api/runs",
        json={"model_name": "  ", "model_version": "v1", "dataset_name": "test"},
    )
    assert bad.status_code == 422
    assert client.get(f"/api/runs/{uuid4()}").status_code == 404
    assert client.get("/api/runs?limit=101").status_code == 422


def test_observation_constraints_are_enforced(client):
    from app.models import Observation
    from app.db.base import Base

    # This validates the key Day-2 invariant in the DB metadata.
    assert any(c.name == "uq_observation_run_scene" for c in Observation.__table__.constraints)
    assert "evaluation_runs" in Base.metadata.tables
    assert "observations" in Base.metadata.tables
