import React, { useState, useEffect } from 'react';
import { NavigationTab, MonitoringStation, ThresholdBreachRecord, GsiLandslideFeature } from './types';
import { Sidebar } from './components/Sidebar';
import { TopBar } from './components/TopBar';
import { OverviewView } from './components/views/OverviewView';
import { LiveGisMapView } from './components/views/LiveGisMapView';
import { EnvironmentalMonitoringView } from './components/views/EnvironmentalMonitoringView';
import { RoadInfrastructureView } from './components/views/RoadInfrastructureView';
import { RiskForecastView } from './components/views/RiskForecastView';
import { AlertsNotificationsView } from './components/views/AlertsNotificationsView';
import { EmergencyPrioritisationView } from './components/views/EmergencyPrioritisationView';
import { FieldReportsView } from './components/views/FieldReportsView';
import { SystemStatusModal } from './components/views/SystemStatusModal';
import { loadResource, ENDPOINTS, unwrapArray } from './api';

const DEFAULT_STATIONS: MonitoringStation[] = [
  {
    station_id: 'STN_GANGTOK',
    name: 'Gangtok',
    state: 'Sikkim',
    district: 'East Sikkim',
    latitude: 27.3389,
    longitude: 88.6065,
    elevation_m: 1515.7,
    slope_degrees: 23.5,
    rainfall_24h_mm: 18.4,
    factor_of_safety: 1.42,
    risk_level: 'MODERATE',
    status: 'OPERATIONAL',
  },
  {
    station_id: 'STN_MANGAN',
    name: 'Mangan',
    state: 'Sikkim',
    district: 'North Sikkim',
    latitude: 27.5054,
    longitude: 88.5334,
    elevation_m: 1310.2,
    slope_degrees: 28.1,
    rainfall_24h_mm: 22.1,
    factor_of_safety: 1.18,
    risk_level: 'HIGH',
    status: 'OPERATIONAL',
  },
  {
    station_id: 'STN_KALIMPONG',
    name: 'Kalimpong',
    state: 'West Bengal',
    district: 'Kalimpong',
    latitude: 27.0667,
    longitude: 88.4667,
    elevation_m: 1247.0,
    slope_degrees: 26.4,
    rainfall_24h_mm: 14.8,
    factor_of_safety: 1.35,
    risk_level: 'MODERATE',
    status: 'OPERATIONAL',
  },
  {
    station_id: 'STN_GUWAHATI',
    name: 'Guwahati',
    state: 'Assam',
    district: 'Kamrup Metropolitan',
    latitude: 26.1445,
    longitude: 91.7362,
    elevation_m: 55.4,
    slope_degrees: 14.2,
    rainfall_24h_mm: 42.6,
    factor_of_safety: 0.98,
    risk_level: 'CRITICAL',
    status: 'OPERATIONAL',
  },
  {
    station_id: 'STN_KOHIMA',
    name: 'Kohima',
    state: 'Nagaland',
    district: 'Kohima',
    latitude: 25.6751,
    longitude: 94.1086,
    elevation_m: 1444.0,
    slope_degrees: 29.8,
    rainfall_24h_mm: 31.5,
    factor_of_safety: 1.05,
    risk_level: 'HIGH',
    status: 'OPERATIONAL',
  },
  {
    station_id: 'STN_AIZAWL',
    name: 'Aizawl',
    state: 'Mizoram',
    district: 'Aizawl',
    latitude: 23.7271,
    longitude: 92.7176,
    elevation_m: 1132.5,
    slope_degrees: 31.2,
    rainfall_24h_mm: 28.9,
    factor_of_safety: 1.02,
    risk_level: 'HIGH',
    status: 'OPERATIONAL',
  },
  {
    station_id: 'STN_SHILLONG',
    name: 'Shillong',
    state: 'Meghalaya',
    district: 'East Khasi Hills',
    latitude: 25.5788,
    longitude: 91.8933,
    elevation_m: 1525.0,
    slope_degrees: 21.0,
    rainfall_24h_mm: 24.3,
    factor_of_safety: 1.28,
    risk_level: 'MODERATE',
    status: 'OPERATIONAL',
  },
  {
    station_id: 'STN_ITANAGAR',
    name: 'Itanagar',
    state: 'Arunachal Pradesh',
    district: 'Papum Pare',
    latitude: 27.0844,
    longitude: 93.6053,
    elevation_m: 320.0,
    slope_degrees: 19.5,
    rainfall_24h_mm: 19.0,
    factor_of_safety: 1.39,
    risk_level: 'MODERATE',
    status: 'OPERATIONAL',
  },
  {
    station_id: 'STN_AGARTALA',
    name: 'Agartala',
    state: 'Tripura',
    district: 'West Tripura',
    latitude: 23.8315,
    longitude: 91.2868,
    elevation_m: 15.0,
    slope_degrees: 5.2,
    rainfall_24h_mm: 11.2,
    factor_of_safety: 1.85,
    risk_level: 'LOW',
    status: 'OPERATIONAL',
  },
  {
    station_id: 'STN_IMPHAL',
    name: 'Imphal',
    state: 'Manipur',
    district: 'Imphal West',
    latitude: 24.817,
    longitude: 93.9368,
    elevation_m: 786.0,
    slope_degrees: 12.8,
    rainfall_24h_mm: 16.5,
    factor_of_safety: 1.54,
    risk_level: 'LOW',
    status: 'OPERATIONAL',
  },
];

