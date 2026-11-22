import pandas as pd

df = pd.read_csv(r"C:\Users\saide\OneDrive\Desktop\PS26001\ml_pipeline\gsi_ner_landslides.csv")
sikkim = df[df["STATE"] == "Sikkim"].copy()

print("GSI Sikkim Records Count:", len(sikkim))
print("Districts in Sikkim:\n", sikkim["DISTRICT"].value_counts(dropna=False))
print("\nInitiation / Year information:\n", sikkim["INITIATION"].value_counts(dropna=False).head(15))
print("\nLatitude range:", sikkim["LATITUDE"].min(), "to", sikkim["LATITUDE"].max())
print("Longitude range:", sikkim["LONGITUDE"].min(), "to", sikkim["LONGITUDE"].max())

sample = sikkim[["SLIDE_NAME", "DISTRICT", "LATITUDE", "LONGITUDE", "TRIGGERING", "FAILURE_MECHANISM", "INITIATION"]].head(5)
print("\nSample GSI Sikkim entries:")
print(sample)
