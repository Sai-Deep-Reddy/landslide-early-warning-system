/**
 * TerraSentinel Central API Client
 * Strict response checking, structured errors, backend API helpers,
 * and resilient direct Open-Meteo live telemetry fallback.
 */

const API_BASE_URL = window.TERRASENTINEL_API_BASE || '/api/v1';

const OPEN_METEO_FORECAST_URL = 'https://api.open-meteo.com/v1/forecast';
const OPEN_METEO_ELEVATION_URL = 'https://api.open-meteo.com/v1/elevation';
const OPEN_METEO_CACHE_TTL_MS = 120000; // 2 min

const DEFAULT_NE_POINTS = [
  { station_id: 'STN_GANGTOK', name: 'Gangtok', state: 'Sikkim', district: 'East Sikkim', latitude: 27.3389, longitude: 88.6065 },
  { station_id: 'STN_MANGAN', name: 'Mangan', state: 'Sikkim', district: 'North Sikkim', latitude: 27.5054, longitude: 88.5334 },
  { station_id: 'STN_KALIMPONG', name: 'Kalimpong', state: 'West Bengal', district: 'Kalimpong', latitude: 27.0667, longitude: 88.4667 },
  { station_id: 'STN_GUWAHATI', name: 'Guwahati', state: 'Assam', district: 'Kamrup Metropolitan', latitude: 26.1445, longitude: 91.7362 },
  { station_id: 'STN_AGARTALA', name: 'Agartala', state: 'Tripura', district: 'West Tripura', latitude: 23.8315, longitude: 91.2868 },
  { station_id: 'STN_KOHIMA', name: 'Kohima', state: 'Nagaland', district: 'Kohima', latitude: 25.6751, longitude: 94.1086 },
  { station_id: 'STN_AIZAWL', name: 'Aizawl', state: 'Mizoram', district: 'Aizawl', latitude: 23.7271, longitude: 92.7176 },
  { station_id: 'STN_ITANAGAR', name: 'Itanagar', state: 'Arunachal Pradesh', district: 'Papum Pare', latitude: 27.0844, longitude: 93.6053 },
  { station_id: 'STN_SHILLONG', name: 'Shillong', state: 'Meghalaya', district: 'East Khasi Hills', latitude: 25.5788, longitude: 91.8933 },
  { station_id: 'STN_IMPHAL', name: 'Imphal', state: 'Manipur', district: 'Imphal West', latitude: 24.8170, longitude: 93.9368 },
];

class TerraSentinelApiClient {
  constructor(baseUrl = API_BASE_URL) {
    this.baseUrl = baseUrl.replace(/\/$/, '');
    this.isBackendAvailable = null;
    this._weatherCache = new Map();
    this._inflightWeather = new Map();
  }

