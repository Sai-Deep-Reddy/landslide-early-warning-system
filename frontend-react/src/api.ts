export type ApiState = 'loading' | 'ready' | 'empty' | 'unavailable' | 'error';

export type ApiResult<T> = {
  state: ApiState;
  data: T | null;
  error: string | null;
  statusCode: number | null;
  reasonCode?: string | null;
  updatedAt: string | null;
};

const API_BASE = (import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000').replace(/\/$/, '');

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      Accept: 'application/json',
      ...(init?.body ? { 'Content-Type': 'application/json' } : {}),
      ...init?.headers,
    },
  });

  if (!response.ok) {
    let errorDetail = `Request failed (${response.status})`;
    let reasonCode: string | undefined;
    try {
      const errorJson = await response.json();
      if (errorJson?.error?.reason_code) {
        reasonCode = errorJson.error.reason_code;
      }
      if (errorJson?.error?.message) {
        errorDetail = errorJson.error.message;
      } else if (errorJson?.detail) {
        errorDetail = typeof errorJson.detail === 'string' ? errorJson.detail : JSON.stringify(errorJson.detail);
      }
    } catch {
      const text = await response.text().catch(() => '');
      if (text) errorDetail = text;
    }
    const err = new Error(errorDetail) as Error & { status: number; reasonCode?: string };
    err.status = response.status;
    err.reasonCode = reasonCode;
    throw err;
  }

  if (response.status === 204) return null as T;
  return (await response.json()) as T;
}

export function apiUrl(path: string) {
  return `${API_BASE}${path}`;
}

export async function loadResource<T>(path: string): Promise<ApiResult<T>> {
  try {
    const data = await request<T>(path);
    const hasData = data !== null && data !== undefined && !(Array.isArray(data) && data.length === 0);
    return {
      state: hasData ? 'ready' : 'empty',
      data,
      error: null,
      statusCode: 200,
      reasonCode: null,
      updatedAt: new Date().toISOString(),
    };
  } catch (error) {
    const statusCode =
      typeof error === 'object' && error && 'status' in error
        ? Number((error as { status: number }).status)
        : null;
    const reasonCode =
      typeof error === 'object' && error && 'reasonCode' in error
        ? (error as { reasonCode?: string }).reasonCode || null
        : null;
    const message = error instanceof Error ? error.message : 'Unknown API error';
    const unavailable = statusCode === 404 || statusCode === null;
    return {
      state: unavailable ? 'unavailable' : 'error',
      data: null,
      error: message,
      statusCode,
      reasonCode,
      updatedAt: null,
    };
  }
}

export async function submitFeedback(payload: Record<string, unknown>) {
  return request('/api/v1/feedback', { method: 'POST', body: JSON.stringify(payload) });
}

export async function checkAlertsLock() {
  try {
    const res = await fetch(`${API_BASE}/api/v1/alerts`, { headers: { Accept: 'application/json' } });
    if (res.status === 403) {
      const data = await res.json().catch(() => ({}));
      return {
        locked: true,
        statusCode: 403,
        reasonCode: data?.error?.reason_code || 'ACCESS_CONTROL_NOT_CONFIGURED',
        message: data?.error?.message || 'Access control not configured for operational alert dispatches.',
      };
    }
    return { locked: false, statusCode: res.status, reasonCode: null, message: null };
  } catch (e) {
    return {
      locked: false,
      statusCode: null,
      reasonCode: null,
      message: e instanceof Error ? e.message : 'Network error',
    };
  }
}

export function unwrapArray<T>(value: unknown): T[] {
  if (Array.isArray(value)) return value as T[];
  if (!value || typeof value !== 'object') return [];
  const record = value as Record<string, unknown>;
  for (const key of ['items', 'results', 'events', 'alerts', 'data', 'regions', 'stations', 'features']) {
    if (Array.isArray(record[key])) return record[key] as T[];
  }
  return [];
}

export const ENDPOINTS = {
  live: '/api/v1/health/live',
  ready: '/api/v1/health/ready',
  system: '/api/v1/system/status',
  regions: '/api/v1/regions',
  events: '/api/v1/landslides/events',
  coverage: '/api/v1/data/coverage',
  thresholdsStatus: '/api/v1/thresholds/status',
  thresholdsRegistry: '/api/v1/thresholds/registry',
  monitoringLatest: '/api/v1/monitoring/latest',
  monitoringBreaches: '/api/v1/monitoring/breaches',
  alerts: '/api/v1/alerts',
  rainfall: '/api/v1/monitoring/rainfall',
  researchScore: '/api/v1/research/score',
  researchForecast: '/api/v1/research/forecast',
  gsiEvents: '/api/v1/landslides/gsi-geojson?limit=6000',
  stations: '/api/v1/monitoring/stations',
  feedback: '/api/v1/feedback',
};
