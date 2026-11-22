import urllib.request
import ssl
import os

ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE

url = "https://pub-0429b8e3b5a946e69ea007df844a6f1c.r2.dev/environment/gsi-landslide-inventory/GSI_Landslide_Inventory.parquet"
dst = r"C:\Users\saide\OneDrive\Desktop\PS26001\ml_pipeline\gsi_landslide_inventory.parquet"

print("Downloading official GSI Landslide Inventory Parquet (2.79 MB)...")
req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
with urllib.request.urlopen(req, context=ctx) as r:
    data = r.read()
    with open(dst, "wb") as f:
        f.write(data)

print(f"Downloaded successfully! Saved to: {dst} ({len(data)} bytes)")

try:
    import pandas as pd
    df = pd.read_parquet(dst)
    print("DataFrame loaded successfully!")
    print("Shape:", df.shape)
    print("Columns:", df.columns.tolist())
    print("\nFirst 3 rows:")
    print(df.head(3))
except Exception as e:
    print("Reading parquet error:", e)
