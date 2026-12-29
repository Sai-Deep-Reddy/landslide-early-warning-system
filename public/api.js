/**
 * TerraSentinel Central API Client
 * Milestone 5 - Robust HTTP communication with error handling, base URL resolution, and offline resilience.
 */

const API_BASE_URL = window.TERRASENTINEL_API_BASE || '/api/v1';

class TerraSentinelApiClient {
  constructor(baseUrl = API_BASE_URL) {
    this.baseUrl = baseUrl.replace(/\/$/, '');
    this.isBackendAvailable = false;
  }

  async request(endpoint, options = {}, useAbsolutePath = false) {
    const url = useAbsolutePath ? endpoint : `${this.baseUrl}${endpoint.startsWith('/') ? endpoint : '/' + endpoint}`;
    const defaultHeaders = {
      'Accept': 'application/json',
      'Content-Type': 'application/json',
    };

    const config = {
      ...options,
      headers: {
        ...defaultHeaders,
        ...(options.headers || {}),
      },
    };

    try {
      const response = await fetch(url, config);
      this.isBackendAvailable = true;

      if (!response.ok) {
        let errorData = null;
        try {
          errorData = await response.json();
        } catch (_) {}
        const payload = errorData && errorData.error;
        const reasonCode = payload && (payload.reason_code || (payload.message && payload.message.reason_code));
        const message = reasonCode === 'ACCESS_CONTROL_NOT_CONFIGURED'
          ? 'Disabled until authenticated access is implemented.'
          : typeof (payload && payload.message) === 'string'
            ? payload.message
            : `HTTP Error ${response.status}: ${response.statusText}`;
        const error = new Error(message);
        error.status = response.status;
        error.reasonCode = reasonCode || null;
        error.details = errorData;
        throw error;
      }

      return await response.json();
    } catch (err) {
      if (err.name === 'TypeError' && err.message.includes('fetch')) {
        this.isBackendAvailable = false;
        console.warn(`[TerraSentinel API] Network error connecting to ${url}`);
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

  // Landslide Events
  async getLandslideEvents(params = {}) {
    const query = new URLSearchParams();
    if (params.cohort) query.set('cohort', params.cohort);
    if (params.state) query.set('state', params.state);
    if (params.training_eligible_only) query.set('training_eligible_only', 'true');
    if (params.limit) query.set('limit', params.limit);
    if (params.offset) query.set('offset', params.offset);
    return this.request(`/landslides/events?${query.toString()}`);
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
    if (params.limit) query.set('limit', params.limit);
    return this.request(`/alerts?${query.toString()}`);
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
    return this.request(`/feedback?limit=${limit}`);
  }

  // Research Assessment
  async runResearchAssessment(data) {
    return this.request('/assessments/research', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  // Stacking Meta-Learner Multi-Tier Decision Fusion
  async runFusionAssessment(data) {
    return this.request('/assessments/fusion', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  // Live Ingestion Scans & Runs
  async triggerIngestionScan() {
    return this.request('/ingestion/trigger', {
      method: 'POST',
    });
  }

  async getIngestionRuns(limit = 20) {
    return this.request(`/ingestion/runs?limit=${limit}`);
  }

  async getMonitoringStations() {
    return this.request('/ingestion/stations');
  }

  // ML & Physics Diagnostics
  async getModelMetrics() {
    return this.request('/models/metrics');
  }

  // Data Providers
  async getProvidersStatus() {
    return this.request('/providers/status');
  }

  // Regional NER Zones & Compat Endpoints
  async getNerZones() {
    const res = await fetch('/api/ner-zones');
    return res.json();
  }

  async predictRisk(data) {
    const res = await fetch('/api/predict', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    });
    return res.json();
  }

  async getEvacuationRoute(zoneId = 'ner-03') {
    const res = await fetch(`/api/evacuation-route?zone_id=${encodeURIComponent(zoneId)}`);
    return res.json();
  }

  async getSubscribers() {
    return this.request('/api/subscribers', {}, true);
  }

  async addSubscriber(data) {
    return this.request('/api/subscribers', { method: 'POST', body: JSON.stringify(data) }, true);
  }

  async sendTestSms(phone, message) {
    return this.request('/api/subscribers/test-sms', {
      method: 'POST', body: JSON.stringify({ phone_number: phone, message }),
    }, true);
  }

  async getCommunityReports(limit = 20) {
    return this.request(`/api/community-reports?limit=${encodeURIComponent(limit)}`, {}, true);
  }

  async getSusceptibilityMetadata() {
    const res = await fetch('/api/susceptibility/metadata');
    return res.json();
  }

  async getSusceptibilityFeatures(bbox) {
    if (!bbox || !['west', 'south', 'east', 'north'].every((key) => Number.isFinite(bbox[key]))) {
      throw new Error('A finite EPSG:4326 bounding box is required for streamed susceptibility features.');
    }
    const query = `?${new URLSearchParams({
      west: String(bbox.west), south: String(bbox.south),
      east: String(bbox.east), north: String(bbox.north),
    }).toString()}`;
    const res = await fetch(`/api/susceptibility/features${query}`);
    if (!res.ok) throw new Error(`Susceptibility stream HTTP ${res.status}`);
    return res.json();
  }
}

// Global API instance
window.apiClient = new TerraSentinelApiClient();
