import type { MetricCounts } from '../api';
import { deltaPP, deltaTone, percent } from '../lib/metrics';

type MetricKey = 'precision' | 'recall' | 'f1';
type DeltaKey = 'precision_delta_pp' | 'recall_delta_pp' | 'f1_delta_pp';

interface Props {
  label: string;
  metric: MetricKey;
  deltaKey: DeltaKey;
  counts: MetricCounts;
  deltas: { precision_delta_pp: number; recall_delta_pp: number; f1_delta_pp: number };
  description: string;
}

export function MetricCard({ label, metric, deltaKey, counts, deltas, description }: Props) {
  const delta = deltas[deltaKey];
  return (
    <section className="metric-card" aria-label={`${label}: ${percent(counts[metric])}`}>
      <span className="card-eyebrow">{label}</span>
      <div className="metric-line">
        <span className="metric-value">{percent(counts[metric])}</span>
        <span className={`delta-pill ${deltaTone(delta)}`}>{deltaPP(delta)}</span>
      </div>
      <p className="muted metric-description">{description}</p>
    </section>
  );
}
