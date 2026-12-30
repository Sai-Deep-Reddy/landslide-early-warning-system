/**
 * TerraSentinel NE India Landslide Early Warning System
 * Shared Application Controller (Zero Fabrication / Real Telemetry)
 */

'use strict';

// =============================================================================
// 1. CANONICAL GEOGRAPHY & REFERENCE DATA
// =============================================================================

const NE_INDIA_CENTER = [26.2, 92.9];
const NE_INDIA_DEFAULT_ZOOM = 6;

const NE_STATES = [
  {
    code: 'AR',
    name: 'Arunachal Pradesh',
    capital: 'Itanagar',
    center: [27.8, 94.6],
    bounds: [[26.6, 91.5], [29.5, 97.4]],
    districts: ['Papum Pare', 'Tawang', 'West Kameng', 'Lower Subansiri', 'Siang', 'Lohit'],
  },
  {
    code: 'AS',
    name: 'Assam',
    capital: 'Guwahati',
    center: [26.2, 92.8],
    bounds: [[24.1, 89.7], [27.9, 96.0]],
    districts: ['Kamrup Metropolitan', 'Dima Hasao', 'Cachar', 'Karbi Anglong', 'Dibrugarh', 'Sonitpur'],
  },
  {
    code: 'MN',
    name: 'Manipur',
    capital: 'Imphal',
    center: [24.7, 93.9],
    bounds: [[23.8, 93.0], [25.7, 94.8]],
    districts: ['Imphal West', 'Senapati', 'Tamenglong', 'Noney', 'Ukhrul', 'Churachandpur'],
  },
  {
    code: 'ML',
    name: 'Meghalaya',
    capital: 'Shillong',
    center: [25.5, 91.3],
    bounds: [[25.0, 89.8], [26.1, 92.8]],
    districts: ['East Khasi Hills', 'West Khasi Hills', 'Ri-Bhoi', 'Jaintia Hills', 'West Garo Hills'],
  },
  {
    code: 'MZ',
    name: 'Mizoram',
    capital: 'Aizawl',
    center: [23.2, 92.8],
    bounds: [[21.9, 92.2], [24.5, 93.4]],
    districts: ['Aizawl', 'Lunglei', 'Champhai', 'Kolasib', 'Serchhip', 'Lawngtlai'],
  },
  {
    code: 'NL',
    name: 'Nagaland',
    capital: 'Kohima',
    center: [26.1, 94.5],
    bounds: [[25.2, 93.3], [27.0, 95.3]],
    districts: ['Kohima', 'Chumukedima', 'Dimapur', 'Mokokchung', 'Wokha', 'Zunheboto'],
  },
  {
    code: 'SK',
    name: 'Sikkim',
    capital: 'Gangtok',
    center: [27.45, 88.5],
    bounds: [[27.05, 88.0], [28.15, 88.95]],
    districts: ['East Sikkim', 'North Sikkim', 'South Sikkim', 'West Sikkim', 'Pakyong', 'Soreng'],
  },
  {
    code: 'TR',
    name: 'Tripura',
    capital: 'Agartala',
    center: [23.8, 91.6],
    bounds: [[22.9, 91.1], [24.5, 92.3]],
    districts: ['West Tripura', 'Dhalai', 'North Tripura', 'Unakoti', 'Gomati', 'South Tripura'],
  },
];

const NE_LANDMARKS = [
  { id: 'likhuveer', name: 'Likhuveer (NH-10)', state: 'West Bengal', district: 'Kalimpong', lat: 27.081, lon: 88.432, corridor: 'NH-10', note: 'Active Teesta gorge slide zone' },
  { id: 'pagla-pahar', name: 'Pagla Pahar (NH-29)', state: 'Nagaland', district: 'Chumukedima', lat: 25.7901, lon: 93.8115, corridor: 'NH-29', note: 'Dimapur-Kohima sinking cut-slope' },
  { id: 'singtam', name: 'Singtam Corridor (NH-10)', state: 'Sikkim', district: 'East Sikkim', lat: 27.234, lon: 88.499, corridor: 'NH-10', note: 'Teesta river valley bridge corridor' },
  { id: 'jatinga', name: 'Jatinga Valley (NH-27)', state: 'Assam', district: 'Dima Hasao', lat: 25.1241, lon: 93.0428, corridor: 'NH-27', note: 'Barail hill railway & road pass' },
  { id: 'gangtok', name: 'Gangtok', state: 'Sikkim', district: 'East Sikkim', lat: 27.3389, lon: 88.6065, corridor: 'NH-10', note: 'Sikkim state capital reference' },
  { id: 'mangan', name: 'Mangan', state: 'Sikkim', district: 'North Sikkim', lat: 27.5054, lon: 88.5334, corridor: 'NH-310A', note: 'North Sikkim ridge reference' },
  { id: 'kalimpong', name: 'Kalimpong', state: 'West Bengal', district: 'Kalimpong', lat: 27.0667, lon: 88.4667, corridor: 'NH-10', note: 'Darjeeling-Sikkim gateway ridge' },
  { id: 'guwahati', name: 'Guwahati', state: 'Assam', district: 'Kamrup Metropolitan', lat: 26.1445, lon: 91.7362, corridor: 'NH-27', note: 'Assam regional command hub' },
  { id: 'shillong', name: 'Shillong', state: 'Meghalaya', district: 'East Khasi Hills', lat: 25.5788, lon: 91.8933, corridor: 'NH-06', note: 'Meghalaya plateau reference' },
  { id: 'aizawl', name: 'Aizawl', state: 'Mizoram', district: 'Aizawl', lat: 23.7271, lon: 92.7176, corridor: 'NH-54', note: 'Mizoram ridge reference' },
  { id: 'kohima', name: 'Kohima', state: 'Nagaland', district: 'Kohima', lat: 25.6751, lon: 94.1086, corridor: 'NH-29', note: 'Nagaland capital reference' },
  { id: 'imphal', name: 'Imphal', state: 'Manipur', district: 'Imphal West', lat: 24.8170, lon: 93.9368, corridor: 'NH-37', note: 'Manipur valley reference' },
  { id: 'agartala', name: 'Agartala', state: 'Tripura', district: 'West Tripura', lat: 23.8315, lon: 91.2868, corridor: 'NH-08', note: 'Tripura capital reference' },
  { id: 'itanagar', name: 'Itanagar', state: 'Arunachal Pradesh', district: 'Papum Pare', lat: 27.0844, lon: 93.6053, corridor: 'NH-13', note: 'Arunachal foothills reference' },
];

const NE_REFERENCE_STATIONS = window.TERRASENTINEL_NE_POINTS || [
  { station_id: 'STN_GANGTOK', name: 'Gangtok', state: 'Sikkim', district: 'East Sikkim', latitude: 27.3389, longitude: 88.6065 },
  { station_id: 'STN_MANGAN', name: 'Mangan', state: 'Sikkim', district: 'North Sikkim', latitude: 27.5054, longitude: 88.5334 },
  { station_id: 'STN_KALIMPONG', name: 'Kalimpong', state: 'West Bengal', district: 'Kalimpong', latitude: 27.0667, longitude: 88.4667 },
  { station_id: 'STN_GUWAHATI', name: 'Guwahati', state: 'Assam', district: 'Kamrup Metropolitan', latitude: 26.1445, longitude: 91.7362 },
  { station_id: 'STN_AGARTALA', name: 'Agartala', state: 'Tripura', district: 'West Tripura', latitude: 23.8315, longitude: 91.2868 },
  { station_id: 'STN_KOHIMA', name: 'Kohima', state: 'Nagaland', district: 'Kohima', latitude: 25.6751, longitude: 94.1086 },
  { station_id: 'STN_AIZAWL', name: 'Aizawl', state: 'Mizoram', district: 'Aizawl', latitude: 23.7271, longitude: 92.7176 },
  { station_id: 'STN_ITANAGAR', name: 'Itanagar', state: 'Arunachal Pradesh', district: 'Papum Pare', latitude: 27.0844, longitude: 93.6053 },
  { station_id: 'STN_SHILLONG', name: 'Shillong', state: 'Meghalaya', district: 'East Khasi Hills', latitude: 25.5788, longitude: 91.8933 },
  { station_id: 'STN_IMPHAL', name: 'Imphal', state: 'Manipur', district: 'Imphal West', latitude: 24.8170, longitude: 93.9368 },
];

const NE_CORRIDORS = [
  {
    id: 'NH-10',
    name: 'NH-10 (Sevoke – Likhuveer – Singtam – Gangtok)',
    states: 'West Bengal / Sikkim',
    midpoint: { latitude: 27.155, longitude: 88.472 },
    riskClass: 'HIGH',
    coords: [
      [26.883, 88.471],
      [26.981, 88.448],
      [27.081, 88.432], // Likhuveer
      [27.154, 88.463],
      [27.234, 88.499], // Singtam
      [27.295, 88.555],
      [27.3389, 88.6065], // Gangtok
    ],
  },
  {
    id: 'NH-29',
    name: 'NH-29 (Dimapur – Pagla Pahar – Kohima)',
    states: 'Nagaland',
    midpoint: { latitude: 25.7901, longitude: 93.8115 },
    riskClass: 'CRITICAL',
    coords: [
      [25.906, 93.727],
      [25.815, 93.782],
      [25.7901, 93.8115], // Pagla Pahar
      [25.741, 93.914],
      [25.702, 94.018],
      [25.6751, 94.1086], // Kohima
    ],
  },
  {
    id: 'NH-13',
    name: 'NH-13 (Bhalukpong – Bomdila – Itanagar Trans-Arunachal)',
    states: 'Arunachal Pradesh',
    midpoint: { latitude: 27.21, longitude: 92.98 },
    riskClass: 'HIGH',
    coords: [
      [27.012, 92.648],
      [27.265, 92.416],
      [27.350, 92.820],
      [27.210, 93.150],
      [27.0844, 93.6053], // Itanagar
    ],
  },
  {
    id: 'NH-06',
    name: 'NH-06 (Guwahati – Shillong – Jowai – Silchar)',
    states: 'Assam / Meghalaya',
    midpoint: { latitude: 25.49, longitude: 92.18 },
    riskClass: 'MODERATE',
    coords: [
      [26.1445, 91.7362], // Guwahati
      [25.905, 91.872],
      [25.5788, 91.8933], // Shillong
      [25.451, 92.201],
      [25.190, 92.430],
      [24.833, 92.779], // Silchar
    ],
  },
  {
    id: 'NH-54',
    name: 'NH-54 (Silchar – Kolasib – Aizawl – Lunglei)',
    states: 'Assam / Mizoram',
    midpoint: { latitude: 23.7271, longitude: 92.7176 },
    riskClass: 'HIGH',
    coords: [
      [24.833, 92.779],
      [24.225, 92.678],
      [23.7271, 92.7176], // Aizawl
      [23.310, 92.855],
      [22.888, 92.748], // Lunglei
    ],
  },
];

const EMERGENCY_SECTORS = [
  { id: 'SEC-SK-01', name: 'NH-10 Likhuveer Cut-Slope', state: 'West Bengal / Sikkim', corridor: 'NH-10', priority: 'P1', lat: 27.081, lon: 88.432, action: 'Clear debris chute, enforce single-lane convoy window' },
  { id: 'SEC-NL-01', name: 'NH-29 Pagla Pahar Sinking Zone', state: 'Nagaland', corridor: 'NH-29', priority: 'P1', lat: 25.7901, lon: 93.8115, action: 'Maintain drainage diversion & slope spotter watch' },
  { id: 'SEC-AS-01', name: 'Jatinga Valley Rail-Road Pass', state: 'Assam', corridor: 'NH-27', priority: 'P2', lat: 25.1241, lon: 93.0428, action: 'Inspect culvert capacity ahead of convective rain' },
  { id: 'SEC-SK-02', name: 'Singtam – Teesta Gorge Bridge Approach', state: 'Sikkim', corridor: 'NH-10', priority: 'P2', lat: 27.234, lon: 88.499, action: 'Monitor toe erosion & river stage telemetry' },
  { id: 'SEC-SK-03', name: 'Mangan North Sikkim Ridge', state: 'Sikkim', corridor: 'NH-310A', priority: 'P2', lat: 27.5054, lon: 88.5334, action: 'Keep earthmoving equipment staged at district depot' },
  { id: 'SEC-MZ-01', name: 'Aizawl Ridge NH-54 Approach', state: 'Mizoram', corridor: 'NH-54', priority: 'P3', lat: 23.7271, lon: 92.7176, action: 'Routine retaining-wall & storm-drain audit' },
  { id: 'SEC-ML-01', name: 'Shillong – Jowai NH-06 Plateau', state: 'Meghalaya', corridor: 'NH-06', priority: 'P3', lat: 25.5788, lon: 91.8933, action: 'Monitor plateau runoff & visibility alerts' },
];

const UI_STRINGS = {
  ENG: {
    overview: 'Overview Dashboard',
    liveGis: 'Live GIS Risk Map',
    env: 'Environmental Sensors',
    roads: 'Corridors & Highways',
    forecast: 'Weather-Linked Forecast',
    alerts: 'Early Warnings',
    reports: 'Field Incident Reports',
    emergency: 'Emergency Prioritisation',
    terrain: 'Satellite & DEM',
    status: 'Data Streams & Health',
    research: 'Research Workspace',
    searchPlaceholder: 'Search lat, lon, corridor (NH-29, NH-10), or place...',
  },
  HIN: {
    overview: 'अवलोकन डैशबोर्ड',
    liveGis: 'लाइव जीआईएस जोखिम मानचित्र',
    env: 'पर्यावरण सेंसर',
    roads: 'राजमार्ग एवं कॉरिडोर',
    forecast: 'मौसम पूर्वानुमान',
    alerts: 'प्रारंभिक चेतावनियाँ',
    reports: 'फील्ड घटना रिपोर्ट',
    emergency: 'आपातकालीन प्राथमिकता',
    terrain: 'सैटेलाइट एवं डीईएम',
    status: 'डेटा स्ट्रीम व स्वास्थ्य',
    research: 'अनुसंधान कार्यक्षेत्र',
    searchPlaceholder: 'अक्षांश, देशांतर, कॉरिडोर या स्थान खोजें...',
  },
  ASM: {
    overview: 'অৱলোকন ডেশ্ববৰ্ড',
    liveGis: 'লাইভ জিআইএছ বিপদ মানচিত্ৰ',
    env: 'পৰিৱেশ চেন্সৰ',
    roads: 'ঘাইপথ আৰু কৰিডৰ',
    forecast: 'বতৰৰ পূৰ্বাভাস',
    alerts: 'প্ৰাৰম্ভিক সতৰ্কবাণী',
    reports: 'ক্ষেত্ৰভিত্তিক প্ৰতিবেদন',
    emergency: 'জৰুৰীকালীন অগ্ৰাধিকাৰ',
    terrain: 'উপগ্ৰহ আৰু ডিইএম',
    status: 'ডেটা ষ্ট্ৰীম আৰু স্বাস্থ্য',
    research: 'গৱেষণা কৰ্মক্ষেত্ৰ',
    searchPlaceholder: 'অক্ষাংশ, দ্ৰাঘিমাংশ, কৰিডৰ বা ঠাই বিচাৰক...',
  },
  BEN: {
    overview: 'সংক্ষিপ্ত ড্যাশবোর্ড',
    liveGis: 'লাইভ জিআইএস ঝুঁকি মানচিত্র',
    env: 'পরিবেশগত সেন্সর',
    roads: 'সড়ক ও করিডোর',
    forecast: 'আবহাওয়ার পূর্বাভাস',
    alerts: 'প্রাথমিক সতর্কতা',
    reports: 'মাঠ পর্যায়ের প্রতিবেদন',
    emergency: 'জরুরি অগ্রাধিকার',
    terrain: 'স্যাটেলাইট ও ডিইএম',
    status: 'ডেটা স্ট্রিম ও স্বাস্থ্য',
    research: 'গবেষণা কর্মক্ষেত্র',
    searchPlaceholder: 'অক্ষাংশ, দ্রাঘিমাংশ, করিডোর বা স্থান খুঁজুন...',
  },
};

