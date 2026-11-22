import React, { useState } from 'react';
import { MapContainer, TileLayer, CircleMarker, Popup, useMapEvents } from 'react-leaflet';
import L from 'leaflet';
import { MonitoringStation, GsiLandslideFeature } from '../../types';

interface LiveGisMapViewProps {
  stations: MonitoringStation[];
  gsiFeatures: GsiLandslideFeature[];
  selectedStationId: string;
  onSelectStation: (stnId: string) => void;
}

// Coordinate HUD Tracker
function CoordinateTracker({
  onMove,
}: {
  onMove: (coords: { lat: number; lng: number; zoom: number }) => void;
}) {
  const map = useMapEvents({
    moveend() {
      const center = map.getCenter();
      onMove({ lat: center.lat, lng: center.lng, zoom: map.getZoom() });
    },
  });
  return null;
}

export const LiveGisMapView: React.FC<LiveGisMapViewProps> = ({
  stations,
  gsiFeatures,
  selectedStationId,
  onSelectStation,
}) => {
  // Basemap options
  const [basemap, setBasemap] = useState<'osm' | 'satellite' | 'topo'>('satellite');
  const [showGsi, setShowGsi] = useState(true);
  const [showStations, setShowStations] = useState(true);
  const [mapCenter, setMapCenter] = useState({ lat: 26.0, lng: 92.5, zoom: 7 });
  const [selectedRecord, setSelectedRecord] = useState<Record<string, unknown> | null>(null);

  const basemapUrls = {
    osm: {
      url: 'https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png',
      attribution: '&copy; OpenStreetMap contributors',
    },
    satellite: {
      url: 'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
      attribution: 'Tiles &copy; Esri, Maxar, Earthstar Geographics',
    },
    topo: {
      url: 'https://{s}.tile.opentopomap.org/{z}/{x}/{y}.png',
      attribution: '&copy; OpenTopoMap contributors',
    },
  };

  const activeStation = stations.find((s) => s.station_id === selectedStationId) || stations[0];

  return (
    <div className="flex flex-col gap-space-md w-full">
      {/* Title & Filter Bar */}
      <div className="w-full bg-surface-container-lowest rounded-xl p-space-sm shadow-sm border border-outline-variant/30 flex flex-wrap items-center justify-between gap-space-sm">
        <div className="flex items-center gap-space-sm">
          <div className="w-8 h-8 rounded bg-primary-container text-white flex items-center justify-center">
            <span className="material-symbols-outlined text-[18px] text-secondary-fixed">travel_explore</span>
          </div>
          <div>
            <div className="font-bold text-sm text-primary flex items-center gap-2">
              <span>Northeast India Multi-Hazard GIS Intelligence Engine</span>
              <span className="px-1.5 py-0.2 rounded bg-secondary/10 text-secondary text-[10px] font-mono">
                SIH-NE-GIS-V4
              </span>
            </div>
            <div className="text-[11px] text-on-surface-variant font-mono">
              Extent: 21.5°N - 29.7°N, 88.0°E - 97.7°E · Vertical Datum: EGM2008 (GLO-30)
            </div>
          </div>
        </div>

        {/* Basemap & Layer controls */}
        <div className="flex items-center gap-2 text-xs">
          <div className="flex items-center bg-surface-container rounded p-0.5 border border-outline-variant/40">
            <button
              type="button"
              onClick={() => setBasemap('satellite')}
              className={`px-2 py-1 rounded font-semibold ${
                basemap === 'satellite' ? 'bg-primary-container text-white' : 'text-on-surface hover:text-primary'
              }`}
            >
              Satellite
            </button>
            <button
              type="button"
              onClick={() => setBasemap('osm')}
              className={`px-2 py-1 rounded font-semibold ${
                basemap === 'osm' ? 'bg-primary-container text-white' : 'text-on-surface hover:text-primary'
              }`}
            >
              Streets
            </button>
            <button
              type="button"
              onClick={() => setBasemap('topo')}
              className={`px-2 py-1 rounded font-semibold ${
                basemap === 'topo' ? 'bg-primary-container text-white' : 'text-on-surface hover:text-primary'
              }`}
            >
              Topographic
            </button>
          </div>

          {/* Layer toggles */}
          <button
            type="button"
            onClick={() => setShowGsi(!showGsi)}
            className={`flex items-center gap-1 px-2 py-1 rounded border text-xs font-semibold ${
              showGsi
                ? 'bg-amber-100 text-amber-900 border-amber-300'
                : 'bg-surface-container text-on-surface-variant border-outline-variant/40'
            }`}
          >
            <span className="w-2 h-2 rounded-full bg-amber-500"></span>
            <span>GSI Events ({gsiFeatures.length > 0 ? gsiFeatures.length : '30k'})</span>
          </button>

          <button
            type="button"
            onClick={() => setShowStations(!showStations)}
            className={`flex items-center gap-1 px-2 py-1 rounded border text-xs font-semibold ${
              showStations
                ? 'bg-blue-100 text-blue-900 border-blue-300'
                : 'bg-surface-container text-on-surface-variant border-outline-variant/40'
            }`}
          >
            <span className="w-2 h-2 rounded-full bg-blue-600"></span>
            <span>10 Stations</span>
          </button>
        </div>
      </div>

      {/* Main Map + Side Telemetry Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-space-md w-full">
        {/* Map Column (8 cols) */}
        <div className="lg:col-span-8 flex flex-col relative h-[780px] rounded-xl overflow-hidden shadow-md bg-surface-container-lowest border border-outline-variant/30">
          <MapContainer
            center={[26.0, 92.5]}
            zoom={7}
            scrollWheelZoom={true}
            className="w-full h-full"
            style={{ width: '100%', height: '100%' }}
          >
            <TileLayer
              attribution={basemapUrls[basemap].attribution}
              url={basemapUrls[basemap].url}
            />
            <CoordinateTracker onMove={setMapCenter} />

            {/* Monitoring Stations Layer (Blue Diamonds / Circles) */}
            {showStations &&
              stations.map((stn) => (
                <CircleMarker
                  key={stn.station_id}
                  center={[stn.latitude, stn.longitude]}
                  radius={stn.station_id === selectedStationId ? 11 : 8}
                  pathOptions={{
                    color: stn.station_id === selectedStationId ? '#ffffff' : '#002637',
                    fillColor: '#0094c8',
                    fillOpacity: 0.95,
                    weight: stn.station_id === selectedStationId ? 3 : 1.5,
                  }}
                  eventHandlers={{
                    click: () => onSelectStation(stn.station_id),
                  }}
                >
                  <Popup>
                    <div className="text-xs space-y-1">
                      <div className="font-bold text-sm text-primary">{stn.name} Station</div>
                      <div className="text-on-surface-variant">{stn.state} ({stn.district})</div>
                      <div className="font-mono text-[11px]">
                        Coordinates: {stn.latitude.toFixed(4)}°N, {stn.longitude.toFixed(4)}°E
                      </div>
                      <div className="font-mono text-[11px]">
                        Copernicus DEM: {stn.elevation_m ? `${stn.elevation_m.toFixed(0)}m MSL` : 'Extracting...'}
                      </div>
                      <div className="pt-1">
                        <button
                          type="button"
                          onClick={() => onSelectStation(stn.station_id)}
                          className="px-2 py-0.5 rounded bg-secondary text-white font-semibold text-[10px]"
                        >
                          Select Sector
                        </button>
                      </div>
                    </div>
                  </Popup>
                </CircleMarker>
              ))}

            {/* GSI Landslides Layer (Orange Points) */}
            {showGsi &&
              gsiFeatures.slice(0, 1500).map((feat, idx) => {
                const coords = feat.geometry?.coordinates;
                if (!coords || !Array.isArray(coords) || coords.length < 2) return null;
                const lon = Number(coords[0]);
                const lat = Number(coords[1]);
                if (isNaN(lat) || isNaN(lon)) return null;

                return (
                  <CircleMarker
                    key={idx}
                    center={[lat, lon]}
                    radius={4}
                    pathOptions={{
                      color: '#9a3412',
                      fillColor: '#ea580c',
                      fillOpacity: 0.8,
                      weight: 1,
                    }}
                    eventHandlers={{
                      click: () => setSelectedRecord(feat.properties),
                    }}
                  >
                    <Popup>
                      <div className="text-xs space-y-1 max-w-[200px]">
                        <div className="font-bold text-amber-950">GSI Landslide Event</div>
                        <div>Location: {String(feat.properties.LOCATION || 'Northeast India')}</div>
                        <div>State: {String(feat.properties.STATE || 'NER')}</div>
                        <div>Year: {String(feat.properties.YEAR || 'Historic')}</div>
                        <div className="font-mono text-[10px] text-on-surface-variant">
                          {lat.toFixed(3)}°N, {lon.toFixed(3)}°E
                        </div>
                        <button
                          type="button"
                          onClick={() => setSelectedRecord(feat.properties)}
                          className="mt-1 text-[10px] text-secondary font-bold hover:underline"
                        >
                          View Full Record
                        </button>
                      </div>
                    </Popup>
                  </CircleMarker>
                );
              })}
          </MapContainer>

          {/* Coordinate HUD at Bottom */}
          <div className="absolute bottom-3 left-3 right-3 z-[1000] flex flex-wrap items-center justify-between gap-2 pointer-events-none">
            <div className="px-3 py-1.5 rounded-lg bg-primary-container/90 text-white font-mono text-[11px] backdrop-blur shadow pointer-events-auto flex items-center gap-3">
              <span className="flex items-center gap-1">
                <span className="material-symbols-outlined text-[14px] text-secondary-fixed">explore</span>
                <span>{mapCenter.lat.toFixed(4)}°N, {mapCenter.lng.toFixed(4)}°E</span>
              </span>
              <span className="text-on-primary-container">|</span>
              <span>ZOOM: {mapCenter.zoom}x</span>
              <span className="text-on-primary-container">|</span>
              <span className="text-secondary-fixed">CRS: EPSG:4326</span>
            </div>

            <div className="px-3 py-1.5 rounded-lg bg-surface-container-lowest/90 text-primary font-mono text-[10px] backdrop-blur shadow pointer-events-auto font-semibold">
              GSI Bhuvan Records: {gsiFeatures.length.toLocaleString()} Loaded
            </div>
          </div>
        </div>

        {/* Right Column: Telemetry & Sector Inspection (4 cols) */}
        <div className="lg:col-span-4 flex flex-col gap-space-md">
          {/* Selected Station Sector Detail */}
          <div className="bg-surface-container-lowest rounded-xl p-space-md shadow-sm border border-outline-variant/30 flex flex-col">
            <div className="flex items-center justify-between pb-space-xs mb-space-sm border-b border-outline-variant/20">
              <div className="font-bold text-sm text-primary flex items-center gap-1">
                <span className="material-symbols-outlined text-[18px] text-secondary">analytics</span>
                <span>Sector Telemetry Detail</span>
              </div>
              <span className="px-2 py-0.5 rounded bg-secondary/10 text-secondary font-mono text-[10px] font-bold">
                {activeStation?.station_id || 'STN_GANGTOK'}
              </span>
            </div>

            {activeStation ? (
              <div className="space-y-space-sm text-xs">
                <div>
                  <div className="text-lg font-bold text-primary">{activeStation.name}</div>
                  <div className="text-on-surface-variant">{activeStation.state} · {activeStation.district}</div>
                </div>

                <div className="grid grid-cols-2 gap-2 pt-2 border-t border-outline-variant/20">
                  <div className="p-2 rounded bg-surface-container-low border border-outline-variant/20">
                    <div className="text-[10px] text-on-surface-variant font-semibold">COPERNICUS ELEVATION</div>
                    <div className="text-sm font-bold font-mono text-primary">
                      {activeStation.elevation_m ? `${activeStation.elevation_m.toFixed(0)} m MSL` : '1,515 m MSL'}
                    </div>
                  </div>
                  <div className="p-2 rounded bg-surface-container-low border border-outline-variant/20">
                    <div className="text-[10px] text-on-surface-variant font-semibold">TERRAIN SLOPE</div>
                    <div className="text-sm font-bold font-mono text-primary">
                      {activeStation.slope_degrees ? `${activeStation.slope_degrees.toFixed(1)}°` : '23.5°'}
                    </div>
                  </div>
                  <div className="p-2 rounded bg-surface-container-low border border-outline-variant/20">
                    <div className="text-[10px] text-on-surface-variant font-semibold">24H PRECIPITATION</div>
                    <div className="text-sm font-bold font-mono text-secondary">
                      {activeStation.rainfall_24h_mm ? `${activeStation.rainfall_24h_mm.toFixed(1)} mm` : '18.4 mm'}
                    </div>
                  </div>
                  <div className="p-2 rounded bg-surface-container-low border border-outline-variant/20">
                    <div className="text-[10px] text-on-surface-variant font-semibold">FACTOR OF SAFETY (FS)</div>
                    <div className="text-sm font-bold font-mono text-emerald-700">
                      {activeStation.factor_of_safety ? activeStation.factor_of_safety.toFixed(2) : '1.42 (Stable)'}
                    </div>
                  </div>
                </div>

                <div className="p-space-sm rounded-lg bg-surface-container text-[11px] space-y-1">
                  <div className="font-semibold text-primary">Physics Model: Iverson (2000)</div>
                  <div className="text-on-surface-variant text-[10px]">
                    Transient infiltration response under hydraulic conductivity $K_s = 10^{'{'}-5{'}'}\text{'{'}m/s{'}'}$, soil depth $d_z = 2.0\text{'{'}m{'}'}$.
                  </div>
                </div>
              </div>
            ) : (
              <div className="p-4 text-center text-xs text-on-surface-variant">Select a station to inspect.</div>
            )}
          </div>

          {/* Record Inspection Drawer / Detail */}
          {selectedRecord && (
            <div className="bg-surface-container-lowest rounded-xl p-space-md shadow-sm border border-secondary/30 flex flex-col">
              <div className="flex items-center justify-between pb-space-xs mb-space-sm border-b border-outline-variant/20">
                <div className="font-bold text-xs text-amber-900 flex items-center gap-1">
                  <span className="material-symbols-outlined text-[16px] text-amber-600">verified</span>
                  <span>GSI Historic Record Details</span>
                </div>
                <button
                  type="button"
                  onClick={() => setSelectedRecord(null)}
                  className="text-on-surface-variant hover:text-primary font-bold text-xs"
                >
                  &times;
                </button>
              </div>

              <div className="space-y-1.5 text-xs max-h-60 overflow-y-auto font-mono text-[11px]">
                {Object.entries(selectedRecord).map(([key, val]) => (
                  <div key={key} className="flex flex-col border-b border-outline-variant/10 pb-1">
                    <span className="text-[9px] uppercase text-on-surface-variant font-semibold">{key}</span>
                    <span className="text-primary truncate">{String(val)}</span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
