import os
import shutil

src_dir = r"C:\Users\saide\.gemini\antigravity\scratch\landslide-early-warning-system\fixkit"
dst_dir = r"C:\Users\saide\OneDrive\Desktop\PS26001\ml_pipeline"

files = ["real_events.csv", "manual_events.csv", "features.csv"]
for f in files:
    sp = os.path.join(src_dir, f)
    dp = os.path.join(dst_dir, f)
    if os.path.exists(sp):
        shutil.copy2(sp, dp)
        print(f"Copied {f}: size={os.path.getsize(dp)}")
    else:
        print(f"Source not found: {sp}")
