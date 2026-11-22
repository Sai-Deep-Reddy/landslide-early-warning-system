import urllib.request
import ssl
import json
import re

ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE

url = "https://bharatlas.com/view/gsi_landslide_inventory"
req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})

try:
    with urllib.request.urlopen(req, context=ctx, timeout=10) as r:
        html = r.read().decode("utf-8", errors="ignore")
        print(f"Page loaded: {len(html)} bytes")
        
        # Look for parquet, geojson, pmtiles download URLs in HTML
        urls = re.findall(r'href=[\'"]?([^\'" >]+(?:parquet|geojson|json|pmtiles|zip))', html, re.IGNORECASE)
        print("Found data links:", urls)
        
        # Also look for api or storage endpoints
        api_urls = re.findall(r'https?://[^\'" >]+(?:parquet|geojson|tiles|data)[^\'" >]*', html, re.IGNORECASE)
        print("Storage/API links:", api_urls[:10])
except Exception as e:
    print("Error:", e)