const LOCAL_REPORT_QUEUE_KEY = 'terrasentinel_local_report_queue_v1';

// Global runtime context for cross-control wiring (search/state/dock/notifications)
const APP_STATE = {
  activeMap: null,
  activeBasemaps: null,
  activeMapState: null,
  searchMarker: null,
  liveWeather: [],
  alertsSummary: [],
  backendOnline: false,
  openMeteoOnline: false,
  bhuvanWarned: false,
  onStateFilter: null,
  onDistrictFilter: null,
};

// =============================================================================
// 2. UTILITIES (SAFE ESCAPING, TOASTS, EXPORTS, RISK CLASSIFICATION)
// =============================================================================

function escapeHtml(value) {
  return String(value ?? '').replace(/[&<>"']/g, (ch) => ({
    '&': '&amp;',
    '<': '&lt;',
    '>': '&gt;',
    '"': '&quot;',
    "'": '&#39;',
  }[ch]));
}

function showToast(title, message, type = 'info') {
  // Support 2-arg calls: showToast('Saved', 'success')
  const validTypes = new Set(['info', 'success', 'warning', 'error']);
  let resolvedTitle = title;
  let resolvedMessage = message;
  let resolvedType = type;
  if (validTypes.has(message) && type === 'info') {
    resolvedType = message;
    resolvedMessage = title;
    resolvedTitle = message.toUpperCase();
  } else if (message == null) {
    resolvedMessage = '';
  }

  let container = document.querySelector('#toast-container');
  if (!container) {
    container = document.createElement('div');
    container.id = 'toast-container';
    container.className = 'fixed bottom-5 right-5 z-[9999] flex flex-col gap-2 pointer-events-none max-w-sm';
    document.body.appendChild(container);
  }

  const palette = {
    error: 'background:#fef2f2;color:#991b1b;border-color:#fca5a5;',
    warning: 'background:#fffbeb;color:#92400e;border-color:#fcd34d;',
    success: 'background:#ecfdf5;color:#065f46;border-color:#6ee7b7;',
    info: 'background:#f0f9ff;color:#0c4a6e;border-color:#7dd3fc;',
  };
  const iconMap = {
    error: 'error',
    warning: 'warning',
    success: 'check_circle',
    info: 'info',
  };

  const toast = document.createElement('div');
  toast.setAttribute('role', resolvedType === 'error' ? 'alert' : 'status');
  toast.style.cssText = `${palette[resolvedType] || palette.info}border-width:1px;border-style:solid;border-radius:10px;padding:12px 14px;box-shadow:0 10px 25px rgba(0,14,32,0.16);display:flex;align-items:flex-start;gap:10px;font-size:12px;pointer-events:auto;transition:opacity 0.25s,transform 0.25s;transform:translateY(8px);opacity:0;`;
  toast.innerHTML = `
    <span class="material-symbols-outlined" style="font-size:18px;line-height:1;flex-shrink:0;">${iconMap[resolvedType] || 'info'}</span>
    <div style="flex:1;min-width:0;">
      <div style="font-weight:700;font-size:11px;letter-spacing:0.04em;text-transform:uppercase;">${escapeHtml(resolvedTitle)}</div>
      ${resolvedMessage ? `<div style="margin-top:2px;line-height:1.35;opacity:0.95;">${escapeHtml(resolvedMessage)}</div>` : ''}
    </div>
    <button type="button" aria-label="Dismiss notification" style="background:none;border:0;color:inherit;cursor:pointer;opacity:0.65;font-size:14px;line-height:1;padding:0 2px;">&times;</button>
  `;
  toast.querySelector('button').addEventListener('click', () => toast.remove());
  container.appendChild(toast);

  requestAnimationFrame(() => {
    toast.style.transform = 'translateY(0)';
    toast.style.opacity = '1';
  });

  setTimeout(() => {
    toast.style.opacity = '0';
    toast.style.transform = 'translateY(8px)';
    setTimeout(() => toast.remove(), 260);
  }, 4800);
}

function classifyRainfallRisk(rain24hMm, rain72hMm = 0) {
  const r24 = Number(rain24hMm) || 0;
  const r72 = Number(rain72hMm) || 0;
  // Screening bands aligned with Himalayan empirical warning heuristics (informational only)
  if (r24 >= 65 || r72 >= 140) {
    return { level: 'CRITICAL', label: 'Critical Watch', color: '#ba1a1a', bg: '#ffdad6', text: '#93000a', score: 90 };
  }
  if (r24 >= 35 || r72 >= 80) {
    return { level: 'HIGH', label: 'High Screening', color: '#d97706', bg: '#fef3c7', text: '#92400e', score: 70 };
  }
  if (r24 >= 15 || r72 >= 35) {
    return { level: 'MODERATE', label: 'Moderate Rain', color: '#0094c8', bg: '#c4e7ff', text: '#004c69', score: 45 };
  }
  return { level: 'LOW', label: 'Low Rain', color: '#006a61', bg: '#d7f7f2', text: '#004d46', score: 18 };
}

function downloadBlob(content, filename, mimeType) {
  const blob = new Blob([content], { type: mimeType });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  setTimeout(() => {
    a.remove();
    URL.revokeObjectURL(url);
  }, 200);
}

function exportJson(data, filename) {
  downloadBlob(JSON.stringify(data, null, 2), filename, 'application/json;charset=utf-8');
  showToast('Export Ready', `Downloaded ${filename}`, 'success');
}

function exportCsv(rows, filename) {
  if (!Array.isArray(rows) || rows.length === 0) {
    showToast('Nothing to Export', 'No records available yet for CSV export.', 'warning');
    return;
  }
  const headers = Object.keys(rows[0]);
  const csvEsc = (v) => {
    const s = String(v ?? '');
    return /[",\n\r]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
  };
  const lines = [
    headers.join(','),
    ...rows.map((r) => headers.map((h) => csvEsc(r[h])).join(',')),
  ];
  downloadBlob(lines.join('\n'), filename, 'text/csv;charset=utf-8');
  showToast('CSV Exported', `Downloaded ${filename} (${rows.length} rows)`, 'success');
}

function formatIst(iso) {
  if (!iso) return 'Unknown';
  const d = new Date(iso);
  if (!Number.isFinite(d.getTime())) return String(iso);
  return `${d.toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', dateStyle: 'medium', timeStyle: 'short' })} IST`;
}

function readLocalReportQueue() {
  try {
    const raw = localStorage.getItem(LOCAL_REPORT_QUEUE_KEY);
    const parsed = raw ? JSON.parse(raw) : [];
    return Array.isArray(parsed) ? parsed : [];
  } catch (_) {
    return [];
  }
}

function saveLocalReportQueue(items) {
  try {
    localStorage.setItem(LOCAL_REPORT_QUEUE_KEY, JSON.stringify(items.slice(0, 50)));
  } catch (_) {}
}

function weatherCodeLabel(code) {
  const c = Number(code);
  if (c === 0) return 'Clear';
  if (c >= 1 && c <= 3) return 'Partly Cloudy';
  if (c >= 45 && c <= 48) return 'Fog';
  if (c >= 51 && c <= 57) return 'Drizzle';
  if (c >= 61 && c <= 65) return 'Rain';
  if (c >= 66 && c <= 67) return 'Freezing Rain';
  if (c >= 80 && c <= 82) return 'Rain Showers';
  if (c >= 95) return 'Thunderstorm';
  return 'Variable';
}

// =============================================================================
// 3. MAP BASEMAP FACTORY & SHARED CONTROLS
// =============================================================================

function createBasemaps() {
  const osm = L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
    maxZoom: 19,
    attribution: '&copy; OpenStreetMap contributors',
  });
  const satellite = L.tileLayer(
    'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
    {
      maxZoom: 19,
      attribution: 'Tiles &copy; Esri, Maxar, Earthstar Geographics',
    }
  );
  const topo = L.tileLayer('https://{s}.tile.opentopomap.org/{z}/{x}/{y}.png', {
    maxZoom: 17,
    attribution: '&copy; OpenTopoMap (CC-BY-SA), OpenStreetMap contributors, SRTM',
  });
  const dark = L.tileLayer('https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png', {
    maxZoom: 19,
    attribution: '&copy; OpenStreetMap &copy; CARTO',
  });
  return { osm, satellite, topo, dark };
}

function createBhuvanOverlay() {
  const layer = L.tileLayer.wms('https://bhuvan-vec1.nrsc.gov.in/bhuvan/wms', {
    layers: 'india3',
    format: 'image/png',
    transparent: true,
    opacity: 0.55,
    attribution: 'ISRO Bhuvan WMS (optional overlay)',
  });
  layer.on('tileerror', () => {
    if (!APP_STATE.bhuvanWarned) {
      APP_STATE.bhuvanWarned = true;
      showToast(
        'Bhuvan WMS Unavailable',
        'ISRO Bhuvan external WMS overlay did not return valid tiles. Base map remains active.',
        'warning'
      );
    }
  });
  return layer;
}

function createBaseMapInstance(mapEl, options = {}) {
  const center = options.center || NE_INDIA_CENTER;
  const zoom = options.zoom ?? NE_INDIA_DEFAULT_ZOOM;
  const basemaps = createBasemaps();
  const map = L.map(mapEl, {
    zoomControl: !options.zoomPosition,
    attributionControl: true,
    scrollWheelZoom: true,
  }).setView(center, zoom);
  if (options.zoomPosition) {
    L.control.zoom({ position: options.zoomPosition }).addTo(map);
  }

  const defaultBase = basemaps[options.defaultBasemap] || basemaps.osm;
  defaultBase.addTo(map);

  const state = {
    currentBase: defaultBase,
    measuring: false,
    measurePoints: [],
    measureLine: null,
    measureMarkers: [],
  };

  APP_STATE.activeMap = map;
  APP_STATE.activeBasemaps = basemaps;
  APP_STATE.activeMapState = state;

  setTimeout(() => map.invalidateSize(), 150);
  window.addEventListener('resize', () => map.invalidateSize());

  return { map, basemaps, state };
}

function setLayerGroupOpacity(layer, opacity) {
  if (!layer) return;
  if (typeof layer.setOpacity === 'function') {
    layer.setOpacity(opacity);
  } else if (typeof layer.eachLayer === 'function') {
    layer.eachLayer((child) => {
      if (typeof child.setStyle === 'function') {
        child.setStyle({ opacity, fillOpacity: Math.min(0.85, opacity) });
      } else if (typeof child.setOpacity === 'function') {
        child.setOpacity(opacity);
      }
    });
  }
}

function switchBasemap(map, basemaps, state, requestedKey) {
  const alias = {
    osm: 'osm',
    vector: 'osm',
    standard: 'osm',
    light: 'osm',
    sat: 'satellite',
    satellite: 'satellite',
    hybrid: 'satellite',
    'sat-hybrid': 'satellite',
    topo: 'topo',
    terrain: 'topo',
    dem: 'topo',
    dark: 'dark',
    carto: 'dark',
  };
  const key = alias[String(requestedKey || '').toLowerCase()] || 'osm';
  const next = basemaps[key];
  if (!next || next === state.currentBase) return key;
  if (state.currentBase) map.removeLayer(state.currentBase);
  next.addTo(map);
  if (typeof next.bringToBack === 'function') next.bringToBack();
  state.currentBase = next;
  return key;
}

function toggleMeasureTool(map, state, btn) {
  state.measuring = !state.measuring;
  const clearMeasure = () => {
    if (state.measureLine) {
      map.removeLayer(state.measureLine);
      state.measureLine = null;
    }
    state.measureMarkers.forEach((m) => map.removeLayer(m));
    state.measureMarkers = [];
    state.measurePoints = [];
  };

  if (btn) btn.setAttribute('aria-pressed', String(state.measuring));

  if (!state.measuring) {
    clearMeasure();
    map.getContainer().style.cursor = '';
    if (state._measureHandler) {
      map.off('click', state._measureHandler);
      state._measureHandler = null;
    }
    showToast('Measure Tool Off', 'Cleared distance ruler.', 'info');
    return;
  }

  clearMeasure();
  map.getContainer().style.cursor = 'crosshair';
  showToast('Measure Tool Active', 'Click points on the map to measure distance. Click tool again to clear.', 'info');

  state._measureHandler = (e) => {
    state.measurePoints.push(e.latlng);
    const dot = L.circleMarker(e.latlng, {
      radius: 4,
      color: '#000e20',
      weight: 2,
      fillColor: '#0094c8',
      fillOpacity: 1,
    }).addTo(map);
    state.measureMarkers.push(dot);

    if (state.measurePoints.length >= 2) {
      if (state.measureLine) map.removeLayer(state.measureLine);
      state.measureLine = L.polyline(state.measurePoints, {
        color: '#0094c8',
        weight: 3,
        dashArray: '6,5',
      }).addTo(map);

      let meters = 0;
      for (let i = 1; i < state.measurePoints.length; i++) {
        meters += map.distance(state.measurePoints[i - 1], state.measurePoints[i]);
      }
      const label = meters >= 1000 ? `${(meters / 1000).toFixed(2)} km` : `${Math.round(meters)} m`;
      dot.bindTooltip(label, { permanent: true, direction: 'top' }).openTooltip();
    }
  };
  map.on('click', state._measureHandler);
}

