import React from 'react';
import { NavigationTab } from '../types';

interface SidebarProps {
  currentTab: NavigationTab;
  onSelectTab: (tab: NavigationTab) => void;
  systemStatus: {
    online: boolean;
    version: string;
    dbStatus: string;
  };
}

export const Sidebar: React.FC<SidebarProps> = ({
  currentTab,
  onSelectTab,
  systemStatus,
}) => {
  const navItems: {
    id: NavigationTab;
    label: string;
    icon: string;
    badge?: string;
    badgeColor?: string;
  }[] = [
    {
      id: 'overview',
      label: 'Overview Dashboard',
      icon: 'grid_view',
    },
    {
      id: 'live-gis-map',
      label: 'Live GIS Risk Map',
      icon: 'travel_explore',
      badge: 'ACTIVE',
      badgeColor: 'bg-secondary text-on-secondary',
    },
    {
      id: 'environmental-monitoring',
      label: 'Environmental Sensors',
      icon: 'thermostat',
      badge: '10 STNS',
      badgeColor: 'bg-primary-container text-on-primary-container',
    },
    {
      id: 'road-infrastructure',
      label: 'Corridors & Highways',
      icon: 'add_road',
      badge: 'NH-10/29',
      badgeColor: 'bg-amber-100 text-amber-900 border border-amber-300',
    },
    {
      id: 'risk-forecast',
      label: 'Weather-Linked Forecast',
      icon: 'cloud_sync',
      badge: '72H',
      badgeColor: 'bg-blue-100 text-blue-900 border border-blue-300',
    },
    {
      id: 'alerts-notifications',
      label: 'Early Warnings',
      icon: 'warning',
      badge: 'LOCKED',
      badgeColor: 'bg-red-100 text-red-900 border border-red-300 font-mono',
    },
    {
      id: 'emergency-prioritisation',
      label: 'Emergency Prioritisation',
      icon: 'e911_emergency',
      badge: 'P1',
      badgeColor: 'bg-red-700 text-white',
    },
    {
      id: 'field-reports',
      label: 'Field Incident Reports',
      icon: 'fact_check',
      badge: 'VERIFIED',
      badgeColor: 'bg-emerald-100 text-emerald-900 border border-emerald-300',
    },
  ];

  return (
    <aside className="fixed left-0 top-20 bottom-0 w-72 bg-primary-container text-on-primary-container z-40 flex flex-col justify-between shadow-[0_1px_8px_rgba(0,0,0,0.04)] select-none">
      <div className="flex-1 flex flex-col overflow-y-auto px-space-sm py-space-md">
        {/* Brand header in sidebar */}
        <div className="px-space-sm pb-space-sm mb-space-sm border-b border-outline-variant/20 flex items-center gap-space-sm">
          <div className="w-8 h-8 rounded bg-secondary flex items-center justify-center text-white font-bold text-sm shadow">
            TS
          </div>
          <div>
            <div className="font-bold text-white text-sm tracking-wide">TERRASENTINEL</div>
            <div className="font-label-telemetry-micro text-[9px] uppercase tracking-wider text-on-primary-container/80">
              GIS Command Centre
            </div>
          </div>
        </div>

        {/* Section title */}
        <div className="px-space-sm mb-space-xs font-label-telemetry-micro text-[10px] uppercase text-on-primary-container/70 tracking-wider flex items-center justify-between">
          <span>Operational Modules</span>
          <span className="material-symbols-outlined text-[13px]">satellite_alt</span>
        </div>

        {/* Navigation list */}
        <nav className="flex flex-col gap-space-xs">
          {navItems.map((item) => {
            const isActive = currentTab === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => onSelectTab(item.id)}
                className={`flex items-center justify-between px-space-sm py-2 rounded text-left transition-all ${
                  isActive
                    ? 'bg-surface-container-lowest text-primary font-semibold shadow-sm'
                    : 'text-on-primary-container hover:bg-tertiary-container hover:text-white'
                }`}
              >
                <div className="flex items-center gap-space-sm min-w-0">
                  <span
                    className={`material-symbols-outlined text-[18px] shrink-0 ${
                      isActive ? 'text-secondary font-bold' : 'text-on-primary-container'
                    }`}
                  >
                    {item.icon}
                  </span>
                  <span className="text-[13px] truncate">{item.label}</span>
                </div>
                {item.badge && (
                  <span
                    className={`text-[9px] font-bold px-1.5 py-0.5 rounded uppercase tracking-wider shrink-0 ${
                      item.badgeColor || 'bg-secondary text-white'
                    }`}
                  >
                    {item.badge}
                  </span>
                )}
              </button>
            );
          })}
        </nav>
      </div>

      {/* Institutional telemetry status footer */}
      <div className="p-space-sm border-t border-outline-variant/20 bg-primary/40 font-label-telemetry-micro text-[10px] space-y-1 text-on-primary-container">
        <div className="flex items-center justify-between">
          <span className="text-on-primary-container/70">BACKEND FEED:</span>
          <span className="flex items-center gap-1 font-semibold text-emerald-400">
            <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse"></span>
            {systemStatus.online ? 'ONLINE' : 'CONNECTING'}
          </span>
        </div>
        <div className="flex items-center justify-between">
          <span className="text-on-primary-container/70">SQLITE STORAGE:</span>
          <span className="font-semibold text-white">{systemStatus.dbStatus}</span>
        </div>
        <div className="flex items-center justify-between">
          <span className="text-on-primary-container/70">VERSION:</span>
          <span className="font-mono text-tertiary-fixed">{systemStatus.version}</span>
        </div>
      </div>
    </aside>
  );
};
