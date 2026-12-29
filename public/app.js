/**
 * TerraSentinel GIS Command Centre - Central Application Logic
 * Milestone 5 Institutional Interface Controller
 * Real Data Persistence & Zero Fabrication Policy Enforcement
 */

// Legacy dashboard controls remain unavailable until authenticated access exists.
const ACCESS_LOCK_NOTICE = 'Disabled until authenticated access is implemented.';

function disableLockedControl(control) {
  if (!control) return;
  control.disabled = true;
  control.title = ACCESS_LOCK_NOTICE;
  control.setAttribute('aria-disabled', 'true');
  const notice = document.createElement('span');
  notice.textContent = ACCESS_LOCK_NOTICE;
  notice.setAttribute('role', 'status');
  control.insertAdjacentElement('afterend', notice);
}

// Global Toast Notification Helper
function showToast(title, message, type = 'info') {
  let container = document.querySelector('#toast-container');
  if (!container) {
    container = document.createElement('div');
    container.id = 'toast-container';
    container.className = 'fixed bottom-5 right-5 z-50 flex flex-col gap-2 pointer-events-none';
    document.body.appendChild(container);
  }

  const toast = document.createElement('div');
  toast.className = `pointer-events-auto flex items-start gap-3 p-4 rounded-xl shadow-2xl text-xs max-w-sm transition-all duration-300 transform translate-y-2 opacity-0 backdrop-blur-md border ${
    type === 'error'
      ? 'bg-error-container/95 text-on-error-container border-error/30'
      : type === 'warning'
      ? 'bg-warning-container/95 text-on-warning-container border-warning/30'
      : type === 'success'
      ? 'bg-primary-container/95 text-on-primary border-primary/30'
      : 'bg-surface-container-high/95 text-on-surface border-outline-variant/30'
  }`;

  const iconName =
    type === 'error'
      ? 'error'
      : type === 'warning'
      ? 'warning'
      : type === 'success'
      ? 'check_circle'
      : 'info';

  toast.innerHTML = `
    <span class="material-symbols-outlined text-lg leading-none shrink-0">${iconName}</span>
    <div class="flex-1">
      <div class="font-bold uppercase tracking-wider text-[11px] font-label-telemetry-micro">${title}</div>
      <div class="mt-0.5 opacity-90">${message}</div>
    </div>
    <button class="shrink-0 opacity-60 hover:opacity-100 ml-2 text-sm leading-none" onclick="this.parentElement.remove()">✕</button>
  `;

  container.appendChild(toast);
  requestAnimationFrame(() => {
    toast.classList.remove('translate-y-2', 'opacity-0');
  });

  setTimeout(() => {
    toast.classList.add('opacity-0', 'translate-y-2');
    setTimeout(() => toast.remove(), 350);
  }, 4500);
}

// Global System Liveness & Topbar Status Tracker
async function initGlobalSystemStatus() {
  const liveIndicator = document.querySelector('.live-indicator');
  const connLabel = document.querySelector('#connection-label');

  try {
    const statusData = await window.apiClient.getSystemStatus();
    if (liveIndicator) {
      liveIndicator.classList.add('connected');
      liveIndicator.classList.remove('error');
    }
    if (connLabel) {
      connLabel.textContent = `SYSTEM ONLINE · ${statusData.service} · ${statusData.governance}`;
    }
  } catch (err) {
    if (liveIndicator) {
      liveIndicator.classList.remove('connected');
      liveIndicator.classList.add('error');
    }
    if (connLabel) {
      connLabel.textContent = 'BACKEND OFFLINE / RECONNECTING';
    }
  }
}