function bindMapControls(map, basemaps, state, overlayRegistry = {}, exportHandlers = {}) {
  // Basemap switch buttons
  const bmButtons = document.querySelectorAll('[data-basemap]');
  bmButtons.forEach((btn) => {
    btn.addEventListener('click', () => {
      const chosen = switchBasemap(map, basemaps, state, btn.getAttribute('data-basemap'));
      bmButtons.forEach((b) => {
        b.classList.remove('bg-primary', 'text-on-primary', 'font-bold', 'shadow-sm');
        b.setAttribute('aria-pressed', 'false');
      });
      btn.classList.add('bg-primary', 'text-on-primary', 'font-bold', 'shadow-sm');
      btn.setAttribute('aria-pressed', 'true');
      showToast('Basemap Updated', `Switched map view to ${chosen.toUpperCase()}.`, 'info');
    });
  });

  // Layer toggle checkboxes
  document.querySelectorAll('[data-layer]').forEach((input) => {
    const layerKey = input.getAttribute('data-layer');
    input.addEventListener('change', () => {
      const entry = overlayRegistry[layerKey];
      if (!entry) return;
      if (input.checked) {
        entry.addTo(map);
      } else {
        map.removeLayer(entry);
      }
    });
  });

  // Layer opacity sliders
  document.querySelectorAll('[data-layer-opacity]').forEach((slider) => {
    const layerKey = slider.getAttribute('data-layer-opacity');
    slider.addEventListener('input', () => {
      const entry = overlayRegistry[layerKey];
      if (!entry) return;
      const val = Number(slider.value);
      const opacity = val > 1 ? Math.max(0, Math.min(1, val / 100)) : Math.max(0, Math.min(1, val));
      setLayerGroupOpacity(entry, opacity);
    });
  });

  // Map action buttons (recenter, fullscreen, measure)
  document.querySelectorAll('[data-map-action]').forEach((btn) => {
    const action = btn.getAttribute('data-map-action');
    btn.addEventListener('click', () => {
      if (action === 'recenter') {
        map.setView(NE_INDIA_CENTER, NE_INDIA_DEFAULT_ZOOM);
      } else if (action === 'fullscreen') {
        const container = map.getContainer().parentElement || map.getContainer();
        if (!document.fullscreenElement) {
          container.requestFullscreen?.().catch(() => {
            showToast('Fullscreen Blocked', 'Browser blocked fullscreen mode.', 'warning');
          });
        } else {
          document.exitFullscreen?.();
        }
        setTimeout(() => map.invalidateSize(), 250);
      } else if (action === 'measure') {
        toggleMeasureTool(map, state, btn);
      }
    });
  });

  // Export buttons
  document.querySelectorAll('[data-export]').forEach((btn) => {
    const fmt = (btn.getAttribute('data-export') || '').toLowerCase();
    btn.addEventListener('click', () => {
      const fn = exportHandlers[fmt];
      if (typeof fn === 'function') {
        fn();
      } else {
        showToast('Export Unavailable', `No ${fmt.toUpperCase()} export handler configured for this view.`, 'warning');
      }
    });
  });
}

function getQueryParams() {
  const params = new URLSearchParams(window.location.search);
  const lat = parseFloat(params.get('lat'));
  const lon = parseFloat(params.get('lon') || params.get('lng'));
  const zoom = parseInt(params.get('zoom'), 10);
  const label = params.get('label') || '';
  return {
    hasCoords: Number.isFinite(lat) && Number.isFinite(lon),
    lat,
    lon,
    zoom: Number.isFinite(zoom) ? zoom : 12,
    label,
  };
}

function focusMapPoint(map, lat, lon, zoom = 12, label = '') {
  if (!map || !Number.isFinite(lat) || !Number.isFinite(lon)) return;
  map.setView([lat, lon], zoom);
  if (APP_STATE.searchMarker) {
    map.removeLayer(APP_STATE.searchMarker);
  }
  APP_STATE.searchMarker = L.marker([lat, lon]).addTo(map);
  if (label) {
    APP_STATE.searchMarker
      .bindPopup(`<strong>${escapeHtml(label)}</strong><br><span style="font-size:11px">${lat.toFixed(4)}°N, ${lon.toFixed(4)}°E</span>`)
      .openPopup();
  }
}

// =============================================================================
// 4. GLOBAL SHELL (NAV, STATUS, SEARCH, STATE/DISTRICT, LANG, BELL, DOCK)
// =============================================================================

function normalizeNavRoute(pathname) {
  const clean = (pathname || '/').toLowerCase();
  if (clean.includes('research-status')) return 'research-status';
  if (clean.includes('live-gis-map') || clean.includes('gis-map')) return 'live-gis-map';
  if (clean.includes('environmental')) return 'environmental-monitoring';
  if (clean.includes('road-infrastructure') || clean.includes('road')) return 'road-infrastructure';
  if (clean.includes('risk-forecast') || clean.includes('forecast')) return 'risk-forecast';
  if (clean.includes('alerts')) return 'alerts-notifications';
  if (clean.includes('field-reports') || clean.includes('reports')) return 'field-reports';
  if (clean.includes('emergency')) return 'emergency-prioritisation';
  if (clean.includes('satellite-terrain') || clean.includes('terrain')) return 'satellite-terrain';
  if (clean.includes('system-status')) return 'system-status';
  return 'overview';
}

function initNavigation() {
  const route = normalizeNavRoute(window.location.pathname);
  const pathToHref = {
    overview: '/index.html',
    'live-gis-map': '/live-gis-map.html',
    'environmental-monitoring': '/environmental-monitoring.html',
    'road-infrastructure': '/road-infrastructure.html',
    'risk-forecast': '/risk-forecast.html',
    'alerts-notifications': '/alerts-notifications.html',
    'field-reports': '/field-reports.html',
    'emergency-prioritisation': '/emergency-prioritisation.html',
    'satellite-terrain': '/satellite-terrain.html',
    'system-status': '/system-status.html',
    'research-status': '/research-status.html',
  };

  document.querySelectorAll('a[data-path]').forEach((link) => {
    const target = link.getAttribute('data-path');
    if (target && pathToHref[target]) {
      link.setAttribute('href', pathToHref[target]);
    }
    const isActive = target === route || (target === 'overview' && route === 'overview');
    if (isActive) {
      link.setAttribute('aria-current', 'page');
      link.classList.add('bg-surface-container-lowest', 'text-primary', 'font-semibold');
      link.classList.remove('text-on-primary-container');
    } else {
      link.removeAttribute('aria-current');
      link.classList.remove('bg-surface-container-lowest', 'text-primary', 'font-semibold');
    }
  });
}

function populateStateAndDistrictSelects() {
  const stateSel = document.querySelector('#global-state-select');
  const distSel = document.querySelector('#global-district-select');

  if (stateSel && stateSel.options.length <= 1) {
    if (stateSel.options.length === 0) {
      const allOpt = document.createElement('option');
      allOpt.value = '';
      allOpt.textContent = 'All 8 NE States';
      stateSel.appendChild(allOpt);
    }
    NE_STATES.forEach((st) => {
      const opt = document.createElement('option');
      opt.value = st.name;
      opt.textContent = st.name;
      stateSel.appendChild(opt);
    });
  }

  const refreshDistricts = (stateName) => {
    if (!distSel) return;
    distSel.innerHTML = '';
    const defaultOpt = document.createElement('option');
    defaultOpt.value = '';
    defaultOpt.textContent = stateName ? `All ${stateName} Districts` : 'All Districts';
    distSel.appendChild(defaultOpt);

    const states = stateName ? NE_STATES.filter((s) => s.name === stateName) : NE_STATES;
    states.forEach((st) => {
      st.districts.forEach((d) => {
        const opt = document.createElement('option');
        opt.value = d;
        opt.textContent = stateName ? d : `${d} (${st.code})`;
        distSel.appendChild(opt);
      });
    });
  };

  if (distSel && distSel.options.length <= 1) {
    refreshDistricts(stateSel ? stateSel.value : '');
  }

  if (stateSel) {
    stateSel.addEventListener('change', () => {
      const val = stateSel.value;
      refreshDistricts(val);
      const found = NE_STATES.find((s) => s.name.toLowerCase() === val.toLowerCase());
      if (APP_STATE.activeMap) {
        if (found) {
          APP_STATE.activeMap.fitBounds(found.bounds, { padding: [20, 20] });
        } else {
          APP_STATE.activeMap.setView(NE_INDIA_CENTER, NE_INDIA_DEFAULT_ZOOM);
        }
      }
      if (typeof APP_STATE.onStateFilter === 'function') {
        APP_STATE.onStateFilter(val);
      }
      window.dispatchEvent(new CustomEvent('ts:state-change', { detail: { state: val } }));
    });
  }

  if (distSel) {
    distSel.addEventListener('change', () => {
      const val = distSel.value;
      if (val && APP_STATE.activeMap) {
        const landmark = NE_LANDMARKS.find(
          (l) => l.district.toLowerCase() === val.toLowerCase() || l.name.toLowerCase().includes(val.toLowerCase())
        );
        if (landmark) {
          focusMapPoint(APP_STATE.activeMap, landmark.lat, landmark.lon, 11, `${landmark.name} (${landmark.district})`);
        }
      }
      if (typeof APP_STATE.onDistrictFilter === 'function') {
        APP_STATE.onDistrictFilter(val);
      }
      window.dispatchEvent(new CustomEvent('ts:district-change', { detail: { district: val } }));
    });
  }
}

function initGlobalSearch() {
  const input = document.querySelector('#global-search-input');
  if (!input) return;

  input.addEventListener('keydown', async (e) => {
    if (e.key !== 'Enter') return;
    e.preventDefault();
    const raw = input.value.trim();
    if (!raw) return;

    // 1. Parse lat, lon coordinates
    const coordMatch = raw.match(/^\s*(-?\d+(?:\.\d+)?)\s*[,;\s]\s*(-?\d+(?:\.\d+)?)\s*$/);
    if (coordMatch) {
      const lat = parseFloat(coordMatch[1]);
      const lon = parseFloat(coordMatch[2]);
      if (lat >= -90 && lat <= 90 && lon >= -180 && lon <= 180) {
        if (APP_STATE.activeMap) {
          focusMapPoint(APP_STATE.activeMap, lat, lon, 12, `Coordinates (${lat.toFixed(4)}, ${lon.toFixed(4)})`);
          showToast('Located Coordinates', `Centered map at ${lat.toFixed(4)}°N, ${lon.toFixed(4)}°E`, 'success');
        } else {
          window.location.href = `/live-gis-map.html?lat=${lat}&lon=${lon}&zoom=12&label=${encodeURIComponent(raw)}`;
        }
        return;
      }
    }

    const q = raw.toLowerCase();

    // 2. Match known landmarks / corridors
    const landmark = NE_LANDMARKS.find(
      (l) =>
        l.name.toLowerCase().includes(q) ||
        l.district.toLowerCase().includes(q) ||
        l.corridor.toLowerCase() === q
    );
    if (landmark) {
      if (APP_STATE.activeMap) {
        focusMapPoint(APP_STATE.activeMap, landmark.lat, landmark.lon, 12, landmark.name);
        showToast('Focused Landmark', `${landmark.name}, ${landmark.state}`, 'info');
      } else {
        window.location.href = `/live-gis-map.html?lat=${landmark.lat}&lon=${landmark.lon}&zoom=12&label=${encodeURIComponent(landmark.name)}`;
      }
      return;
    }

    // 3. Match NE state
    const st = NE_STATES.find((s) => s.name.toLowerCase().includes(q) || s.code.toLowerCase() === q);
    if (st) {
      if (APP_STATE.activeMap) {
        APP_STATE.activeMap.fitBounds(st.bounds, { padding: [20, 20] });
        showToast('State View', `Focused on ${st.name}`, 'info');
      } else {
        window.location.href = `/live-gis-map.html?lat=${st.center[0]}&lon=${st.center[1]}&zoom=8&label=${encodeURIComponent(st.name)}`;
      }
      return;
    }

    // 4. Fallback Nominatim geocoding (India bounded)
    try {
      showToast('Geocoding', `Searching "${raw}" via OpenStreetMap Nominatim...`, 'info');
      const url = `https://nominatim.openstreetmap.org/search?format=json&limit=1&countrycodes=in&q=${encodeURIComponent(raw)}`;
      const res = await fetch(url, { headers: { Accept: 'application/json' } });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const results = await res.json();
      if (Array.isArray(results) && results.length > 0) {
        const hit = results[0];
        const lat = parseFloat(hit.lat);
        const lon = parseFloat(hit.lon);
        const label = hit.display_name ? hit.display_name.split(',').slice(0, 2).join(', ') : raw;
        if (APP_STATE.activeMap) {
          focusMapPoint(APP_STATE.activeMap, lat, lon, 12, label);
          showToast('Location Found', label, 'success');
        } else {
          window.location.href = `/live-gis-map.html?lat=${lat}&lon=${lon}&zoom=12&label=${encodeURIComponent(label)}`;
        }
      } else {
        showToast('No Match', `Could not find "${raw}" in Northeast India.`, 'warning');
      }
    } catch (err) {
      showToast('Search Error', `Geocoding unavailable (${err.message}). Try "27.081, 88.432" or a highway like "NH-29".`, 'error');
    }
  });
}

function initLanguageSelector() {
  const select = document.querySelector('#lang-select');
  if (!select) return;

  const applyLang = (code) => {
    const dict = UI_STRINGS[code] || UI_STRINGS.ENG;
    const navMap = {
      overview: dict.overview,
      'live-gis-map': dict.liveGis,
      'environmental-monitoring': dict.env,
      'road-infrastructure': dict.roads,
      'risk-forecast': dict.forecast,
      'alerts-notifications': dict.alerts,
      'field-reports': dict.reports,
      'emergency-prioritisation': dict.emergency,
      'satellite-terrain': dict.terrain,
      'system-status': dict.status,
      'research-status': dict.research,
    };
    document.querySelectorAll('a[data-path]').forEach((a) => {
      const p = a.getAttribute('data-path');
      if (navMap[p]) {
        const labelSpan = a.querySelector('div span:last-child');
        if (labelSpan) labelSpan.textContent = navMap[p];
      }
    });
    const search = document.querySelector('#global-search-input');
    if (search) search.placeholder = dict.searchPlaceholder;
  };

  const saved = (() => {
    try { return localStorage.getItem('ts_lang') || 'ENG'; } catch (_) { return 'ENG'; }
  })();
  if (UI_STRINGS[saved]) {
    select.value = saved;
    applyLang(saved);
  }

  select.addEventListener('change', () => {
    const code = select.value;
    applyLang(code);
    try { localStorage.setItem('ts_lang', code); } catch (_) {}
  });
}

function initDockConsole() {
  const btn = document.querySelector('#btn-dock-console');
  if (!btn) return;
  const sidebar = document.querySelector('#sidebar-nav') || document.querySelector('aside.fixed.left-0');
  const mainWrap = sidebar ? sidebar.nextElementSibling : null;

  btn.addEventListener('click', () => {
    const collapsed = document.body.classList.toggle('ts-sidebar-collapsed');
    if (sidebar) {
      sidebar.style.width = collapsed ? '72px' : '';
      sidebar.querySelectorAll('a[data-path] div span:last-child, .ts-dock-hide').forEach((el) => {
        el.style.display = collapsed ? 'none' : '';
      });
    }
    if (mainWrap && mainWrap.classList.contains('pl-72')) {
      mainWrap.style.paddingLeft = collapsed ? '72px' : '';
    }
    btn.setAttribute('aria-expanded', String(!collapsed));
    setTimeout(() => {
      if (APP_STATE.activeMap) APP_STATE.activeMap.invalidateSize();
    }, 180);
  });
}

