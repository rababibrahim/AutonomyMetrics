export interface EvaluationRun {
  id: string;
  model_name: string;
  model_version: string;
  dataset_name: string;
  created_at: string;
}

export interface MetricCounts {
  scenes: number;
  true_positives: number;
  false_positives: number;
  false_negatives: number;
  precision: number; // fraction 0..1, not a percentage
  recall: number;
  f1: number;
}

export interface ConditionMetrics extends MetricCounts {
  condition: string;
}

export interface RunMetrics {
  run_id: string;
  overall: MetricCounts;
  by_condition: ConditionMetrics[];
}

export interface ComparisonSlice {
  baseline: MetricCounts;
  candidate: MetricCounts;
  precision_delta_pp: number;
  recall_delta_pp: number;
  f1_delta_pp: number;
  recall_regression: boolean;
}

export interface ConditionComparison extends ComparisonSlice {
  condition: string;
}

export interface Comparison {
  model_name: string;
  dataset_name: string;
  baseline_run_id: string;
  candidate_run_id: string;
  baseline_version: string;
  candidate_version: string;
  regression_threshold_pp: number;
  overall: ComparisonSlice;
  by_condition: ConditionComparison[];
}

const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? '').replace(/\/+$/, '');

async function getJson<T>(path: string, signal?: AbortSignal): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, { signal });
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') throw error;
    throw new Error('Could not connect to the API. Is FastAPI running on port 8000?');
  }

  if (!response.ok) {
    let detail = `Request failed (HTTP ${response.status})`;
    try {
      const payload: unknown = await response.json();
      if (payload && typeof payload === 'object' && 'detail' in payload) {
        const message = (payload as { detail?: unknown }).detail;
        if (typeof message === 'string') detail = message;
      }
    } catch {
      // Fall back to the HTTP status if the response isn't valid JSON.
    }
    throw new Error(detail);
  }
  return (await response.json()) as T;
}

export function listRuns(signal?: AbortSignal): Promise<EvaluationRun[]> {
  return getJson<EvaluationRun[]>('/api/runs?limit=100', signal);
}

export function getRunMetrics(runId: string, signal?: AbortSignal): Promise<RunMetrics> {
  return getJson<RunMetrics>(`/api/runs/${encodeURIComponent(runId)}/metrics`, signal);
}

export function getComparison(
  baselineId: string,
  candidateId: string,
  thresholdPP: number,
  signal?: AbortSignal,
): Promise<Comparison> {
  const query = new URLSearchParams({
    baseline: baselineId,
    candidate: candidateId,
    threshold_pp: String(thresholdPP),
  });
  return getJson<Comparison>(`/api/comparisons?${query.toString()}`, signal);
}
