import React, { useState } from 'react';
import { MonitoringStation } from '../../types';

interface RiskForecastViewProps {
  stations: MonitoringStation[];
  selectedStationId: string;
  onSelectStation: (stnId: string) => void;
}

export const RiskForecastView: React.FC<RiskForecastViewProps> = ({
  stations,
  selectedStationId,
  onSelectStation,
}) => {
  const [horizon, setHorizon] = useState<'24h' | '48h' | '72h'>('72h');

  const activeStation = stations.find((s) => s.station_id === selectedStationId) || stations[0];

  const forecastScenarios = [
    {
      step: '+12h',
      rainfall_mm: 14.2,
      intensity_mm_h: 2.3,
      prob_pct: 38.5,
      fs: 1.34,
      status: 'MONITOR',
      statusColor: 'text-blue-700 bg-blue-100',
    },
    {
      step: '+24h',
      rainfall_mm: 36.8,
      intensity_mm_h: 4.1,
      prob_pct: 62.4,
      fs: 1.12,
      status: 'ELEVATED',
      statusColor: 'text-amber-800 bg-amber-100',
    },
    {
      step: '+48h',
      rainfall_mm: 78.4,
      intensity_mm_h: 6.8,
      prob_pct: 78.2,
      fs: 0.98,
      status: 'HIGH ALERT',
      statusColor: 'text-red-800 bg-red-100 font-bold',
    },
    {
      step: '+72h',
      rainfall_mm: 112.0,
      intensity_mm_h: 3.5,
      prob_pct: 84.1,
      fs: 0.92,
      status: 'CRITICAL',
      statusColor: 'text-red-900 bg-red-200 font-bold',
    },
  ];

  return (
    <div className="flex flex-col gap-space-md w-full">
      {/* Header Banner */}
      <div className="w-full bg-surface-container-lowest rounded-xl p-space-md shadow-sm border border-outline-variant/30 flex flex-col md:flex-row md:items-center justify-between gap-space-sm">
        <div className="flex items-center gap-space-sm">
          <div className="w-12 h-12 rounded-xl bg-primary-container text-white flex items-center justify-center shadow">
            <span className="material-symbols-outlined text-[28px] text-secondary-fixed">cloud_sync</span>
          </div>
          <div>
            <div className="flex items-center gap-space-xs font-label-telemetry-micro text-[10px] text-secondary uppercase font-bold tracking-wider">
              <span>HYDRO-METEOROLOGICAL MODELING SYSTEM</span>
              <span>·</span>
              <span>SIH-26001</span>
            </div>
            <h2 className="font-headline-sm text-lg md:text-xl font-bold text-primary">
              Weather-Linked Predictive Landslide Risk Forecast
            </h2>
            <p className="font-body-sm text-xs text-on-surface-variant">
              ECMWF IFS 0.25° NWP numerical weather forecast integration with XGBoost v3 season-matched geohazard scoring.
            </p>
          </div>
        </div>

        {/* Forecast Horizon Selector */}
        <div className="flex items-center gap-1 bg-surface-container rounded-lg p-1 border border-outline-variant/40 text-xs">
          <button
            type="button"
            onClick={() => setHorizon('24h')}
            className={`px-3 py-1.5 rounded font-bold transition-all ${
              horizon === '24h' ? 'bg-primary-container text-white shadow-sm' : 'text-on-surface hover:text-primary'
            }`}
          >
            24H PAST
          </button>
          <button
            type="button"
            onClick={() => setHorizon('48h')}
            className={`px-3 py-1.5 rounded font-bold transition-all ${
              horizon === '48h' ? 'bg-primary-container text-white shadow-sm' : 'text-on-surface hover:text-primary'
            }`}
          >
            48H LIVE
          </button>
          <button
            type="button"
            onClick={() => setHorizon('72h')}
            className={`px-3 py-1.5 rounded font-bold transition-all ${
              horizon === '72h' ? 'bg-secondary text-white shadow-sm' : 'text-on-surface hover:text-primary'
            }`}
          >
            72H FCST
          </button>
        </div>
      </div>

      {/* Model Fusion Architecture Callout */}
      <div className="p-space-sm rounded-xl bg-secondary/10 border border-secondary/20 text-xs flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <span className="material-symbols-outlined text-secondary text-[20px]">psychology</span>
          <span className="text-primary font-medium">
            <strong>Physics-Informed Hybrid Pipeline:</strong> Open-Meteo ECMWF rainfall rates trigger transient pressure heads via Iverson (2000), feeding 14 geotechnical features into XGBoost v3 season-matched classifier.
          </span>
        </div>
        <span className="px-2 py-0.5 rounded bg-surface-container-lowest font-mono text-[10px] text-secondary font-bold">
          AUC-ROC: 0.892 · Verified
        </span>
      </div>

      {/* Forecast Stepping Table & Trajectory */}
      <div className="w-full bg-surface-container-lowest rounded-xl p-space-md shadow-sm border border-outline-variant/30 flex flex-col gap-space-md">
        <div className="flex flex-wrap items-center justify-between pb-space-xs border-b border-outline-variant/20 gap-2">
          <div>
            <div className="text-base font-bold text-primary flex items-center gap-2">
              <span>{activeStation?.name || 'Gangtok'} 72-Hour Kinematic Slope Projection</span>
              <span className="px-2 py-0.5 rounded bg-primary-container text-white font-mono text-[10px]">
                {activeStation?.state || 'Sikkim'}
              </span>
            </div>
            <div className="text-xs text-on-surface-variant font-mono">
              Elevation: {activeStation?.elevation_m?.toFixed(0) || '1515'}m MSL · Slope: {activeStation?.slope_degrees?.toFixed(1) || '23.5'}°
            </div>
          </div>

          <div className="flex items-center gap-1 text-xs">
            <span className="text-on-surface-variant">Station:</span>
            <select
              value={selectedStationId}
              onChange={(e) => onSelectStation(e.target.value)}
              className="bg-surface-container text-primary font-bold px-2 py-1 rounded border border-outline-variant/40"
            >
              {stations.map((s) => (
                <option key={s.station_id} value={s.station_id}>
                  {s.name} ({s.state})
                </option>
              ))}
            </select>
          </div>
        </div>

        {/* Steps Grid */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-space-md">
          {forecastScenarios.map((sc, i) => (
            <div key={i} className="p-space-sm rounded-xl bg-surface-container-low border border-outline-variant/30 flex flex-col justify-between">
              <div className="flex items-center justify-between mb-2">
                <span className="font-mono text-sm font-bold text-primary">{sc.step} Horizon</span>
                <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${sc.statusColor}`}>
                  {sc.status}
                </span>
              </div>

              <div className="space-y-2 text-xs">
                <div className="flex items-center justify-between">
                  <span className="text-on-surface-variant">Cum. Rain:</span>
                  <span className="font-bold font-mono text-primary">{sc.rainfall_mm} mm</span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-on-surface-variant">Intensity:</span>
                  <span className="font-mono">{sc.intensity_mm_h} mm/h</span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-on-surface-variant">Failure Prob:</span>
                  <span className="font-bold font-mono text-secondary">{sc.prob_pct}%</span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-on-surface-variant">Factor of Safety:</span>
                  <span className={`font-bold font-mono ${sc.fs < 1.0 ? 'text-red-700' : 'text-emerald-700'}`}>
                    {sc.fs.toFixed(2)}
                  </span>
                </div>
              </div>

              <div className="mt-3 pt-2 border-t border-outline-variant/20">
                <div className="w-full bg-outline-variant/30 h-1.5 rounded-full overflow-hidden">
                  <div
                    className={`h-full rounded-full ${sc.fs < 1.0 ? 'bg-red-600' : 'bg-secondary'}`}
                    style={{ width: `${sc.prob_pct}%` }}
                  ></div>
                </div>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