const DEFAULT_BREACHES: ThresholdBreachRecord[] = [
  {
    station_id: 'STN_GUWAHATI',
    station_name: 'Guwahati',
    state: 'Assam',
    intensity_mm_h: 5.3,
    duration_h: 8,
    threshold_name: 'Monga2026',
    threshold_ratio: 1.69,
    status: 'BREACHED',
  },
  {
    station_id: 'STN_AIZAWL',
    station_name: 'Aizawl',
    state: 'Mizoram',
    intensity_mm_h: 3.6,
    duration_h: 8,
    threshold_name: 'Dikshit2018',
    threshold_ratio: 1.004,
    status: 'BREACHED',
  },
];

export const App: React.FC = () => {
  const [currentTab, setCurrentTab] = useState<NavigationTab>('overview');
  const [selectedStationId, setSelectedStationId] = useState<string>('STN_GANGTOK');
  const [stations, setStations] = useState<MonitoringStation[]>(DEFAULT_STATIONS);
  const [breaches, setBreaches] = useState<ThresholdBreachRecord[]>(DEFAULT_BREACHES);
  const [gsiFeatures, setGsiFeatures] = useState<GsiLandslideFeature[]>([]);
  const [isSystemModalOpen, setIsSystemModalOpen] = useState(false);
  const [systemStatus, setSystemStatus] = useState({
    online: true,
    version: 'v5.2.0',
    dbStatus: 'PERSISTENT (6 TABLES)',
  });

  // Fetch live backend data
  useEffect(() => {
    // 1. Stations
    loadResource<any>(ENDPOINTS.stations).then((res) => {
      if (res.data && res.data.features && Array.isArray(res.data.features)) {
        const mapped = res.data.features.map((f: any) => ({
          station_id: f.properties?.station_id || 'STN',
          name: f.properties?.name || 'Station',
          state: f.properties?.state || 'NER',
          district: f.properties?.district || '',
          latitude: f.geometry?.coordinates ? f.geometry.coordinates[1] : 26.0,
          longitude: f.geometry?.coordinates ? f.geometry.coordinates[0] : 92.0,
          status: f.properties?.status || 'OPERATIONAL',
        }));
        if (mapped.length > 0) setStations(mapped);
      }
    });

    // 2. Breaches
    loadResource<any>(ENDPOINTS.monitoringBreaches).then((res) => {
      const arr = unwrapArray<ThresholdBreachRecord>(res.data);
      if (arr.length > 0) setBreaches(arr);
    });

    // 3. GSI Landslides
    loadResource<any>(ENDPOINTS.gsiEvents).then((res) => {
      if (res.data && res.data.features && Array.isArray(res.data.features)) {
        setGsiFeatures(res.data.features);
      }
    });

    // 4. System Status
    loadResource<any>(ENDPOINTS.system).then((res) => {
      if (res.data) {
        setSystemStatus({
          online: true,
          version: res.data.version || 'v5.2.0',
          dbStatus: res.data.database?.connected ? 'PERSISTENT (WAL)' : 'CONNECTED',
        });
      }
    });
  }, []);

  return (
    <div className="min-h-screen bg-surface flex flex-col font-sans">
      {/* Top Header & Ticker Bar */}
      <TopBar
        currentTab={currentTab}
        selectedStation={selectedStationId}
        onSelectStation={setSelectedStationId}
        stations={stations}
        onOpenSystemModal={() => setIsSystemModalOpen(true)}
      />

      {/* Institutional Sidebar Navigation */}
      <Sidebar
        currentTab={currentTab}
        onSelectTab={setCurrentTab}
        systemStatus={systemStatus}
      />

      {/* Main Content Area (offset by 72 (w-72 sidebar) and pt-20 (80px topbar)) */}
      <main className="pl-72 w-full min-h-screen pt-20 px-margin pb-margin bg-surface transition-all">
        {currentTab === 'overview' && (
          <OverviewView
            stations={stations}
            breaches={breaches}
            gsiCount={gsiFeatures.length > 0 ? gsiFeatures.length : 30842}
            onNavigateTab={setCurrentTab}
            onSelectStation={setSelectedStationId}
          />
        )}

        {currentTab === 'live-gis-map' && (
          <LiveGisMapView
            stations={stations}
            gsiFeatures={gsiFeatures}
            selectedStationId={selectedStationId}
            onSelectStation={setSelectedStationId}
          />
        )}

        {currentTab === 'environmental-monitoring' && (
          <EnvironmentalMonitoringView
            stations={stations}
            breaches={breaches}
            selectedStationId={selectedStationId}
            onSelectStation={setSelectedStationId}
          />
        )}

        {currentTab === 'road-infrastructure' && <RoadInfrastructureView />}

        {currentTab === 'risk-forecast' && (
          <RiskForecastView
            stations={stations}
            selectedStationId={selectedStationId}
            onSelectStation={setSelectedStationId}
          />
        )}

        {currentTab === 'alerts-notifications' && <AlertsNotificationsView />}

        {currentTab === 'emergency-prioritisation' && <EmergencyPrioritisationView />}

        {currentTab === 'field-reports' && <FieldReportsView />}
      </main>

      {/* System Health Diagnostics Modal */}
      <SystemStatusModal
        isOpen={isSystemModalOpen}
        onClose={() => setIsSystemModalOpen(false)}
      />
    </div>
  );
};
export default App;
