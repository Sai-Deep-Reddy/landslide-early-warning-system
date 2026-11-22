import os

cur = os.path.abspath(r"C:\Users\saide\OneDrive\Desktop\PS26001\backend\app\services\ml_engine.py")
p1 = os.path.dirname(cur)
p2 = os.path.dirname(p1)
p3 = os.path.dirname(p2)
p4 = os.path.dirname(p3)

print("cur:", cur)
print("p1:", p1)
print("p2:", p2)
print("p3:", p3)
print("p4:", p4)
print("artifacts at p4:", os.path.exists(os.path.join(p4, "artifacts", "xgb_monotone.joblib")))
print("artifacts at p3:", os.path.exists(os.path.join(p3, "artifacts", "xgb_monotone.joblib")))
