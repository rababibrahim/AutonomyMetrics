from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.runs import router as runs_router
from app.api.observations import router as observations_router
from app.api.metrics import router as metrics_router
from app.api.comparisons import router as comparisons_router
from app.db.session import get_db

app = FastAPI(title="AutonomyMetrics API", version="0.1.0")

# Development-only frontend origin. Configure explicitly for a real deployment.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


@app.get("/healthz", tags=["health"])
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/readyz", tags=["health"])
def ready(db: Session = Depends(get_db)) -> dict[str, str]:
    try:
        db.execute(text("SELECT 1"))
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Database unavailable") from exc
    return {"status": "ready"}


app.include_router(runs_router)
app.include_router(observations_router)
app.include_router(metrics_router)
app.include_router(comparisons_router)