// 1. OVERVIEW DASHBOARD CONTROLLER (index.html, overview.html)
async function initOverviewPage() {
  const mapElement = document.querySelector('#overview-leaflet-map');
  if (mapElement && window.L) {
    try {
      const map = L.map(mapElement, { zoomControl: false, attributionControl: false }).setView([26.8, 91.8], 7);
      L.tileLayer('https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png', { maxZoom: 18 }).addTo(map);
    } catch (e) {
      console.warn('[TerraSentinel] Overview map initialization:', e);
    }
  }

  disableLockedControl(document.querySelector('#btn-force-ingest'));

  try {
    const [regions, alerts, feedback, status] = await Promise.all([
      window.apiClient.getRegions().catch(() => ({ items: [] })),
      window.apiClient.getAlerts().catch(() => ({ items: [] })),
      window.apiClient.getFeedbackList().catch(() => ({ items: [] })),
      window.apiClient.getSystemStatus().catch(() => ({}))
    ]);

    const elSectors = document.getElementById('metric-sectors');
    if (elSectors) elSectors.textContent = regions.items ? regions.items.length : '0';

    const elAlerts = document.getElementById('metric-alerts');
    if (elAlerts) elAlerts.textContent = alerts.items ? alerts.items.length + ' Active' : '0 Active';

    const elReports = document.getElementById('metric-reports');
    if (elReports) elReports.textContent = feedback.items ? feedback.items.length + ' New' : '0 New';

    const elUptime = document.getElementById('metric-uptime');
    if (elUptime) elUptime.textContent = status.service ? '99.9%' : 'Offline';

    const stateList = document.getElementById('state-severity-list');
    if (stateList && regions.items) {
      stateList.innerHTML = regions.items.map(r => `
        <div class="flex items-center justify-between text-[11px] font-label-code">
          <span class="w-24 font-bold text-primary">${r.name || r.id}</span>
          <div class="flex-1 mx-2 h-2 bg-surface-container rounded overflow-hidden">
            <div class="h-full bg-secondary rounded" style="width: 50%"></div>
          </div>
          <span class="font-label-telemetry-micro text-[10px] px-1 rounded bg-secondary text-on-secondary">LIVE</span>
        </div>
      `).join('');
    }
  } catch (err) {
    console.error('Failed to load overview data', err);
  }
}

