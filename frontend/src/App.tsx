import { useEffect, useMemo, useState } from 'react';
import type { Comparison, EvaluationRun, RunMetrics } from './api';
import { getComparison, getRunMetrics, listRuns } from './api';
import { defaultPair, isComparable, percent, thresholdValue } from './lib/metrics';
import { MetricCard } from './components/MetricCard';
import { ConditionBars } from './components/ConditionBars';
import { RegressionTable } from './components/RegressionTable';

type LoadState = 'loading' | 'ready' | 'error';

function runLabel(run: EvaluationRun): string {
  return `${run.model_version} · ${run.model_name} · ${run.dataset_name}`;
}

function Mark({ size = 33 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 40 40" role="img" aria-label="AutonomyMetrics logo">
      <rect x="0" y="0" width="40" height="40" rx="12" fill="#44dfbf" />
      <path d="M8 29 L19 10 L25 22 L29 17 L34 29 H29.5 L25.5 24 L22.5 29 H17 L19.8 24 L18.5 19 L13 29 Z" fill="#07251f" />
    </svg>
  );
}

function Message({ title, description, variant = 'neutral', onRetry }: {
  title: string; description: string; variant?: 'neutral' | 'error'; onRetry?: () => void;
}) {
  return (
    <div className={`message-panel ${variant}`} role={variant === 'error' ? 'alert' : 'status'}>
      <div className="message-symbol" aria-hidden="true">{variant === 'error' ? '!' : '◎'}</div>
      <h2>{title}</h2>
      <p>{description}</p>
      {onRetry && <button className="button button-primary" onClick={onRetry}>Try again</button>}
    </div>
  );
}

