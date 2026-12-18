"""Day 5: all-or-nothing validation and safe resumption after partial uploads."""

import json
from uuid import uuid4

import pytest

from scripts.ingest_observations import ingest_records, read_jsonl
from scripts.export_synthetic_jsonl import export


def make_run(client, version="v1"):
    result = client.post(
        "/api/runs",
        json={
            "model_name": "pedestrian-detector",
            "model_version": version,
            "dataset_name": "synthetic-scenes",
        },
    )
    assert result.status_code == 201
    return result.json()["id"]


def observation(scene_id: str, *, tp: int = 7) -> dict:
    return {
        "scene_id": scene_id,
        "condition": "rain",
        "true_positives": tp,
        "false_positives": 2,
        "false_negatives": 10 - tp,
    }


def write_jsonl(path, items):
    path.write_text("\n".join(json.dumps(item) for item in items) + "\n", encoding="utf-8")


def test_jsonl_validation_is_all_or_nothing(tmp_path, client):
    path = tmp_path / "bad.jsonl"
    write_jsonl(path, [observation("scene-1"), observation("scene-2", tp=-1)])
    with pytest.raises(ValueError, match="line 2"):
        read_jsonl(path)
    run_id = make_run(client)
    assert client.get(f"/api/runs/{run_id}/observations").json() == []


def test_jsonl_duplicate_scene_rejected(tmp_path):
    path = tmp_path / "duplicate.jsonl"
    write_jsonl(path, [observation("scene-1"), observation("scene-1")])
    with pytest.raises(ValueError, match="Duplicate scene_id"):
        read_jsonl(path)


def test_ingest_multiple_batches_and_resume_exact_data(client):
    run_id = make_run(client)
    records = [observation(f"scene-{index}") for index in range(5)]
    first = ingest_records(client, run_id, records[:3], batch_size=2)
    assert first.uploaded == 3

    # Simulate a retry after a crash or ambiguous response. Resume must skip
    # only exact rows already stored and insert the missing observations.
    second = ingest_records(client, run_id, records, batch_size=2, resume=True)
    assert second.uploaded == 2
    assert second.skipped == 3
    assert len(client.get(f"/api/runs/{run_id}/observations").json()) == 5

    third = ingest_records(client, run_id, records, resume=True)
    assert third.uploaded == 0 and third.skipped == 5


def test_resume_detects_conflicting_duplicate(client):
    run_id = make_run(client)
    ingest_records(client, run_id, [observation("scene-1")])
    with pytest.raises(ValueError, match="DIFFERENT values"):
        ingest_records(client, run_id, [observation("scene-1", tp=3)], resume=True)
    assert client.get(f"/api/runs/{run_id}/metrics").json()["overall"]["true_positives"] == 7


def test_duplicate_without_resume_is_not_silently_ignored(client):
    run_id = make_run(client)
    ingest_records(client, run_id, [observation("scene-1")])
    with pytest.raises(ValueError, match="Duplicate scene"):
        ingest_records(client, run_id, [observation("scene-1")])


def test_invalid_run_raises_http_error(client):
    with pytest.raises(Exception):
        ingest_records(client, str(uuid4()), [observation("scene-1")])


def test_synthetic_jsonl_export_produces_matching_scenes(tmp_path):
    baseline, candidate = export(tmp_path, 300, 42)
    b, c = read_jsonl(baseline), read_jsonl(candidate)
    assert len(b) == len(c) == 300
    assert [(x["scene_id"], x["condition"]) for x in b] == [
        (x["scene_id"], x["condition"]) for x in c
    ]
    for left, right in zip(b, c):
        assert (left["true_positives"] + left["false_negatives"]) == (
            right["true_positives"] + right["false_negatives"]
        )