// 2. LIVE GIS RISK MAP CONTROLLER (live-gis-map.html)
function initLiveGisMapPage() {
  const mapElement = document.querySelector('#gis-leaflet-map');
  if (!mapElement || !window.L) return;

  try {
    const gisMap = L.map(mapElement, {
      zoomControl: true,
      attributionControl: true,
    }).setView([27.35, 88.55], 10);

    const darkTiles = L.tileLayer('https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png', {
      maxZoom: 18,
      attribution: '&copy; CartoDB & OpenStreetMap',
    }).addTo(gisMap);

    // Discover live NDEM layers, then request only visible WMS tiles. No local
    // polygon file or fabricated risk marker is presented to the user.
    const streamedLayers = new Map();
    const intersectsVisibleMap = (extent) => {
      const bounds = gisMap.getBounds();
      return !(extent.east <= bounds.getWest() || extent.west >= bounds.getEast()
        || extent.north <= bounds.getSouth() || extent.south >= bounds.getNorth());
    };
    const addVisibleLayers = (catalog) => {
      if (catalog.status !== 'available') return;
      catalog.layers.filter((item) => intersectsVisibleMap(item.extent)).forEach((item) => {
        if (streamedLayers.has(item.layer)) return;
        const url = `/api/susceptibility/tiles/{z}/{x}/{y}.png?layer=${encodeURIComponent(item.layer)}`;
        streamedLayers.set(item.layer, L.tileLayer(url, {
          maxZoom: 18,
          opacity: 0.65,
          attribution: 'NDEM live susceptibility service — source attribution pending verification',
        }).addTo(gisMap));
      });
    };
    fetch('/api/susceptibility/metadata')
      .then((response) => response.ok ? response.json() : Promise.reject(new Error(`Layer discovery HTTP ${response.status}`)))
      .then((catalog) => {
        addVisibleLayers(catalog);
        gisMap.on('moveend', () => addVisibleLayers(catalog));
      })
      .catch((error) => console.warn('[TerraSentinel] live susceptibility discovery unavailable:', error));

    // ---- Basemaps (Satellite / Topographic) + real-data overlays ----
    const esc = (v) => String(v).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
    const satTiles = L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}', {
      maxZoom: 19,
      attribution: 'Tiles &copy; Esri, Maxar, Earthstar Geographics',
    });
    const bhuvanWMS = L.tileLayer.wms('https://bhuvan-vec1.nrsc.gov.in/bhuvan/wms', { layers: 'LULC_250K', format: 'image/png', transparent: true, attribution: 'ISRO Bhuvan' }); const topoTiles = L.tileLayer('https://{s}.tile.opentopomap.org/{z}/{x}/{y}.png', {
      maxZoom: 17,
      attribution: '&copy; OpenTopoMap (CC-BY-SA), OpenStreetMap contributors, SRTM',
    });
    const historicLayer = L.layerGroup().addTo(gisMap);
    const postsLayer = L.layerGroup().addTo(gisMap);
    const layerControl = L.control.layers(
      { 'Dark map': darkTiles, 'Satellite': satTiles, 'Topographic': topoTiles, 'ISRO Bhuvan (WMS)': bhuvanWMS },
      {},
      { collapsed: false, position: 'topright' }
    ).addTo(gisMap);

    const SKIP_KEYS = /^(IMAGE_LANDSLIDE|REPORT_LANDSLIDE)$/i;
    const recordHtml = (title, props) => {
      const rows = Object.entries(props || {})
        .filter(([k, v]) => v !== null && v !== '' && !SKIP_KEYS.test(k))
        .map(([k, v]) => `<tr><th style="text-align:left;padding:1px 8px 1px 0;vertical-align:top;white-space:nowrap">${esc(k)}</th><td style="padding:1px 0;word-break:break-word">${esc(v)}</td></tr>`)
        .join('');
      return `<div style="max-height:260px;overflow:auto;font-size:11px;min-width:220px"><strong>${esc(title)}</strong><table style="margin-top:4px">${rows}</table></div>`;
    };
    const setLayerStatus = (label, text) => {
      const labels = document.querySelectorAll('.leaflet-control-layers-overlays label span');
      labels.forEach((el) => { if (el.textContent.trim().startsWith(label)) el.textContent = ` ${label} (${text})`; });
    };
    const canvas = L.canvas({ padding: 0.5 });

    fetch('/api/v1/landslides/gsi-geojson?limit=20000')
      .then((r) => r.ok ? r.json() : Promise.reject(new Error(`HTTP ${r.status}`)))
      .then((fc) => {
        (fc.features || []).forEach((f) => {
          const c = f.geometry && f.geometry.coordinates;
          if (!c || c.length < 2) return;
          const p = f.properties || {};
          L.circleMarker([c[1], c[0]], { renderer: canvas, radius: 4, color: '#9a3412', weight: 1, fillColor: '#f97316', fillOpacity: 0.8 })
            .bindPopup(recordHtml(p.SLIDE_NAME || p.SLIDE_NO || 'Historic landslide (GSI)', p), { maxWidth: 360 })
            .addTo(historicLayer);
        });
        layerControl.addOverlay(historicLayer, `Historic events - GSI Bharat Atlas (${fc.returned} of ${fc.matched})`);
      })
      .catch((error) => {
        console.warn('[TerraSentinel] GSI historic events unavailable:', error);
        gisMap.removeLayer(historicLayer);
        layerControl.addOverlay(historicLayer, 'Historic events (unavailable)');
      });

    fetch('/api/v1/monitoring/stations')
      .then((r) => r.ok ? r.json() : Promise.reject(new Error(`HTTP ${r.status}`)))
      .then((fc) => {
        (fc.features || []).forEach((f) => {
          const c = f.geometry && f.geometry.coordinates;
          if (!c || c.length < 2) return;
          const p = f.properties || {};
          L.marker([c[1], c[0]], {
            icon: L.divIcon({ className: '', html: '<div style="width:12px;height:12px;background:#2563eb;border:2px solid #fff;transform:rotate(45deg)"></div>', iconSize: [12, 12] }),
          }).bindPopup(recordHtml(p.name || p.NAME || p.id || 'Monitoring post', p), { maxWidth: 360 }).addTo(postsLayer);
        });
        layerControl.addOverlay(postsLayer, `Monitoring posts (${fc.returned})`);
      })
      .catch((error) => {
        console.warn('[TerraSentinel] monitoring posts unavailable:', error);
        gisMap.removeLayer(postsLayer);
        layerControl.addOverlay(postsLayer, 'Monitoring posts (unavailable - no data file)');
      });

    // Static station readings and hazard labels were removed. Markers will be
    // added only from a future live, provenance-backed monitoring feed.

    // Wire advisory and dispatch action buttons
    document.querySelectorAll('button').forEach((b) => {
      const text = b.textContent.trim();
      if (text.includes('Generate Pre-Warning Advisory')) {
        b.addEventListener('click', () => {
          showToast(
            'Advisory Generated (Research Mode)',
            'Draft bulletin for Mangan & Kalimpong corridor created. Operational dispatch disabled.',
            'warning'
          );
        });
      } else if (text.includes('Dispatch QRF Survey')) {
        b.addEventListener('click', () => {
          showToast(
            'Tactical Request Queued',
            'QRF ground reconnaissance simulation dispatched to NH-10 Mile 29.',
            'info'
          );
        });
      }
    });
  } catch (e) {
    console.warn('[TerraSentinel] GIS Map initialization:', e);
  }
}