function renderNotificationsPopover(popover, items, backendAuthNote) {
  if (!popover) return;
  const rows = (items || []).slice(0, 6).map((item) => {
    const risk = classifyRainfallRisk(item.rain24h, item.rain72h);
    return `
      <div style="padding:8px 10px;border-bottom:1px solid #e5e8eb;display:flex;justify-content:space-between;gap:8px;align-items:flex-start;">
        <div>
          <div style="font-weight:600;font-size:12px;color:#000e20;">${escapeHtml(item.title)}</div>
          <div style="font-size:11px;color:#44474d;">${escapeHtml(item.summary)}</div>
        </div>
        <span style="font-size:9px;font-weight:700;padding:2px 6px;border-radius:4px;background:${risk.bg};color:${risk.text};white-space:nowrap;">${escapeHtml(item.level || risk.level)}</span>
      </div>
    `;
  }).join('');

  popover.innerHTML = `
    <div style="padding:10px 12px;border-bottom:1px solid #e0e3e6;display:flex;justify-content:space-between;align-items:center;">
      <strong style="font-size:11px;letter-spacing:0.05em;text-transform:uppercase;color:#000e20;">Live Screening Alerts</strong>
      <a href="/alerts-notifications.html" style="font-size:11px;color:#006a61;font-weight:600;text-decoration:none;">View all &rarr;</a>
    </div>
    <div style="max-height:280px;overflow-y:auto;">
      ${rows || '<div style="padding:14px;font-size:12px;color:#44474d;text-align:center;">No elevated rainfall thresholds detected.</div>'}
    </div>
    ${backendAuthNote ? `<div style="padding:8px 10px;background:#f1f4f7;font-size:10px;color:#44474d;">${escapeHtml(backendAuthNote)}</div>` : ''}
  `;
}

function initNotifications() {
  const bell = document.querySelector('#btn-notifications');
  if (!bell) return;
  let popover = document.querySelector('#notifications-popover');
  if (!popover) {
    popover = document.createElement('div');
    popover.id = 'notifications-popover';
    popover.hidden = true;
    popover.style.cssText = 'position:fixed;top:64px;right:18px;width:320px;max-width:calc(100vw - 24px);background:#fff;border:1px solid #c4c6cd;border-radius:10px;box-shadow:0 16px 36px rgba(0,14,32,0.18);z-index:9000;overflow:hidden;';
    document.body.appendChild(popover);
  }

  bell.addEventListener('click', (e) => {
    e.stopPropagation();
    const isHidden = popover.hidden;
    popover.hidden = !isHidden;
    bell.setAttribute('aria-expanded', String(isHidden));
  });

  document.addEventListener('click', (e) => {
    if (!popover.hidden && !popover.contains(e.target) && !bell.contains(e.target)) {
      popover.hidden = true;
      bell.setAttribute('aria-expanded', 'false');
    }
  });

  // Ensure bell is NEVER disabled
  bell.disabled = false;
  bell.removeAttribute('aria-disabled');
}

function initForceIngestButton() {
  const btn = document.querySelector('#btn-force-ingest');
  // Safety guard: never bind ingest lock/handler to notification bell
  if (!btn || btn.id === 'btn-notifications' || btn.querySelector('.material-symbols-outlined')?.textContent?.trim() === 'notifications') {
    return;
  }
  btn.addEventListener('click', async () => {
    const original = btn.innerHTML;
    btn.disabled = true;
    btn.innerHTML = '<span class="material-symbols-outlined text-[16px] animate-spin">sync</span><span>Syncing…</span>';
    try {
      await window.apiClient.triggerIngestionScan();
      showToast('Ingestion Triggered', 'Live telemetry scan started on backend.', 'success');
    } catch (err) {
      if (err && err.status === 403) {
        showToast(
          'Authentication Required',
          'Manual backend ingestion trigger requires authenticated operator access. Browser weather feeds refreshed via Open-Meteo instead.',
          'warning'
        );
      } else {
        showToast(
          'Backend Sync Unavailable',
          `Live backend ingest unreachable (${err.message}). Refreshing browser Open-Meteo telemetry.`,
          'warning'
        );
      }
      try {
        APP_STATE.liveWeather = await window.apiClient.fetchOpenMeteoBatch(NE_REFERENCE_STATIONS, { forceRefresh: true });
      } catch (_) {}
    } finally {
      btn.disabled = false;
      btn.innerHTML = original;
    }
  });
}

async function initGlobalSystemStatus() {
  const banner = document.querySelector('#system-status-banner');
  const liveIndicator = document.querySelector('.live-indicator');
  const connLabel = document.querySelector('#connection-label');
  const streamsCounter = document.querySelector('#streams-counter');
  const badge = document.querySelector('#notifications-badge');
  const popover = document.querySelector('#notifications-popover');

  const [statusRes, weatherRes] = await Promise.allSettled([
    window.apiClient.getSystemStatus(),
    window.apiClient.fetchOpenMeteoBatch(NE_REFERENCE_STATIONS),
  ]);

  const backendOk = statusRes.status === 'fulfilled';
  const weatherOk = weatherRes.status === 'fulfilled' && Array.isArray(weatherRes.value) && weatherRes.value.length > 0;
  APP_STATE.backendOnline = backendOk;
  APP_STATE.openMeteoOnline = weatherOk;
  if (weatherOk) APP_STATE.liveWeather = weatherRes.value;

  const statusData = backendOk ? statusRes.value : null;

  if (liveIndicator) {
    liveIndicator.classList.toggle('connected', backendOk || weatherOk);
    liveIndicator.classList.toggle('error', !backendOk && !weatherOk);
  }

  let statusText = 'OFFLINE';
  if (backendOk && weatherOk) {
    statusText = `API ONLINE · LIVE OPEN-METEO (${weatherRes.value.length} STATIONS)`;
  } else if (backendOk) {
    statusText = `API ONLINE · ${statusData.eligibility_status || 'SCREENING'}`;
  } else if (weatherOk) {
    statusText = `LIVE OPEN-METEO ACTIVE · BACKEND API DEGRADED`;
  } else {
    statusText = 'TELEMETRY UNREACHABLE';
  }

  if (connLabel) connLabel.textContent = statusText;
  if (banner) {
    if (backendOk && weatherOk) {
      banner.textContent = `MDoNER | SIH26001 · Backend Online · Live Open-Meteo Telemetry (${weatherRes.value.length} NE Stations) · Scientific Screening Only`;
    } else if (weatherOk) {
      banner.textContent = `MDoNER | SIH26001 · Live Open-Meteo Telemetry Active (${weatherRes.value.length} NE Stations) · Backend API Reconnecting`;
    } else if (backendOk) {
      banner.textContent = `MDoNER | SIH26001 · Backend API Online · Open-Meteo Direct Feed Unavailable`;
    } else {
      banner.textContent = `MDoNER | SIH26001 · Telemetry Feeds Currently Unavailable`;
    }
  }

  if (streamsCounter) {
    const activeCount = weatherOk ? weatherRes.value.length : 0;
    const totalCount = NE_REFERENCE_STATIONS.length;
    streamsCounter.textContent = weatherOk
      ? `LIVE MET: ${activeCount}/${totalCount}`
      : backendOk
        ? 'API: ONLINE'
        : 'STREAMS: 0';
  }

  // Compute real threshold notifications from Open-Meteo weather
  const alertItems = [];
  if (weatherOk) {
    weatherRes.value.forEach((st) => {
      const r24 = st.summary.rain_24h_fcst_mm;
      const r72 = st.summary.rain_72h_fcst_mm;
      const risk = classifyRainfallRisk(r24, r72);
      if (risk.level === 'CRITICAL' || risk.level === 'HIGH' || risk.level === 'MODERATE') {
        alertItems.push({
          title: `${st.name} (${st.state})`,
          summary: `24h fcst ${r24.toFixed(1)} mm · 72h fcst ${r72.toFixed(1)} mm`,
          level: risk.level,
          rain24h: r24,
          rain72h: r72,
        });
      }
    });
    alertItems.sort((a, b) => b.rain24h - a.rain24h);
  }
  APP_STATE.alertsSummary = alertItems;

  if (badge) {
    badge.textContent = String(alertItems.length);
    badge.style.display = alertItems.length > 0 ? '' : 'none';
  }
  if (popover) {
    renderNotificationsPopover(
      popover,
      alertItems,
      'Derived from live Open-Meteo rainfall forecasts. Official backend alerts require institutional auth.'
    );
  }
}

// =============================================================================
// 5. PAGE INITIALIZERS (ALL 10 PAGES)
// =============================================================================

async function initOverviewPage() {
  const mapEl = document.querySelector('#overview-leaflet-map');
  let map = null;
  let stationLayer = null;

  if (mapEl && window.L) {
    const instance = createBaseMapInstance(mapEl, { defaultBasemap: 'osm' });
    map = instance.map;
    stationLayer = L.layerGroup().addTo(map);
    bindMapControls(map, instance.basemaps, instance.state, { stations: stationLayer }, {
      csv: () => exportCsv(
        (APP_STATE.liveWeather || []).map((w) => ({
          station: w.name, state: w.state, lat: w.latitude, lon: w.longitude,
          temp_c: w.current.temperature_c, humidity_pct: w.current.humidity_pct,
          rain_24h_fcst_mm: w.summary.rain_24h_fcst_mm, rain_72h_fcst_mm: w.summary.rain_72h_fcst_mm,
        })),
        'terrasentinel-overview-stations.csv'
      ),
      geojson: () => exportJson({
        type: 'FeatureCollection',
        features: (APP_STATE.liveWeather || []).map((w) => ({
          type: 'Feature',
          geometry: { type: 'Point', coordinates: [w.longitude, w.latitude] },
          properties: { station_id: w.station_id, name: w.name, state: w.state, ...w.current, ...w.summary },
        })),
      }, 'terrasentinel-overview-stations.geojson'),
    });
  }

  const [regionsRes, alertsRes, feedbackRes, readinessRes, weatherRes] = await Promise.allSettled([
    window.apiClient.getRegions(),
    window.apiClient.getAlerts(),
    window.apiClient.getFeedbackList(),
    window.apiClient.getReadiness(),
    APP_STATE.liveWeather.length ? Promise.resolve(APP_STATE.liveWeather) : window.apiClient.fetchOpenMeteoBatch(NE_REFERENCE_STATIONS),
  ]);

  const regionsList = regionsRes.status === 'fulfilled'
    ? (regionsRes.value.regions || regionsRes.value.items || [])
    : NE_STATES.map((s) => ({ id: s.code, name: s.name, cohort: 'COHORT_A_PRIMARY_NER' }));

  const weatherList = weatherRes.status === 'fulfilled' ? weatherRes.value : [];
  if (weatherList.length) APP_STATE.liveWeather = weatherList;

  const elevatedCount = weatherList.filter((w) => {
    const r = classifyRainfallRisk(w.summary.rain_24h_fcst_mm, w.summary.rain_72h_fcst_mm);
    return r.level === 'CRITICAL' || r.level === 'HIGH';
  }).length;

  const elSectors = document.getElementById('metric-sectors');
  if (elSectors) elSectors.textContent = String(regionsList.length || 0);

  const elAlerts = document.getElementById('metric-alerts');
  if (elAlerts) {
    if (alertsRes.status === 'fulfilled') {
      const items = alertsRes.value.items || [];
      elAlerts.textContent = `${items.length} Active`;
    } else if (alertsRes.reason && alertsRes.reason.status === 403) {
      elAlerts.textContent = `${elevatedCount} Rain Watch`;
    } else {
      elAlerts.textContent = weatherList.length ? `${elevatedCount} Rain Watch` : 'Unavailable';
    }
  }

  const elReports = document.getElementById('metric-reports');
  if (elReports) {
    if (feedbackRes.status === 'fulfilled') {
      const items = feedbackRes.value.items || [];
      elReports.textContent = `${items.length} Reports`;
    } else {
      const queued = readLocalReportQueue().length;
      elReports.textContent = queued > 0 ? `${queued} Local Queue` : 'Auth Required';
    }
  }

  const elUptime = document.getElementById('metric-uptime');
  if (elUptime) {
    if (readinessRes.status === 'fulfilled') {
      elUptime.textContent = readinessRes.value.status || 'DEGRADED';
    } else if (weatherList.length > 0) {
      elUptime.textContent = 'MET LIVE';
    } else {
      elUptime.textContent = 'OFFLINE';
    }
  }

  // Render live Open-Meteo markers on overview map
  if (map && stationLayer && weatherList.length > 0) {
    stationLayer.clearLayers();
    weatherList.forEach((w) => {
      const risk = classifyRainfallRisk(w.summary.rain_24h_fcst_mm, w.summary.rain_72h_fcst_mm);
      L.circleMarker([w.latitude, w.longitude], {
        radius: 9,
        color: '#ffffff',
        weight: 2,
        fillColor: risk.color,
        fillOpacity: 0.9,
      })
        .bindPopup(`
          <div style="font-size:12px;min-width:190px;">
            <strong>${escapeHtml(w.name)}</strong> (${escapeHtml(w.state)})<br>
            <span style="display:inline-block;margin:3px 0;padding:1px 6px;border-radius:4px;background:${risk.bg};color:${risk.text};font-weight:700;font-size:10px;">${risk.label}</span><br>
            Temp: ${w.current.temperature_c ?? '—'} °C · RH: ${w.current.humidity_pct ?? '—'}%<br>
            24h Fcst Rain: <strong>${w.summary.rain_24h_fcst_mm.toFixed(1)} mm</strong><br>
            72h Fcst Rain: <strong>${w.summary.rain_72h_fcst_mm.toFixed(1)} mm</strong><br>
            <a href="/live-gis-map.html?lat=${w.latitude}&lon=${w.longitude}&zoom=11&label=${encodeURIComponent(w.name)}" style="color:#006a61;font-weight:600;">Focus on GIS &rarr;</a>
          </div>
        `)
        .addTo(stationLayer);
    });
  }

  // State severity breakdown driven by REAL 24h forecast rainfall (no hardcoded 50%)
  const stateList = document.getElementById('state-severity-list');
  if (stateList) {
    const byState = NE_STATES.map((st) => {
      const matches = weatherList.filter((w) => w.state === st.name);
      const maxRain = matches.length ? Math.max(...matches.map((m) => m.summary.rain_24h_fcst_mm)) : null;
      const risk = maxRain !== null ? classifyRainfallRisk(maxRain, 0) : null;
      const pct = maxRain !== null ? Math.min(100, Math.max(4, Math.round((maxRain / 80) * 100))) : 0;
      return { name: st.name, center: st.center, bounds: st.bounds, maxRain, risk, pct };
    });

    stateList.innerHTML = byState.map((s) => `
      <div class="flex items-center justify-between gap-2 py-1 text-[11px] font-label-code cursor-pointer hover:bg-surface-container-low rounded px-1" data-focus-state="${escapeHtml(s.name)}">
        <span class="w-36 shrink-0 whitespace-nowrap font-semibold text-primary">${escapeHtml(s.name)}</span>
        <div class="flex-1 h-2 bg-surface-container rounded overflow-hidden">
          <div class="h-full rounded" style="width:${s.pct}%;background:${s.risk ? s.risk.color : '#c4c6cd'};"></div>
        </div>
        <span class="w-16 text-right font-mono" style="color:${s.risk ? s.risk.color : '#74777d'};">${s.maxRain !== null ? `${s.maxRain.toFixed(1)} mm` : '—'}</span>
      </div>
    `).join('');

    stateList.querySelectorAll('[data-focus-state]').forEach((row) => {
      row.addEventListener('click', () => {
        const st = NE_STATES.find((x) => x.name === row.getAttribute('data-focus-state'));
        if (st && map) map.fitBounds(st.bounds, { padding: [18, 18] });
      });
    });
  }
}

