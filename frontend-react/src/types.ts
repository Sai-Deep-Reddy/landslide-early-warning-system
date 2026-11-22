export type NavigationTab =
  | 'overview'
  | 'live-gis-map'
  | 'environmental-monitoring'
  | 'road-infrastructure'
  | 'risk-forecast'
  | 'alerts-notifications'
  | 'emergency-prioritisation'
  | 'field-reports';

export interface MonitoringStation {
  station_id: string;
  name: string;
  state: string;
  district: string;
  latitude: number;
  longitude: number;
  elevation_m?: number;
  slope_degrees?: number;
  rainfall_24h_mm?: number;
  soil_saturation_pct?: number;
  factor_of_safety?: number;
  risk_level?: 'LOW' | 'MODERATE' | 'HIGH' | 'CRITICAL';
  status?: string;
}

export interface ThresholdBreachRecord {
  station_id: string;
  station_name: string;
  state: string;
  intensity_mm_h: number;
  duration_h: number;
  threshold_name: string;
  threshold_ratio: number;
  breach_timestamp?: string;
  status: string;
}

export interface GsiLandslideFeature {
  type: 'Feature';
  geometry: {
    type: string;
    coordinates: number[] | number[][] | number[][][];
  };
  properties: {
    OBJECTID?: number | string;
    LANDSLIDE_?: string;
    LOCATION?: string;
    STATE?: string;
    DISTRICT?: string;
    YEAR?: string | number;
    TRIGGER?: string;
    MATERIAL?: string;
    [key: string]: unknown;
  };
}

export interface SystemStatusData {
  service: string;
  version: string;
  status: string;
  governance: string;
  database?: {
    connected: boolean;
    schema_version: number;
    database_path: string;
  };
  models?: {
    xgboost_v3: string;
    physics_iverson: string;
  };
}

export interface FeedbackSubmission {
  source: string;
  reporter_agency: string;
  location: string;
  state: string;
  latitude: number;
  longitude: number;
  incident_type: string;
  severity: string;
  comments: string;
}
