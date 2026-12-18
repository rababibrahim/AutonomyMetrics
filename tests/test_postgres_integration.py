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
