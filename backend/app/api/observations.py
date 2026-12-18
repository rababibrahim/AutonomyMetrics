"""Batch ingestion and inspection of scene-level perception observations."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models import EvaluationRun, Observation
from app.schemas import ObservationBatchCreate, ObservationBatchRead, ObservationRead

router = APIRouter(prefix="/api/runs/{run_id}/observations", tags=["observations"])


@router.post("", response_model=ObservationBatchRead, status_code=status.HTTP_201_CREATED)
def ingest_observations(
    run_id: uuid.UUID,
    payload: ObservationBatchCreate,
    db: Session = Depends(get_db),
) -> ObservationBatchRead:
    """Insert one atomic batch. Existing scene IDs are rejected with HTTP 409.

    The unique constraint on (run_id, scene_id) also handles concurrent requests:
    checking for duplicates only in Python would not be race-safe.
    """
    if db.get(EvaluationRun, run_id) is None:
        raise HTTPException(status_code=404, detail="Evaluation run not found")

    scene_ids = [observation.scene_id for observation in payload.observations]
    if len(scene_ids) != len(set(scene_ids)):
        raise HTTPException(status_code=422, detail="Duplicate scene_id values in batch")

    db.add_all(
        Observation(run_id=run_id, **observation.model_dump())
        for observation in payload.observations
    )

    try:
        db.commit()
    except IntegrityError as exc:
        # Rollback prevents partially ingesting the batch. The database's unique
        # constraint is the final safeguard even under concurrent requests.
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="An observation already exists for this scene in this run",
        ) from exc

    return ObservationBatchRead(run_id=run_id, inserted=len(payload.observations))


@router.get("", response_model=list[ObservationRead])
def list_observations(
    run_id: uuid.UUID,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> list[Observation]:
    if db.get(EvaluationRun, run_id) is None:
        raise HTTPException(status_code=404, detail="Evaluation run not found")

    stmt = (
        select(Observation)
        .where(Observation.run_id == run_id)
        .order_by(Observation.scene_id, Observation.id)
        .limit(limit)
        .offset(offset)
    )
    return list(db.scalars(stmt).all())
