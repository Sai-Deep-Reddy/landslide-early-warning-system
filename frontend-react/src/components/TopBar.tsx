import React from 'react';
import { NavigationTab } from '../types';

interface TopBarProps {
  currentTab: NavigationTab;
  selectedStation: string;
  onSelectStation: (stn: string) => void;
  stations: { station_id: string; name: string; state: string }[];
  onOpenSystemModal: () => void;
}

export const TopBar: React.FC<TopBarProps> = ({
  currentTab,
  selectedStation,
  onSelectStation,
  stations,
  onOpenSystemModal,
}) => {
  const tabTitles: Record<NavigationTab, { title: string; subtitle: string }> = {
    overview: {
      title: 'Northeast Regional Risk Intelligence Overview',
      subtitle: 'Comprehensive geohazard synthesis across 8 North Eastern Region states',
    },
    'live-gis-map': {
      title: 'Multi-Hazard Live GIS Risk Mapping & Intelligence Engine',
      subtitle: 'Copernicus GLO-30 DEM 30m resolution & GSI 30,842 historic landslide events',
    },
    'environmental-monitoring': {
      title: 'Multi-Source Environmental & Sensor Telemetry Mesh',
      subtitle: '10 primary hydro-meteorological stations, I-D rainfall intensity & piezometric moisture',
    },
    'road-infrastructure': {
      title: 'Strategic Lifeline Corridors & Road Vulnerability Engine',
      subtitle: 'Critical Himalayan lifelines (NH-10, NH-29, NH-102, NH-6) & BRO task force readiness',
    },
    'risk-forecast': {
      title: 'Weather-Linked Predictive Landslide Hazard Forecast',
      subtitle: 'Open-Meteo ECMWF IFS 0.25° NWP forecast coupled with Iverson 2000 infiltration physics',
    },
    'alerts-notifications': {
      title: 'Early Warning Management & Multilingual Notification Engine',
      subtitle: 'CAP-compliant emergency bulletins, draft research advisories & access-locked dispatches',
    },
    'emergency-prioritisation': {
      title: 'Emergency Prioritisation & Resource Allocation Grid',
      subtitle: 'Sector triage prioritization, NDRF / SDRF battalions & heavy equipment routing',
    },
    'field-reports': {
      title: 'Field Incident Reporting & Ground Truth Verification',
      subtitle: 'Offline-first ground observation ingestion, public feedback submission & audit trail',
    },
  };

  const currentInfo = tabTitles[currentTab] || tabTitles.overview;

  return (
    <div className="fixed top-0 left-0 right-0 z-50 flex flex-col select-none">
      {/* 24px Ticker Ribbon */}
      <aside className="h-6 bg-tertiary text-on-tertiary px-margin flex items-center justify-between font-label-telemetry-micro text-[10px] uppercase tracking-wider">
        <div className="flex items-center gap-space-md truncate">
          <span className="flex items-center gap-1 text-tertiary-fixed font-semibold">
            <span className="material-symbols-outlined text-[13px]">policy</span>
            MDoNER · SIH26001 · Landslide Early Warning System
          </span>
          <span className="text-outline/60">|</span>
          <span className="text-surface-container-high hidden md:inline">
            PHYSICS-INFORMED ML: IVERSON 2000 + XGBOOST v3
          </span>
          <span className="text-outline/60 hidden md:inline">|</span>
          <span className="text-surface-container-high hidden lg:inline">
            COPERNICUS GLO-30 30m DEM + GSI INVENTORY (30,842 RECORDS)
          </span>
        </div>
        <div className="flex items-center gap-space-sm shrink-0">
          <span className="bg-amber-900/60 text-amber-300 px-1.5 py-0.5 rounded border border-amber-500/30 font-semibold">
            RESEARCH ONLY
          </span>
          <span className="bg-red-950/60 text-red-300 px-1.5 py-0.5 rounded border border-red-500/30 hidden sm:inline font-semibold">
            OPERATIONAL WARNINGS: DISABLED
          </span>
        </div>
      </aside>

      {/* 56px Command Centre Header */}
      <header className="h-14 bg-surface-container-lowest border-b border-outline-variant/60 shadow-[0_1px_8px_rgba(0,0,0,0.04)] px-margin flex items-center justify-between gap-space-md">
        {/* Left: Active Module Title */}
        <div className="flex items-center gap-space-sm min-w-0">
          <div className="w-9 h-9 rounded bg-primary-container text-white flex items-center justify-center shrink-0">
            <span className="material-symbols-outlined text-[20px] text-secondary-fixed">radar</span>
          </div>
          <div className="truncate">
            <h1 className="font-headline-sm text-sm md:text-base font-bold text-primary truncate leading-tight">
              {currentInfo.title}
            </h1>
            <p className="font-body-sm text-[11px] text-on-surface-variant truncate hidden sm:block">
              {currentInfo.subtitle}
            </p>
          </div>
        </div>

        {/* Right: Station Quick-Selector & System Health */}
        <div className="flex items-center gap-space-sm shrink-0">
          {/* Station dropdown */}
          <div className="flex items-center gap-1 bg-surface-container px-2 py-1 rounded border border-outline-variant/40 text-xs">
            <span className="material-symbols-outlined text-[15px] text-secondary">location_on</span>
            <select
              value={selectedStation}
              onChange={(e) => onSelectStation(e.target.value)}
              className="bg-transparent text-primary font-semibold text-xs focus:outline-none cursor-pointer"
            >
              {stations.length > 0 ? (
                stations.map((s) => (
                  <option key={s.station_id} value={s.station_id}>
                    {s.name} ({s.state})
                  </option>
                ))
              ) : (
                <option value="STN_GANGTOK">Gangtok (Sikkim)</option>
              )}
            </select>
          </div>

          {/* Live Data Badge */}
          <div className="hidden lg:flex items-center gap-1.5 px-2 py-1 rounded bg-emerald-50 text-emerald-900 border border-emerald-200 text-[11px] font-semibold">
            <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse"></span>
            <span>TELEMETRY STREAM: LIVE</span>
          </div>

          {/* System Health / Data Streams Button */}
          <button
            type="button"
            onClick={onOpenSystemModal}
            className="flex items-center gap-1 px-2.5 py-1 rounded bg-primary-container hover:bg-tertiary-container text-white text-xs font-semibold transition-colors"
          >
            <span className="material-symbols-outlined text-[15px] text-secondary-container">dns</span>
            <span className="hidden sm:inline">Health & Audits</span>
          </button>
        </div>
      </header>
    </div>
  );
};
