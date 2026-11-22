import React, { useState } from 'react';

export const EmergencyPrioritisationView: React.FC = () => {
  const [selectedSector, setSelectedSector] = useState<string>('SEC-9B');

  const triageSectors = [
    {
      id: 'SEC-9B',
      name: 'Sector 9B: Pagla Pahar',
      highway: 'NH-29 Km 14.2 (Chumukedima)',
      state: 'Nagaland',
      triageScore: 92.4,
      priority: 'P1 CRITICAL',
      priorityColor: 'bg-red-700 text-white',
      taskForces: 'BRO 15 BRTF + SDRF Nagaland (2 Units)',
      equipment: '2x Komatsu PC210 Hydraulic Excavators, 1x Wheel Loader',
      shelter: 'Chumukedima Community Center (Cap: 450)',
      medicalLifeline: 'Direct transit to Dimapur Civil Hospital (18 km)',
    },
    {
      id: 'SEC-4A',
      name: 'Sector 4A: 29th Mile',
      highway: 'NH-10 Km 46 (Teesta Valley)',
      state: 'Sikkim / West Bengal Border',
      triageScore: 88.1,
      priority: 'P1 CRITICAL',
      priorityColor: 'bg-red-700 text-white',
      taskForces: 'Project Swastik (758 BRTF) + NDRF 2nd Bn',
      equipment: '3x JCB 3DX Backhoes, 2x Heavy Rock Breakers',
      shelter: 'Melli Bazaar Relief Staging Post (Cap: 300)',
      medicalLifeline: 'Corridor to North Bengal Medical College (Siliguri)',
    },
    {
      id: 'SEC-12C',
      name: 'Sector 12C: Sonapur Bypass',
      highway: 'NH-6 (Jaintia Hills)',
      state: 'Meghalaya',
      triageScore: 71.5,
      priority: 'P2 ELEVATED',
      priorityColor: 'bg-amber-600 text-white',
      taskForces: 'Meghalaya PWD + Project Pushpak',
      equipment: '1x Dozer D6R, 2x Tipper Trucks',
      shelter: 'Khliehriat Government School (Cap: 250)',
      medicalLifeline: 'Jowai District Hospital (42 km)',
    },
    {
      id: 'SEC-2E',
      name: 'Sector 2E: Potin Ridge',
      highway: 'NH-13 Trans-Arunachal Highway',
      state: 'Arunachal Pradesh',
      triageScore: 64.8,
      priority: 'P2 ELEVATED',
      priorityColor: 'bg-amber-600 text-white',
      taskForces: 'Project Vartak + State Disaster Response',
      equipment: '1x Hydraulic Excavator, Standby Bailey Bridge Kit',
      shelter: 'Yachuli Administrative Center (Cap: 180)',
      medicalLifeline: 'Itanagar Medical College Approach',
    },
  ];

  const active = triageSectors.find((s) => s.id === selectedSector) || triageSectors[0];

  return (
    <div className="flex flex-col gap-space-md w-full">
      {/* Banner */}
      <div className="w-full bg-surface-container-lowest rounded-xl p-space-md shadow-sm border border-outline-variant/30 flex flex-col md:flex-row md:items-center justify-between gap-space-sm">
        <div className="flex items-center gap-space-sm">
          <div className="w-12 h-12 rounded-xl bg-primary-container text-white flex items-center justify-center shadow">
            <span className="material-symbols-outlined text-[28px] text-red-500">e911_emergency</span>
          </div>
          <div>
            <div className="flex items-center gap-space-xs font-label-telemetry-micro text-[10px] text-red-700 uppercase font-bold tracking-wider">
              <span>NDMA TACTICAL RESPONSE DIRECTIVE</span>
              <span>·</span>
              <span>MDoNER REGIONAL GRID</span>
            </div>
            <h2 className="font-headline-sm text-lg md:text-xl font-bold text-primary">
              Emergency Prioritisation & Resource Allocation
            </h2>
            <p className="font-body-sm text-xs text-on-surface-variant">
              Risk-weighted disaster triage matrix, heavy earthmoving equipment deployment & lifeline medical evacuation corridors.
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <span className="px-2.5 py-1 rounded bg-red-100 text-red-900 border border-red-300 font-bold text-xs flex items-center gap-1.5">
            <span className="w-2 h-2 rounded-full bg-red-600 animate-pulse"></span>
            <span>2 SECTORS AT P1 TRIAGE</span>
          </span>
        </div>
      </div>

      {/* Triage Matrix Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-space-md">
        {triageSectors.map((sec) => (
          <div
            key={sec.id}
            onClick={() => setSelectedSector(sec.id)}
            className={`cursor-pointer rounded-xl p-space-md shadow-sm border transition-all flex flex-col justify-between ${
              selectedSector === sec.id
                ? 'bg-surface-container-lowest border-red-600 ring-2 ring-red-600/20 shadow-md'
                : 'bg-surface-container-lowest border-outline-variant/30 hover:border-outline-variant/60'
            }`}
          >
            <div>
              <div className="flex items-center justify-between mb-1">
                <span className="font-bold text-sm text-primary">{sec.id}</span>
                <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${sec.priorityColor}`}>
                  {sec.priority}
                </span>
              </div>
              <div className="text-xs font-bold text-primary">{sec.name}</div>
              <div className="text-[11px] text-on-surface-variant">{sec.highway}</div>
            </div>

            <div className="mt-4 pt-2 border-t border-outline-variant/20 flex items-center justify-between text-xs">
              <span className="text-on-surface-variant font-mono">{sec.state}</span>
              <span className="font-bold font-mono text-red-700">Triage: {sec.triageScore}</span>
            </div>
          </div>
        ))}
      </div>

      {/* Selected Sector Resource Inspection */}
      <div className="w-full bg-surface-container-lowest rounded-xl p-space-md shadow-sm border border-outline-variant/30 flex flex-col gap-space-md">
        <div className="flex flex-wrap items-center justify-between pb-space-xs border-b border-outline-variant/20 gap-2">
          <div>
            <div className="text-base font-bold text-primary flex items-center gap-2">
              <span>{active.name} Tactical Staging</span>
              <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${active.priorityColor}`}>
                {active.priority}
              </span>
            </div>
            <div className="text-xs text-on-surface-variant">{active.highway} · {active.state}</div>
          </div>
          <div className="font-mono text-xs text-red-700 font-bold">
            Composite Triage Priority: {active.triageScore} / 100
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-space-md text-xs">
          {/* Deployed Task Forces */}
          <div className="p-space-sm rounded-lg bg-surface-container-low border border-outline-variant/30">
            <div className="font-bold text-primary mb-2 flex items-center gap-1">
              <span className="material-symbols-outlined text-[16px] text-primary">groups</span>
              <span>Designated Task Forces</span>
            </div>
            <div className="text-on-surface-variant mb-2">{active.taskForces}</div>
            <div className="font-bold text-primary mt-2 mb-1">Pre-Positioned Heavy Assets:</div>
            <div className="text-[11px] font-mono text-secondary">{active.equipment}</div>
          </div>

          {/* Evacuation Shelters */}
          <div className="p-space-sm rounded-lg bg-surface-container-low border border-outline-variant/30">
            <div className="font-bold text-primary mb-2 flex items-center gap-1">
              <span className="material-symbols-outlined text-[16px] text-emerald-700">night_shelter</span>
              <span>Designated Community Shelter</span>
            </div>
            <div className="text-on-surface-variant mb-2">{active.shelter}</div>
            <div className="text-[11px] font-semibold text-emerald-800">
              Provisioning: Rations, Emergency Power & Medical Kits Verified
            </div>
          </div>

          {/* Medical Lifeline Transit */}
          <div className="p-space-sm rounded-lg bg-surface-container-low border border-outline-variant/30">
            <div className="font-bold text-primary mb-2 flex items-center gap-1">
              <span className="material-symbols-outlined text-[16px] text-red-600">local_hospital</span>
              <span>Emergency Medical Route</span>
            </div>
            <div className="text-on-surface-variant mb-2">{active.medicalLifeline}</div>
            <div className="text-[10px] font-mono text-on-surface-variant">
              Ambulance Transit Protocol Active with BRO Escort
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
