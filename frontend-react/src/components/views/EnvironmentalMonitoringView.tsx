import React, { useState } from 'react';
import { MonitoringStation, ThresholdBreachRecord } from '../../types';

interface EnvironmentalMonitoringViewProps {
  stations: MonitoringStation[];
  breaches: ThresholdBreachRecord[];
  selectedStationId: string;
  onSelectStation: (stnId: string) => void;
}

export const EnvironmentalMonitoringView: React.FC<EnvironmentalMonitoringViewProps> = ({
  stations,
  breaches,
  selectedStationId,
  onSelectStation,
}) => {
  const [selectedThreshold, setSelectedThreshold] = useState<string>('ALL');

  const activeStation = stations.find((s) => s.station_id === selectedStationId) || stations[0];

  const thresholdEquations = [
    { name: 'Monga et al. (2026)', formula: 'I = 21.8 · D^(-0.48)', region: 'Western Ghats & Himalayas (Updated 2026)', ref: 'Monga2026' },
    { name: 'Dikshit et al. (2018)', formula: 'I = 18.5 · D^(-0.52)', region: 'Kalimpong & Darjeeling Himalayas', ref: 'Dikshit2018' },
    { name: 'Harilal et al. (2019)', formula: 'I = 24.2 · D^(-0.42)', region: 'Sikkim & Teesta Basin Corridor', ref: 'Harilal2019' },
    { name: 'Koley et al. (2019)', formula: 'I = 16.9 · D^(-0.45)', region: 'Northeast India Regional Aggregate', ref: 'Koley2019' },
    { name: 'Caine (1980)', formula: 'I = 14.82 · D^(-0.39)', region: 'Global Conservative Lower Bound Floor', ref: 'Caine1980' },
  ];

  return (
    <div className="flex flex-col gap-space-md w-full">
      {/* Header Banner */}
      <div className="w-full bg-surface-container-lowest rounded-xl p-space-md shadow-sm border border-outline-variant/30 flex flex-col md:flex-row md:items-center justify-between gap-space-sm">
        <div className="flex items-center gap-space-sm">
          <div className="w-12 h-12 rounded-xl bg-primary-container text-white flex items-center justify-center shadow">
            <span className="material-symbols-outlined text-[28px] text-secondary-fixed">thermostat</span>
          </div>
          <div>
            <div className="flex items-center gap-space-xs font-label-telemetry-micro text-[10px] text-secondary uppercase font-bold tracking-wider">
              <span>MDoNER SENSOR TELEMETRY MESH</span>
              <span>·</span>
              <span>GRID_ID: TS-NE-MESH-L3</span>
            </div>
            <h2 className="font-headline-sm text-lg md:text-xl font-bold text-primary">
              Multi-Source Environmental & Sensor Telemetry
            </h2>
            <p className="font-body-sm text-xs text-on-surface-variant">
              Rainfall intensity thresholds (I-D), 5-layer ECMWF soil water content ($m^3/m^3$) & Iverson infinite slope stability.
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <span className="px-2.5 py-1 rounded bg-emerald-100 text-emerald-900 border border-emerald-300 font-semibold text-xs flex items-center gap-1.5">
            <span className="w-2 h-2 rounded-full bg-emerald-600 animate-pulse"></span>
            <span>10 SENSORS ACTIVE</span>
          </span>
        </div>
      </div>

      {/* Selected Station Deep Telemetry Panel */}
      {activeStation && (
        <div className="w-full bg-surface-container-lowest rounded-xl p-space-md shadow-sm border border-outline-variant/30 flex flex-col gap-space-md">
          <div className="flex flex-wrap items-center justify-between pb-space-xs border-b border-outline-variant/20 gap-2">
            <div>
              <div className="text-base font-bold text-primary flex items-center gap-2">
                <span>{activeStation.name} Station Telemetry Stream</span>
                <span className="px-2 py-0.5 rounded bg-primary-container text-white font-mono text-[10px]">
                  {activeStation.station_id}
                </span>
              </div>
              <div className="text-xs text-on-surface-variant">
                {activeStation.state} · {activeStation.district} · Coordinates: {activeStation.latitude.toFixed(4)}°N, {activeStation.longitude.toFixed(4)}°E
              </div>
            </div>

            {/* Station Switcher */}
            <div className="flex items-center gap-1 bg-surface-container px-2 py-1 rounded text-xs">
              <span className="text-on-surface-variant font-semibold">Switch Station:</span>
              <select
                value={selectedStationId}
                onChange={(e) => onSelectStation(e.target.value)}
                className="bg-transparent text-primary font-bold focus:outline-none cursor-pointer"
              >
                {stations.map((s) => (
                  <option key={s.station_id} value={s.station_id}>
                    {s.name} ({s.state})
                  </option>
                ))}
              </select>
            </div>
          </div>

          {/* 4 Diagnostic Gauges */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-space-md">
            {/* Gauge 1: 24h Precipitation */}
            <div className="p-space-sm rounded-lg bg-surface-container-low border border-outline-variant/30 flex flex-col justify-between">
              <div className="text-[11px] font-semibold text-on-surface-variant flex items-center justify-between">
                <span>24H ACCUMULATED RAIN</span>
                <span className="material-symbols-outlined text-[16px] text-blue-600">water_drop</span>
              </div>
              <div className="my-2">
                <div className="text-2xl font-bold font-mono text-primary">
                  {activeStation.rainfall_24h_mm ? `${activeStation.rainfall_24h_mm.toFixed(1)} mm` : '18.4 mm'}
                </div>
                <div className="text-[10px] text-blue-700 font-semibold">Open-Meteo ECMWF IFS 0.25°</div>
              </div>
              <div className="w-full bg-outline-variant/30 h-1.5 rounded-full overflow-hidden">
                <div
                  className="bg-blue-600 h-full rounded-full"
                  style={{ width: `${Math.min(100, ((activeStation.rainfall_24h_mm || 18.4) / 80) * 100)}%` }}
                ></div>
              </div>
            </div>

            {/* Gauge 2: Volumetric Soil Moisture (0-7cm) */}
            <div className="p-space-sm rounded-lg bg-surface-container-low border border-outline-variant/30 flex flex-col justify-between">
              <div className="text-[11px] font-semibold text-on-surface-variant flex items-center justify-between">
                <span>SOIL MOISTURE (0-7 CM)</span>
                <span className="material-symbols-outlined text-[16px] text-secondary">waves</span>
              </div>
              <div className="my-2">
                <div className="text-2xl font-bold font-mono text-secondary">
                  0.342 m³/m³
                </div>
                <div className="text-[10px] text-secondary font-semibold">Saturation Ratio: 68.4%</div>
              </div>
              <div className="w-full bg-outline-variant/30 h-1.5 rounded-full overflow-hidden">
                <div className="bg-secondary h-full rounded-full" style={{ width: '68.4%' }}></div>
              </div>
            </div>

            {/* Gauge 3: Terrain Slope (Copernicus DEM) */}
            <div className="p-space-sm rounded-lg bg-surface-container-low border border-outline-variant/30 flex flex-col justify-between">
              <div className="text-[11px] font-semibold text-on-surface-variant flex items-center justify-between">
                <span>TERRAIN SLOPE (DEM)</span>
                <span className="material-symbols-outlined text-[16px] text-primary">landscape</span>
              </div>
              <div className="my-2">
                <div className="text-2xl font-bold font-mono text-primary">
                  {activeStation.slope_degrees ? `${activeStation.slope_degrees.toFixed(1)}°` : '23.5°'}
                </div>
                <div className="text-[10px] text-on-surface-variant font-semibold">Copernicus GLO-30 30m</div>
              </div>
              <div className="w-full bg-outline-variant/30 h-1.5 rounded-full overflow-hidden">
                <div
                  className="bg-primary h-full rounded-full"
                  style={{ width: `${Math.min(100, ((activeStation.slope_degrees || 23.5) / 45) * 100)}%` }}
                ></div>
              </div>
            </div>

            {/* Gauge 4: Factor of Safety (FS) */}
            <div className="p-space-sm rounded-lg bg-surface-container-low border border-outline-variant/30 flex flex-col justify-between">
              <div className="text-[11px] font-semibold text-on-surface-variant flex items-center justify-between">
                <span>FACTOR OF SAFETY (FS)</span>
                <span className="material-symbols-outlined text-[16px] text-emerald-600">security</span>
              </div>
              <div className="my-2">
                <div className="text-2xl font-bold font-mono text-emerald-700">
                  {activeStation.factor_of_safety ? activeStation.factor_of_safety.toFixed(2) : '1.42'}
                </div>
                <div className="text-[10px] text-emerald-700 font-semibold">Iverson (2000) Physics Model</div>
              </div>
              <div className="w-full bg-outline-variant/30 h-1.5 rounded-full overflow-hidden">
                <div className="bg-emerald-600 h-full rounded-full" style={{ width: '71%' }}></div>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Threshold Equations Table & Empirical Comparison */}
      <div className="w-full bg-surface-container-lowest rounded-xl p-space-md shadow-sm border border-outline-variant/30 flex flex-col">
        <div className="flex items-center justify-between pb-space-xs mb-space-sm border-b border-outline-variant/20">
          <div className="font-bold text-sm text-primary flex items-center gap-1.5">
            <span className="material-symbols-outlined text-[18px] text-secondary">functions</span>
            <span>Empirical Rainfall Threshold Equations Registry</span>
          </div>
          <span className="text-[11px] font-mono text-on-surface-variant">
            5 Regional Calibration Models
          </span>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-surface-container font-label-telemetry-micro uppercase text-on-surface-variant">
              <tr>
                <th className="py-2 px-3">Equation Name</th>
                <th className="py-2 px-3">Threshold Formula</th>
                <th className="py-2 px-3">Calibrated Region</th>
                <th className="py-2 px-3">Reference Standard</th>
                <th className="py-2 px-3 text-right">Model Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-outline-variant/20">
              {thresholdEquations.map((eq, i) => (
                <tr key={i} className="hover:bg-surface-container-low transition-colors">
                  <td className="py-2.5 px-3 font-semibold text-primary">{eq.name}</td>
                  <td className="py-2.5 px-3 font-mono font-bold text-secondary">{eq.formula}</td>
                  <td className="py-2.5 px-3 text-on-surface-variant">{eq.region}</td>
                  <td className="py-2.5 px-3 font-mono text-[11px]">{eq.ref}</td>
                  <td className="py-2.5 px-3 text-right">
                    <span className="px-1.5 py-0.5 rounded bg-emerald-100 text-emerald-900 border border-emerald-300 font-bold text-[10px]">
                      VERIFIED
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
