export type ResultStatus = 'ready' | 'stale' | 'unavailable';
export type SourceKind = 'live' | 'archive' | 'demo';

export interface Observation {
  timestamp: string;
  value: number | null;
}

export interface Metric {
  model: string;
  mae: number | null;
  rmse: number | null;
  samples: number;
  trainStartAt?: string;
  trainEndAt?: string;
  testStartAt?: string;
  testEndAt?: string;
}

export interface StationResult {
  id: string;
  name: string;
  timezone: string;
  unit: string;
  forecast: { targetAt: string; value: number | null } | null;
  history: Observation[];
  metrics: Metric[];
}

export function initialStationId(stations: StationResult[]): string {
  return stations.find((station) => station.forecast !== null && station.forecast.value !== null)?.id ?? stations[0]?.id ?? '';
}

export interface ResultsPayload {
  schemaVersion: 1;
  status: ResultStatus;
  generatedAt: string | null;
  source: { name: string; kind: SourceKind; lastObservedAt?: string | null };
  forecast: { stationId?: string; targetAt: string; value: number | null } | null;
  history: Observation[];
  metrics: Metric[];
  stations?: Array<{
    id: string;
    name: string;
    timezone: string;
    unit: string;
    forecast: { targetAt: string; value: number | null } | null;
    history: Observation[];
    metrics: Metric[];
  }>;
  message?: string;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function isTimestamp(value: unknown): value is string {
  return typeof value === 'string' && value.trim() !== '' && Number.isFinite(Date.parse(value));
}

function isTimezone(value: string): boolean {
  try {
    new Intl.DateTimeFormat('en', { timeZone: value });
    return true;
  } catch {
    return false;
  }
}

function isNumberOrNull(value: unknown): value is number | null {
  return value === null || (typeof value === 'number' && Number.isFinite(value));
}

function isObservation(value: unknown): value is Observation {
  return isRecord(value) && isTimestamp(value.timestamp) && isNumberOrNull(value.value);
}

function isMetric(value: unknown): value is Metric {
  return isRecord(value) && typeof value.model === 'string' && isNumberOrNull(value.mae) &&
    isNumberOrNull(value.rmse) && typeof value.samples === 'number' && Number.isInteger(value.samples) && value.samples >= 0 &&
    ['trainStartAt', 'trainEndAt', 'testStartAt', 'testEndAt'].every((field) => value[field] === undefined || isTimestamp(value[field]));
}

export function parseResults(value: unknown): ResultsPayload {
  if (!isRecord(value) || value.schemaVersion !== 1) {
    throw new Error('Unsupported results schema');
  }

  const { status, generatedAt, source, forecast, history, metrics } = value;
  if (!['ready', 'stale', 'unavailable'].includes(String(status))) throw new Error('Invalid results status');
  if (generatedAt !== null && !isTimestamp(generatedAt)) throw new Error('Invalid generatedAt');
  if ((status === 'ready' || status === 'stale') && (!isRecord(forecast) || forecast.value === null || !isNumberOrNull(forecast.value))) {
    throw new Error('Invalid status requires a forecast value');
  }
  if (!isRecord(source) || typeof source.name !== 'string' || !['live', 'archive', 'demo'].includes(String(source.kind))) {
    throw new Error('Invalid result source');
  }
  if (forecast !== null && (!isRecord(forecast) || !isTimestamp(forecast.targetAt) || !isNumberOrNull(forecast.value))) {
    throw new Error('Invalid forecast');
  }
  if (!Array.isArray(history) || !history.every(isObservation)) throw new Error('Invalid history');
  if (!Array.isArray(metrics) || !metrics.every(isMetric)) throw new Error('Invalid metrics');
  if (value.stations !== undefined) {
    if (!Array.isArray(value.stations) || !value.stations.every((station) => {
      if (!isRecord(station) || typeof station.id !== 'string' || typeof station.name !== 'string' ||
          typeof station.timezone !== 'string' || !isTimezone(station.timezone) || typeof station.unit !== 'string' ||
          !Array.isArray(station.history) || !station.history.every(isObservation) ||
          !Array.isArray(station.metrics) || !station.metrics.every(isMetric)) return false;
      return station.forecast === null || (isRecord(station.forecast) &&
        isTimestamp(station.forecast.targetAt) && isNumberOrNull(station.forecast.value));
    })) throw new Error('Invalid station data');
  }

  return value as unknown as ResultsPayload;
}
