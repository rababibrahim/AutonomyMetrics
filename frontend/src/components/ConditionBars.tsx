import type { ConditionComparison } from '../api';
import { barWidth, deltaPP, percent } from '../lib/metrics';

export function ConditionBars({ comparisons }: { comparisons: ConditionComparison[] }) {
  return (
    <section className="panel chart-panel" aria-labelledby="chart-title">
      <div className="panel-header">
        <div>
          <div className="panel-kicker">CONDITION BREAKDOWN</div>
          <h2 id="chart-title">Recall by environment</h2>
          <p className="muted">Spot the scenarios where the candidate misses more objects.</p>
        </div>
        <div className="legend"><span><i className="legend-dot baseline" />Baseline</span><span><i className="legend-dot candidate" />Candidate</span></div>
      </div>
      <div className="chart-axis" aria-hidden="true"><span>0%</span><span>25%</span><span>50%</span><span>75%</span><span>100%</span></div>
      <div className="conditions-chart">
        {comparisons.map((slice) => (
          <div className="chart-row" key={slice.condition}>
            <div className="chart-row-header">
              <span className="condition-name">{slice.condition}</span>
              <span className={`chart-delta ${slice.recall_regression ? 'regression' : ''}`}>
                {deltaPP(slice.recall_delta_pp)}
              </span>
            </div>
            <div className="bar-line" aria-label={`${slice.condition} baseline recall ${percent(slice.baseline.recall)}`}>
              <div className="bar-track"><span className="bar-fill baseline" style={{ width: barWidth(slice.baseline.recall) }} /></div>
              <span className="bar-value">{percent(slice.baseline.recall)}</span>
            </div>
            <div className="bar-line" aria-label={`${slice.condition} candidate recall ${percent(slice.candidate.recall)}`}>
              <div className="bar-track"><span className="bar-fill candidate" style={{ width: barWidth(slice.candidate.recall) }} /></div>
              <span className="bar-value">{percent(slice.candidate.recall)}</span>
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}
