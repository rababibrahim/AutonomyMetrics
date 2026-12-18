import assert from 'node:assert/strict';
import { test } from 'node:test';
import { barWidth, defaultPair, deltaPP, deltaTone, isComparable, percent, thresholdValue } from './metrics.ts';
import type { EvaluationRun } from '../api';

const run = (id: string, version: string, date: string, dataset = 'set-a'): EvaluationRun => ({
  id, model_name: 'detector', model_version: version, dataset_name: dataset, created_at: date,
});

test('selects newest run as candidate with a compatible baseline', () => {
  const pair = defaultPair([
    run('a', '1', '2026-01-01T00:00:00Z'),
    run('other', '9', '2026-02-10T00:00:00Z', 'set-b'),
    run('b', '2', '2026-02-01T00:00:00Z'),
  ]);
  assert.deepEqual(pair, { baselineId: 'a', candidateId: 'b' });
});

test('rejects incomparable data and missing pairs', () => {
  assert.equal(isComparable(run('a', '1', '2026-01-01'), run('b', '2', '2026-01-02', 'set-b')), false);
  assert.equal(defaultPair([run('a', '1', '2026-01-01')]), null);
});

test('formats ratios and deltas accurately', () => {
  assert.equal(percent(0.9181), '91.8%');
  assert.equal(deltaPP(-6.964), '-6.96 pp');
  assert.equal(deltaPP(2), '+2.00 pp');
  assert.equal(deltaTone(-1), 'negative');
  assert.equal(deltaTone(0), 'neutral');
});

test('clamps bar width and validates threshold', () => {
  assert.equal(barWidth(1.5), '100%');
  assert.equal(barWidth(-0.2), '0%');
  assert.equal(thresholdValue('3.5'), 3.5);
  assert.equal(thresholdValue('0'), null);
  assert.equal(thresholdValue(''), null);
  assert.equal(thresholdValue('NaN'), null);
  assert.equal(thresholdValue('101'), null);
});
