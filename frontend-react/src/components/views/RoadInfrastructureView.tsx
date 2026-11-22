import React, { useState } from 'react';

export const RoadInfrastructureView: React.FC = () => {
  const [selectedCorridor, setSelectedCorridor] = useState<string>('NH-10');

  const corridors = [
    {
      id: 'NH-10',
      name: 'NH-10 (Sikkim Lifeline)',
      route: 'Siliguri · Sevoke · Teesta Bazaar · 29th Mile · Gangtok',
      length: '115 km',
      vulnerability: 84.2,
      riskLevel: 'HIGH WATCH',
      statusColor: 'bg-amber-100 text-amber-900 border-amber-300',
      broTaskForce: 'Project Swastik (758 BRTF)',
      criticalSectors: ['29th Mile Cut-Slope', 'Seti Jhora Infiltration Zone', 'Likhu Bhir Rockfall Area'],
      detour: 'Via Lava - Algarah - Gorubathan (Passable light vehicles)',
      trafficStatus: 'One-way regulated convoy',
    },
    {
      id: 'NH-29',
      name: 'NH-29 (Nagaland Lifeline)',
      route: 'Dimapur · Chumukedima · Pagla Pahar · Kohima',
      length: '74 km',
      vulnerability: 88.4,
      riskLevel: 'HIGH WATCH',
      statusColor: 'bg-amber-100 text-amber-900 border-amber-300',
      broTaskForce: 'Project Sewak (15 BRTF)',
      criticalSectors: ['Pagla Pahar (Km 14.2)', 'Chumukedima 4-Lane Cut-Slope', 'Piphema Sinking Zone'],
      detour: 'Via Niuland - Kohima bypass road',
      trafficStatus: 'Heavy vehicles restricted during rainfall',
    },
    {
      id: 'NH-6',
      name: 'NH-6 (Meghalaya - Barak Valley)',
      route: 'Shillong · Jowai · Sonapur · Silchar',
      length: '210 km',
      vulnerability: 56.1,
      riskLevel: 'MODERATE',
      statusColor: 'bg-blue-100 text-blue-900 border-blue-300',
      broTaskForce: 'Project Pushpak / State PWD',
      criticalSectors: ['Sonapur Tunnel Outfall', 'Kliehriat Coal Basin Slopes'],
      detour: 'No all-weather heavy detour',
      trafficStatus: 'Open normal throughput',
    },
    {
      id: 'NH-102',
      name: 'NH-102 (Manipur - Myanmar Corridor)',
      route: 'Imphal · Thoubal · Pallel · Tengnoupal · Moreh',
      length: '107 km',
      vulnerability: 42.8,
      riskLevel: 'NOMINAL',
      statusColor: 'bg-emerald-100 text-emerald-900 border-emerald-300',
      broTaskForce: 'Project Sewak',
      criticalSectors: ['Tengnoupal Ridge Cut', 'Lokchao Bridge Approach'],
      detour: 'Standard border transit alignment',
      trafficStatus: 'Fully operational',
    },
    {
      id: 'NH-13',
      name: 'NH-13 (Trans-Arunachal Highway)',
      route: 'Potin · Bame · Along · Pasighat',
      length: '312 km',
      vulnerability: 62.5,
      riskLevel: 'MODERATE',
      statusColor: 'bg-blue-100 text-blue-900 border-blue-300',
      broTaskForce: 'Project Brahmank / Vartak',
      criticalSectors: ['Potin Sinking Zone', 'Yembung Gorges'],
      detour: 'River crossing ferries on standby',
      trafficStatus: 'Escorted convoy speed',
    },
  ];

  const active = corridors.find((c) => c.id === selectedCorridor) || corridors[0];

  return (
    <div className="flex flex-col gap-space-md w-full">
      {/* Top Banner */}
      <div className="w-full bg-surface-container-lowest rounded-xl p-space-md shadow-sm border border-outline-variant/30 flex flex-col md:flex-row md:items-center justify-between gap-space-sm">
        <div className="flex items-center gap-space-sm">
          <div className="w-12 h-12 rounded-xl bg-primary-container text-white flex items-center justify-center shadow">
            <span className="material-symbols-outlined text-[28px] text-secondary-fixed">add_road</span>
          </div>
          <div>
            <div className="flex items-center gap-space-xs font-label-telemetry-micro text-[10px] text-secondary uppercase font-bold tracking-wider">
              <span>BORDER ROADS ORGANISATION & PWD FEEDS</span>
              <span>·</span>
              <span>CRITICAL LIFELINES</span>
            </div>
            <h2 className="font-headline-sm text-lg md:text-xl font-bold text-primary">
              Strategic Lifeline Corridors & Road Vulnerability Engine
            </h2>
            <p className="font-body-sm text-xs text-on-surface-variant">
              Dynamic landslide blockage assessment along arterial mountain highways connecting isolated frontier communities.
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <span className="px-2.5 py-1 rounded bg-amber-100 text-amber-900 border border-amber-300 font-semibold text-xs flex items-center gap-1.5">
            <span className="material-symbols-outlined text-[15px]">verified_user</span>
            <span>TACTICAL BRO LIAISON ACTIVE</span>
          </span>
        </div>
      </div>

      {/* Corridor Cards Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-space-md">
        {corridors.map((c) => (
          <div
            key={c.id}
            onClick={() => setSelectedCorridor(c.id)}
            className={`cursor-pointer rounded-xl p-space-md shadow-sm border transition-all flex flex-col justify-between ${
              selectedCorridor === c.id
                ? 'bg-surface-container-lowest border-secondary ring-2 ring-secondary/20 shadow-md'
                : 'bg-surface-container-lowest border-outline-variant/30 hover:border-outline-variant/60'
            }`}
          >
            <div>
              <div className="flex items-center justify-between mb-1">
                <span className="font-bold text-sm text-primary">{c.name}</span>
                <span className={`px-2 py-0.5 rounded text-[10px] font-bold border ${c.statusColor}`}>
                  {c.riskLevel}
                </span>
              </div>
              <div className="text-xs text-on-surface-variant line-clamp-1">{c.route}</div>
            </div>

            <div className="mt-4 pt-2 border-t border-outline-variant/20 flex items-center justify-between text-xs">
              <span className="text-on-surface-variant font-mono">Length: {c.length}</span>
              <span className="font-bold font-mono text-primary">Vulnerability: {c.vulnerability}%</span>
            </div>
          </div>
        ))}
      </div>

      {/* Selected Corridor Tactical Inspection Panel */}
      <div className="w-full bg-surface-container-lowest rounded-xl p-space-md shadow-sm border border-outline-variant/30 flex flex-col gap-space-md">
        <div className="flex flex-wrap items-center justify-between pb-space-xs border-b border-outline-variant/20 gap-2">
          <div>
            <div className="text-base font-bold text-primary flex items-center gap-2">
              <span>{active.name} Tactical Overview</span>
              <span className={`px-2 py-0.5 rounded text-[10px] font-bold border ${active.statusColor}`}>
                {active.riskLevel}
              </span>
            </div>
            <div className="text-xs text-on-surface-variant">{active.route}</div>
          </div>
          <div className="text-xs font-mono text-on-surface-variant">
            Command Unit: <strong className="text-primary">{active.broTaskForce}</strong>
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-space-md text-xs">
          {/* Critical Sectors */}
          <div className="p-space-sm rounded-lg bg-surface-container-low border border-outline-variant/30">
            <div className="font-bold text-primary mb-2 flex items-center gap-1">
              <span className="material-symbols-outlined text-[16px] text-amber-600">report_problem</span>
              <span>Monitored Hazard Sectors</span>
            </div>
            <ul className="space-y-1.5">
              {active.criticalSectors.map((sec, i) => (
                <li key={i} className="flex items-center gap-1.5 text-on-surface-variant">
                  <span className="w-1.5 h-1.5 rounded-full bg-amber-500"></span>
                  <span>{sec}</span>
                </li>
              ))}
            </ul>
          </div>

          {/* Alternate Detour Pathway */}
          <div className="p-space-sm rounded-lg bg-surface-container-low border border-outline-variant/30">
            <div className="font-bold text-primary mb-2 flex items-center gap-1">
              <span className="material-symbols-outlined text-[16px] text-secondary">alt_route</span>
              <span>Alternate Lifeline Bypass</span>
            </div>
            <div className="text-on-surface-variant mb-2">{active.detour}</div>
            <div className="text-[11px] font-semibold text-secondary">
              Emergency Services Clearance Protocol Active
            </div>
          </div>

          {/* Traffic Regulation */}
          <div className="p-space-sm rounded-lg bg-surface-container-low border border-outline-variant/30">
            <div className="font-bold text-primary mb-2 flex items-center gap-1">
              <span className="material-symbols-outlined text-[16px] text-blue-600">traffic</span>
              <span>Current Traffic Status</span>
            </div>
            <div className="text-on-surface-variant mb-2">{active.trafficStatus}</div>
            <div className="text-[10px] font-mono text-on-surface-variant">
              Last BRO Inspection: 25 mins ago
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
