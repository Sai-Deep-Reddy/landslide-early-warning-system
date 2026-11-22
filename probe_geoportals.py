import urllib.request
import ssl
import json
import xml.etree.ElementTree as ET

ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE

candidates = [
    ("Bhuvan WMS Vec1", "https://bhuvan-vec1.nrsc.gov.in/bhuvan/wms?service=WMS&version=1.1.1&request=GetCapabilities"),
    ("Bhuvan WFS Vec2", "https://bhuvan-vec2.nrsc.gov.in/bhuvan/wfs?service=WFS&version=1.0.0&request=GetCapabilities"),
    ("Bhuvan App1 WMS", "https://bhuvan-app1.nrsc.gov.in/bhuvan/wms?service=WMS&version=1.1.1&request=GetCapabilities"),
    ("NDEM GeoServer WMS", "https://ndem.nrsc.gov.in/geoserver/wms?request=GetCapabilities"),
    ("NDEM GeoServer OWS", "https://ndem.nrsc.gov.in/geoserver/ows?service=WFS&version=1.0.0&request=GetCapabilities"),
    ("NASA Disasters ArcGIS Landslide", "https://maps.disasters.nasa.gov/ags04/rest/services/landslide?f=pjson"),
    ("NASA Disasters Root", "https://maps.disasters.nasa.gov/ags04/rest/services?f=pjson"),
    ("NASA SEDAC Global Landslide WMS", "https://sedac.ciesin.columbia.edu/geoserver/wms?service=WMS&request=GetCapabilities")
]

print(f"Probing {len(candidates)} candidate geoportals from this machine...\n")

results = []
for name, url in candidates:
    print(f"Checking: {name} ({url[:65]}...)")
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
        with urllib.request.urlopen(req, context=ctx, timeout=8) as resp:
            code = resp.getcode()
            content_type = resp.headers.get("Content-Type", "")
            data = resp.read()
            size = len(data)
            
            # Check for layer keywords in XML/JSON
            sample = data.decode("utf-8", errors="ignore")
            has_landslide = "landslide" in sample.lower()
            has_slope = "slope" in sample.lower()
            has_hazard = "hazard" in sample.lower()
            
            print(f"  -> SUCCESS HTTP {code} | {content_type} | {size} bytes")
            print(f"     Keywords found: landslide={has_landslide}, slope={has_slope}, hazard={has_hazard}")
            if sample.startswith("<?xml") or "<WMS_Capabilities" in sample or "<WFS_Capabilities" in sample:
                print(f"     Valid OGC XML Capabilities document returned!\n")
            elif sample.startswith("{") or sample.startswith("["):
                print(f"     Valid JSON REST API returned!\n")
            else:
                print(f"     Preview: {sample[:120].strip()}...\n")
                
            results.append({"name": name, "url": url, "status": "LIVE", "code": code, "keywords": {"landslide": has_landslide, "slope": has_slope, "hazard": has_hazard}})
    except Exception as e:
        err_msg = f"{type(e).__name__}: {str(e)[:80]}"
        print(f"  -> FAILED: {err_msg}\n")
        results.append({"name": name, "url": url, "status": "FAILED", "error": err_msg})

with open("probe_results.json", "w", encoding="utf-8") as f:
    json.dump(results, f, indent=2)

print("\nFull probe report saved to probe_results.json")