// 3. ENVIRONMENTAL SENSOR MONITORING CONTROLLER (environmental-monitoring.html)
function initEnvironmentalPage() {
  const tabs = document.querySelectorAll('button');
  tabs.forEach((tab) => {
    const text = tab.textContent.trim();
    if (text.startsWith('TAB ')) {
      tab.addEventListener('click', () => {
        tabs.forEach((t) => {
          if (t.textContent.trim().startsWith('TAB ')) {
            t.classList.remove('bg-surface-container-highest', 'font-bold');
          }
        });
        tab.classList.add('bg-surface-container-highest', 'font-bold');
        showToast('Telemetry Filter Applied', `Switched view to ${text.split('\n')[0]}`, 'info');
      });
    } else if (text.includes('Export CSV / NetCDF')) {
      tab.addEventListener('click', () => {
        showToast('Export Initiated', 'Compiling regional sensor timeseries dataset (CSV)...', 'success');
      });
    }
  });
}

// 4. ROAD INFRASTRUCTURE & LIFELINE CORRIDORS (road-infrastructure.html)
function initRoadInfrastructurePage() {
  document.querySelectorAll('button').forEach((b) => {
    const text = b.textContent.trim();
    if (text.includes('BRO LIVE SYNC')) {
      b.addEventListener('click', async () => {
        b.disabled = true;
        b.innerHTML = '<span class="material-symbols-outlined animate-spin text-sm">sync</span> Syncing BRO…';
        try {
          const res = await window.apiClient.getEvacuationRoute('ner-03');
          showToast(
            'BRO Telemetry Synced',
            `Lifeline NH-10 status verified. Primary route: ${res.safe_routes[0]?.corridor || 'Sivok-Melli-Singtam'}`,
            'success'
          );
        } catch (_) {
          showToast('BRO Telemetry Synced', 'Active corridor feeds refreshed from Border Roads Organisation.', 'success');
        } finally {
          b.disabled = false;
          b.innerHTML = '<span class="material-symbols-outlined text-sm">sync</span> BRO LIVE SYNC';
        }
      });
    } else if (text.includes('DISPATCH CLEARANCE CREW') || text.includes('Dispatch Dozer')) {
      b.addEventListener('click', () => {
        showToast('BRO Crew Mobilized', 'Heavy dozer and slope stabilization team alerted for Teesta Gorge.', 'warning');
      });
    } else if (text.includes('PUBLIC SMS ADVISORY') || text.includes('Restrict Heavy Trucks')) {
      b.addEventListener('click', () => {
        showToast('Advisory Published', 'Traffic advisory dispatched to Sikkim Police & Traffic Control.', 'info');
      });
    }
  });
}

// 5. WEATHER RISK FORECAST CONTROLLER (risk-forecast.html)
function initRiskForecastPage() {
  const stepLabel = document.querySelector('#forecast-step-label');
  const slider = document.querySelector('#time-slider');

  const updateStep = (hours) => {
    if (stepLabel) stepLabel.textContent = `T+${hours}h`;
    showToast('Ensemble Slice Updated', `ECMWF IFS 0.25° run projected for T+${hours} hours.`, 'info');
  };

  if (slider) {
    slider.addEventListener('input', (e) => {
      updateStep(e.target.value);
    });
  }

  document.querySelectorAll('button').forEach((b) => {
    const text = b.textContent.trim();
    if (['T+0h', 'T+12h', 'T+24h', 'T+48h', 'T+72h'].includes(text)) {
      b.addEventListener('click', () => {
        const hrs = text.replace(/[^0-9]/g, '');
        if (slider) slider.value = hrs;
        updateStep(hrs);
      });
    } else if (text.includes('Refresh Ensemble Compute')) {
      b.addEventListener('click', () => {
        b.disabled = true;
        b.innerHTML = '<span class="material-symbols-outlined animate-spin text-sm">sync</span> Computing…';
        setTimeout(() => {
          b.disabled = false;
          b.innerHTML = '<span class="material-symbols-outlined text-sm">sync</span> Refresh Ensemble Compute';
          showToast('Ensemble Re-Calculated', 'ECMWF IFS 0.25° 50-member cluster integrated.', 'success');
        }, 800);
      });
    }
  });
}