async function initLiveGisMapPage() {
  const mapEl = document.querySelector('#gis-leaflet-map');
  if (!mapEl || !window.L) return;

  const qp = getQueryParams();
  const { map, basemaps, state } = createBaseMapInstance(mapEl, {
    center: qp.hasCoords ? [qp.lat, qp.lon] : NE_INDIA_CENTER,
    zoom: qp.hasCoords ? qp.zoom : NE_INDIA_DEFAULT_ZOOM,
    defaultBasemap: 'osm',
    zoomPosition: 'bottomright',
  });

  const liveRainLayer = L.layerGroup().addTo(map);
  const corridorsLayer = L.layerGroup().addTo(map);
  const postsLayer = L.layerGroup().addTo(map);
  const historicLayer = L.layerGroup().addTo(map);
  const bhuvanOverlay = createBhuvanOverlay();
  const ndemLayer = L.layerGroup();

  const overlayRegistry = {
    rainfall: liveRainLayer,
    heatmap: liveRainLayer,
    corridors: corridorsLayer,
    stations: postsLayer,
    sensors: postsLayer,
    historic: historicLayer,
    events: historicLayer,
    bhuvan: bhuvanOverlay,
    susceptibility: ndemLayer,
  };

  // Add Leaflet layer control with optional Bhuvan WMS overlay (never as base!)
  const layerControl = L.control.layers(
    {
      'OpenStreetMap': basemaps.osm,
      'Esri Satellite': basemaps.satellite,
      'OpenTopoMap': basemaps.topo,
      'CartoDB Dark': basemaps.dark,
    },
    {
      'Live Rainfall (Open-Meteo)': liveRainLayer,
      'Highway Corridors': corridorsLayer,
      'Reference Locations': postsLayer,
      'Historic Landslides (GSI)': historicLayer,
      'ISRO Bhuvan WMS (optional)': bhuvanOverlay,
    },
    { collapsed: true, position: 'topright' }
  ).addTo(map);

  let weatherData = [];
  let historicCount = 0;

  bindMapControls(map, basemaps, state, overlayRegistry, {
    geojson: () => exportJson({
      type: 'FeatureCollection',
      features: weatherData.map((w) => ({
        type: 'Feature',
        geometry: { type: 'Point', coordinates: [w.longitude, w.latitude] },
        properties: { name: w.name, state: w.state, source: w.source, ...w.current, ...w.summary },
      })),
    }, 'terrasentinel-live-gis.geojson'),
    csv: () => exportCsv(
      weatherData.map((w) => ({
        station: w.name, state: w.state, lat: w.latitude, lon: w.longitude,
        rain_24h_fcst_mm: w.summary.rain_24h_fcst_mm, rain_72h_fcst_mm: w.summary.rain_72h_fcst_mm,
        soil_moisture_0_7: w.current.soil_moisture_0_7, temp_c: w.current.temperature_c,
      })),
      'terrasentinel-live-gis.csv'
    ),
  });

  // Draw corridor lines
  NE_CORRIDORS.forEach((c) => {
    const color = c.riskClass === 'CRITICAL' ? '#ba1a1a' : c.riskClass === 'HIGH' ? '#d97706' : '#006a61';
    L.polyline(c.coords, { color, weight: 3.5, opacity: 0.85 })
      .bindPopup(`<strong>${escapeHtml(c.id)}</strong><br>${escapeHtml(c.name)}<br><span style="font-size:11px;">States: ${escapeHtml(c.states)}</span>`)
      .addTo(corridorsLayer);
  });

  // Query param focused pin
  if (qp.hasCoords) {
    focusMapPoint(map, qp.lat, qp.lon, qp.zoom, qp.label || 'Selected Location');
  }

  // Fetch live Open-Meteo rainfall & backend GIS datasets in parallel
  const [weatherRes, postsRes, gsiRes, metaRes] = await Promise.allSettled([
    APP_STATE.liveWeather.length ? Promise.resolve(APP_STATE.liveWeather) : window.apiClient.fetchOpenMeteoBatch(NE_REFERENCE_STATIONS),
    window.apiClient.getMonitoringStations(),
    window.apiClient.getGsiGeoJson(3000),
    window.apiClient.getSusceptibilityMetadata(),
  ]);

  if (weatherRes.status === 'fulfilled') {
    weatherData = weatherRes.value;
    APP_STATE.liveWeather = weatherData;
    weatherData.forEach((w) => {
      const risk = classifyRainfallRisk(w.summary.rain_24h_fcst_mm, w.summary.rain_72h_fcst_mm);
      L.circle([w.latitude, w.longitude], {
        radius: 18000 + Math.min(45000, w.summary.rain_24h_fcst_mm * 550),
        color: risk.color,
        weight: 1.5,
        fillColor: risk.color,
        fillOpacity: 0.25,
      }).addTo(liveRainLayer);

      L.circleMarker([w.latitude, w.longitude], {
        radius: 7,
        color: '#fff',
        weight: 1.8,
        fillColor: risk.color,
        fillOpacity: 0.95,
      })
        .bindPopup(`
          <div style="font-size:12px;min-width:210px;">
            <strong>${escapeHtml(w.name)}</strong> · ${escapeHtml(w.state)}<br>
            <span style="display:inline-block;margin:3px 0;padding:1px 6px;border-radius:4px;background:${risk.bg};color:${risk.text};font-size:10px;font-weight:700;">${risk.label}</span><br>
            24h Fcst Rain: <strong>${w.summary.rain_24h_fcst_mm.toFixed(1)} mm</strong><br>
            72h Fcst Rain: <strong>${w.summary.rain_72h_fcst_mm.toFixed(1)} mm</strong><br>
            Soil Moisture (0–7cm): ${w.current.soil_moisture_0_7 !== null ? `${(w.current.soil_moisture_0_7 * 100).toFixed(1)}%` : '—'}<br>
            Temp: ${w.current.temperature_c ?? '—'} °C · Wind: ${w.current.wind_speed_kmh ?? '—'} km/h<br>
            <span style="font-size:10px;color:#64748b;">Source: Open-Meteo Live Forecast</span>
          </div>
        `)
        .addTo(postsLayer);
    });
  }

  // Merge backend monitoring posts if available
  if (postsRes.status === 'fulfilled' && Array.isArray(postsRes.value?.features)) {
    postsRes.value.features.forEach((f) => {
      const c = f.geometry?.coordinates;
      if (!c || c.length < 2) return;
      const p = f.properties || {};
      L.marker([c[1], c[0]], {
        icon: L.divIcon({
          className: '',
          html: '<div style="width:10px;height:10px;background:#006a61;border:2px solid #fff;transform:rotate(45deg);box-shadow:0 1px 4px rgba(0,0,0,0.4);"></div>',
          iconSize: [10, 10],
        }),
      })
        .bindPopup(`<strong>${escapeHtml(p.name || p.station_id)}</strong><br>${escapeHtml(p.district || '')}, ${escapeHtml(p.state || '')}<br><span style="font-size:10px;">${escapeHtml(p.type || 'Reference Location')}</span>`)
        .addTo(postsLayer);
    });
  }

  // Historic GSI landslides (rendered on canvas for performance)
  if (gsiRes.status === 'fulfilled' && Array.isArray(gsiRes.value?.features)) {
    const renderer = L.canvas({ padding: 0.5 });
    historicCount = gsiRes.value.features.length;
    gsiRes.value.features.forEach((f) => {
      const c = f.geometry?.coordinates;
      if (!c || c.length < 2) return;
      const p = f.properties || {};
      L.circleMarker([c[1], c[0]], {
        renderer,
        radius: 3.5,
        color: '#9a3412',
        weight: 0.8,
        fillColor: '#f97316',
        fillOpacity: 0.78,
      })
        .bindPopup(`<strong>${escapeHtml(p.SLIDE_NAME || p.SLIDE_NO || 'Historic Landslide')}</strong><br>State: ${escapeHtml(p.STATE || '—')}<br>District: ${escapeHtml(p.DISTRICT || '—')}<br>Source: GSI Bharat Atlas`)
        .addTo(historicLayer);
    });
  } else {
    map.removeLayer(historicLayer);
  }

  // Optional NDEM live WMS susceptibility tiles if backend reports available
  if (metaRes.status === 'fulfilled' && metaRes.value?.status === 'available' && Array.isArray(metaRes.value.layers)) {
    metaRes.value.layers.slice(0, 3).forEach((item) => {
      const url = `/api/susceptibility/tiles/{z}/{x}/{y}.png?layer=${encodeURIComponent(item.layer)}`;
      L.tileLayer(url, { maxZoom: 18, opacity: 0.55, attribution: 'NDEM Susceptibility' }).addTo(ndemLayer);
    });
    layerControl.addOverlay(ndemLayer, 'NDEM Susceptibility (live WMS)');
  }

  // Update optional GIS summary indicator if present
  const statusEl = document.querySelector('#gis-layer-status');
  if (statusEl) {
    statusEl.textContent = `Live Open-Meteo: ${weatherData.length} stations · Historic events: ${historicCount}`;
  }
}

async function initRoadInfrastructurePage() {
  const mapEl = document.querySelector('#road-leaflet-map');
  let map = null;
  let corridorLayer = null;

  if (mapEl && window.L) {
    const instance = createBaseMapInstance(mapEl, { defaultBasemap: 'osm' });
    map = instance.map;
    corridorLayer = L.layerGroup().addTo(map);
    bindMapControls(map, instance.basemaps, instance.state, { corridors: corridorLayer }, {
      geojson: () => exportJson({
        type: 'FeatureCollection',
        features: NE_CORRIDORS.map((c) => ({
          type: 'Feature',
          geometry: { type: 'LineString', coordinates: c.coords.map(([la, lo]) => [lo, la]) },
          properties: { id: c.id, name: c.name, states: c.states, riskClass: c.riskClass },
        })),
      }, 'terrasentinel-corridors.geojson'),
      csv: () => exportCsv(
        NE_CORRIDORS.map((c) => ({ id: c.id, name: c.name, states: c.states, risk: c.riskClass })),
        'terrasentinel-corridors.csv'
      ),
    });
  }

  // Fetch live Open-Meteo weather at each corridor midpoint
  let corridorWeather = [];
  try {
    corridorWeather = await window.apiClient.fetchOpenMeteoBatch(
      NE_CORRIDORS.map((c) => ({
        station_id: c.id,
        name: c.name,
        latitude: c.midpoint.latitude,
        longitude: c.midpoint.longitude,
      }))
    );
  } catch (_) {}

  if (map && corridorLayer) {
    NE_CORRIDORS.forEach((c, idx) => {
      const wx = corridorWeather[idx];
      const rain24 = wx ? wx.summary.rain_24h_fcst_mm : null;
      const risk = rain24 !== null ? classifyRainfallRisk(rain24, wx.summary.rain_72h_fcst_mm) : null;
      const color = risk
        ? risk.color
        : c.riskClass === 'CRITICAL' ? '#ba1a1a' : c.riskClass === 'HIGH' ? '#d97706' : '#006a61';

      const line = L.polyline(c.coords, { color, weight: 5, opacity: 0.9 }).addTo(corridorLayer);
      line.bindPopup(`
        <div style="font-size:12px;min-width:210px;">
          <strong>${escapeHtml(c.id)}</strong> · ${escapeHtml(c.states)}<br>
          ${escapeHtml(c.name)}<br>
          ${wx ? `Midpoint 24h Fcst Rain: <strong>${wx.summary.rain_24h_fcst_mm.toFixed(1)} mm</strong><br>Temp: ${wx.current.temperature_c ?? '—'} °C · Wind: ${wx.current.wind_speed_kmh ?? '—'} km/h<br>Weather: ${weatherCodeLabel(wx.current.weather_code)}` : 'Live weather unavailable'}
        </div>
      `);

      L.circleMarker([c.midpoint.latitude, c.midpoint.longitude], {
        radius: 6, color: '#fff', weight: 2, fillColor: color, fillOpacity: 1,
      }).bindTooltip(`${c.id}${rain24 !== null ? ` · ${rain24.toFixed(1)}mm/24h` : ''}`).addTo(corridorLayer);
    });
  }

  // Clickable corridor list items pan the map
  document.querySelectorAll('[data-corridor-id]').forEach((el) => {
    el.addEventListener('click', () => {
      const id = el.getAttribute('data-corridor-id');
      const found = NE_CORRIDORS.find((c) => c.id === id);
      if (found && map) {
        map.fitBounds(found.coords, { padding: [30, 30] });
      }
    });
  });

  // Update optional corridor live weather container
  const listEl = document.querySelector('#corridor-weather-list');
  if (listEl && corridorWeather.length > 0) {
    listEl.innerHTML = NE_CORRIDORS.map((c, idx) => {
      const wx = corridorWeather[idx];
      const risk = classifyRainfallRisk(wx.summary.rain_24h_fcst_mm, wx.summary.rain_72h_fcst_mm);
      return `
        <button type="button" data-corridor-pan="${escapeHtml(c.id)}" class="w-full text-left p-2.5 rounded-lg bg-surface-container-low hover:bg-surface-container transition-colors flex items-center justify-between gap-2">
          <div>
            <div class="font-bold text-primary text-xs">${escapeHtml(c.id)} · ${escapeHtml(c.states)}</div>
            <div class="text-[11px] text-on-surface-variant">${escapeHtml(c.name)}</div>
          </div>
          <div class="text-right shrink-0">
            <div class="font-mono text-xs font-bold" style="color:${risk.color};">${wx.summary.rain_24h_fcst_mm.toFixed(1)} mm</div>
            <div class="text-[10px] text-on-surface-variant">24h fcst</div>
          </div>
        </button>
      `;
    }).join('');
    listEl.querySelectorAll('[data-corridor-pan]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const c = NE_CORRIDORS.find((x) => x.id === btn.getAttribute('data-corridor-pan'));
        if (c && map) map.fitBounds(c.coords, { padding: [30, 30] });
      });
    });
  }
}

