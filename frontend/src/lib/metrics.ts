import type { EvaluationRun } from '../api';

export function isComparable(a: EvaluationRun, b: EvaluationRun): boolean {
  return a.id !== b.id && a.model_name === b.model_name && a.dataset_name === b.dataset_name;
}

export function defaultPair(runs: EvaluationRun[]): { baselineId: string; candidateId: string } | null {
  const newestFirst = [...runs].sort(
    (a, b) => b.created_at.localeCompare(a.created_at) || b.id.localeCompare(a.id),
  );
  for (const candidate of newestFirst) {
    const baseline = newestFirst.find((run) => isComparable(candidate, run));
    if (baseline) return { baselineId: baseline.id, candidateId: candidate.id };
  }
  return null;
}

export function percent(ratio: number): string {
  return `${(ratio * 100).toFixed(1)}%`;
}

export function deltaPP(value: number): string {
  return `${value > 0 ? '+' : ''}${value.toFixed(2)} pp`;
}

export function barWidth(ratio: number): string {
  return `${Math.min(100, Math.max(0, ratio * 100))}%`;
}

export function thresholdValue(raw: string): number | null {
  if (!raw.trim()) return null;
  const parsed = Number(raw);
  return Number.isFinite(parsed) && parsed > 0 && parsed <= 100 ? parsed : null;
}

export function deltaTone(value: number): 'positive' | 'negative' | 'neutral' {
  return value > 0 ? 'positive' : value < 0 ? 'negative' : 'neutral';
}
