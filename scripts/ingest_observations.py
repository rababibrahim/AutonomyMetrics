"""Validate a JSONL observation file, then ingest it into an existing run.

Usage:
    uv run python scripts/ingest_observations.py \
      --run-id <uuid> --file demo_data/baseline.jsonl

This importer deliberately does NOT automatically retry POST requests: a timeout
can occur after PostgreSQL has committed the batch. Re-run with --resume, which
reads server-side records and only skips exact matches. A conflicting payload
for an existing scene fails rather than silently overwriting results.

The full input file is validated before the first write. Batches are atomic,
but the complete file is not one database transaction; --resume is the recovery
mechanism for a partial upload.
"""

import argparse
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx
from pydantic import ValidationError

# Reuse the FastAPI request contract instead of maintaining a second validator.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.schemas import ObservationCreate  # noqa: E402

MAX_FILE_OBSERVATIONS = 100_000
PAGE_SIZE = 500


@dataclass(frozen=True)
class IngestionResult:
    uploaded: int
    skipped: int


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    """Parse and validate every line before making any database writes."""
    if not path.is_file():
        raise ValueError(f"Input file not found: {path}")

    records: list[dict[str, Any]] = []
    seen: set[str] = set()
    with path.open("r", encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, start=1):
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
                parsed = ObservationCreate.model_validate(obj)
            except (ValueError, ValidationError) as exc:
                raise ValueError(f"Invalid observation on line {line_number}: {exc}") from exc
            # Ignore unknown fields exactly as the API's Pydantic model does.
            record = parsed.model_dump()
            if record["scene_id"] in seen:
                raise ValueError(f"Duplicate scene_id in input: {record['scene_id']}")
            seen.add(record["scene_id"])
            records.append(record)
            if len(records) > MAX_FILE_OBSERVATIONS:
                raise ValueError(f"Input exceeds {MAX_FILE_OBSERVATIONS} observations")

    if not records:
        raise ValueError("Input file contains no observations")
    return records


def existing_observations(client: Any, run_id: str) -> dict[str, dict[str, Any]]:
    """Read all stored observations, using the existing paginated endpoint."""
    existing: dict[str, dict[str, Any]] = {}
    offset = 0
    while True:
        response = client.get(
            f"/api/runs/{run_id}/observations",
            params={"limit": PAGE_SIZE, "offset": offset},
        )
        response.raise_for_status()
        page = response.json()
        for item in page:
            existing[item["scene_id"]] = {
                field: item[field] for field in ObservationCreate.model_fields
            }
        if len(page) < PAGE_SIZE:
            return existing
        offset += len(page)


def ingest_records(
    client: Any,
    run_id: str,
    records: list[dict[str, Any]],
    *,
    batch_size: int = 200,
    resume: bool = False,
    dry_run: bool = False,
) -> IngestionResult:
    """Import in atomic batches. Safe to resume only after comparing payloads."""
    if not 1 <= batch_size <= 500:
        raise ValueError("batch_size must be between 1 and 500")
    if dry_run:
        return IngestionResult(uploaded=0, skipped=0)

    response = client.get(f"/api/runs/{run_id}")
    response.raise_for_status()

    stored = existing_observations(client, run_id) if resume else {}
    missing: list[dict[str, Any]] = []
    skipped = 0
    for record in records:
        previous = stored.get(record["scene_id"])
        if previous is None:
            missing.append(record)
        elif previous == record:
            skipped += 1
        else:
            raise ValueError(
                f"Scene {record['scene_id']} already exists with DIFFERENT values; "
                "refusing to overwrite evaluation data"
            )

    uploaded = 0
    for start in range(0, len(missing), batch_size):
        batch = missing[start : start + batch_size]
        response = client.post(
            f"/api/runs/{run_id}/observations", json={"observations": batch}
        )
        if response.status_code == 409:
            raise ValueError(
                "Duplicate scene detected during upload. Check for concurrent writers "
                "and re-run with --resume to verify exact matches."
            )
        response.raise_for_status()
        uploaded += response.json()["inserted"]

    return IngestionResult(uploaded=uploaded, skipped=skipped)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--file", type=Path, required=True, help="JSONL file to ingest")
    parser.add_argument("--run-id", required=True, help="ID returned by POST /api/runs")
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--batch-size", type=int, default=200)
    parser.add_argument("--resume", action="store_true", help="Skip only exact existing records")
    parser.add_argument("--dry-run", action="store_true", help="Validate file without writing")
    args = parser.parse_args()

    try:
        records = read_jsonl(args.file)
        if args.dry_run:
            print(f"Validated {len(records)} observations (dry-run; no database writes)")
            return 0
        with httpx.Client(base_url=args.base_url, timeout=30.0) as client:
            result = ingest_records(
                client, args.run_id, records,
                batch_size=args.batch_size, resume=args.resume,
            )
        print(f"Validated={len(records)} uploaded={result.uploaded} already_present={result.skipped}")
        return 0
    except (ValueError, httpx.HTTPError) as exc:
        print(f"Ingestion failed: {exc}", file=sys.stderr)
        print(
            "If an earlier batch may have committed, re-run with --resume. "
            "It verifies existing records before skipping them.",
            file=sys.stderr,
        )
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
