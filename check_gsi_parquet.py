import urllib.request
import ssl

ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE

url = "https://pub-0429b8e3b5a946e69ea007df844a6f1c.r2.dev/environment/gsi-landslide-inventory/GSI_Landslide_Inventory.parquet"
req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "Mozilla/5.0"})

try:
    with urllib.request.urlopen(req, context=ctx, timeout=10) as r:
        print("Status:", r.getcode())
        print("Content-Length:", r.headers.get("Content-Length"))
        print("Content-Type:", r.headers.get("Content-Type"))
        size_mb = int(r.headers.get("Content-Length", 0)) / (1024 * 1024)
        print(f"File Size: {size_mb:.2f} MB")
except Exception as e:
    print("Error:", e)
