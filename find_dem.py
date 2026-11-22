import os

old_proj = r"C:\Users\saide\.gemini\antigravity\scratch\landslide-early-warning-system"
for root, dirs, files in os.walk(old_proj):
    for f in files:
        if f.endswith(".npz") or "srtm" in f.lower() or "dem" in f.lower():
            print(os.path.join(root, f), os.path.getsize(os.path.join(root, f)))
