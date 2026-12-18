"""Compare two evaluation runs on identical scenes and ground-truth counts."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session, aliased

from app.db.session import get_db
from app.models import EvaluationRun, Observation
from app.schemas import (
    ComparisonRead,
    ComparisonSlice,
    ConditionComparison,
    MetricCounts,
)
from app.services.metrics import aggregate_run

router = APIRouter(prefix="/api/comparisons", tags=["comparisons"])


def compare_slice(baseline: MetricCounts, candidate: MetricCounts, threshold: float) -> ComparisonSlice:
    # Compute using ratios before rounding, so threshold decisions are not
    # altered by response formatting. Deltas are in *percentage points*.
    recall_delta = (candidate.recall - baseline.recall) * 100.0
    return ComparisonSlice(
        baseline=baseline,
        candidate=candidate,
        precision_delta_pp=round((candidate.precision - baseline.precision) * 100, 2),
        recall_delta_pp=round(recall_delta, 2),
        f1_delta_pp=round((candidate.f1 - baseline.f1) * 100, 2),
        recall_regression=recall_delta <= -threshold,
    )


@router.get("", response_model=ComparisonRead)
def compare_runs(
    baseline: uuid.UUID,
    candidate: uuid.UUID,
    threshold_pp: float = Query(default=3.0, gt=0, le=100),
    db: Session = Depends(get_db),
) -> ComparisonRead:
    if baseline == candidate:
        raise HTTPException(status_code=422, detail="Choose two different runs")

    baseline_run = db.get(EvaluationRun, baseline)
    candidate_run = db.get(EvaluationRun, candidate)
    if baseline_run is None or candidate_run is None:
        raise HTTPException(status_code=404, detail="Evaluation run not found")
    if (
        baseline_run.model_name != candidate_run.model_name
        or baseline_run.dataset_name != candidate_run.dataset_name
    ):
        raise HTTPException(
            status_code=422,
            detail="Runs must use the same model name and dataset to be comparable",
        )

    baseline_metrics = aggregate_run(db, baseline)
    candidate_metrics = aggregate_run(db, candidate)
    baseline_count = baseline_metrics.overall.scenes
    candidate_count = candidate_metrics.overall.scenes
    if not baseline_count or not candidate_count:
        raise HTTPException(status_code=422, detail="Both runs must contain observations")

    # Validate apples-to-apples comparisons using a SQL join on the unique
    # (run_id, scene_id) key: same scenes, condition labels and ground truth.
    # This avoids loading potentially large lists of scene IDs into Python.
    a, b = aliased(Observation), aliased(Observation)
    matched_count = db.scalar(
        select(func.count())
        .select_from(a)
        .join(b, and_(a.scene_id == b.scene_id, b.run_id == candidate))
        .where(
            a.run_id == baseline,
            a.condition == b.condition,
            a.true_positives + a.false_negatives == b.true_positives + b.false_negatives,
        )
    )
    if matched_count != baseline_count or matched_count != candidate_count:
        raise HTTPException(
            status_code=422,
            detail="Runs must have matching scene IDs, conditions, and ground-truth object counts",
        )

    baseline_groups = {group.condition: group for group in baseline_metrics.by_condition}
    candidate_groups = {group.condition: group for group in candidate_metrics.by_condition}
    return ComparisonRead(
        model_name=baseline_run.model_name,
        dataset_name=baseline_run.dataset_name,
        baseline_run_id=baseline,
        candidate_run_id=candidate,
        baseline_version=baseline_run.model_version,
        candidate_version=candidate_run.model_version,
        regression_threshold_pp=threshold_pp,
        overall=compare_slice(baseline_metrics.overall, candidate_metrics.overall, threshold_pp),
        by_condition=[
            ConditionComparison(
                condition=condition,
                **compare_slice(baseline_groups[condition], candidate_groups[condition], threshold_pp).model_dump(),
            )
            for condition in sorted(baseline_groups)
        ],
    )