function drawForecastChart(container, weatherData, stepHours) {
  if (!container) return;
  const isCanvas = container.tagName && container.tagName.toLowerCase() === 'canvas';
  const rows = weatherData.map((w) => {
    const idx = Math.min(Math.max(0, Math.round(stepHours)), (w.hourly.precipitation.length || 1) - 1);
    const cum = w.hourly.precipitation.slice(0, idx + 1).reduce((s, v) => s + (Number.isFinite(v) ? v : 0), 0);
    return { name: w.name, value: Math.round(cum * 10) / 10, color: classifyRainfallRisk(cum, cum).color };
  }).sort((a, b) => b.value - a.value);

  const maxVal = Math.max(10, ...rows.map((r) => r.value));

  if (isCanvas) {
    const ctx = container.getContext('2d');
    if (!ctx) return;
    const width = container.width || container.clientWidth || 640;
    const height = container.height || 220;
    if (container.width !== width) container.width = width;
    if (container.height !== height) container.height = height;

    ctx.clearRect(0, 0, width, height);
    ctx.fillStyle = '#f8fafc';
    ctx.fillRect(0, 0, width, height);

    const padL = 42;
    const padR = 16;
    const padT = 22;
    const padB = 46;
    const plotW = width - padL - padR;
    const plotH = height - padT - padB;
    const barW = Math.max(12, Math.floor(plotW / Math.max(1, rows.length)) - 10);

    ctx.strokeStyle = '#cbd5e1';
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(padL, padT);
    ctx.lineTo(padL, padT + plotH);
    ctx.lineTo(padL + plotW, padT + plotH);
    ctx.stroke();

    ctx.fillStyle = '#475569';
    ctx.font = '10px Inter, sans-serif';
    ctx.fillText(`${maxVal.toFixed(0)} mm`, 4, padT + 6);
    ctx.fillText('0 mm', 14, padT + plotH);

    rows.forEach((r, i) => {
      const x = padL + i * (plotW / rows.length) + 5;
      const h = Math.max(2, (r.value / maxVal) * plotH);
      const y = padT + plotH - h;
      ctx.fillStyle = r.color;
      ctx.fillRect(x, y, barW, h);

      ctx.fillStyle = '#0f172a';
      ctx.font = '10px JetBrains Mono, monospace';
      ctx.fillText(r.value.toFixed(1), x, Math.max(12, y - 4));

      ctx.fillStyle = '#334155';
      ctx.font = '10px Inter, sans-serif';
      ctx.save();
      ctx.translate(x + barW / 2, padT + plotH + 10);
      ctx.rotate(-0.35);
      ctx.textAlign = 'center';
      ctx.fillText(r.name.slice(0, 10), 0, 8);
      ctx.restore();
    });
    return;
  }

  // Fallback SVG bar chart inside div container
  container.innerHTML = rows.map((r) => {
    const pct = Math.min(100, Math.max(2, (r.value / maxVal) * 100));
    return `
      <div class="flex items-center gap-2 text-xs py-1">
        <span class="w-24 truncate font-medium text-primary">${escapeHtml(r.name)}</span>
        <div class="flex-1 h-2.5 bg-surface-container rounded overflow-hidden">
          <div class="h-full rounded" style="width:${pct}%;background:${r.color};"></div>
        </div>
        <span class="w-16 text-right font-mono font-semibold" style="color:${r.color};">${r.value.toFixed(1)} mm</span>
      </div>
    `;
  }).join('');
}

async function initRiskForecastPage() {
  const mapEl = document.querySelector('#forecast-leaflet-map');
  const slider = document.querySelector('#time-slider');
  const stepLabel = document.querySelector('#forecast-step-label');
  const chartTarget = document.querySelector('#forecast-chart-canvas') || document.querySelector('#forecast-chart');
  const refreshBtn = document.querySelector('#btn-refresh-forecast');

  let map = null;
  let forecastLayer = null;
  let weatherData = [];

  if (mapEl && window.L) {
    const instance = createBaseMapInstance(mapEl, { defaultBasemap: 'osm' });
    map = instance.map;
    forecastLayer = L.layerGroup().addTo(map);
    bindMapControls(map, instance.basemaps, instance.state, { forecast: forecastLayer }, {
      csv: () => exportCsv(
        weatherData.map((w) => ({
          station: w.name, state: w.state, lat: w.latitude, lon: w.longitude,
          rain_24h_fcst_mm: w.summary.rain_24h_fcst_mm, rain_48h_fcst_mm: w.summary.rain_48h_fcst_mm,
          rain_72h_fcst_mm: w.summary.rain_72h_fcst_mm, peak_hourly_mm: w.summary.peak_hourly_mm,
        })),
        'terrasentinel-72h-forecast.csv'
      ),
      json: () => exportJson(weatherData, 'terrasentinel-72h-forecast.json'),
    });
  }

  const renderStep = (hoursRaw) => {
    const hours = Math.max(0, Math.min(72, parseInt(hoursRaw, 10) || 0));
    if (stepLabel) stepLabel.textContent = `T+${hours}h`;
    if (slider) slider.value = String(hours);

    if (map && forecastLayer) {
      forecastLayer.clearLayers();
      weatherData.forEach((w) => {
        const idx = Math.min(hours, Math.max(0, w.hourly.precipitation.length - 1));
        const cumRain = w.hourly.precipitation.slice(0, idx + 1).reduce((s, v) => s + (Number.isFinite(v) ? v : 0), 0);
        const hrRain = Number.isFinite(w.hourly.precipitation[idx]) ? w.hourly.precipitation[idx] : 0;
        const sm = Number.isFinite(w.hourly.soil_moisture_0_7cm?.[idx])
          ? w.hourly.soil_moisture_0_7cm[idx]
          : w.hourly.soil_moisture_0_to_7cm?.[idx];
        const risk = classifyRainfallRisk(cumRain, cumRain);

        L.circle([w.latitude, w.longitude], {
          radius: 16000 + Math.min(50000, cumRain * 500),
          color: risk.color,
          weight: 2,
          fillColor: risk.color,
          fillOpacity: 0.35,
        })
          .bindPopup(`
            <div style="font-size:12px;min-width:195px;">
              <strong>${escapeHtml(w.name)}</strong> (${escapeHtml(w.state)})<br>
              Horizon: <strong>T+${hours}h</strong><br>
              Cumulative Rain: <strong>${cumRain.toFixed(1)} mm</strong><br>
              Hourly Rate: ${hrRain.toFixed(1)} mm/h<br>
              Soil Moisture (0–7cm): ${Number.isFinite(sm) ? `${(sm * 100).toFixed(1)}%` : '—'}<br>
              <span style="font-size:10px;color:#64748b;">Open-Meteo live 72h ensemble blend</span>
            </div>
          `)
          .addTo(forecastLayer);

        L.circleMarker([w.latitude, w.longitude], {
          radius: 5,
          color: '#fff',
          weight: 1.5,
          fillColor: risk.color,
          fillOpacity: 1,
        }).bindTooltip(`${w.name}: ${cumRain.toFixed(1)}mm`).addTo(forecastLayer);
      });
    }

    drawForecastChart(chartTarget, weatherData, hours);
  };

  const loadForecast = async (forceRefresh = false) => {
    try {
      weatherData = await window.apiClient.fetchOpenMeteoBatch(NE_REFERENCE_STATIONS, { forceRefresh });
      APP_STATE.liveWeather = weatherData;
      renderStep(slider ? slider.value : 24);
      if (forceRefresh) {
        showToast('Forecast Refreshed', 'Loaded live 72h Open-Meteo rainfall & soil moisture.', 'success');
      }
    } catch (err) {
      showToast('Forecast Error', `Open-Meteo request failed: ${err.message}`, 'error');
    }
  };

  if (slider) {
    slider.addEventListener('input', () => renderStep(slider.value));
  }

  document.querySelectorAll('[data-forecast-step]').forEach((btn) => {
    btn.addEventListener('click', () => {
      const hrs = btn.getAttribute('data-forecast-step');
      renderStep(hrs);
    });
  });

  if (refreshBtn) {
    refreshBtn.addEventListener('click', async () => {
      refreshBtn.disabled = true;
      await loadForecast(true);
      refreshBtn.disabled = false;
    });
  }

  await loadForecast(false);
}

async function initEnvironmentalPage() {
  const mapEl = document.querySelector('#env-leaflet-map');
  let map = null;
  let sensorLayer = null;
  let weatherData = [];

  if (mapEl && window.L) {
    const instance = createBaseMapInstance(mapEl, { defaultBasemap: 'osm' });
    map = instance.map;
    sensorLayer = L.layerGroup().addTo(map);
    bindMapControls(map, instance.basemaps, instance.state, { sensors: sensorLayer }, {
      csv: () => exportCsv(
        weatherData.map((w) => ({
          station: w.name, state: w.state, temp_c: w.current.temperature_c,
          humidity_pct: w.current.humidity_pct, wind_kmh: w.current.wind_speed_kmh,
          precip_now_mm: w.current.precipitation_mm, rain_24h_fcst_mm: w.summary.rain_24h_fcst_mm,
          soil_moisture_0_7: w.current.soil_moisture_0_7,
        })),
        'terrasentinel-environmental-telemetry.csv'
      ),
    });
  }

  try {
    weatherData = APP_STATE.liveWeather.length
      ? APP_STATE.liveWeather
      : await window.apiClient.fetchOpenMeteoBatch(NE_REFERENCE_STATIONS);
    APP_STATE.liveWeather = weatherData;
  } catch (err) {
    showToast('Telemetry Error', `Unable to load Open-Meteo telemetry: ${err.message}`, 'warning');
  }

  if (map && sensorLayer && weatherData.length > 0) {
    weatherData.forEach((w) => {
      const risk = classifyRainfallRisk(w.summary.rain_24h_fcst_mm, w.summary.rain_72h_fcst_mm);
      L.circleMarker([w.latitude, w.longitude], {
        radius: 9,
        color: '#fff',
        weight: 2,
        fillColor: risk.color,
        fillOpacity: 0.9,
      })
        .bindPopup(`
          <div style="font-size:12px;min-width:200px;">
            <strong>${escapeHtml(w.name)}</strong> (${escapeHtml(w.state)})<br>
            Temp: <strong>${w.current.temperature_c ?? '—'} °C</strong> · RH: <strong>${w.current.humidity_pct ?? '—'}%</strong><br>
            Wind: ${w.current.wind_speed_kmh ?? '—'} km/h<br>
            Soil Moisture (0–7cm): ${w.current.soil_moisture_0_7 !== null ? `${(w.current.soil_moisture_0_7 * 100).toFixed(1)}%` : '—'}<br>
            Soil Moisture (7–28cm): ${w.current.soil_moisture_7_28 !== null ? `${(w.current.soil_moisture_7_28 * 100).toFixed(1)}%` : '—'}<br>
            24h Fcst Rain: ${w.summary.rain_24h_fcst_mm.toFixed(1)} mm<br>
            <span style="font-size:10px;color:#64748b;">Open-Meteo live meteorological grid</span>
          </div>
        `)
        .addTo(sensorLayer);
    });
  }
}

async function initAlertsNotificationsPage() {
  const feed = document.querySelector('#alerts-feed-container');
  const mapEl = document.querySelector('#alerts-leaflet-map');
  const kpiTotal = document.querySelector('#kpi-total');
  const kpiCritical = document.querySelector('#kpi-critical');
  const kpiHigh = document.querySelector('#kpi-high');
  const kpiModerate = document.querySelector('#kpi-moderate');

  let map = null;
  let alertLayer = null;
  let allAlerts = [];
  let authBanner = '';

  if (mapEl && window.L) {
    const instance = createBaseMapInstance(mapEl, { defaultBasemap: 'osm' });
    map = instance.map;
    alertLayer = L.layerGroup().addTo(map);
    bindMapControls(map, instance.basemaps, instance.state, { alerts: alertLayer }, {
      csv: () => exportCsv(allAlerts, 'terrasentinel-alerts.csv'),
      json: () => exportJson(allAlerts, 'terrasentinel-alerts.json'),
    });
  }

  const renderAlerts = (filter = 'ALL') => {
    const upper = String(filter || 'ALL').toUpperCase();
    const filtered = upper === 'ALL'
      ? allAlerts
      : allAlerts.filter((a) => String(a.severity || '').toUpperCase() === upper);

    if (feed) {
      const noteHtml = authBanner
        ? `<div class="p-3 mb-3 rounded-lg border border-outline-variant bg-surface-container-low text-xs text-on-surface-variant">${escapeHtml(authBanner)}</div>`
        : '';

      if (filtered.length === 0) {
        feed.innerHTML = `${noteHtml}<div class="p-6 text-center text-on-surface-variant text-sm">No alerts match filter "${escapeHtml(upper)}".</div>`;
      } else {
        feed.innerHTML = noteHtml + filtered.map((a) => {
          const sev = String(a.severity || 'MODERATE').toUpperCase();
          const badgeStyle = sev === 'CRITICAL'
            ? 'background:#ffdad6;color:#93000a;'
            : sev === 'HIGH'
              ? 'background:#fef3c7;color:#92400e;'
              : 'background:#c4e7ff;color:#004c69;';
          return `
            <article class="bg-surface-container-lowest rounded-lg p-3.5 shadow-sm border border-outline-variant/40 mb-2.5 flex flex-col gap-1.5">
              <div class="flex items-center justify-between gap-2 flex-wrap">
                <div class="flex items-center gap-2">
                  <span style="padding:2px 7px;border-radius:4px;font-size:10px;font-weight:700;${badgeStyle}">${escapeHtml(sev)}</span>
                  <h4 class="font-bold text-primary text-sm">${escapeHtml(a.region_id || 'NE India')}</h4>
                </div>
                <span class="text-[11px] text-on-surface-variant font-mono">${escapeHtml(formatIst(a.created_at))}</span>
              </div>
              <p class="text-xs text-on-surface">${escapeHtml(a.summary || 'Rainfall threshold screening advisory.')}</p>
              <div class="flex items-center justify-between text-[11px] text-on-surface-variant">
                <span>Source: ${escapeHtml(a.trigger_source || 'OPEN_METEO_SCREENING')}</span>
                ${Number.isFinite(a.lat) && Number.isFinite(a.lon)
                  ? `<a href="/live-gis-map.html?lat=${a.lat}&lon=${a.lon}&zoom=10&label=${encodeURIComponent(a.region_id || '')}" class="text-secondary font-semibold hover:underline">Focus on GIS &rarr;</a>`
                  : ''}
              </div>
            </article>
          `;
        }).join('');
      }
    }

    if (map && alertLayer) {
      alertLayer.clearLayers();
      filtered.forEach((a) => {
        if (!Number.isFinite(a.lat) || !Number.isFinite(a.lon)) return;
        const sev = String(a.severity || '').toUpperCase();
        const color = sev === 'CRITICAL' ? '#ba1a1a' : sev === 'HIGH' ? '#d97706' : '#0094c8';
        L.circleMarker([a.lat, a.lon], {
          radius: sev === 'CRITICAL' ? 11 : 8,
          color: '#fff',
          weight: 2,
          fillColor: color,
          fillOpacity: 0.9,
        })
          .bindPopup(`<strong>${escapeHtml(a.region_id)}</strong><br>Severity: <b>${escapeHtml(sev)}</b><br>${escapeHtml(a.summary)}`)
          .addTo(alertLayer);
      });
    }
  };

  if (feed) {
    feed.innerHTML = '<div class="p-4 text-center text-xs text-on-surface-variant">Loading alerts & live Open-Meteo rainfall thresholds…</div>';
  }

  const [alertsRes, weatherRes] = await Promise.allSettled([
    window.apiClient.getAlerts(),
    APP_STATE.liveWeather.length ? Promise.resolve(APP_STATE.liveWeather) : window.apiClient.fetchOpenMeteoBatch(NE_REFERENCE_STATIONS),
  ]);

  if (alertsRes.status === 'fulfilled' && Array.isArray(alertsRes.value?.items)) {
    allAlerts = alertsRes.value.items.map((a) => ({
      alert_id: a.alert_id,
      region_id: a.region_id,
      severity: String(a.severity || 'ADVISORY').toUpperCase(),
      trigger_source: a.trigger_source,
      summary: a.summary,
      created_at: a.created_at,
    }));
  } else {
    authBanner = alertsRes.reason && alertsRes.reason.status === 403
      ? 'Official backend alerts (/api/v1/alerts) require institutional authentication (HTTP 403). Showing live Open-Meteo rainfall threshold screening below.'
      : 'Backend alert endpoint unavailable. Showing live Open-Meteo rainfall threshold screening below.';
  }

  if (weatherRes.status === 'fulfilled' && Array.isArray(weatherRes.value)) {
    const screening = weatherRes.value.map((w) => {
      const risk = classifyRainfallRisk(w.summary.rain_24h_fcst_mm, w.summary.rain_72h_fcst_mm);
      return {
        alert_id: `OM-${w.station_id}`,
        region_id: `${w.name}, ${w.state}`,
        severity: risk.level === 'LOW' ? 'MODERATE' : risk.level,
        trigger_source: 'OPEN_METEO_LIVE_SCREENING',
        summary: `24h forecast ${w.summary.rain_24h_fcst_mm.toFixed(1)} mm · 72h forecast ${w.summary.rain_72h_fcst_mm.toFixed(1)} mm · Peak ${w.summary.peak_hourly_mm.toFixed(1)} mm/h (${risk.label}).`,
        created_at: w.fetched_at,
        lat: w.latitude,
        lon: w.longitude,
      };
    });
    allAlerts = [...allAlerts, ...screening];
  }

  const critCount = allAlerts.filter((a) => a.severity === 'CRITICAL').length;
  const highCount = allAlerts.filter((a) => a.severity === 'HIGH').length;
  const modCount = allAlerts.filter((a) => a.severity === 'MODERATE' || a.severity === 'ADVISORY').length;

  if (kpiTotal) kpiTotal.textContent = String(allAlerts.length);
  if (kpiCritical) kpiCritical.textContent = String(critCount);
  if (kpiHigh) kpiHigh.textContent = String(highCount);
  if (kpiModerate) kpiModerate.textContent = String(modCount);

  document.querySelectorAll('[data-alert-filter]').forEach((btn) => {
    btn.addEventListener('click', () => {
      const f = btn.getAttribute('data-alert-filter') || 'ALL';
      document.querySelectorAll('[data-alert-filter]').forEach((b) => {
        b.classList.remove('bg-primary', 'text-on-primary', 'font-bold');
      });
      btn.classList.add('bg-primary', 'text-on-primary', 'font-bold');
      renderAlerts(f);
    });
  });

  renderAlerts('ALL');
}

