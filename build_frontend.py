import os
import shutil
import re

SOURCE_DIR = r"C:\Users\saide\OneDrive\Desktop\PS26001\frontend_extracted\stitch_terrasentinel_gis_command_centre"
TARGET_DIR = r"C:\Users\saide\OneDrive\Desktop\PS26001\frontend"

PAGES = [
    {
        "source_sub": "northeast_regional_risk_intelligence_overview",
        "target_file": "index.html",
        "path_key": "overview",
        "title": "TerraSentinel | Northeast Regional Risk Intelligence Overview",
    },
    {
        "source_sub": "northeast_regional_risk_intelligence_overview",
        "target_file": "overview.html",
        "path_key": "overview",
        "title": "TerraSentinel | Northeast Regional Risk Intelligence Overview",
    },
    {
        "source_sub": "live_gis_risk_map_geospatial_intelligence_engine",
        "target_file": "live-gis-map.html",
        "path_key": "live-gis-map",
        "title": "TerraSentinel | Multi-Hazard Live GIS Risk Mapping & Intelligence Engine",
    },
    {
        "source_sub": "multi_source_environmental_sensor_telemetry",
        "target_file": "environmental-monitoring.html",
        "path_key": "environmental-monitoring",
        "title": "TerraSentinel | Multi-Source Environmental & Sensor Telemetry",
    },
    {
        "source_sub": "road_infrastructure_intelligence_lifeline_corridors",
        "target_file": "road-infrastructure.html",
        "path_key": "road-infrastructure",
        "title": "TerraSentinel | Road Infrastructure & Lifeline Corridors Intelligence",
    },
    {
        "source_sub": "weather_linked_risk_forecast_predictive_intelligence",
        "target_file": "risk-forecast.html",
        "path_key": "risk-forecast",
        "title": "TerraSentinel | Weather-Linked Predictive Landslide Risk Forecast",
    },
    {
        "source_sub": "alerts_notifications_early_warning_engine",
        "target_file": "alerts-notifications.html",
        "path_key": "alerts-notifications",
        "title": "TerraSentinel | Early Warning & Alerts Notification Engine",
    },
    {
        "source_sub": "field_incident_reporting_ground_verification",
        "target_file": "field-reports.html",
        "path_key": "field-reports",
        "title": "TerraSentinel | Field Incident Reporting & Ground Verification Portal",
    },
    {
        "source_sub": "emergency_prioritisation_resource_allocation",
        "target_file": "emergency-prioritisation.html",
        "path_key": "emergency-prioritisation",
        "title": "TerraSentinel | Emergency Resource Prioritisation & Allocation Engine",
    },
]

PATH_TO_HREF = {
    "overview": "/index.html",
    "live-gis-map": "/live-gis-map.html",
    "environmental-monitoring": "/environmental-monitoring.html",
    "road-infrastructure": "/road-infrastructure.html",
    "risk-forecast": "/risk-forecast.html",
    "alerts-notifications": "/alerts-notifications.html",
    "field-reports": "/field-reports.html",
    "emergency-prioritisation": "/emergency-prioritisation.html",
    "satellite-terrain": "/live-gis-map.html",
    "system-status": "/api/v1/system/status",
}

# Copy screen preview images
screens_dir = os.path.join(TARGET_DIR, "screens")
os.makedirs(screens_dir, exist_ok=True)
for p in PAGES:
    sub = os.path.join(SOURCE_DIR, p["source_sub"])
    img = os.path.join(sub, "screen.png")
    if os.path.exists(img):
        shutil.copy2(img, os.path.join(screens_dir, f"{p['path_key']}.png"))

print("Copied screen images.")

