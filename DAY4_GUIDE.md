# Day 4 — React + TypeScript model comparison dashboard

AutonomyMetrics now includes a Vite/React dashboard that consumes the real Day 3 FastAPI endpoints. All data is **synthetic**.

## What's included

- Candidate/baseline selectors, restricted to runs with the same model and dataset.
- Precision, recall and F1 cards, including percentage-point changes.
- Recall comparison chart grouped by driving condition.
- Regression table and an alert controlled by the recall-drop threshold.
- Loading, empty-data, API-failure, and incompatible-run states.
- Mobile-friendly styling, typed API contracts, and small pure-function tests.
- A local Vite development proxy that forwards `/api` to FastAPI.

### 1. Prepare backend (Terminal A, from repository root)

```bash
cp .env.example .env  # Only if you haven't already created .env
uv sync
docker compose up -d db
uv run alembic upgrade head
uv run uvicorn app.main:app --app-dir backend --reload
```

Check http://127.0.0.1:8000/docs and http://127.0.0.1:8000/readyz.

### 2. Create demo evaluation runs (Terminal B, from repository root)

Only run this when you need fresh demo data (it creates **new** runs each time):

```bash
uv run python scripts/seed_evaluations.py --scenes 300
```

The generator creates matching baseline/candidate evaluations for `pedestrian-detector`, including a deliberately worse rainy-condition recall in the candidate.

### 3. Start frontend (Terminal C)

```bash
cd frontend
node --version   # Vite requires Node 20.19+ or 22.12+
npm install
npm run dev
```

Open http://127.0.0.1:5173. The Vite dev server proxies requests for `/api` to http://127.0.0.1:8000, so CORS is not required for normal local development.

Use the drop-downs to select compatible runs, and change the recall regression threshold from 3 percentage points to experiment with the flags.

### 4. Run tests

From repository root:

```bash
uv run pytest -q
```

From `frontend/`:

```bash
npm test
npm run build
```

The frontend tests exercise run-pair selection and metric/threshold formatting. `npm run build` runs TypeScript checks and Vite's production build. **Commit `frontend/package-lock.json` after installing** for reproducible builds; run `npm ci` in CI after it exists.

### 5. Verify functional behavior

1. Seed data once (two comparable runs).
2. Refresh the browser. Candidate and baseline options should be populated.
3. Verify three score cards and charts display values in percentages, not fractions.
4. Verify the intentionally weaker rainy-condition recall triggers a warning at 3 pp.
5. Change the threshold to `10`, press Apply, and verify the warning disappears if no drop meets that threshold.
6. Select another candidate or incompatible single run and check the empty-state guidance.
7. Stop FastAPI, refresh, and verify an API error is displayed instead of a blank screen.
8. Test a narrow mobile viewport.

### API contracts consumed by the UI

```
GET /api/runs?limit=100
GET /api/runs/<candidate-id>/metrics
GET /api/comparisons?baseline=<uuid>&candidate=<uuid>&threshold_pp=3
```

- Precision, recall, and F1 are returned by the backend as fractions between `0` and `1`.
- `*_delta_pp` values are already in **percentage points**; do not multiply them by 100.
- Conditions come directly from `Comparison.by_condition`. The backend enforces same-model, same-dataset and matching scene/ground-truth checks.
- Run listing is limited to the most recent 100 runs for this portfolio MVP. Add pagination/search later if needed.

### Notes for later deployment

- Vite proxy only runs in development. For a separately hosted frontend, set `VITE_API_BASE_URL` to the HTTPS backend origin at build time, and update backend CORS to permit exactly your frontend's production origin.
- Do not publish the backend with open write APIs, hardcoded dev database credentials, or no rate limiting. Day 6 adds proper hosted-demo safeguards and CI/CD.
- Real vehicle evaluation requires dataset provenance, object-detection matching semantics, calibration, and additional safety validation; these synthetic detection counts are illustrative only.
