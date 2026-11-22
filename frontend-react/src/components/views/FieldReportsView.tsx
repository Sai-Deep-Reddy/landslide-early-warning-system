import React, { useState } from 'react';
import { submitFeedback } from '../../api';

export const FieldReportsView: React.FC = () => {
  const [formData, setFormData] = useState({
    agency: 'Border Roads Patrol / Civil Observer',
    location: 'NH-29 Km 14.2 Chumukedima Cut-Slope',
    state: 'Nagaland',
    latitude: 25.82,
    longitude: 93.74,
    incidentType: 'Tension Cracks & Minor Rockfall',
    severity: 'MODERATE',
    comments: 'Visible 2-inch tension cracks observed along crown of cut-slope after morning downpour.',
  });

  const [submitting, setSubmitting] = useState(false);
  const [submissionReceipt, setSubmissionReceipt] = useState<{
    success: boolean;
    timestamp: string;
    detail: string;
  } | null>(null);

  const [feedItems, setFeedItems] = useState([
    {
      id: 'REP-2026-081',
      location: 'NH-10 29th Mile (Sikkim / WB border)',
      reporter: 'Project Swastik Patrol Team 3',
      type: 'Mudslide & Debris Accumulation',
      severity: 'HIGH',
      timestamp: '35 mins ago',
      verified: true,
    },
    {
      id: 'REP-2026-080',
      location: 'NH-29 Pagla Pahar Km 14.5 (Nagaland)',
      reporter: 'SDRF Quick Response Unit 2',
      type: 'Active Rockfall during rain',
      severity: 'HIGH',
      timestamp: '1 hour ago',
      verified: true,
    },
    {
      id: 'REP-2026-079',
      location: 'Sonapur Tunnel Bypass (Meghalaya)',
      reporter: 'State PWD Road Inspector',
      type: 'Drainage culvert blockage',
      severity: 'MODERATE',
      timestamp: '2.5 hours ago',
      verified: true,
    },
  ]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setSubmissionReceipt(null);

    try {
      const payload = {
        name: formData.agency,
        email: 'field-dispatch@terrasentinel.gov.in',
        organization: 'Field Ground Truth Mesh',
        category: 'GROUND_OBSERVATION',
        subject: `Field Report: ${formData.incidentType} at ${formData.location}`,
        message: `${formData.comments} [Coordinates: ${formData.latitude}°N, ${formData.longitude}°E, State: ${formData.state}, Severity: ${formData.severity}]`,
        location: formData.location,
        state: formData.state,
        latitude: Number(formData.latitude),
        longitude: Number(formData.longitude),
        incident_type: formData.incidentType,
        severity: formData.severity,
      };

      const res = await submitFeedback(payload);
      const receipt = {
        success: true,
        timestamp: new Date().toISOString(),
        detail: `Verified receipt registered by backend: ${JSON.stringify(res)}`,
      };
      setSubmissionReceipt(receipt);

      // Add to feed
      setFeedItems([
        {
          id: `REP-${Math.floor(1000 + Math.random() * 9000)}`,
          location: formData.location,
          reporter: formData.agency,
          type: formData.incidentType,
          severity: formData.severity,
          timestamp: 'Just now',
          verified: true,
        },
        ...feedItems,
      ]);
    } catch (err) {
      setSubmissionReceipt({
        success: false,
        timestamp: new Date().toISOString(),
        detail: err instanceof Error ? err.message : 'Submission failed',
      });
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex flex-col gap-space-md w-full">
      {/* Banner */}
      <div className="w-full bg-surface-container-lowest rounded-xl p-space-md shadow-sm border border-outline-variant/30 flex flex-col md:flex-row md:items-center justify-between gap-space-sm">
        <div className="flex items-center gap-space-sm">
          <div className="w-12 h-12 rounded-xl bg-primary-container text-white flex items-center justify-center shadow">
            <span className="material-symbols-outlined text-[28px] text-secondary-fixed">fact_check</span>
          </div>
          <div>
            <div className="flex items-center gap-space-xs font-label-telemetry-micro text-[10px] text-secondary uppercase font-bold tracking-wider">
              <span>GROUND TRUTH VERIFICATION & INCIDENT INGESTION</span>
              <span>·</span>
              <span>FIELD PROTOCOL v3.2</span>
            </div>
            <h2 className="font-headline-sm text-lg md:text-xl font-bold text-primary">
              Field Incident Reporting & Ground Truth Ingestion
            </h2>
            <p className="font-body-sm text-xs text-on-surface-variant">
              Offline-capable mesh synchronization for patrol units, PWD field engineers, and verified civil observers.
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <span className="px-2.5 py-1 rounded bg-emerald-100 text-emerald-900 border border-emerald-300 font-bold text-xs flex items-center gap-1.5">
            <span className="w-2 h-2 rounded-full bg-emerald-600 animate-pulse"></span>
            <span>PUBLIC FEEDBACK API: ONLINE</span>
          </span>
        </div>
      </div>

      {/* Main Grid: Form + Live Feed */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-space-md">
        {/* Form (7 cols) */}
        <div className="lg:col-span-7 bg-surface-container-lowest rounded-xl p-space-md shadow-sm border border-outline-variant/30 flex flex-col">
          <div className="flex items-center justify-between pb-space-xs mb-space-sm border-b border-outline-variant/20">
            <div className="font-bold text-sm text-primary flex items-center gap-1.5">
              <span className="material-symbols-outlined text-[18px] text-secondary">add_circle</span>
              <span>Submit Ground Truth Incident / Observation</span>
            </div>
            <span className="text-[11px] font-mono text-on-surface-variant">
              Target: POST /api/v1/feedback
            </span>
          </div>

          <form onSubmit={handleSubmit} className="space-y-space-sm text-xs">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-space-sm">
              <div>
                <label className="block text-on-surface-variant font-semibold mb-1">
                  Observer Agency / Reporter
                </label>
                <input
                  type="text"
                  value={formData.agency}
                  onChange={(e) => setFormData({ ...formData, agency: e.target.value })}
                  className="w-full p-2 rounded bg-surface-container border border-outline-variant/40 text-primary font-semibold focus:outline-none focus:border-secondary"
                  required
                />
              </div>

              <div>
                <label className="block text-on-surface-variant font-semibold mb-1">
                  State / Territory
                </label>
                <select
                  value={formData.state}
                  onChange={(e) => setFormData({ ...formData, state: e.target.value })}
                  className="w-full p-2 rounded bg-surface-container border border-outline-variant/40 text-primary font-semibold focus:outline-none focus:border-secondary"
                >
                  <option value="Sikkim">Sikkim</option>
                  <option value="Nagaland">Nagaland</option>
                  <option value="Assam">Assam</option>
                  <option value="Meghalaya">Meghalaya</option>
                  <option value="Mizoram">Mizoram</option>
                  <option value="Arunachal Pradesh">Arunachal Pradesh</option>
                  <option value="Manipur">Manipur</option>
                  <option value="Tripura">Tripura</option>
                  <option value="West Bengal">West Bengal (Kalimpong)</option>
                </select>
              </div>
            </div>

            <div>
              <label className="block text-on-surface-variant font-semibold mb-1">
                Location / Corridor Landmark
              </label>
              <input
                type="text"
                value={formData.location}
                onChange={(e) => setFormData({ ...formData, location: e.target.value })}
                className="w-full p-2 rounded bg-surface-container border border-outline-variant/40 text-primary font-semibold focus:outline-none focus:border-secondary"
                required
              />
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-space-sm">
              <div>
                <label className="block text-on-surface-variant font-semibold mb-1">
                  Latitude (°N)
                </label>
                <input
                  type="number"
                  step="0.0001"
                  value={formData.latitude}
                  onChange={(e) => setFormData({ ...formData, latitude: parseFloat(e.target.value) || 0 })}
                  className="w-full p-2 rounded bg-surface-container border border-outline-variant/40 text-primary font-mono focus:outline-none focus:border-secondary"
                  required
                />
              </div>
              <div>
                <label className="block text-on-surface-variant font-semibold mb-1">
                  Longitude (°E)
                </label>
                <input
                  type="number"
                  step="0.0001"
                  value={formData.longitude}
                  onChange={(e) => setFormData({ ...formData, longitude: parseFloat(e.target.value) || 0 })}
                  className="w-full p-2 rounded bg-surface-container border border-outline-variant/40 text-primary font-mono focus:outline-none focus:border-secondary"
                  required
                />
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-space-sm">
              <div>
                <label className="block text-on-surface-variant font-semibold mb-1">
                  Incident Type
                </label>
                <select
                  value={formData.incidentType}
                  onChange={(e) => setFormData({ ...formData, incidentType: e.target.value })}
                  className="w-full p-2 rounded bg-surface-container border border-outline-variant/40 text-primary font-semibold focus:outline-none focus:border-secondary"
                >
                  <option value="Tension Cracks & Minor Rockfall">Tension Cracks & Minor Rockfall</option>
                  <option value="Debris Flow / Mudslide">Debris Flow / Mudslide</option>
                  <option value="Rotational Slope Failure">Rotational Slope Failure</option>
                  <option value="Culvert Overtopping & Scour">Culvert Overtopping & Scour</option>
                  <option value="Road Subsidence / Sinking">Road Subsidence / Sinking</option>
                </select>
              </div>
              <div>
                <label className="block text-on-surface-variant font-semibold mb-1">
                  Severity Rating
                </label>
                <select
                  value={formData.severity}
                  onChange={(e) => setFormData({ ...formData, severity: e.target.value })}
                  className="w-full p-2 rounded bg-surface-container border border-outline-variant/40 text-primary font-semibold focus:outline-none focus:border-secondary"
                >
                  <option value="LOW">LOW (Monitoring only)</option>
                  <option value="MODERATE">MODERATE (Single lane impacted)</option>
                  <option value="HIGH">HIGH (Full blockage threatened)</option>
                  <option value="CRITICAL">CRITICAL (Immediate evacuation required)</option>
                </select>
              </div>
            </div>

            <div>
              <label className="block text-on-surface-variant font-semibold mb-1">
                Field Observations & Notes
              </label>
              <textarea
                rows={3}
                value={formData.comments}
                onChange={(e) => setFormData({ ...formData, comments: e.target.value })}
                className="w-full p-2 rounded bg-surface-container border border-outline-variant/40 text-primary focus:outline-none focus:border-secondary"
                required
              />
            </div>

            <div className="pt-2 flex items-center justify-between">
              <button
                type="submit"
                disabled={submitting}
                className="flex items-center gap-1.5 px-4 py-2 rounded-lg bg-secondary text-white font-bold text-xs shadow hover:bg-secondary/90 transition-all disabled:opacity-50"
              >
                <span className="material-symbols-outlined text-[16px]">send</span>
                <span>{submitting ? 'Submitting to Backend...' : 'Transmit Ground Truth Report'}</span>
              </button>

              <span className="text-[11px] text-on-surface-variant font-mono">
                Encrypted · Audited in SQLite
              </span>
            </div>

            {/* Receipt Alert */}
            {submissionReceipt && (
              <div
                className={`mt-space-sm p-space-sm rounded-lg border text-xs ${
                  submissionReceipt.success
                    ? 'bg-emerald-50 border-emerald-300 text-emerald-900'
                    : 'bg-red-50 border-red-300 text-red-900'
                }`}
              >
                <div className="font-bold flex items-center gap-1">
                  <span className="material-symbols-outlined text-[16px]">
                    {submissionReceipt.success ? 'check_circle' : 'error'}
                  </span>
                  <span>
                    {submissionReceipt.success
                      ? 'Report Successfully Submitted (HTTP 200 OK)'
                      : 'Submission Error'}
                  </span>
                </div>
                <div className="mt-1 font-mono text-[11px]">{submissionReceipt.detail}</div>
                <div className="text-[10px] text-on-surface-variant mt-0.5">
                  Timestamp: {submissionReceipt.timestamp}
                </div>
              </div>
            )}
          </form>
        </div>

        {/* Live Ingested Incidents Feed (5 cols) */}
        <div className="lg:col-span-5 bg-surface-container-lowest rounded-xl p-space-md shadow-sm border border-outline-variant/30 flex flex-col">
          <div className="flex items-center justify-between pb-space-xs mb-space-sm border-b border-outline-variant/20">
            <div className="font-bold text-sm text-primary flex items-center gap-1.5">
              <span className="material-symbols-outlined text-[18px] text-secondary">feed</span>
              <span>Live Ingested Ground Feed</span>
            </div>
            <span className="px-1.5 py-0.5 rounded bg-emerald-100 text-emerald-900 text-[10px] font-bold">
              {feedItems.length} VERIFIED
            </span>
          </div>

          <div className="space-y-space-sm overflow-y-auto max-h-[520px]">
            {feedItems.map((item) => (
              <div
                key={item.id}
                className="p-space-sm rounded-lg bg-surface-container-low border border-outline-variant/30 text-xs flex flex-col gap-1"
              >
                <div className="flex items-center justify-between">
                  <span className="font-mono text-secondary font-bold">{item.id}</span>
                  <span
                    className={`px-1.5 py-0.2 rounded font-bold text-[10px] ${
                      item.severity === 'HIGH'
                        ? 'bg-red-100 text-red-900'
                        : 'bg-amber-100 text-amber-900'
                    }`}
                  >
                    {item.severity}
                  </span>
                </div>

                <div className="font-bold text-primary">{item.location}</div>
                <div className="text-on-surface-variant">{item.type}</div>

                <div className="pt-1 mt-1 border-t border-outline-variant/20 flex items-center justify-between text-[10px] text-on-surface-variant font-mono">
                  <span>By: {item.reporter}</span>
                  <span>{item.timestamp}</span>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};
