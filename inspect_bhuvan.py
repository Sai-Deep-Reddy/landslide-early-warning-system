import urllib.request
import ssl

ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE

url = "https://bhuvan-vec2.nrsc.gov.in/bhuvan/wfs?service=WFS&version=1.0.0&request=GetCapabilities"
req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})

try:
    with urllib.request.urlopen(req, context=ctx, timeout=10) as r:
        content = r.read().decode("utf-8", errors="ignore")
        print("=== Bhuvan WFS Response ===")
        print(content)
except Exception as e:
    print(f"Error: {e}")
