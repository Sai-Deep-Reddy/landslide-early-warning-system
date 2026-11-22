import numpy as np

path = r"C:\Users\saide\.gemini\antigravity\scratch\landslide-early-warning-system\backend\app\data\dem\terrain_sikkim.npz"
d = np.load(path)
print("Keys in terrain_sikkim.npz:", d.files)
for k in d.files:
    v = d[k]
    if hasattr(v, "shape"):
        print(f"  {k}: shape={v.shape}, dtype={v.dtype}, min={v.min()}, max={v.max()}")
    else:
        print(f"  {k}: {v}")