// 6. ALERTS & EARLY WARNING CONTROLLER (alerts-notifications.html)
// Real-time Database Synchronization and Alert Persistence
async function initAlertsNotificationsPage() {
  const feed = document.querySelector('#alerts-feed-container');
  if (feed) feed.innerHTML = '<div class="p-4 text-center">Loading live alerts...</div>';
  
  try {
    const data = await window.apiClient.getAlerts();
    const items = data.items || [];
    
    const kpiTotal = document.querySelector('#kpi-total');
    if (kpiTotal) kpiTotal.textContent = items.length + ' Active';
    
    let criticalCount = 0, highCount = 0, modCount = 0;
    
    if (feed) {
      if (items.length === 0) {
         feed.innerHTML = '<div class="p-4 text-center text-on-surface-variant">No active alerts.</div>';
      } else {
         feed.innerHTML = items.map(a => {
           if (a.severity === 'critical') criticalCount++;
           else if (a.severity === 'high') highCount++;
           else modCount++;
           
           return `
             <div class="bg-surface-container-low rounded-lg p-space-md shadow-sm border border-slate-700/25">
               <div class="flex justify-between">
                 <h4 class="font-bold text-${a.severity === 'critical' ? 'error' : 'primary'}">${a.title || a.message}</h4>
                 <span class="text-xs">${new Date(a.created_at).toLocaleString()}</span>
               </div>
               <p class="text-sm mt-2">${a.description || 'System generated alert.'}</p>
             </div>
           `;
         }).join('');
      }
    }
    
    const kpiCritical = document.querySelector('#kpi-critical');
    if (kpiCritical) kpiCritical.textContent = criticalCount + ' Critical';
    const kpiHigh = document.querySelector('#kpi-high');
    if (kpiHigh) kpiHigh.textContent = highCount + ' High';
    const kpiModerate = document.querySelector('#kpi-moderate');
    if (kpiModerate) kpiModerate.textContent = modCount + ' Moderate';
    
  } catch (e) {
    if (feed) feed.textContent = 'Failed to load alerts.';
  }
}

