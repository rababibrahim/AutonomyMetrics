import type { ConditionComparison } from '../api';
import { deltaPP, percent } from '../lib/metrics';

export function RegressionTable({ comparisons }: { comparisons: ConditionComparison[] }) {
  return (
    <section className="panel table-panel" aria-labelledby="table-title">
      <div className="panel-header">
        <div>
          <div className="panel-kicker">QUALITY GATE</div>
          <h2 id="table-title">Evaluation findings</h2>
          <p className="muted">Flags are based on the selected recall threshold.</p>
        </div>
        <span className="table-count">{comparisons.length} conditions</span>
      </div>
      <div className="table-scroll">
        <table>
          <thead><tr><th>Condition</th><th>Baseline recall</th><th>Candidate recall</th><th>Δ recall</th><th>Status</th></tr></thead>
          <tbody>
            {[...comparisons].sort((a,b)=>a.recall_delta_pp-b.recall_delta_pp).map((slice) => (
              <tr key={slice.condition}>
                <td className="td-strong">{slice.condition}</td>
                <td>{percent(slice.baseline.recall)}</td>
                <td>{percent(slice.candidate.recall)}</td>
                <td className={slice.recall_delta_pp < 0 ? 'negative-text' : 'positive-text'}>{deltaPP(slice.recall_delta_pp)}</td>
                <td><span className={`status-tag ${slice.recall_regression ? 'flagged' : 'passing'}`}>
                  <span aria-hidden="true">{slice.recall_regression ? '●' : '✓'}</span>
                  {slice.recall_regression ? 'Review' : 'Pass'}
                </span></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
