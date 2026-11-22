import urllib.request
import ssl
import json

ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE

candidates = [
    # NASA LHASA 2.0 ArcGIS Hub services
    ("NASA LHASA ArcGIS Online Hub", "https://services9.arcgis.com/RHVPKKQg9nvBgugQ/arcgis/rest/services?f=pjson"),
    ("NASA Disasters Portal REST", "https://maps.disasters.nasa.gov/arcgis/rest/services?f=pjson"),
    ("Bhuvan WMS Vec2", "https://bhuvan-vec2.nrsc.gov.in/bhuvan/wms?service=WMS&version=1.1.1&request=GetCapabilities"),
    ("Bhuvan Thematic Services", "https://bhuvan-thematic.nrsc.gov.in/bhuvan/wms?service=WMS&version=1.1.1&request=GetCapabilities"),
    ("OpenStreetMap Vector Tiles", "https://tile.openstreetmap.org/0/0/0.png")
]

for name, url in candidates:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
    try:
        with urllib.request.urlopen(req, context=ctx, timeout=8) as r:
            code = r.getcode()
            data = r.read(1000)
            print(f"[SUCCESS {code}] {name}")
            try:
                js = json.loads(data)
                services = [s.get('name') for s in js.get('services', [])]
                print(f"   Services: {services[:8]}")
            except:
                print(f"   Snippet: {data[:120].decode('utf-8', errors='ignore').strip()}")
    except Exception as e:
        print(f"[FAILED] {name}: {e}")
