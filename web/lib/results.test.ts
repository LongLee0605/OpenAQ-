import test from 'node:test';
import assert from 'node:assert/strict';
import { initialStationId, parseResults } from './results.ts';


test('initial station selection prefers a station with a forecast', () => {
  assert.equal(initialStationId([
    { id: 'no-forecast', name: 'No forecast', timezone: 'Asia/Ho_Chi_Minh', unit: 'µg/m³', forecast: null, history: [], metrics: [] },
    { id: 'forecast', name: 'Forecast', timezone: 'Asia/Ho_Chi_Minh', unit: 'µg/m³', forecast: { targetAt: '2026-01-01T01:00:00Z', value: 18.2 }, history: [], metrics: [] },
  ]), 'forecast');
});

test('unavailable values stay null instead of becoming zero', () => {
  const result = parseResults({
    schemaVersion: 1,
    status: 'unavailable',
    generatedAt: null,
    source: { name: 'OpenAQ', kind: 'live' },
    forecast: null,
    history: [],
    metrics: [],
    message: 'No eligible observations yet.',
  });
  assert.equal(result.status, 'unavailable');
  assert.equal(result.forecast, null);
  assert.deepEqual(result.history, []);
});

test('unsupported result schemas are rejected', () => {
  assert.throws(() => parseResults({ schemaVersion: 99 }), /Unsupported results schema/);
});

test('malformed station forecast is rejected before it reaches the dashboard', () => {
  assert.throws(() => parseResults({
    schemaVersion: 1,
    status: 'ready',
    generatedAt: '2026-01-01T00:00:00Z',
    source: { name: 'OpenAQ', kind: 'live' },
    forecast: { targetAt: '2026-01-01T01:00:00Z', value: 18.2 },
    history: [],
    metrics: [],
    stations: [{
      id: 'a', name: 'Station A', timezone: 'Asia/Ho_Chi_Minh', unit: 'µg/m³',
      forecast: { targetAt: '2026-01-01T01:00:00Z', value: '18.2' }, history: [], metrics: [],
    }],
  }), /Invalid station/);
});

test('invalid station forecast timestamps are rejected', () => {
  assert.throws(() => parseResults({
    schemaVersion: 1,
    status: 'unavailable',
    generatedAt: null,
    source: { name: 'OpenAQ', kind: 'live' },
    forecast: null,
    history: [],
    metrics: [],
    stations: [{
      id: 'a', name: 'Station A', timezone: 'Asia/Ho_Chi_Minh', unit: 'µg/m³',
      forecast: { targetAt: 'not-a-time', value: 18 }, history: [], metrics: [],
    }],
  }), /Invalid station/);
});

test('invalid station timezones are rejected', () => {
  assert.throws(() => parseResults({
    schemaVersion: 1,
    status: 'unavailable',
    generatedAt: null,
    source: { name: 'OpenAQ', kind: 'live' },
    forecast: null,
    history: [],
    metrics: [],
    stations: [{
      id: 'a', name: 'Station A', timezone: 'Not/AZone', unit: 'µg/m³',
      forecast: null, history: [], metrics: [],
    }],
  }), /Invalid station/);
});

test('metric evaluation date ranges are validated', () => {
  assert.throws(() => parseResults({
    schemaVersion: 1,
    status: 'unavailable',
    generatedAt: null,
    source: { name: 'OpenAQ', kind: 'live' },
    forecast: null,
    history: [],
    metrics: [{ model: 'Baseline', mae: 1, rmse: 1, samples: 2, testStartAt: 'bad-time' }],
  }), /Invalid metrics/);
});

test('invalid timestamps and ready-without-forecast results are rejected', () => {
  assert.throws(() => parseResults({
    schemaVersion: 1,
    status: 'ready',
    generatedAt: 'not-a-time',
    source: { name: 'OpenAQ', kind: 'live' },
    forecast: null,
    history: [{ timestamp: 'bad-time', value: 1 }],
    metrics: [],
  }), /Invalid/);
});
