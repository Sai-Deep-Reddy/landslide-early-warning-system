import os
import numpy as np

src = r"C:\Users\saide\.gemini\antigravity\scratch\landslide-early-warning-system\backend\app\data\sikkim_srtm_1arcsec_real.npz"
if os.path.exists(src):
    d = np.load(src)
    print("Keys in npz:", d.files)
    for k in d.files:
        val = d[k]
        if hasattr(val, "shape"):
            print(f"  {k}: shape={val.shape}, dtype={val.dtype}, min={val.min()}, max={val.max()}")
        else:
            print(f"  {k}: {val}")
else:
    print(f"File not found: {src}")