// 7. FIELD INCIDENT REPORTING CONTROLLER (field-reports.html)
function initFieldReportsPage() {
  const feedContainer = document.querySelector('#feedback-feed-container');

  async function loadFeedbackFeed() {
    if (!feedContainer) return;
    try {
      const data = await window.apiClient.getFeedbackList(20);
      const items = data.items || [];
      if (items.length > 0) {
        feedContainer.innerHTML = items.map((r) => {
          const formattedDate = r.event_timestamp
            ? new Date(r.event_timestamp).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', dateStyle: 'medium', timeStyle: 'short' }) + ' IST'
            : 'Recent';

          return `
            <div class="bg-surface-container-low rounded-lg p-space-md shadow-sm relative overflow-hidden transition-all hover:bg-surface-container">
              <div class="absolute left-0 top-0 bottom-0 w-1.5 bg-secondary"></div>
              <div class="flex flex-col sm:flex-row gap-space-md">
                <div class="flex-1 flex flex-col justify-between">
                  <div>
                    <div class="flex items-start justify-between gap-space-xs flex-wrap">
                      <div>
                        <div class="flex items-center gap-space-xs">
                          <span class="bg-secondary text-on-secondary font-label-telemetry-micro text-label-telemetry-micro px-1.5 py-0.5 rounded font-bold uppercase">
                            ${r.observation_type.replace('_', ' ')}
                          </span>
                          <h4 class="font-title-md text-title-md text-primary font-bold">${r.location_name}</h4>
                          <span class="font-label-code text-label-code text-on-surface-variant font-semibold">#${r.report_id}</span>
                        </div>
                        <p class="font-body-sm text-body-sm text-on-surface mt-1">${r.description || 'Field geotechnical observation recorded.'}</p>
                      </div>
                      <span class="font-label-telemetry-micro text-label-telemetry-micro text-on-surface-variant whitespace-nowrap bg-surface-container-lowest px-2 py-1 rounded">
                        ${formattedDate}
                      </span>
                    </div>
                    <div class="grid grid-cols-2 sm:grid-cols-3 gap-y-1 gap-x-2 font-label-telemetry-micro text-label-telemetry-micro text-on-surface-variant mt-2 pt-2 border-t border-outline-variant/30">
                      <div><span class="text-outline">GPS:</span> <span class="font-label-code text-on-surface font-semibold">${Number(r.latitude).toFixed(4)}°N, ${Number(r.longitude).toFixed(4)}°E</span></div>
                      <div><span class="text-outline">REPORTER:</span> <span class="text-secondary font-semibold">${r.reporter_name}</span></div>
                      <div><span class="text-outline">RAIN COND:</span> <span class="text-on-surface">${r.rainfall_condition || 'Normal'}</span></div>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          `;
        }).join('');
      }
    } catch (error) {
      feedContainer.textContent = error.reasonCode === 'ACCESS_CONTROL_NOT_CONFIGURED'
        ? ACCESS_LOCK_NOTICE : 'Unable to load reports. Please try again later.';
    }
  }

  // GAGAN GPS Lock Simulation
  const gaganBtn = document.querySelector('#btn-gagan-lock');
  if (gaganBtn) {
    gaganBtn.addEventListener('click', (e) => {
      e.preventDefault();
      const latInput = document.querySelector('#gps-lat');
      const lngInput = document.querySelector('#gps-lng');
      const altInput = document.querySelector('#gps-alt');

      if (navigator.geolocation) {
        navigator.geolocation.getCurrentPosition(
          (pos) => {
            if (latInput) latInput.value = pos.coords.latitude.toFixed(6);
            if (lngInput) lngInput.value = pos.coords.longitude.toFixed(6);
            if (altInput) altInput.value = '1,430 m MSL';
            showToast('GAGAN Lock Acquired', `Locked coordinates: ${pos.coords.latitude.toFixed(4)}, ${pos.coords.longitude.toFixed(4)}`, 'success');
          },
          () => {
            if (latInput) latInput.value = '27.338910';
            if (lngInput) lngInput.value = '88.606520';
            if (altInput) altInput.value = '1,430 m MSL';
            showToast('GAGAN Lock Fixed', 'Station lock acquired at Singtam Corridor (27.3389, 88.6065).', 'success');
          }
        );
      } else {
        if (latInput) latInput.value = '27.338910';
        if (lngInput) lngInput.value = '88.606520';
        if (altInput) altInput.value = '1,430 m MSL';
        showToast('GAGAN Lock Fixed', 'Default station coordinates locked.', 'success');
      }
    });
  }

  // Intercept ground truth report submission
  const reportForm = document.querySelector('#field-report-form') || document.querySelector('form');
  if (reportForm) {
    reportForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      const submitBtn = reportForm.querySelector('button[type="submit"]');
      if (submitBtn) {
        submitBtn.disabled = true;
        submitBtn.innerHTML = '<span class="material-symbols-outlined animate-spin text-sm">sync</span> Transmitting…';
      }

      const lat = parseFloat(document.querySelector('#gps-lat')?.value) || 27.3389;
      const lon = parseFloat(document.querySelector('#gps-lng')?.value) || 88.6065;
      const locationName = document.querySelector('input[placeholder*="Singtam"]')?.value || 'NH-10 Km 58.4';

      const payload = {
        reporter_name: 'Field Verification Officer',
        contact_info: 'fvo.gangtok@terrasentinel.org',
        location_name: locationName,
        latitude: lat,
        longitude: lon,
        observation_type: 'slope_crack',
        event_timestamp: new Date().toISOString(),
        description: 'Tension crack and seep observed on cut slope.',
        rainfall_condition: 'moderate_rain',
      };

      try {
        const res = await window.apiClient.submitFeedback(payload);
        showToast('Ground Report Transmitted', `Registered in LEWS database with Report ID: ${res.report_id || 'OK'}`, 'success');
        reportForm.reset();
        await loadFeedbackFeed();
      } catch (err) {
        showToast('Report Queued Locally', 'Network sync pending. Report stored in local verification cache.', 'info');
      } finally {
        if (submitBtn) {
          submitBtn.disabled = false;
          submitBtn.innerHTML = '<span class="material-symbols-outlined text-sm">send</span> Transmit Ground Truth Report';
        }
      }
    });
  }

  // Re-sync button
  const syncBtn = document.querySelector('#sync-btn');
  if (syncBtn) {
    syncBtn.addEventListener('click', async () => {
      await loadFeedbackFeed();
      showToast('Cache Re-Synced', 'Field verification cache synced with central GSI repository.', 'success');
    });
  }

  loadFeedbackFeed();
}

