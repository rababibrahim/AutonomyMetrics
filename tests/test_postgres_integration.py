"""Optional test of actual PostgreSQL constraints and batch rollback.

Create a *dedicated* empty autonomymetrics_test database before running.
Never point this test at a development or production database: it creates
and drops schema tables.
"""

import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.engine import make_url

from app.db.base import Base
from app.db.session import get_db
from app.main import app


@pytest.fixture
def pg_client():
    url = os.environ.get("POSTGRES_TEST_DATABASE_URL")
    if not url:
        pytest.skip("Set POSTGRES_TEST_DATABASE_URL to opt in to PostgreSQL integration test")
    if make_url(url).database != "autonomymetrics_test":
        raise RuntimeError("Integration test requires a dedicated autonomymetrics_test database")
    if not url.startswith("postgresql+psycopg://"):
        raise RuntimeError("Expected postgresql+psycopg:// in POSTGRES_TEST_DATABASE_URL")

    engine = create_engine(url, pool_pre_ping=True)
    Base.metadata.create_all(engine)

    def override_db():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_db] = override_db
    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(engine)
        engine.dispose()


def test_postgres_unique_constraint_and_atomic_batch(pg_client):
    created = pg_client.post(
        "/api/runs",
        json={"model_name": "detector", "model_version": "v1", "dataset_name": "synthetic"},
    )
    assert created.status_code == 201, created.text
    run_id = created.json()["id"]
    endpoint = f"/api/runs/{run_id}/observations"

    def sample(scene):
        return {
            "scene_id": scene,
            "condition": "rain",
            "true_positives": 10,
            "false_positives": 2,
            "false_negatives": 1,
        }

    assert pg_client.post(endpoint, json={"observations": [sample("existing")]}).status_code == 201
    duplicate = pg_client.post(
        endpoint, json={"observations": [sample("new"), sample("existing")]}
    )
    assert duplicate.status_code == 409, duplicate.text
    assert [row["scene_id"] for row in pg_client.get(endpoint).json()] == ["existing"]


def test_postgres_metrics_and_model_comparison(pg_client):
    """Optional end-to-end check of SQL aggregates and join-based comparability in PostgreSQL."""
    def run(version):
        response = pg_client.post(
            "/api/runs",
            json={"model_name": "pedestrian-detector", "model_version": version, "dataset_name": "same-scenes"},
        )
        assert response.status_code == 201, response.text
        return response.json()["id"]

    baseline, candidate = run("v1"), run("v2")
    for run_id, tp, fp, fn in (
        (baseline, 8, 1, 2),
        (candidate, 5, 2, 5),
    ):
        response = pg_client.post(
            f"/api/runs/{run_id}/observations",
            json={"observations": [{
                "scene_id": "same-scene",
                "condition": "rain",
                "true_positives": tp,
                "false_positives": fp,
                "false_negatives": fn,
            }]},
        )
        assert response.status_code == 201, response.text

    metrics = pg_client.get(f"/api/runs/{baseline}/metrics")
    assert metrics.status_code == 200, metrics.text
    assert metrics.json()["overall"]["recall"] == pytest.approx(0.8)

    comparison = pg_client.get(
        "/api/comparisons", params={"baseline": baseline, "candidate": candidate, "threshold_pp": 3}
    )
    assert comparison.status_code == 200, comparison.text
    assert comparison.json()["by_condition"][0]["recall_delta_pp"] == pytest.approx(-30.0)
    assert comparison.json()["by_condition"][0]["recall_regression"] is True


def test_postgres_day5_jsonl_import_resume_and_comparison(pg_client):
    """Test importer + SQL aggregation on PostgreSQL, not SQLite."""
    from scripts.ingest_observations import ingest_records

    def run(version):
        response = pg_client.post(
            "/api/runs",
            json={"model_name": "detector", "model_version": version, "dataset_name": "same-scenes"},
        )
        assert response.status_code == 201, response.text
        return response.json()["id"]

    baseline, candidate = run("v1"), run("v2")
    left = [
        {"scene_id": f"scene-{n}", "condition": "rain", "true_positives": 9, "false_positives": 1, "false_negatives": 1}
        for n in range(25)
    ]
    right = [dict(row, true_positives=6, false_negatives=4) for row in left]
    assert ingest_records(pg_client, baseline, left, batch_size=10).uploaded == 25
    assert ingest_records(pg_client, candidate, right, batch_size=10).uploaded == 25
    assert ingest_records(pg_client, candidate, right, resume=True).skipped == 25
    response = pg_client.get(
        "/api/comparisons",
        params={"baseline": baseline, "candidate": candidate, "threshold_pp": 3},
    )
    assert response.status_code == 200, response.text
    assert response.json()["by_condition"][0]["recall_regression"] is True