for p in PAGES:
    src_file = os.path.join(SOURCE_DIR, p["source_sub"], "code.html")
    dst_file = os.path.join(TARGET_DIR, p["target_file"])

    with open(src_file, "r", encoding="utf-8") as f:
        html = f.read()

    # 1. Ensure title tag exists
    if "<title>" in html:
        html = re.sub(r"<title>.*?</title>", f"<title>{p['title']}</title>", html)
    else:
        html = html.replace("<head>", f"<head><title>{p['title']}</title>")

    # 2. Wire navigation links for every data-path
    for path_key, href in PATH_TO_HREF.items():
        # Match <a ... data-path="path_key" ... href="#">
        pattern = rf'(<a\s+[^>]*?data-path=["\']{path_key}["\'][^>]*?)href=["\'][^"\']*["\']'
        replacement = rf'\1href="{href}"'
        html = re.sub(pattern, replacement, html)

    # 3. Update active classes in sidebar navigation
    active_key = p["path_key"]
    # Ensure current page has active link styling
    def mark_active(match):
        tag = match.group(0)
        dp = re.search(r'data-path=["\']([^"\']+)["\']', tag)
        if dp and dp.group(1) == active_key:
            # Add prominent active styles if not already active
            if "bg-secondary" not in tag and "bg-tertiary-container" not in tag:
                tag = tag.replace('class="', 'class="bg-tertiary-container text-on-tertiary font-semibold ')
        return tag

    html = re.sub(r'<a\s+[^>]*?data-path=["\'][^"\']+["\'][^>]*>', mark_active, html)

    # 4. Inject Leaflet CDN and glue scripts
    scripts_to_inject = """
    <!-- Leaflet GIS Support -->
    <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" integrity="sha256-p4NxAoJBhIIN+hmNHrzRCf9tD/miZyoHS5obTRR9BMY=" crossorigin="" />
    <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js" integrity="sha256-20nQCchB9co0qIjJZRGuk2/Z9VM+kNiyxNV1lvTlZBo=" crossorigin=""></script>
    <link rel="stylesheet" href="/styles.css">
    <script src="/api.js" defer></script>
    <script src="/app.js" defer></script>
    """
    html = html.replace("</head>", f"{scripts_to_inject}\n</head>")

    # 5. Page-specific container ID tagging for Leaflet and interactivity
    if p["path_key"] in ["overview"]:
        html = html.replace(
            '<div class="absolute inset-0 w-full h-full bg-cover bg-center"></div>',
            '<div id="overview-leaflet-map" class="absolute inset-0 w-full h-full z-0"></div>',
            1
        )
        html = html.replace("Force Sensor Ingest", "Force Sensor Ingest", 1)
        # Give force ingest button an ID
        html = re.sub(
            r'(<button\s+[^>]*?)(>.*?Force Sensor Ingest.*?</button>)',
            r'\1 id="btn-force-ingest"\2',
            html,
            flags=re.DOTALL
        )

    if p["path_key"] == "live-gis-map":
        html = html.replace(
            '<div class="absolute inset-0 w-full h-full bg-cover bg-center"></div>',
            '<div id="gis-leaflet-map" class="absolute inset-0 w-full h-full z-0"></div>',
            1
        )

    if p["path_key"] == "field-reports":
        html = html.replace('<form class="space-y-space-md">', '<form id="field-report-form" class="space-y-space-md">', 1)
        html = html.replace(
            '<div class="flex flex-col gap-space-md mt-space-md">',
            '<div id="feedback-feed-container" class="flex flex-col gap-space-md mt-space-md">',
            1
        )
        html = re.sub(
            r'(<button\s+[^>]*?)(>.*?CALIBRATE GAGAN LOCK.*?</button>)',
            r'\1 id="btn-gagan-lock"\2',
            html,
            flags=re.DOTALL
        )

    if p["path_key"] == "alerts-notifications":
        # Tag Refresh Gateways button
        html = re.sub(
            r'(<button\s+[^>]*?)(>.*?Refresh Gateways.*?</button>)',
            r'\1 id="btn-refresh-alerts"\2',
            html,
            flags=re.DOTALL
        )

        # Replace KPI counters with dynamic IDs
        kpi_replacement = """<!-- Alert Metric KPI Bar (Real-Time Database Counters) -->
<div class="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-space-sm">
<!-- Critical KPI -->
<div class="bg-surface-container-lowest border border-outline-variant/60 p-space-sm rounded-lg flex flex-col justify-between shadow-sm relative overflow-hidden">
<div class="flex items-center justify-between mb-space-xs">
<span class="font-label-telemetry-micro text-label-telemetry-micro uppercase text-on-surface-variant font-semibold">Critical Evacuations</span>
<span class="bg-error text-on-error font-label-telemetry-micro text-label-telemetry-micro px-1.5 py-0.5 rounded font-bold">RED TIER-1</span>
</div>
<div class="flex items-baseline gap-space-xs">
<span id="kpi-critical" class="font-headline-xl text-headline-xl font-bold text-error leading-none">0</span>
<span class="font-label-telemetry-micro text-label-telemetry-micro text-on-surface-variant uppercase">Active</span>
</div>
<span class="font-body-sm text-body-sm text-on-surface-variant mt-space-xs truncate">Immediate evacuation</span>
<div class="absolute bottom-0 left-0 right-0 h-1 bg-error"></div>
</div>
<!-- High Risk KPI -->
<div class="bg-surface-container-lowest border border-outline-variant/60 p-space-sm rounded-lg flex flex-col justify-between shadow-sm relative overflow-hidden">
<div class="flex items-center justify-between mb-space-xs">
<span class="font-label-telemetry-micro text-label-telemetry-micro uppercase text-on-surface-variant font-semibold">High-Risk Watches</span>
<span class="bg-on-tertiary-container text-on-tertiary font-label-telemetry-micro text-label-telemetry-micro px-1.5 py-0.5 rounded font-bold">ORANGE TIER-2</span>
</div>
<div class="flex items-baseline gap-space-xs">
<span id="kpi-high" class="font-headline-xl text-headline-xl font-bold text-on-tertiary-container leading-none">0</span>
<span class="font-label-telemetry-micro text-label-telemetry-micro text-on-surface-variant uppercase">Active</span>
</div>
<span class="font-body-sm text-body-sm text-on-surface-variant mt-space-xs truncate">Pore pressure watch</span>
<div class="absolute bottom-0 left-0 right-0 h-1 bg-on-tertiary-container"></div>
</div>
<!-- Moderate KPI -->
<div class="bg-surface-container-lowest border border-outline-variant/60 p-space-sm rounded-lg flex flex-col justify-between shadow-sm relative overflow-hidden">
<div class="flex items-center justify-between mb-space-xs">
<span class="font-label-telemetry-micro text-label-telemetry-micro uppercase text-on-surface-variant font-semibold">Moderate Advisories</span>
<span class="bg-surface-container-highest text-on-surface font-label-telemetry-micro text-label-telemetry-micro px-1.5 py-0.5 rounded font-bold">YELLOW TIER-3</span>
</div>
<div class="flex items-baseline gap-space-xs">
<span id="kpi-moderate" class="font-headline-xl text-headline-xl font-bold text-on-surface leading-none">0</span>
<span class="font-label-telemetry-micro text-label-telemetry-micro text-on-surface-variant uppercase">Active</span>
</div>
<span class="font-body-sm text-body-sm text-on-surface-variant mt-space-xs truncate">Rainfall advisory</span>
<div class="absolute bottom-0 left-0 right-0 h-1 bg-outline-variant"></div>
</div>
<!-- Database Records KPI -->
<div class="bg-surface-container-lowest border border-outline-variant/60 p-space-sm rounded-lg flex flex-col justify-between shadow-sm relative overflow-hidden">
<div class="flex items-center justify-between mb-space-xs">
<span class="font-label-telemetry-micro text-label-telemetry-micro uppercase text-on-surface-variant font-semibold">Database Records</span>
<span class="bg-secondary-container text-on-secondary-container font-label-telemetry-micro text-label-telemetry-micro px-1.5 py-0.5 rounded font-bold">TOTAL</span>
</div>
<div class="flex items-baseline gap-space-xs">
<span id="kpi-total" class="font-headline-xl text-headline-xl font-bold text-secondary leading-none">0</span>
<span class="font-label-telemetry-micro text-label-telemetry-micro text-secondary font-semibold uppercase">Total Alerts</span>
</div>
<span class="font-body-sm text-body-sm text-on-surface-variant mt-space-xs truncate">Persisted in SQLite</span>
<div class="absolute bottom-0 left-0 right-0 h-1 bg-secondary"></div>
</div>
<!-- Community Geofence KPI -->
<div class="col-span-2 sm:col-span-1 bg-surface-container-lowest border border-outline-variant/60 p-space-sm rounded-lg flex flex-col justify-between shadow-sm relative overflow-hidden">
<div class="flex items-center justify-between mb-space-xs">
<span class="font-label-telemetry-micro text-label-telemetry-micro uppercase text-on-surface-variant font-semibold">Registered Endpoints</span>
<span class="bg-primary-container text-on-primary-fixed font-label-telemetry-micro text-label-telemetry-micro px-1.5 py-0.5 rounded font-bold">DISPATCH QUEUE</span>
</div>
<div class="flex items-baseline gap-space-xs">
<span id="kpi-subscribers" class="font-headline-xl text-headline-xl font-bold text-primary leading-none">0</span>
<span class="font-label-telemetry-micro text-label-telemetry-micro text-on-surface-variant uppercase">Subscribers</span>
</div>
<span class="font-body-sm text-body-sm text-secondary font-semibold mt-space-xs truncate">Verified active recipients</span>
<div class="absolute bottom-0 left-0 right-0 h-1 bg-primary"></div>
</div>
</div>"""
        html = re.sub(
            r'<!-- Alert Metric KPI Bar -->.*?<!-- Two-Column Operations Layout -->',
            kpi_replacement + '\n<!-- Two-Column Operations Layout -->',
            html,
            flags=re.DOTALL
        )

        filter_replacement = """<!-- Filter Pill Tabs -->
<div class="flex flex-wrap items-center gap-1 pt-space-xs border-t border-outline-variant/30">
<button id="alert-filter-all" class="bg-primary text-on-primary px-space-sm py-1 rounded font-label-code text-label-code font-semibold shadow-xs">
All Alerts (<span id="count-all">0</span>)
</button>
<button id="alert-filter-critical" class="bg-surface-container text-error hover:bg-error-container hover:text-on-error-container px-space-sm py-1 rounded font-label-code text-label-code transition-colors">
Critical Tier-1 (<span id="count-critical">0</span>)
</button>
<button id="alert-filter-high" class="bg-surface-container text-on-surface hover:bg-surface-container-high px-space-sm py-1 rounded font-label-code text-label-code transition-colors">
High Tier-2 (<span id="count-high">0</span>)
</button>
<button id="alert-filter-moderate" class="bg-surface-container text-on-surface hover:bg-surface-container-high px-space-sm py-1 rounded font-label-code text-label-code transition-colors">
Moderate Tier-3 (<span id="count-moderate">0</span>)
</button>
</div>
</div>
<!-- Dynamic Real Alerts Feed Container (Replaces Fake Hardcoded Cards) -->
<div id="alerts-feed-container" class="flex flex-col gap-space-sm">
<div class="p-space-md text-center bg-surface-container-low rounded border border-outline-variant/40 text-on-surface-variant font-body-sm">
<span class="material-symbols-outlined text-2xl animate-spin text-secondary mb-1">sync</span>
<div>Loading real alerts from SQLite database...</div>
</div>
</div>
</div>"""

        html = re.sub(
            r'<!-- Filter Pill Tabs -->.*?<!-- Right Column \(45% -> 5 Cols\): Multilingual Emergency Broadcast Composer & Recipient Dispatch -->',
            filter_replacement + '\n<!-- Right Column (45% -> 5 Cols): Multilingual Emergency Broadcast Composer & Recipient Dispatch -->',
            html,
            flags=re.DOTALL
        )

        composer_replacement = """<!-- Right Column: Real Alert Dispatch & Database Persistence Console -->
<div class="lg:col-span-5 flex flex-col gap-space-sm">
<div class="bg-surface-container-lowest border border-outline-variant/70 rounded-lg p-space-md shadow-sm flex flex-col gap-space-md">
<div class="flex items-start justify-between pb-space-xs border-b border-outline-variant/40">
<div>
<div class="flex items-center gap-1 font-label-telemetry-micro text-label-telemetry-micro uppercase text-secondary font-bold">
<span class="material-symbols-outlined text-[14px]">cell_tower</span>
<span>Live Database Ingestion</span>
</div>
<h2 class="font-headline-sm text-headline-sm text-primary font-bold">
Dispatch &amp; Insert Real Alert
</h2>
</div>
<span class="bg-secondary-container text-on-secondary-container font-label-telemetry-micro text-label-telemetry-micro px-2 py-0.5 rounded font-bold uppercase">
ACTIVE SQLITE
</span>
</div>

<!-- Alert Insertion Form -->
<form id="create-real-alert-form" class="flex flex-col gap-space-sm">
<div class="flex flex-col gap-1">
<label for="alert-region" class="font-label-telemetry-micro text-label-telemetry-micro uppercase text-on-surface-variant font-semibold">
1. Target Region / Corridor Section
</label>
<select id="alert-region" required class="bg-surface-container-low border border-outline-variant/60 rounded px-space-sm py-1.5 font-body-sm text-body-sm text-on-surface font-semibold focus:outline-none focus:border-secondary">
<option value="NH-10 Teesta Gorge (Km 42 Likhuveer)">NH-10 Teesta Gorge (Km 42 Likhuveer, Sikkim-WB)</option>
<option value="Mangan Town North Axis (North Sikkim)">Mangan Town North Axis (North Sikkim)</option>
<option value="Gangtok Ridge Station (East Sikkim)" selected>Gangtok Ridge Station (East Sikkim)</option>
<option value="Namchi Market Slope (South Sikkim)">Namchi Market Slope (South Sikkim)</option>
<option value="Geyzing West Spur (West Sikkim)">Geyzing West Spur (West Sikkim)</option>
<option value="Pakyong Airport Approach (Pakyong)">Pakyong Airport Approach (Pakyong)</option>
<option value="Kalimpong 29th Mile NH-10 (West Bengal)">Kalimpong 29th Mile NH-10 (West Bengal)</option>
<option value="Kohima NH-29 Ridge (Nagaland)">Kohima NH-29 Ridge (Nagaland)</option>
<option value="Haflong Hill Cut (Assam)">Haflong Hill Cut (Assam)</option>
<option value="Aizawl North Chhim (Mizoram)">Aizawl North Chhim (Mizoram)</option>
</select>
</div>

<div class="grid grid-cols-2 gap-space-xs">
<div class="flex flex-col gap-1">
<label for="alert-severity" class="font-label-telemetry-micro text-label-telemetry-micro uppercase text-on-surface-variant font-semibold">
2. Alert Severity Tier
</label>
<select id="alert-severity" required class="bg-surface-container-low border border-outline-variant/60 rounded px-space-sm py-1.5 font-body-sm text-body-sm text-on-surface font-bold focus:outline-none focus:border-secondary">
<option value="CRITICAL" class="text-error font-bold">CRITICAL (Tier-1 Evacuation)</option>
<option value="HIGH" class="text-on-tertiary-container font-bold" selected>HIGH (Tier-2 Watch)</option>
<option value="ADVISORY" class="text-secondary font-bold">ADVISORY (Tier-3 Advisory)</option>
</select>
</div>

<div class="flex flex-col gap-1">
<label for="alert-trigger" class="font-label-telemetry-micro text-label-telemetry-micro uppercase text-on-surface-variant font-semibold">
3. Trigger Source
</label>
<select id="alert-trigger" required class="bg-surface-container-low border border-outline-variant/60 rounded px-space-sm py-1.5 font-body-sm text-body-sm text-on-surface font-medium focus:outline-none focus:border-secondary">
<option value="THRESHOLD_BREACH_MONGA2026">Rainfall Threshold (Monga 2026)</option>
<option value="PHYSICS_IVERSON_FOS">Iverson Factor of Safety &lt; 1.0</option>
<option value="STACKING_ML_FUSION">Multi-Tier Stacking Meta-Learner</option>
<option value="FIELD_INSPECTION_CRACK">Field Geological Ground Survey</option>
<option value="IMD_CLOUDBURST_RADAR">IMD Doppler Cloudburst Radar</option>
</select>
</div>
</div>

<div class="flex flex-col gap-1">
<label for="alert-summary" class="font-label-telemetry-micro text-label-telemetry-micro uppercase text-on-surface-variant font-semibold">
4. Official Early Warning Bulletin &amp; Advisory Notice
</label>
<textarea id="alert-summary" rows="3" required class="bg-surface-container-low border border-outline-variant/60 rounded p-space-sm font-body-sm text-body-sm text-on-surface focus:outline-none focus:border-secondary" placeholder="Enter official advisory summary... e.g., Critical rainfall threshold exceeded. Immediate debris flow danger. Divert vehicular traffic via Lava-Gorubathan.">Critical rainfall threshold exceeded along Gangtok Ridge corridor. Infiltration depth approaching slip surface. Advise caution on cut slopes and avoid non-essential travel.</textarea>
</div>

<div class="bg-surface-container-low p-space-sm rounded border border-outline-variant/60 flex items-center justify-between text-on-surface-variant font-label-telemetry-micro text-label-telemetry-micro">
<div class="flex items-center gap-1">
<span class="material-symbols-outlined text-[15px] text-secondary">verified_user</span>
<span>Governance: <strong>RESEARCH_ONLY</strong></span>
</div>
<span class="text-error font-semibold">OPERATIONAL WARNINGS SUPPRESSED</span>
</div>

<div class="flex flex-col sm:flex-row items-center justify-between gap-space-xs pt-space-xs border-t border-outline-variant/40">
<button type="button" id="btn-simulate-reach" class="w-full sm:w-auto bg-surface-container text-on-surface hover:bg-surface-container-high px-space-sm py-1.5 rounded border border-outline-variant/60 font-label-code text-label-code font-semibold transition-colors flex items-center justify-center gap-1">
<span class="material-symbols-outlined text-[15px]">sensors</span>
<span>Check Verified Reach</span>
</button>
<button type="submit" id="btn-insert-real-alert" class="w-full sm:w-auto bg-error text-on-error hover:bg-on-error-container px-space-md py-1.5 rounded font-label-code text-label-code font-bold transition-colors flex items-center justify-center gap-1 shadow-sm">
<span class="material-symbols-outlined text-[16px]">add_alert</span>
<span>Insert Real Alert &amp; Persist</span>
</button>
</div>
</form>
</div>"""

        html = re.sub(
            r'<!-- Right Column \(45% -> 5 Cols\): Multilingual Emergency Broadcast Composer & Recipient Dispatch -->.*?<!-- Quick Agency Relay Feed Widget -->',
            composer_replacement + '\n<!-- Quick Agency Relay Feed Widget -->',
            html,
            flags=re.DOTALL
        )

    # 6. Ensure toast container exists
    if 'id="toast-container"' not in html:
        html = html.replace("</body>", '<div id="toast-container" class="fixed bottom-5 right-5 z-50 flex flex-col gap-2 pointer-events-none"></div>\n</body>')

    with open(dst_file, "w", encoding="utf-8") as f:
        f.write(html)

    print(f"Generated: {p['target_file']} ({len(html)} bytes)")

print("All frontend pages successfully created!")
