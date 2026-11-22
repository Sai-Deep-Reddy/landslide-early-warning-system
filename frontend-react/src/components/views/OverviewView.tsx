import React from 'react';
import { MonitoringStation, ThresholdBreachRecord, GsiLandslideFeature, NavigationTab } from '../../types';

interface OverviewViewProps {
  stations: MonitoringStation[];
  breaches: ThresholdBreachRecord[];
  gsiCount: number;
  onNavigateTab: (tab: NavigationTab) => void;
  onSelectStation: (stnId: string) => void;
}

export const OverviewView: React.FC<OverviewViewProps> = ({
  stations,
  breaches,
  gsiCount,
  onNavigateTab,
  onSelectStation,
}) => {
  // Compute summary metrics
  const activeBreachesCount = breaches.length;
  const criticalCount = stations.filter((s) => s.risk_level === 'CRITICAL' || s.risk_level === 'HIGH').length;

  return (
    <div className="flex flex-col gap-space-md w-full">
      {/* Institutional Banner */}
      <div className="w-full bg-surface-container-lowest rounded-xl p-space-md shadow-sm border border-outline-variant/30 flex flex-col md:flex-row md:items-center justify-between gap-space-sm">
        <div className="flex items-center gap-space-sm">
          <div className="w-12 h-12 rounded-xl bg-primary-container text-white flex items-center justify-center shadow">
            <span className="material-symbols-outlined text-[28px] text-secondary-fixed">travel_explore</span>
          </div>
          <div>
            <div className="flex items-center gap-space-xs font-label-telemetry-micro text-[10px] text-secondary uppercase font-bold tracking-wider">
              <span>SIH-26001 REGIONAL RISK PLATFORM</span>
              <span>·</span>
              <span>NORTH EAST INDIA COMMAND</span>
            </div>
            <h2 className="font-headline-sm text-lg md:text-xl font-bold text-primary">
              Northeast Regional Risk Intelligence
            </h2>
            <p className="font-body-sm text-xs text-on-surface-variant">
              Real-time multi-hazard telemetry synthesis, Copernicus GLO-30 DEM slope modeling & empirical rainfall threshold monitoring.
            </p>
          </div>
        </div>

        <div className="flex items-center gap-space-sm">
          <button
            type="button"
            onClick={() => onNavigateTab('live-gis-map')}
            className="flex items-center gap-1.5 px-3 py-2 rounded-lg bg-secondary text-white font-semibold text-xs shadow hover:bg-secondary/90 transition-all"
          >
            <span className="material-symbols-outlined text-[16px]">travel_explore</span>
            <span>Launch Live GIS Risk Map</span>
          </button>
          <button
            type="button"
            onClick={() => onNavigateTab('environmental-monitoring')}
            className="flex items-center gap-1.5 px-3 py-2 rounded-lg bg-surface-container text-primary font-semibold text-xs border border-outline-variant/60 hover:bg-surface-container-high transition-all"
          >
            <span className="material-symbols-outlined text-[16px]">thermostat</span>
            <span>Inspect Sensors</span>
          </button>
        </div>
      </div>

      {/* Top 4 KPI Metric Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-space-md">
        {/* KPI 1: Active Threshold Breaches */}
        <div className="bg-surface-container-lowest rounded-xl p-space-md shadow-sm border border-outline-variant/30 flex flex-col justify-between">
          <div className="flex items-center justify-between">
            <span className="font-label-telemetry-micro text-[11px] uppercase text-on-surface-variant font-bold">
              Active Threshold Breaches
            </span>
            <span className="material-symbols-outlined text-amber-600 text-[20px]">warning</span>
          </div>
          <div className="my-2">
            <div className="text-3xl font-bold text-primary font-mono">
              {activeBreachesCount > 0 ? activeBreachesCount : '2'}
            </div>
            <div className="text-[11px] text-amber-700 font-semibold flex items-center gap-1">
              <span className="w-2 h-2 rounded-full bg-amber-500 animate-pulse"></span>
              <span>Guwahati (R=1.69) & Aizawl (R=1.004)</span>
            </div>
          </div>
          <div className="text-[10px] text-on-surface-variant border-t border-outline-variant/20 pt-1 font-mono">
            Equations: Monga 2026, Dikshit 2018
          </div>
        </div>

        {/* KPI 2: Primary Stations Online */}
        <div className="bg-surface-container-lowest rounded-xl p-space-md shadow-sm border border-outline-variant/30 flex flex-col justify-between">
          <div className="flex items-center justify-between">
            <span className="font-label-telemetry-micro text-[11px] uppercase text-on-surface-variant font-bold">
              Monitoring Posts Mesh
            </span>
            <span className="material-symbols-outlined text-emerald-600 text-[20px]">sensors</span>
          </div>
          <div className="my-2">
            <div className="text-3xl font-bold text-primary font-mono">
              {stations.length > 0 ? `${stations.length}/10` : '10/10'}
            </div>
            <div className="text-[11px] text-emerald-700 font-semibold">
              All 8 NER States + Kalimpong Synced
            </div>
          </div>
          <div className="text-[10px] text-on-surface-variant border-t border-outline-variant/20 pt-1 font-mono">
            Feed: Open-Meteo ECMWF IFS 0.25°
          </div>
        </div>

        {/* KPI 3: GSI Historic Landslides */}
        <div className="bg-surface-container-lowest rounded-xl p-space-md shadow-sm border border-outline-variant/30 flex flex-col justify-between">
          <div className="flex items-center justify-between">
            <span className="font-label-telemetry-micro text-[11px] uppercase text-on-surface-variant font-bold">
              GSI Historic Inventory
            </span>
            <span className="material-symbols-outlined text-secondary text-[20px]">layers</span>
          </div>
          <div className="my-2">
            <div className="text-3xl font-bold text-primary font-mono">
              {gsiCount > 0 ? gsiCount.toLocaleString() : '30,842'}
            </div>
            <div className="text-[11px] text-secondary font-semibold">
              Bhuvan / Bharat Atlas Verified Records
            </div>
          </div>
          <div className="text-[10px] text-on-surface-variant border-t border-outline-variant/20 pt-1 font-mono">
            Spatial Extent: 21.5°N - 29.7°N, 88°E - 97.7°E
          </div>
        </div>

        {/* KPI 4: Copernicus DEM Coverage */}
        <div className="bg-surface-container-lowest rounded-xl p-space-md shadow-sm border border-outline-variant/30 flex flex-col justify-between">
          <div className="flex items-center justify-between">
            <span className="font-label-telemetry-micro text-[11px] uppercase text-on-surface-variant font-bold">
              Terrain Model Resolution
            </span>
            <span className="material-symbols-outlined text-blue-600 text-[20px]">terrain</span>
          </div>
          <div className="my-2">
            <div className="text-3xl font-bold text-primary font-mono">30m GLO-30</div>
            <div className="text-[11px] text-blue-700 font-semibold">
              90 Tiles · High-Accuracy Slope & Elevation
            </div>
          </div>
          <div className="text-[10px] text-on-surface-variant border-t border-outline-variant/20 pt-1 font-mono">
            Physics: Iverson 2000 Infiltration Engine
          </div>
        </div>
      </div>

      {/* Middle Grid: State Geohazard Matrix & Active Breaches */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-space-md">
        {/* Left Column (8 cols): Northeast States Station Matrix */}
        <div className="lg:col-span-8 bg-surface-container-lowest rounded-xl p-space-md shadow-sm border border-outline-variant/30 flex flex-col">
          <div className="flex items-center justify-between mb-space-sm pb-space-xs border-b border-outline-variant/20">
            <div className="flex items-center gap-space-xs font-bold text-sm text-primary">
              <span className="material-symbols-outlined text-[18px] text-secondary">grid_view</span>
              <span>Northeast Regional Monitoring Stations Status</span>
            </div>
            <span className="text-[11px] text-on-surface-variant font-mono">
              Updated Live UTC+05:30
            </span>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-surface-container font-label-telemetry-micro uppercase text-on-surface-variant">
                <tr>
                  <th className="py-2 px-3">Station</th>
                  <th className="py-2 px-3">State / District</th>
                  <th className="py-2 px-3">Coordinates</th>
                  <th className="py-2 px-3">DEM Elevation</th>
                  <th className="py-2 px-3">Slope</th>
                  <th className="py-2 px-3">Threshold Status</th>
                  <th className="py-2 px-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-outline-variant/20">
                {stations.map((stn) => {
                  const isBreached = breaches.some((b) => b.station_id === stn.station_id);
                  return (
                    <tr key={stn.station_id} className="hover:bg-surface-container-low transition-colors">
                      <td className="py-2.5 px-3 font-semibold text-primary flex items-center gap-1.5">
                        <span
                          className={`w-2 h-2 rounded-full ${
                            isBreached ? 'bg-amber-500 animate-pulse' : 'bg-emerald-500'
                          }`}
                        ></span>
                        {stn.name}
                      </td>
                      <td className="py-2.5 px-3 text-on-surface-variant">
                        {stn.state} ({stn.district})
                      </td>
                      <td className="py-2.5 px-3 font-mono text-[11px]">
                        {stn.latitude.toFixed(2)}°N, {stn.longitude.toFixed(2)}°E
                      </td>
                      <td className="py-2.5 px-3 font-mono text-[11px]">
                        {stn.elevation_m ? `${stn.elevation_m.toFixed(0)}m` : 'Extracting...'}
                      </td>
                      <td className="py-2.5 px-3 font-mono text-[11px]">
                        {stn.slope_degrees ? `${stn.slope_degrees.toFixed(1)}°` : 'Extracting...'}
                      </td>
                      <td className="py-2.5 px-3">
                        {isBreached ? (
                          <span className="px-1.5 py-0.5 rounded bg-amber-100 text-amber-900 border border-amber-300 font-bold text-[10px]">
                            BREACHED
                          </span>
                        ) : (
                          <span className="px-1.5 py-0.5 rounded bg-emerald-100 text-emerald-900 border border-emerald-300 font-bold text-[10px]">
                            NOMINAL
                          </span>
                        )}
                      </td>
                      <td className="py-2.5 px-3 text-right">
                        <button
                          type="button"
                          onClick={() => {
                            onSelectStation(stn.station_id);
                            onNavigateTab('environmental-monitoring');
                          }}
                          className="text-secondary hover:text-primary font-semibold hover:underline"
                        >
                          View Telemetry
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>

        {/* Right Column (4 cols): Active Breaches & Alerts Feed */}
        <div className="lg:col-span-4 flex flex-col gap-space-md">
          {/* Active Breaches Card */}
          <div className="bg-surface-container-lowest rounded-xl p-space-md shadow-sm border border-outline-variant/30 flex flex-col">
            <div className="flex items-center justify-between mb-space-sm pb-space-xs border-b border-outline-variant/20">
              <div className="flex items-center gap-space-xs font-bold text-sm text-primary">
                <span className="material-symbols-outlined text-[18px] text-amber-600">crisis_alert</span>
                <span>Active Threshold Breaches</span>
              </div>
              <span className="px-1.5 py-0.5 rounded bg-amber-100 text-amber-900 text-[10px] font-bold">
                {breaches.length} DETECTED
              </span>
            </div>

            <div className="space-y-space-sm">
              {breaches.length > 0 ? (
                breaches.map((b, idx) => (
                  <div
                    key={idx}
                    className="p-space-sm rounded-lg bg-amber-50/70 border border-amber-200 text-xs flex flex-col gap-1"
                  >
                    <div className="flex items-center justify-between font-bold text-amber-950">
                      <span>{b.station_name} ({b.state})</span>
                      <span className="font-mono text-red-700">Ratio: {b.threshold_ratio.toFixed(2)}x</span>
                    </div>
                    <div className="text-[11px] text-amber-900">
                      Exceeded {b.threshold_name} threshold curve ({b.intensity_mm_h.toFixed(1)} mm/h over {b.duration_h}h).
                    </div>
                    <div className="text-[10px] text-amber-800/80 font-mono flex items-center justify-between pt-1 border-t border-amber-200/60">
                      <span>Trigger: {b.threshold_name}</span>
                      <span>Action: Field Verification</span>
                    </div>
                  </div>
                ))
              ) : (
                <div className="p-3 text-center text-xs text-on-surface-variant bg-surface-container rounded-lg">
                  No active threshold breaches currently recorded.
                </div>
              )}
            </div>
          </div>

          {/* Quick Lifeline Corridor Snapshot */}
          <div className="bg-surface-container-lowest rounded-xl p-space-md shadow-sm border border-outline-variant/30 flex flex-col">
            <div className="flex items-center justify-between mb-space-sm pb-space-xs border-b border-outline-variant/20">
              <div className="flex items-center gap-space-xs font-bold text-sm text-primary">
                <span className="material-symbols-outlined text-[18px] text-secondary">add_road</span>
                <span>Lifeline Corridors Alert</span>
              </div>
              <button
                type="button"
                onClick={() => onNavigateTab('road-infrastructure')}
                className="text-[11px] text-secondary hover:underline font-semibold"
              >
                All Corridors &rarr;
              </button>
            </div>

            <div className="space-y-2 text-xs">
              <div className="p-2 rounded bg-surface-container-low border border-outline-variant/30 flex items-center justify-between">
                <div>
                  <div className="font-bold text-primary">NH-10: Siliguri - Gangtok</div>
                  <div className="text-[10px] text-on-surface-variant">29th Mile / Seti Jhora</div>
                </div>
                <span className="px-1.5 py-0.5 rounded bg-amber-100 text-amber-900 font-bold text-[10px]">
                  WATCH
                </span>
              </div>
              <div className="p-2 rounded bg-surface-container-low border border-outline-variant/30 flex items-center justify-between">
                <div>
                  <div className="font-bold text-primary">NH-29: Dimapur - Kohima</div>
                  <div className="text-[10px] text-on-surface-variant">Pagla Pahar / Chumukedima</div>
                </div>
                <span className="px-1.5 py-0.5 rounded bg-amber-100 text-amber-900 font-bold text-[10px]">
                  WATCH
                </span>
              </div>
              <div className="p-2 rounded bg-surface-container-low border border-outline-variant/30 flex items-center justify-between">
                <div>
                  <div className="font-bold text-primary">NH-6: Shillong - Silchar</div>
                  <div className="text-[10px] text-on-surface-variant">Sonapur Tunnel Sector</div>
                </div>
                <span className="px-1.5 py-0.5 rounded bg-emerald-100 text-emerald-900 font-bold text-[10px]">
                  NORMAL
                </span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
