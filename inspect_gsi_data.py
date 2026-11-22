import pandas as pd

parquet_path = r"C:\Users\saide\OneDrive\Desktop\PS26001\ml_pipeline\gsi_landslide_inventory.parquet"
df = pd.read_parquet(parquet_path)

print("=== GSI Landslide Inventory Dataset ===")
print("Total historical records:", len(df))
print("Columns:", df.columns.tolist())
print("\nUnique States / Regions represented:")
if "state" in [c.lower() for c in df.columns]:
    state_col = [c for c in df.columns if c.lower() == "state"][0]
    print(df[state_col].value_counts().head(15))
else:
    print(df.head(2))

print("\nSample records:")
for i, row in df.head(3).iterrows():
    print(f"Record {i}:")
    for k, v in row.items():
        if pd.notna(v):
            print(f"   {k}: {v}")