export default function App() {
  const [runs, setRuns] = useState<EvaluationRun[]>([]);
  const [runsState, setRunsState] = useState<LoadState>('loading');
  const [runsError, setRunsError] = useState('');
  const [candidateId, setCandidateId] = useState('');
  const [baselineId, setBaselineId] = useState('');
  const [refreshNumber, setRefreshNumber] = useState(0);
  const [thresholdDraft, setThresholdDraft] = useState('3');
  const [thresholdPP, setThresholdPP] = useState(3);
  const [metrics, setMetrics] = useState<RunMetrics | null>(null);
  const [comparison, setComparison] = useState<Comparison | null>(null);
  const [dataState, setDataState] = useState<LoadState>('loading');
  const [dataError, setDataError] = useState('');

  useEffect(() => {
    const controller = new AbortController();
    setRunsState('loading');
    setRunsError('');
    listRuns(controller.signal)
      .then((loaded) => {
        if (controller.signal.aborted) return;
        setRuns(loaded);
        const pair = defaultPair(loaded);
        setCandidateId((previous) => loaded.some((run) => run.id === previous) ? previous : (pair?.candidateId ?? loaded[0]?.id ?? ''));
        setBaselineId((previous) => loaded.some((run) => run.id === previous) ? previous : (pair?.baselineId ?? ''));
        setRunsState('ready');
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted) return;
        setRunsState('error');
        setRunsError(error instanceof Error ? error.message : 'Unable to load evaluation runs.');
      });
    return () => controller.abort();
  }, [refreshNumber]);

  const candidateRun = useMemo(() => runs.find((run) => run.id === candidateId), [runs, candidateId]);
  const baselineOptions = useMemo(
    () => candidateRun ? runs.filter((run) => isComparable(run, candidateRun)) : [],
    [runs, candidateRun],
  );
  const baselineRun = baselineOptions.find((run) => run.id === baselineId);
  const validPair = Boolean(candidateRun && baselineRun);

  useEffect(() => {
    if (!validPair) {
      setMetrics(null);
      setComparison(null);
      return;
    }
    const controller = new AbortController();
    setDataState('loading');
    setDataError('');
    setMetrics(null);
    setComparison(null);
    Promise.all([
      getRunMetrics(candidateId, controller.signal),
      getComparison(baselineId, candidateId, thresholdPP, controller.signal),
    ])
      .then(([runMetrics, comparisonData]) => {
        if (controller.signal.aborted) return;
        setMetrics(runMetrics);
        setComparison(comparisonData);
        setDataState('ready');
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted) return;
        setDataState('error');
        setDataError(error instanceof Error ? error.message : 'Unable to load metrics.');
      });
    return () => controller.abort();
  }, [candidateId, baselineId, thresholdPP, validPair, refreshNumber]);

  function chooseCandidate(nextId: string) {
    const nextCandidate = runs.find((run) => run.id === nextId);
    if (!nextCandidate) return;
    const options = runs.filter((run) => isComparable(run, nextCandidate));
    setCandidateId(nextId);
    setBaselineId((current) => options.some((run) => run.id === current) ? current : (options[0]?.id ?? ''));
  }

  const parsedThreshold = thresholdValue(thresholdDraft);
  const regressions = comparison?.by_condition.filter((slice) => slice.recall_regression) ?? [];

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand"><Mark /><div><strong>AUTONOMY<span>METRICS</span></strong><small>PERCEPTION INTELLIGENCE</small></div></div>
        <div className="sidebar-label">WORKSPACE</div>
        <div className="sidebar-link selected"><span className="nav-glyph">▦</span> Overview</div>
        <div className="sidebar-link muted-nav"><span className="nav-glyph">⌁</span> Model evaluation <span className="soon">LIVE</span></div>
        <div className="sidebar-spacer" />
        <div className="sidebar-note"><div className="sidebar-note-icon">◈</div><strong>Simulation workspace</strong><p>All evaluation data is synthetic. No real driving telemetry is used.</p></div>
        <div className="sidebar-foot">FastAPI <span>·</span> PostgreSQL <span>·</span> React</div>
      </aside>

      <div className="content-shell">
        <header className="topbar">
          <div className="breadcrumb">Workspace <span>/</span> Model evaluation <span>/</span> <strong>Overview</strong></div>
          <div className="topbar-actions">
            <span className={`connection ${runsState === 'error' ? 'offline' : ''}`}><i />{runsState === 'error' ? 'API disconnected' : runsState === 'loading' ? 'Connecting…' : 'API connected'}</span>
            <button type="button" className="button button-ghost" onClick={() => setRefreshNumber((n) => n + 1)} aria-label="Refresh evaluation data">↻ <span>Refresh</span></button>
          </div>
        </header>

        <main className="main-content">
          <div className="hero">
            <div>
              <div className="eyebrow"><span className="eyebrow-line" />PERCEPTION EVALUATION / DASHBOARD 01</div>
              <h1>Model performance <em>at a glance.</em></h1>
              <p>Compare model versions, surface regressions, and understand how detection quality changes across driving conditions.</p>
            </div>
            <div className="hero-mark"><span>AM</span><small>ENGINEERING / DEMO</small></div>
          </div>

          <section className="panel selector-panel" aria-label="Evaluation selection">
            <div className="selection-intro"><span className="panel-kicker">CONFIGURATION</span><h2>Evaluation setup</h2><p className="muted">Select two runs from the same model and dataset.</p></div>
            <div className="selection-controls">
              <label className="field"><span>BASELINE VERSION</span>
                <select value={baselineRun?.id ?? ''} onChange={(event) => setBaselineId(event.target.value)} disabled={runsState !== 'ready' || baselineOptions.length === 0}>
                  {baselineOptions.length === 0 && <option value="">No compatible baseline</option>}
                  {baselineOptions.map((run) => <option key={run.id} value={run.id}>{runLabel(run)}</option>)}
                </select>
              </label>
              <div className="versus" aria-hidden="true">→</div>
              <label className="field"><span>CANDIDATE VERSION</span>
                <select value={candidateRun?.id ?? ''} onChange={(event) => chooseCandidate(event.target.value)} disabled={runsState !== 'ready' || runs.length === 0}>
                  {runs.length === 0 && <option value="">No runs found</option>}
                  {runs.map((run) => <option key={run.id} value={run.id}>{runLabel(run)}</option>)}
                </select>
              </label>
              <form className="threshold-control" onSubmit={(event) => { event.preventDefault(); if (parsedThreshold !== null) setThresholdPP(parsedThreshold); }}>
                <label htmlFor="threshold"><span>RECALL ALERT THRESHOLD</span></label>
                <div className="threshold-row"><input id="threshold" aria-label="Recall regression threshold in percentage points" type="number" min="0.01" max="100" step="0.5" value={thresholdDraft} onChange={(event) => setThresholdDraft(event.target.value)} /><span className="threshold-unit">pp</span><button className="apply-button" type="submit" disabled={parsedThreshold === null || parsedThreshold === thresholdPP}>Apply</button></div>
              </form>
            </div>
          </section>

          {runsState === 'error' ? (
            <Message variant="error" title="Unable to reach your backend" description={runsError} onRetry={() => setRefreshNumber((n) => n + 1)} />
          ) : runsState === 'loading' ? (
            <Message title="Loading evaluation runs" description="Fetching available model versions from the API…" />
          ) : runs.length === 0 ? (
            <Message title="No evaluation data yet" description="Run 'uv run python scripts/seed_evaluations.py --scenes 300' from your repository root, then click Refresh." />
          ) : !validPair ? (
            <Message title="Choose two comparable runs" description="You need at least two evaluations with the same model name and dataset. Seed the sample data to create a baseline and candidate." />
          ) : dataState === 'error' ? (
            <Message variant="error" title="Unable to compare selected runs" description={dataError} onRetry={() => setRefreshNumber((n) => n + 1)} />
          ) : dataState === 'loading' || !metrics || !comparison ? (
            <Message title="Calculating model performance" description="Loading aggregate metrics and validating that the evaluated scenes are comparable…" />
          ) : (
            <>
              <div className="summary-heading">
                <div><div className="panel-kicker">PERFORMANCE SNAPSHOT</div><h2>Candidate model health</h2><p className="muted">{metrics.overall.scenes.toLocaleString()} evaluated scenes <span className="small-divider">·</span> {comparison.by_condition.length} driving conditions <span className="small-divider">·</span> {candidateRun?.dataset_name}</p></div>
                <span className="comparison-label">{comparison.baseline_version} <span>→</span> {comparison.candidate_version}</span>
              </div>
              <div className="metric-grid">
                <MetricCard label="PRECISION" metric="precision" deltaKey="precision_delta_pp" counts={metrics.overall} deltas={comparison.overall} description="How often predicted positives are correct" />
                <MetricCard label="RECALL" metric="recall" deltaKey="recall_delta_pp" counts={metrics.overall} deltas={comparison.overall} description="How often relevant objects are detected" />
                <MetricCard label="F1 SCORE" metric="f1" deltaKey="f1_delta_pp" counts={metrics.overall} deltas={comparison.overall} description="Balance between precision and recall" />
              </div>

              <div className={`insight ${regressions.length > 0 ? 'warning' : 'healthy'}`} role="status">
                <div className="insight-icon">{regressions.length > 0 ? '!' : '✓'}</div>
                <div><strong>{regressions.length > 0 ? `${regressions.length} driving ${regressions.length === 1 ? 'condition requires' : 'conditions require'} review` : 'No recall regressions detected'}</strong>
                  <p>{regressions.length > 0
                    ? `${regressions.map((r) => r.condition).join(', ')} ${regressions.length === 1 ? 'exceeds' : 'exceed'} the ${thresholdPP} pp recall-drop threshold. Investigate before considering this model ready.`
                    : `Candidate recall meets the ${thresholdPP} percentage-point regression threshold in all compared driving conditions.`}</p>
                </div>
                <span className="insight-secondary">Overall recall: {percent(metrics.overall.recall)}</span>
              </div>

              <ConditionBars comparisons={comparison.by_condition} />
              <RegressionTable comparisons={comparison.by_condition} />
            </>
          )}

          <footer className="footer"><span>AutonomyMetrics <b>·</b> Developer portfolio project</span><span>Synthetic evaluation data only — not vehicle safety certification.</span></footer>
        </main>
      </div>
    </div>
  );
}
