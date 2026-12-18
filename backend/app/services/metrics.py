"""Aggregate scene-level detection counts into model evaluation metrics.

Metrics are MICRO averages: aggregate TP/FP/FN first, compute ratios second.
Zero-denominator ratios are reported as 0.0 (documented API convention).
"""

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Observation
from app.schemas import MetricCounts, RunMetricsRead, ConditionMetrics


@dataclass(frozen=True)
class Totals:
    scenes: int = 0
    tp: int = 0
    fp: int = 0
    fn: int = 0


def summarize(totals: Totals) -> MetricCounts:
    """Compute micro-precision/recall/F1 without averaging scene-level ratios."""
    tp, fp, fn = totals.tp, totals.fp, totals.fn
    return MetricCounts(
        scenes=totals.scenes,
        true_positives=tp,
        false_positives=fp,
        false_negatives=fn,
        precision=tp / (tp + fp) if tp + fp else 0.0,
        recall=tp / (tp + fn) if tp + fn else 0.0,
        f1=(2 * tp) / (2 * tp + fp + fn) if (2 * tp + fp + fn) else 0.0,
    )


def aggregate_run(db: Session, run_id: UUID) -> RunMetricsRead:
    """Two grouped SQL queries; no per-scene records loaded into Python."""
    overall = db.execute(
        select(
            func.count(Observation.id),
            func.coalesce(func.sum(Observation.true_positives), 0),
            func.coalesce(func.sum(Observation.false_positives), 0),
            func.coalesce(func.sum(Observation.false_negatives), 0),
        ).where(Observation.run_id == run_id)
    ).one()

    grouped = db.execute(
        select(
            Observation.condition,
            func.count(Observation.id),
            func.sum(Observation.true_positives),
            func.sum(Observation.false_positives),
            func.sum(Observation.false_negatives),
        )
        .where(Observation.run_id == run_id)
        .group_by(Observation.condition)
        .order_by(Observation.condition)
    ).all()

    return RunMetricsRead(
        run_id=run_id,
        overall=summarize(Totals(*map(int, overall))),
        by_condition=[
            ConditionMetrics(condition=condition, **summarize(Totals(int(count), int(tp), int(fp), int(fn))).model_dump())
            for condition, count, tp, fp, fn in grouped
        ],
    )
