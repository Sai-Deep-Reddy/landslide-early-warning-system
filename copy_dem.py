import os
import shutil

src = r"C:\Users\saide\.gemini\antigravity\scratch\landslide-early-warning-system\backend\app\data\dem\terrain_sikkim.npz"
dst_dir = r"C:\Users\saide\OneDrive\Desktop\PS26001\backend\app\data\dem"
os.makedirs(dst_dir, exist_ok=True)
dst = os.path.join(dst_dir, "terrain_sikkim.npz")
shutil.copy2(src, dst)
print("Copied successfully! Size:", os.path.getsize(dst))