function initFieldReportsPage() {
  const mapEl = document.querySelector('#report-picker-map');
  const latInput = document.querySelector('#gps-lat');
  const lngInput = document.querySelector('#gps-lng');
  const gaganBtn = document.querySelector('#btn-gagan-lock');
  const reportForm = document.querySelector('#field-report-form');
  const feedContainer = document.querySelector('#feedback-feed-container');

  let map = null;
  let pinMarker = null;

  const setPickedCoords = (lat, lon, pan = true) => {
    if (latInput) latInput.value = Number(lat).toFixed(5);
    if (lngInput) lngInput.value = Number(lon).toFixed(5);
    if (map) {
      if (pinMarker) {
        pinMarker.setLatLng([lat, lon]);
      } else {
        pinMarker = L.marker([lat, lon], { draggable: true }).addTo(map);
        pinMarker.on('dragend', () => {
          const pos = pinMarker.getLatLng();
          if (latInput) latInput.value = pos.lat.toFixed(5);
          if (lngInput) lngInput.value = pos.lng.toFixed(5);
        });
      }
      if (pan) map.setView([lat, lon], Math.max(map.getZoom(), 11));
    }
  };

  if (mapEl && window.L) {
    const instance = createBaseMapInstance(mapEl, { defaultBasemap: 'osm' });
    map = instance.map;
    map.on('click', (e) => {
      setPickedCoords(e.latlng.lat, e.latlng.lng, false);
      showToast('Pin Placed', `Selected ${e.latlng.lat.toFixed(4)}°N, ${e.latlng.lng.toFixed(4)}°E`, 'info');
    });
    bindMapControls(map, instance.basemaps, instance.state, {}, {
      json: () => exportJson(readLocalReportQueue(), 'terrasentinel-local-reports.json'),
      csv: () => exportCsv(readLocalReportQueue(), 'terrasentinel-local-reports.csv'),
    });
  }

  // Real browser geolocation (NO fake Gangtok fallback!)
  if (gaganBtn) {
    gaganBtn.addEventListener('click', (e) => {
      e.preventDefault();
      if (!navigator.geolocation) {
        showToast('Geolocation Unavailable', 'Your browser does not support GPS positioning. Click the map to drop a pin.', 'warning');
        return;
      }
      gaganBtn.disabled = true;
      navigator.geolocation.getCurrentPosition(
        (pos) => {
          gaganBtn.disabled = false;
          setPickedCoords(pos.coords.latitude, pos.coords.longitude, true);
          showToast(
            'GPS Fix Acquired',
            `Locked ${pos.coords.latitude.toFixed(5)}°N, ${pos.coords.longitude.toFixed(5)}°E (±${Math.round(pos.coords.accuracy)} m).`,
            'success'
          );
        },
        (err) => {
          gaganBtn.disabled = false;
          showToast(
            'GPS Fix Failed',
            `${err.message || 'Location permission denied.'} Click the map to place your coordinates manually.`,
            'warning'
          );
        },
        { enableHighAccuracy: true, timeout: 10000 }
      );
    });
  }

  async function renderFeed() {
    if (!feedContainer) return;
    const localQueue = readLocalReportQueue();
    let backendItems = [];
    let backendNote = '';

    try {
      const data = await window.apiClient.getFeedbackList(20);
      backendItems = data.items || [];
    } catch (err) {
      backendNote = err && err.status === 403
        ? 'Server report archive (/api/v1/feedback GET) requires institutional authentication. Local unsynced submissions remain visible below.'
        : 'Server report archive temporarily unreachable. Local unsynced submissions remain visible below.';
    }

    const renderCard = (r, isLocal) => `
      <article class="bg-surface-container-lowest rounded-lg p-3.5 shadow-sm border border-outline-variant/40 mb-2.5">
        <div class="flex items-start justify-between gap-2 flex-wrap">
          <div>
            <span class="px-1.5 py-0.5 rounded text-[10px] font-bold uppercase ${isLocal ? 'bg-warning-container text-on-warning-container' : 'bg-secondary text-on-secondary'}">
              ${escapeHtml(isLocal ? 'QUEUED LOCALLY (PENDING SYNC)' : (r.observation_type || 'REPORT').replace(/_/g, ' '))}
            </span>
            <h4 class="font-bold text-primary text-sm mt-1">${escapeHtml(r.location_name)}</h4>
          </div>
          <span class="text-[11px] font-mono text-on-surface-variant">${escapeHtml(formatIst(r.event_timestamp))}</span>
        </div>
        ${r.description ? `<p class="text-xs text-on-surface mt-1.5">${escapeHtml(r.description)}</p>` : ''}
        <div class="mt-2 pt-2 border-t border-outline-variant/30 flex flex-wrap gap-x-4 gap-y-1 text-[11px] text-on-surface-variant">
          <span>GPS: <strong class="font-mono text-primary">${Number(r.latitude).toFixed(4)}°N, ${Number(r.longitude).toFixed(4)}°E</strong></span>
          <span>Reporter: <strong>${escapeHtml(r.reporter_name)}</strong></span>
          <span>Rain: <strong>${escapeHtml(r.rainfall_condition || 'Unspecified')}</strong></span>
        </div>
      </article>
    `;

    const html = [
      backendNote ? `<div class="p-3 mb-3 rounded-lg border border-outline-variant bg-surface-container-low text-xs text-on-surface-variant">${escapeHtml(backendNote)}</div>` : '',
      ...localQueue.map((r) => renderCard(r, true)),
      ...backendItems.map((r) => renderCard(r, false)),
    ].filter(Boolean).join('');

    feedContainer.innerHTML = html || '<div class="p-6 text-center text-xs text-on-surface-variant">No reports submitted yet.</div>';
  }

  if (reportForm) {
    reportForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      const lat = parseFloat(latInput?.value);
      const lon = parseFloat(lngInput?.value);
      const locationName = document.querySelector('#report-location')?.value?.trim() || '';
      const observationType = document.querySelector('#report-type')?.value || 'slope_crack';
      const severity = document.querySelector('#report-severity')?.value || '';
      const rawDesc = document.querySelector('#report-description')?.value?.trim() || '';
      const reporterName = document.querySelector('#report-reporter')?.value?.trim() || '';
      const contactInfo = document.querySelector('#report-contact')?.value?.trim() || '';
      const rainfallCondition = document.querySelector('#report-rainfall')?.value || '';

      if (!Number.isFinite(lat) || !Number.isFinite(lon)) {
        showToast('Coordinates Required', 'Click the map or press GPS Lock to provide valid latitude and longitude.', 'warning');
        return;
      }
      if (reporterName.length < 2) {
        showToast('Reporter Name Required', 'Please enter your name (at least 2 characters).', 'warning');
        return;
      }
      if (locationName.length < 2) {
        showToast('Location Required', 'Please enter a descriptive location name.', 'warning');
        return;
      }

      const description = severity ? `[Severity: ${severity}] ${rawDesc}`.trim() : rawDesc;
      const payload = {
        reporter_name: reporterName,
        contact_info: contactInfo || null,
        location_name: locationName,
        latitude: lat,
        longitude: lon,
        observation_type: observationType,
        event_timestamp: new Date().toISOString(),
        description: description || null,
        rainfall_condition: rainfallCondition || null,
      };

      const submitBtn = reportForm.querySelector('button[type="submit"]');
      const originalHtml = submitBtn ? submitBtn.innerHTML : '';
      if (submitBtn) {
        submitBtn.disabled = true;
        submitBtn.innerHTML = '<span class="material-symbols-outlined text-sm animate-spin">sync</span> Submitting…';
      }

      try {
        const res = await window.apiClient.submitFeedback(payload);
        showToast('Report Saved', `Recorded on server with ID ${res.report_id || 'OK'} (status: RECEIVED).`, 'success');
        reportForm.reset();
      } catch (err) {
        const queue = readLocalReportQueue();
        queue.unshift({ ...payload, local_id: `LOCAL-${Date.now()}`, queued_at: new Date().toISOString() });
        saveLocalReportQueue(queue);
        showToast(
          'Queued Locally (Not Synced)',
          `Backend rejected/unreachable (${err.message}). Saved in browser localStorage queue for later submission.`,
          'warning'
        );
      } finally {
        if (submitBtn) {
          submitBtn.disabled = false;
          submitBtn.innerHTML = originalHtml;
        }
        renderFeed();
      }
    });
  }

  renderFeed();
}

function initEmergencyPrioritisationPage() {
  const mapEl = document.querySelector('#sector-leaflet-map');
  const inspector = document.querySelector('#sector-inspector');
  const exportBtn = document.querySelector('#btn-export-iap');
  let map = null;
  let sectorLayer = null;

  if (mapEl && window.L) {
    const instance = createBaseMapInstance(mapEl, { defaultBasemap: 'osm' });
    map = instance.map;
    sectorLayer = L.layerGroup().addTo(map);
    bindMapControls(map, instance.basemaps, instance.state, { sectors: sectorLayer }, {
      json: () => exportJson({ generated_at: new Date().toISOString(), sectors: EMERGENCY_SECTORS }, 'terrasentinel-iap.json'),
      csv: () => exportCsv(EMERGENCY_SECTORS, 'terrasentinel-iap.csv'),
    });
  }

  const renderSectorInspector = (sector) => {
    if (!inspector) return;
    inspector.innerHTML = `
      <div class="flex items-center justify-between gap-2 mb-1">
        <span class="px-1.5 py-0.5 rounded text-[10px] font-bold ${sector.priority === 'P1' ? 'bg-error text-on-error' : sector.priority === 'P2' ? 'bg-warning-container text-on-warning-container' : 'bg-secondary text-on-secondary'}">${escapeHtml(sector.priority)}</span>
        <span class="font-mono text-[11px] text-on-surface-variant">${escapeHtml(sector.id)}</span>
      </div>
      <h4 class="font-bold text-primary text-sm">${escapeHtml(sector.name)}</h4>
      <div class="text-xs text-on-surface-variant mt-1">${escapeHtml(sector.state)} · ${escapeHtml(sector.corridor)}</div>
      <div class="text-xs font-mono mt-1">${sector.lat.toFixed(4)}°N, ${sector.lon.toFixed(4)}°E</div>
      <p class="text-xs text-on-surface mt-2">${escapeHtml(sector.action)}</p>
      <a href="/live-gis-map.html?lat=${sector.lat}&lon=${sector.lon}&zoom=12&label=${encodeURIComponent(sector.name)}" class="inline-block mt-2 text-xs text-secondary font-semibold hover:underline">Open on Live GIS Map &rarr;</a>
    `;
  };

  const renderMarkers = (filter = 'ALL') => {
    if (!map || !sectorLayer) return;
    sectorLayer.clearLayers();
    EMERGENCY_SECTORS.filter((s) => filter === 'ALL' || s.priority === filter).forEach((s) => {
      const color = s.priority === 'P1' ? '#ba1a1a' : s.priority === 'P2' ? '#d97706' : '#006a61';
      L.circleMarker([s.lat, s.lon], {
        radius: s.priority === 'P1' ? 10 : 8,
        color: '#fff',
        weight: 2,
        fillColor: color,
        fillOpacity: 0.92,
      })
        .bindPopup(`<strong>${escapeHtml(s.name)}</strong><br>Priority: <b>${escapeHtml(s.priority)}</b><br>${escapeHtml(s.action)}`)
        .on('click', () => renderSectorInspector(s))
        .addTo(sectorLayer);
    });
  };

  renderMarkers('ALL');

  // Wire clickable rows with [data-sector-lat][data-sector-lon]
  document.querySelectorAll('[data-sector-lat][data-sector-lon]').forEach((row) => {
    row.style.cursor = 'pointer';
    row.addEventListener('click', () => {
      const lat = parseFloat(row.getAttribute('data-sector-lat'));
      const lon = parseFloat(row.getAttribute('data-sector-lon'));
      const match = EMERGENCY_SECTORS.find((s) => Math.abs(s.lat - lat) < 0.05 && Math.abs(s.lon - lon) < 0.05) || {
        id: row.getAttribute('data-sector-id') || 'SECTOR',
        name: row.getAttribute('data-sector-name') || 'Selected Sector',
        state: row.getAttribute('data-sector-state') || 'NE India',
        corridor: row.getAttribute('data-sector-corridor') || '',
        priority: row.getAttribute('data-priority') || 'P2',
        lat,
        lon,
        action: 'Inspect slope condition and drainage continuity.',
      };
      if (map && Number.isFinite(lat) && Number.isFinite(lon)) {
        map.setView([lat, lon], 12);
      }
      renderSectorInspector(match);
    });
  });

  // Wire [data-priority-filter] buttons
  document.querySelectorAll('[data-priority-filter]').forEach((btn) => {
    btn.addEventListener('click', () => {
      const p = String(btn.getAttribute('data-priority-filter') || 'ALL').toUpperCase();
      document.querySelectorAll('[data-priority-filter]').forEach((b) => {
        b.classList.remove('bg-primary', 'text-on-primary', 'font-bold');
      });
      btn.classList.add('bg-primary', 'text-on-primary', 'font-bold');

      document.querySelectorAll('[data-priority]').forEach((row) => {
        const rp = String(row.getAttribute('data-priority') || '').toUpperCase();
        row.style.display = p === 'ALL' || rp === p ? '' : 'none';
      });
      renderMarkers(p);
    });
  });

  if (exportBtn) {
    exportBtn.addEventListener('click', () => {
      exportJson(
        {
          document: 'TerraSentinel Incident Action Plan (IAP)',
          generated_at: new Date().toISOString(),
          region: 'Northeast India (8 States)',
          sectors: EMERGENCY_SECTORS,
        },
        `terrasentinel-iap-${new Date().toISOString().slice(0, 10)}.json`
      );
    });
  }
}

