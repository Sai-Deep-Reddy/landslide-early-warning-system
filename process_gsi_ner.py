import pandas as pd
import os

parquet_path = r"C:\Users\saide\OneDrive\Desktop\PS26001\ml_pipeline\gsi_landslide_inventory.parquet"
df = pd.read_parquet(parquet_path)

ner_states = [
    "Sikkim",
    "West Bengal",
    "Assam",
    "Meghalaya",
    "Arunachal Pradesh",
    "Nagaland",
    "Manipur",
    "Mizoram",
    "Tripura"
]

# Filter for NER states
df_ner = df[df["STATE"].isin(ner_states)].copy()
print(f"Total NER GSI Landslide records: {len(df_ner)}")
print("\nNER Breakdown by State:")
print(df_ner["STATE"].value_counts())

print("\nNER Breakdown by Failure Mechanism:")
print(df_ner["FAILURE_MECHANISM"].value_counts().head(8))

print("\nTriggering factor counts:")
print(df_ner["TRIGGERING"].value_counts().head(8))

out_csv = r"C:\Users\saide\OneDrive\Desktop\PS26001\ml_pipeline\gsi_ner_landslides.csv"
df_ner.to_csv(out_csv, index=False)
print(f"\nSaved filtered NER GSI records to: {out_csv} ({os.path.getsize(out_csv)} bytes)")
