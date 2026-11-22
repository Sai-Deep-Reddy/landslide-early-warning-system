import pandas as pd

df = pd.read_csv(r"C:\Users\saide\OneDrive\Desktop\PS26001\ml_pipeline\features.csv")
print("Features DataFrame shape:", df.shape)
print("Columns:", df.columns.tolist())
print("Label distribution:\n", df['label'].value_counts())
print("Years distribution:\n", df['year'].value_counts().sort_index())
print("\nSample row:")
print(df.iloc[0].to_dict())