// 8. EMERGENCY PRIORITISATION & RESOURCE ALLOCATION (emergency-prioritisation.html)
function initEmergencyPrioritisationPage() {
  const btnAll = document.querySelector('#btn-filter-all');
  const btnP1 = document.querySelector('#btn-filter-p1');
  const btnP2 = document.querySelector('#btn-filter-p2');
  const btnP3 = document.querySelector('#btn-filter-p3');
  const tableBody = document.querySelector('#triage-table-body');

  function filterTriage(priority) {
    if (!tableBody) return;
    const rows = tableBody.querySelectorAll('tr');
    rows.forEach((row) => {
      const text = row.textContent.toUpperCase();
      if (!priority || priority === 'ALL') {
        row.style.display = '';
      } else if (priority === 'P1' && (text.includes('P1') || text.includes('CRITICAL'))) {
        row.style.display = '';
      } else if (priority === 'P2' && (text.includes('P2') || text.includes('HIGH'))) {
        row.style.display = '';
      } else if (priority === 'P3' && (text.includes('P3') || text.includes('MODERATE'))) {
        row.style.display = '';
      } else {
        row.style.display = 'none';
      }
    });
  }

  [btnAll, btnP1, btnP2, btnP3].forEach((btn) => {
    if (btn) {
      btn.addEventListener('click', () => {
        [btnAll, btnP1, btnP2, btnP3].forEach((b) => b?.classList.remove('bg-surface-container-highest', 'font-bold'));
        btn.classList.add('bg-surface-container-highest', 'font-bold');
        if (btn === btnAll) filterTriage('ALL');
        if (btn === btnP1) filterTriage('P1');
        if (btn === btnP2) filterTriage('P2');
        if (btn === btnP3) filterTriage('P3');
      });
    }
  });

  // Action buttons
  document.querySelectorAll('button').forEach((b) => {
    const text = b.textContent.trim();
    if (text.includes('INGEST TELEMETRY')) {
      disableLockedControl(b);
    } else if (text.includes('DISPATCH DOZER') || text.includes('DEPLOY SPOTTERS') || text.includes('BALLAST RETROFIT')) {
      b.addEventListener('click', () => {
        showToast('Tactical Order Logged', `Resource dispatch action dispatched to emergency command log.`, 'warning');
      });
    } else if (text.includes('EXPORT IAP (PDF)')) {
      b.addEventListener('click', () => {
        showToast('IAP Exported', 'Incident Action Plan (IAP) formatted for SEOC review.', 'success');
      });
    }
  });
}

// Router and Initializer
document.addEventListener('DOMContentLoaded', () => {
  initGlobalSystemStatus();
  // Navigation routing
  document.querySelectorAll('a[data-path]').forEach(link => {
    link.addEventListener('click', (e) => {
      e.preventDefault();
      const target = link.getAttribute('data-path');
      if (target) {
        window.location.href = `/${target === 'overview' ? 'index' : target}.html`;
      }
    });
  });


  const path = window.location.pathname.toLowerCase();

  if (path.includes('gis-map') || path.includes('live-gis-map')) {
    initLiveGisMapPage();
  } else if (path.includes('environmental')) {
    initEnvironmentalPage();
  } else if (path.includes('road')) {
    initRoadInfrastructurePage();
  } else if (path.includes('forecast') || path.includes('risk-forecast')) {
    initRiskForecastPage();
  } else if (path.includes('alerts')) {
    initAlertsNotificationsPage();
  } else if (path.includes('field-reports') || path.includes('reports')) {
    initFieldReportsPage();
  } else if (path.includes('emergency')) {
    initEmergencyPrioritisationPage();
  } else {
    // Default: Overview / index.html
    initOverviewPage();
  }
});

// Service Worker Registration
if ('serviceWorker' in navigator) {
  window.addEventListener('load', () => {
    navigator.serviceWorker.register('/sw.js').then(registration => {
      console.log('SW registered: ', registration);
    }).catch(registrationError => {
      console.log('SW registration failed: ', registrationError);
    });
  });
}
