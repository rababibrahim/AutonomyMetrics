# AutonomyMetrics — Architecture and design decisions

> Portfolio demonstration only. All detection counts are **synthetic**; this is
> not an autonomous-driving perception model, safety assessment, or vehicle
> production system.

```mermaid
flowchart TD
    G["Synthetic JSONL generator"] --> I["Python ingestion CLI"]
    I --> API["FastAPI + Pydantic validation"]
    API --> DB[("PostgreSQL: runs + observations")]
    DB --> M["SQL GROUP BY: micro-precision / recall / F1"]
    M --> API
    API --> R["React / TypeScript dashboard"]
    API --> Q["Regression gate CLI"]
    G -.-> S["Optional PySpark offline batch aggregation"]
    S -.-> V["Parity validation against FastAPI metrics"]
    C["GitHub Actions tests"] -.-> API
```

## Key engineering trade-offs

- **SQL aggregation instead of pulling all scenes into Python:** bounded API
  payloads, fewer transfers, clearer database-index observability. The
  `(run_id, condition)` index already exists; validate plans with EXPLAIN.
- **Micro-average metrics:** aggregate TP, FP, FN counts before dividing.
  Simple arithmetic means of scene metrics can be misleading.
- **Comparable evaluation:** baseline and candidate must share scene IDs,
  condition labels, and object counts. Treat domain differences as invalid
  comparisons, not merely lower scores.
- **Integrity:** database unique constraint on `(run_id, scene_id)` and
  transactional batch ingestion prevent duplicate scenes and partial batches.
  Explicit resume mode can recover after ambiguous network failures.
- **Quality gate:** regression threshold is in percentage points, and the CLI
  returns nonzero exit status to support automated checks.
- **Spark is offline and optional:** useful for potentially large batch inputs,
  unnecessary for the MVP's small datasets. The REST API reads PostgreSQL
  directly and is not served from Spark jobs.

## Data flow and trust boundaries

1. A generated dataset records scene ID, condition, TP/FP/FN counts.
2. Python prevalidates JSONL; FastAPI validates payloads again.
3. PostgreSQL enforces referential integrity, nonnegative counts, uniqueness.
4. Metrics service performs grouped SQL sums, calculating scores server-side.
5. React renders those scores. The regression CLI consumes the same API.

An actual multi-tenant service would need proper authentication, tenant
isolation, read/write authorization, quotas, secret management, and validated
measurement datasets. A public demo should not expose unprotected writes.

## Known limitations and possible next steps

- Counts are synthetic, not verified ground-truth perception evaluations.
- Single `condition` categorizes each scene; real evaluation uses multiple
  independent dimensions and careful sampling/bias analysis.
- The comparison threshold is a demonstration rule, not a statistically valid
  safety or model-release decision.
- There is no streaming input or autonomous deployment integration.
- Performance benchmarks are local and need documented environment details.