  async _fetchJson(url, options = {}, timeoutMs = 15000) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), timeoutMs);
    try {
      const response = await fetch(url, {
        ...options,
        signal: options.signal || controller.signal,
        headers: {
          Accept: 'application/json',
          ...(options.body ? { 'Content-Type': 'application/json' } : {}),
          ...(options.headers || {}),
        },
      });

      if (!response.ok) {
        let errorData = null;
        try {
          errorData = await response.json();
        } catch (_) {}
        const payload = errorData && errorData.error;
        const reasonCode = payload && (payload.reason_code || (payload.message && payload.message.reason_code));
        const detail = errorData && errorData.detail;
        const message =
          reasonCode === 'ACCESS_CONTROL_NOT_CONFIGURED'
            ? 'Institutional authentication required for this endpoint.'
            : typeof (payload && payload.message) === 'string'
              ? payload.message
              : typeof detail === 'string'
                ? detail
                : `HTTP ${response.status}: ${response.statusText || 'Request failed'}`;
        const error = new Error(message);
        error.status = response.status;
        error.reasonCode = reasonCode || null;
        error.details = errorData;
        throw error;
      }

      const contentType = response.headers.get('content-type') || '';
      if (!contentType.includes('application/json')) {
        const error = new Error(`Unexpected response type from ${url} (${contentType || 'unknown'})`);
        error.status = response.status;
        throw error;
      }

      return await response.json();
    } finally {
      clearTimeout(timer);
    }
  }

  async request(endpoint, options = {}, useAbsolutePath = false) {
    const url = useAbsolutePath
      ? endpoint
      : `${this.baseUrl}${endpoint.startsWith('/') ? endpoint : '/' + endpoint}`;

    try {
      const data = await this._fetchJson(url, options);
      this.isBackendAvailable = true;
      return data;
    } catch (err) {
      if (err && (err.name === 'TypeError' || err.name === 'AbortError' || err.status >= 500)) {
        this.isBackendAvailable = false;
      }
      throw err;
    }
  }

  // Health & System
  async getLiveness() {
    return this.request('/health/live');
  }

  async getReadiness() {
    return this.request('/health/ready');
  }

  async getSystemStatus() {
    return this.request('/system/status');
  }

  // Regions & Coverage
  async getRegions() {
    return this.request('/regions');
  }

  async getDataCoverage() {
    return this.request('/data/coverage');
  }

  async getCoverage() {
    return this.getDataCoverage();
  }

  // Landslide Events & GIS
  async getLandslideEvents(params = {}) {
    const normalized = typeof params === 'number' ? { limit: params } : (params || {});
    const query = new URLSearchParams();
    if (normalized.cohort) query.set('cohort', normalized.cohort);
    if (normalized.state) query.set('state', normalized.state);
    if (normalized.training_eligible_only) query.set('training_eligible_only', 'true');
    if (normalized.limit != null) query.set('limit', String(normalized.limit));
    if (normalized.offset != null) query.set('offset', String(normalized.offset));
    const qs = query.toString();
    return this.request(`/landslides/events${qs ? '?' + qs : ''}`);
  }

  async getGsiGeoJson(limit = 5000) {
    return this.request(`/landslides/gsi-geojson?limit=${encodeURIComponent(limit)}`);
  }

  // Terrain Lookup (backend /api/v1/terrain with Open-Meteo elevation fallback)
  async getTerrain(lat, lon) {
    const la = Number(lat);
    const lo = Number(lon);
    if (!Number.isFinite(la) || !Number.isFinite(lo)) {
      throw new Error('Valid finite latitude and longitude are required.');
    }

    try {
      const data = await this.request(
        `/terrain?lat=${encodeURIComponent(la.toFixed(5))}&lon=${encodeURIComponent(lo.toFixed(5))}`
      );
      return data;
    } catch (_) {
      return this.fetchOpenMeteoTerrain(la, lo);
    }
  }

  async fetchOpenMeteoTerrain(lat, lon) {
    const delta = 0.001; // ~111 m N/S
    const cosLat = Math.max(0.1, Math.cos((lat * Math.PI) / 180));
    const points = [
      [lat, lon],
      [lat + delta, lon],
      [lat - delta, lon],
      [lat, lon + delta],
      [lat, lon - delta],
    ];
    const lats = points.map((p) => p[0].toFixed(5)).join(',');
    const lons = points.map((p) => p[1].toFixed(5)).join(',');
    const url = `${OPEN_METEO_ELEVATION_URL}?latitude=${lats}&longitude=${lons}`;
    const res = await this._fetchJson(url, {}, 10000);
    const elev = Array.isArray(res && res.elevation) ? res.elevation : [];
    const center = Number(elev[0]);
    const n = Number(elev[1]);
    const s = Number(elev[2]);
    const e = Number(elev[3]);
    const w = Number(elev[4]);

    let slopeDeg = null;
    let aspectDeg = null;
    if ([center, n, s, e, w].every(Number.isFinite)) {
      const dy = 2 * delta * 111320;
      const dx = 2 * delta * 111320 * cosLat;
      const dzdy = (n - s) / dy;
      const dzdx = (e - w) / dx;
      const grad = Math.sqrt(dzdx * dzdx + dzdy * dzdy);
      slopeDeg = Math.round(((Math.atan(grad) * 180) / Math.PI) * 10) / 10;
      aspectDeg = Math.round((((Math.atan2(-dzdx, dzdy) * 180) / Math.PI) + 360) % 360);
    }

    return {
      latitude: lat,
      longitude: lon,
      elevation_m: Number.isFinite(center) ? Math.round(center * 10) / 10 : null,
      slope_deg: slopeDeg,
      aspect_deg: aspectDeg,
      spacing_m: Math.round(delta * 111320),
      source: 'Open-Meteo DEM (Copernicus GLO-90 / SRTM)',
      status: 'LIVE_EXTERNAL_DEM',
    };
  }

  // Live Open-Meteo Multi-Point Telemetry (zero API key, browser-resilient)
  async fetchOpenMeteoBatch(points = DEFAULT_NE_POINTS, opts = {}) {
    const list = Array.isArray(points) && points.length > 0 ? points : DEFAULT_NE_POINTS;
    const key = list
      .map((p) => `${Number(p.latitude ?? p.lat).toFixed(3)},${Number(p.longitude ?? p.lon).toFixed(3)}`)
      .join('|');

    if (!opts.forceRefresh) {
      const mem = this._weatherCache.get(key);
      if (mem && Date.now() - mem.ts < OPEN_METEO_CACHE_TTL_MS) {
        return mem.data;
      }
      if (this._inflightWeather.has(key)) {
        return this._inflightWeather.get(key);
      }
    }

    const lats = list.map((p) => Number(p.latitude ?? p.lat).toFixed(4)).join(',');
    const lons = list.map((p) => Number(p.longitude ?? p.lon).toFixed(4)).join(',');
    const params = new URLSearchParams({
      latitude: lats,
      longitude: lons,
      current: 'temperature_2m,relative_humidity_2m,precipitation,rain,weather_code,wind_speed_10m',
      hourly: 'precipitation,rain,soil_moisture_0_to_7cm,soil_moisture_7_to_28cm',
      past_days: '1',
      forecast_days: '3',
      timezone: 'Asia/Kolkata',
    });

    const url = `${OPEN_METEO_FORECAST_URL}?${params.toString()}`;
    const promise = this._fetchJson(url, {}, 15000)
      .then((raw) => {
        const arr = Array.isArray(raw) ? raw : [raw];
        const fetchedAt = new Date().toISOString();
        const normalized = list.map((pt, idx) => {
          const item = arr[idx] || {};
          const cur = item.current || {};
          const hourly = item.hourly || {};
          const times = Array.isArray(hourly.time) ? hourly.time : [];
          const precip = Array.isArray(hourly.precipitation) ? hourly.precipitation : [];
          const rain = Array.isArray(hourly.rain) ? hourly.rain : [];
          const smShallow = Array.isArray(hourly.soil_moisture_0_to_7cm) ? hourly.soil_moisture_0_to_7cm : [];
          const smMid = Array.isArray(hourly.soil_moisture_7_to_28cm) ? hourly.soil_moisture_7_to_28cm : [];

          // Determine "now" index from current.time or closest past hour
          let nowIdx = cur.time ? times.findIndex((t) => t === cur.time.slice(0, 13) + ':00') : -1;
          if (nowIdx < 0) nowIdx = Math.min(24, Math.max(0, times.length - 1));

          const sumSlice = (arrVals, start, end) =>
            arrVals.slice(Math.max(0, start), Math.min(arrVals.length, end)).reduce((acc, v) => acc + (Number.isFinite(v) ? v : 0), 0);

          const rain24hPast = Math.round(sumSlice(precip, nowIdx - 24, nowIdx + 1) * 10) / 10;
          const rain24hFcst = Math.round(sumSlice(precip, nowIdx, nowIdx + 24) * 10) / 10;
          const rain48hFcst = Math.round(sumSlice(precip, nowIdx, nowIdx + 48) * 10) / 10;
          const rain72hFcst = Math.round(sumSlice(precip, nowIdx, nowIdx + 72) * 10) / 10;
          const peakHourly = Math.round(
            Math.max(0, ...precip.slice(nowIdx, nowIdx + 72).map((v) => (Number.isFinite(v) ? v : 0))) * 10
          ) / 10;

          const latestSmShallow = Number.isFinite(smShallow[nowIdx]) ? smShallow[nowIdx] : null;
          const latestSmMid = Number.isFinite(smMid[nowIdx]) ? smMid[nowIdx] : null;

          // Construct T+0..T+72 hourly slice aligned from nowIdx
          const forecastHourly = {
            time: times.slice(nowIdx, nowIdx + 73),
            precipitation: precip.slice(nowIdx, nowIdx + 73),
            rain: rain.slice(nowIdx, nowIdx + 73),
            soil_moisture_0_to_7cm: smShallow.slice(nowIdx, nowIdx + 73),
            soil_moisture_7_to_28cm: smMid.slice(nowIdx, nowIdx + 73),
          };

          return {
            ...pt,
            latitude: Number(pt.latitude ?? pt.lat),
            longitude: Number(pt.longitude ?? pt.lon),
            elevation_m: Number.isFinite(item.elevation) ? Math.round(item.elevation) : null,
            fetched_at: fetchedAt,
            source: 'Open-Meteo Live Forecast (ECMWF/GFS blend)',
            current: {
              time: cur.time || null,
              temperature_c: Number.isFinite(cur.temperature_2m) ? cur.temperature_2m : null,
              humidity_pct: Number.isFinite(cur.relative_humidity_2m) ? cur.relative_humidity_2m : null,
              precipitation_mm: Number.isFinite(cur.precipitation) ? cur.precipitation : null,
              rain_mm: Number.isFinite(cur.rain) ? cur.rain : null,
              wind_speed_kmh: Number.isFinite(cur.wind_speed_10m) ? cur.wind_speed_10m : null,
              weather_code: cur.weather_code ?? null,
              soil_moisture_0_7: latestSmShallow,
              soil_moisture_7_28: latestSmMid,
            },
            summary: {
              rain_24h_past_mm: rain24hPast,
              rain_24h_fcst_mm: rain24hFcst,
              rain_48h_fcst_mm: rain48hFcst,
              rain_72h_fcst_mm: rain72hFcst,
              peak_hourly_mm: peakHourly,
            },
            hourly: forecastHourly,
          };
        });

        this._weatherCache.set(key, { ts: Date.now(), data: normalized });
        return normalized;
      })
      .finally(() => {
        this._inflightWeather.delete(key);
      });

    this._inflightWeather.set(key, promise);
    return promise;
  }

  async getLiveNeWeather(points = DEFAULT_NE_POINTS, opts = {}) {
    return this.fetchOpenMeteoBatch(points, opts);
  }

  async getBackendLiveNeWeather() {
    return this.request('/weather/ne-live');
  }

  // Thresholds
  async getThresholdsStatus() {
    return this.request('/thresholds/status');
  }

  async evaluateThreshold(data) {
    return this.request('/thresholds/evaluate', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  // Alerts
  async getAlerts(params = {}) {
    const query = new URLSearchParams();
    if (params.region_id) query.set('region_id', params.region_id);
    if (params.severity) query.set('severity', params.severity);
    if (params.limit != null) query.set('limit', String(params.limit));
    const qs = query.toString();
    return this.request(`/alerts${qs ? '?' + qs : ''}`);
  }

  async createAlert(data) {
    return this.request('/alerts', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  // Feedback Reports
  async submitFeedback(data) {
    return this.request('/feedback', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async getFeedbackList(limit = 20) {
    return this.request(`/feedback?limit=${encodeURIComponent(limit)}`);
  }

  // Research Assessment & Fusion
  async runResearchAssessment(data) {
    return this.request('/assessments/research', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async runFusionAssessment(data) {
    return this.request('/assessments/fusion', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  // Live Ingestion Scans, Runs & Stations
  async triggerIngestionScan() {
    return this.request('/ingestion/trigger', { method: 'POST' });
  }

  async getIngestionRuns(limit = 20) {
    return this.request(`/ingestion/runs?limit=${encodeURIComponent(limit)}`);
  }

  async getIngestionStations() {
    return this.request('/ingestion/stations');
  }

  async getMonitoringStations() {
    return this.request('/monitoring/stations');
  }

  // ML & Physics Diagnostics
  async getModelMetrics() {
    return this.request('/models/metrics');
  }

  // Data Providers
  async getProvidersStatus() {
    return this.request('/providers/status');
  }

  // Regional NER Zones & Legacy Compat Endpoints (all checked via request())
  async getNerZones() {
    return this.request('/api/ner-zones', {}, true);
  }

  async predictRisk(data) {
    return this.request('/api/predict', {
      method: 'POST',
      body: JSON.stringify(data),
    }, true);
  }

  async getEvacuationRoute(zoneId = 'ner-03') {
    return this.request(`/api/evacuation-route?zone_id=${encodeURIComponent(zoneId)}`, {}, true);
  }

  async getSubscribers() {
    return this.request('/api/subscribers', {}, true);
  }

  async addSubscriber(data) {
    return this.request('/api/subscribers', {
      method: 'POST',
      body: JSON.stringify(data),
    }, true);
  }

  async sendTestSms(phone, message) {
    return this.request('/api/subscribers/test-sms', {
      method: 'POST',
      body: JSON.stringify({ phone_number: phone, message }),
    }, true);
  }

  async getCommunityReports(limit = 20) {
    return this.request(`/api/community-reports?limit=${encodeURIComponent(limit)}`, {}, true);
  }

  async getSusceptibilityMetadata() {
    return this.request('/api/susceptibility/metadata', {}, true);
  }

  async getSusceptibilityFeatures(bbox) {
    if (!bbox || !['west', 'south', 'east', 'north'].every((key) => Number.isFinite(bbox[key]))) {
      throw new Error('A finite EPSG:4326 bounding box is required for streamed susceptibility features.');
    }
    const query = new URLSearchParams({
      west: String(bbox.west),
      south: String(bbox.south),
      east: String(bbox.east),
      north: String(bbox.north),
    }).toString();
    return this.request(`/api/susceptibility/features?${query}`, {}, true);
  }
}

window.TERRASENTINEL_NE_POINTS = DEFAULT_NE_POINTS;
window.apiClient = new TerraSentinelApiClient();
