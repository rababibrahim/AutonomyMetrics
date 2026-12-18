"""Read aggregated evaluation metrics for a model run."""

import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models import EvaluationRun
from app.schemas import RunMetricsRead
from app.services.metrics import aggregate_run

router = APIRouter(prefix="/api/runs", tags=["metrics"])


@router.get("/{run_id}/metrics", response_model=RunMetricsRead)
def get_run_metrics(run_id: uuid.UUID, db: Session = Depends(get_db)) -> RunMetricsRead:
    if db.get(EvaluationRun, run_id) is None:
        raise HTTPException(status_code=404, detail="Evaluation run not found")
    return aggregate_run(db, run_id)