function initSatelliteTerrainPage() {
  const mapEl = document.querySelector('#terrain-leaflet-map');
  const infoPanel = document.querySelector('#terrain-info-panel');
  const latInput = document.querySelector('#terrain-lat');
  const lonInput = document.querySelector('#terrain-lon');
  const lookupBtn = document.querySelector('#btn-lookup-terrain');

  let map = null;
  let marker = null;

  const performLookup = async (lat, lon) => {
    if (!Number.isFinite(lat) || !Number.isFinite(lon)) {
      showToast('Invalid Coordinates', 'Enter finite latitude and longitude values.', 'warning');
      return;
    }
    if (latInput) latInput.value = lat.toFixed(5);
    if (lonInput) lonInput.value = lon.toFixed(5);

    if (map) {
      if (marker) marker.setLatLng([lat, lon]);
      else marker = L.marker([lat, lon]).addTo(map);
      map.setView([lat, lon], Math.max(map.getZoom(), 11));
    }

    if (infoPanel) {
      infoPanel.innerHTML = `<div class="text-xs text-on-surface-variant p-2">Querying DEM elevation at ${lat.toFixed(4)}°N, ${lon.toFixed(4)}°E…</div>`;
    }

    try {
      const data = await window.apiClient.getTerrain(lat, lon);
      let elev = data.elevation_m ?? data.elevation ?? null;
      let slope = data.slope_deg ?? data.slope ?? null;
      let aspect = data.aspect_deg ?? data.aspect ?? null;
      let src = data.elevation_source || data.source || 'DEM Service';
      if (slope === null && typeof window.apiClient.fetchOpenMeteoTerrain === 'function') {
        try {
          const est = await window.apiClient.fetchOpenMeteoTerrain(lat, lon);
          if (elev === null) elev = est.elevation_m;
          slope = est.slope_deg;
          aspect = est.aspect_deg;
          if (slope !== null) src += ' + Open-Meteo finite-diff slope estimate';
        } catch (_) {}
      }

      if (infoPanel) {
        infoPanel.innerHTML = `
          <div class="grid grid-cols-2 gap-2 text-xs">
            <div class="p-2.5 rounded bg-surface-container-low">
              <div class="text-[10px] uppercase text-on-surface-variant">Coordinates</div>
              <div class="font-mono font-bold text-primary">${lat.toFixed(5)}°N, ${lon.toFixed(5)}°E</div>
            </div>
            <div class="p-2.5 rounded bg-surface-container-low">
              <div class="text-[10px] uppercase text-on-surface-variant">Elevation (MSL)</div>
              <div class="font-mono font-bold text-primary">${elev !== null ? `${elev} m` : 'Unavailable'}</div>
            </div>
            <div class="p-2.5 rounded bg-surface-container-low">
              <div class="text-[10px] uppercase text-on-surface-variant">Estimated Slope</div>
              <div class="font-mono font-bold ${slope !== null && slope >= 30 ? 'text-error' : 'text-secondary'}">${slope !== null ? `${slope}°` : 'Unavailable'}</div>
            </div>
            <div class="p-2.5 rounded bg-surface-container-low">
              <div class="text-[10px] uppercase text-on-surface-variant">Aspect</div>
              <div class="font-mono font-bold text-primary">${aspect !== null ? `${aspect}°` : 'Unavailable'}</div>
            </div>
          </div>
          <div class="mt-2 text-[11px] text-on-surface-variant">Source: <strong>${escapeHtml(src)}</strong></div>
        `;
      }
      if (marker) {
        marker.bindPopup(`<strong>${lat.toFixed(4)}°N, ${lon.toFixed(4)}°E</strong><br>Elevation: ${elev !== null ? `${elev} m` : '—'}<br>Slope: ${slope !== null ? `${slope}°` : '—'}`).openPopup();
      }
    } catch (err) {
      if (infoPanel) {
        infoPanel.innerHTML = `<div class="p-2 text-xs text-error">Terrain lookup failed: ${escapeHtml(err.message)}</div>`;
      }
      showToast('Terrain Error', err.message, 'error');
    }
  };

  if (mapEl && window.L) {
    const instance = createBaseMapInstance(mapEl, { defaultBasemap: 'topo' });
    map = instance.map;
    const bhuvanOverlay = createBhuvanOverlay();
    L.control.layers(
      { 'OpenTopoMap': instance.basemaps.topo, 'Esri Satellite': instance.basemaps.satellite, 'OpenStreetMap': instance.basemaps.osm, 'CartoDB Dark': instance.basemaps.dark },
      { 'ISRO Bhuvan WMS (optional)': bhuvanOverlay },
      { collapsed: true }
    ).addTo(map);
    bindMapControls(map, instance.basemaps, instance.state, { bhuvan: bhuvanOverlay }, {});

    map.on('click', (e) => performLookup(e.latlng.lat, e.latlng.lng));
  }

  if (lookupBtn) {
    lookupBtn.addEventListener('click', () => {
      performLookup(parseFloat(latInput?.value), parseFloat(lonInput?.value));
    });
  }

  // Initial sample lookup at Gangtok if inputs are empty
  const initLat = parseFloat(latInput?.value);
  const initLon = parseFloat(lonInput?.value);
  if (Number.isFinite(initLat) && Number.isFinite(initLon)) {
    performLookup(initLat, initLon);
  }
}

async function initSystemStatusPage() {
  const grid = document.querySelector('#system-status-grid');
  const extGrid = document.querySelector('#extended-health-grid');
  const runsTable = document.querySelector('#ingestion-runs-table');
  const coveragePanel = document.querySelector('#data-coverage-panel');
  const refreshBtn = document.querySelector('#btn-refresh-status');

  const loadAll = async () => {
    const [statusRes, readyRes, coverageRes, runsRes, providersRes, gsiRes, weatherRes] = await Promise.allSettled([
      window.apiClient.getSystemStatus(),
      window.apiClient.getReadiness(),
      window.apiClient.getCoverage(),
      window.apiClient.getIngestionRuns(15),
      window.apiClient.getProvidersStatus(),
      window.apiClient.getGsiGeoJson(1),
      window.apiClient.fetchOpenMeteoBatch(NE_REFERENCE_STATIONS.slice(0, 3)),
    ]);

    const card = (title, ok, detail, badgeText) => `
      <div class="p-3.5 rounded-lg bg-surface-container-lowest border border-outline-variant/40 shadow-sm">
        <div class="flex items-center justify-between gap-2 mb-1">
          <strong class="text-xs text-primary uppercase tracking-wider">${escapeHtml(title)}</strong>
          <span class="px-1.5 py-0.5 rounded text-[10px] font-bold ${ok ? 'bg-secondary text-on-secondary' : 'bg-error-container text-on-error-container'}">${escapeHtml(badgeText || (ok ? 'ONLINE' : 'DEGRADED'))}</span>
        </div>
        <div class="text-[11px] text-on-surface-variant font-mono break-words">${escapeHtml(detail)}</div>
      </div>
    `;

    if (grid) {
      grid.innerHTML = [
        card('Backend API (/system/status)', statusRes.status === 'fulfilled', statusRes.status === 'fulfilled' ? `${statusRes.value.service} v${statusRes.value.version}` : (statusRes.reason?.message || 'Unreachable')),
        card('Readiness Probe (/health/ready)', readyRes.status === 'fulfilled' && readyRes.value.status === 'READY', readyRes.status === 'fulfilled' ? `Status: ${readyRes.value.status}` : (readyRes.reason?.message || 'Unreachable'), readyRes.status === 'fulfilled' ? readyRes.value.status : 'OFFLINE'),
        card('Providers Registry', providersRes.status === 'fulfilled', providersRes.status === 'fulfilled' ? `${(providersRes.value.providers || []).length} providers registered` : (providersRes.reason?.message || 'Unreachable')),
        card('Live Open-Meteo Direct', weatherRes.status === 'fulfilled', weatherRes.status === 'fulfilled' ? `Responding (${weatherRes.value.length} test nodes ok)` : (weatherRes.reason?.message || 'Unreachable')),
      ].join('');
    }

    if (extGrid) {
      const compsList = readyRes.status === 'fulfilled' && Array.isArray(readyRes.value.components) ? readyRes.value.components : [];
      const findComp = (name) => compsList.find((c) => c && c.name === name);
      const dbComp = findComp('database_postgres');
      const physComp = findComp('physics_engine');
      const dbStatus = dbComp?.status || statusRes.value?.records_loaded?.database_status || readyRes.value?.database?.db_url || 'UNKNOWN';
      const dbOk = Boolean(readyRes.value?.database?.connected) || ['READY', 'CONNECTED'].includes(String(dbStatus).toUpperCase());
      const physInfo = statusRes.status === 'fulfilled' ? statusRes.value?.records_loaded?.active_physics_engine : null;
      const physOk = Boolean(physInfo?.name) || Boolean(physComp && physComp.status !== 'NOT_READY' && physComp.status !== 'ERROR');
      const physDetail = physInfo ? `${physInfo.name} (${physInfo.runtime || 'active'})` : (physComp?.detail || 'Iverson engine check unavailable');
      const gsiCount = gsiRes.status === 'fulfilled' ? (gsiRes.value?.matched ?? gsiRes.value?.provenance?.total_features_in_file ?? gsiRes.value?.features?.length ?? 0) : 0;
      const tileOk = Boolean(window.L);
      extGrid.innerHTML = [
        card('PostGIS Database', dbOk, `State: ${dbStatus}${dbComp?.detail ? ` — ${dbComp.detail}` : ''}`, dbOk ? 'OK' : 'DEGRADED'),
        card('Iverson Physics Engine', physOk, physDetail, physOk ? 'ACTIVE' : 'DEGRADED'),
        card('GSI Landslide Inventory', gsiCount > 0, gsiCount > 0 ? `${gsiCount.toLocaleString()} records indexed (${gsiRes.value?.provenance?.source_file || 'canonical'})` : 'Unavailable', gsiCount > 0 ? 'OK' : 'DEGRADED'),
        card('Leaflet 1.9.4 Tiles', tileOk, tileOk ? 'Leaflet loaded (OSM / Esri / Topo / Dark)' : 'Leaflet missing', tileOk ? 'OK' : 'DEGRADED'),
      ].join('');
    }

    if (runsTable) {
      if (runsRes.status === 'fulfilled' && Array.isArray(runsRes.value) && runsRes.value.length > 0) {
        runsTable.innerHTML = runsRes.value.map((r) => `
          <tr class="border-b border-outline-variant/30 text-xs">
            <td class="py-2 px-2 font-mono">${escapeHtml(r.run_id)}</td>
            <td class="py-2 px-2">${escapeHtml(r.provider_name)}</td>
            <td class="py-2 px-2 font-semibold">${escapeHtml(r.status)}</td>
            <td class="py-2 px-2 font-mono">${escapeHtml(r.records_processed)}</td>
            <td class="py-2 px-2 font-mono text-[11px]">${escapeHtml(formatIst(r.executed_at))}</td>
          </tr>
        `).join('');
      } else {
        runsTable.innerHTML = `<tr><td colspan="5" class="py-4 px-2 text-center text-xs text-on-surface-variant">${runsRes.status === 'fulfilled' ? 'No ingestion runs recorded yet.' : escapeHtml(`Unavailable: ${runsRes.reason?.message || 'backend unreachable'}`)}</td></tr>`;
      }
    }

    if (coveragePanel) {
      if (coverageRes.status === 'fulfilled') {
        coveragePanel.textContent = JSON.stringify(coverageRes.value, null, 2);
      } else {
        coveragePanel.textContent = `Coverage endpoint unavailable: ${coverageRes.reason?.message || 'backend unreachable'}`;
      }
    }
  };

  if (refreshBtn) {
    refreshBtn.addEventListener('click', async () => {
      refreshBtn.disabled = true;
      await loadAll();
      refreshBtn.disabled = false;
      showToast('Status Refreshed', 'Queried live health, providers, coverage, and Open-Meteo.', 'info');
    });
  }

  await loadAll();
}

// =============================================================================
// 6. BOOTSTRAP & ROUTER
// =============================================================================

document.addEventListener('DOMContentLoaded', () => {
  const route = normalizeNavRoute(window.location.pathname);

  // Skip shell/init interference on standalone research-status.html
  if (route === 'research-status') {
    return;
  }

  initNavigation();
  populateStateAndDistrictSelects();
  initGlobalSearch();
  initLanguageSelector();
  initDockConsole();
  initNotifications();
  initForceIngestButton();

  // Start global live status + Open-Meteo check
  initGlobalSystemStatus();

  switch (route) {
    case 'live-gis-map':
      initLiveGisMapPage();
      break;
    case 'environmental-monitoring':
      initEnvironmentalPage();
      break;
    case 'road-infrastructure':
      initRoadInfrastructurePage();
      break;
    case 'risk-forecast':
      initRiskForecastPage();
      break;
    case 'alerts-notifications':
      initAlertsNotificationsPage();
      break;
    case 'field-reports':
      initFieldReportsPage();
      break;
    case 'emergency-prioritisation':
      initEmergencyPrioritisationPage();
      break;
    case 'satellite-terrain':
      initSatelliteTerrainPage();
      break;
    case 'system-status':
      initSystemStatusPage();
      break;
    default:
      initOverviewPage();
      break;
  }
});

// Service Worker Registration (safe, HTTPS or localhost only)
if (
  'serviceWorker' in navigator &&
  (window.location.protocol === 'https:' || window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1')
) {
  window.addEventListener('load', () => {
    navigator.serviceWorker.register('/sw.js').catch((err) => {
      console.warn('[TerraSentinel] SW registration skipped:', err && err.message);
    });
  });
}
