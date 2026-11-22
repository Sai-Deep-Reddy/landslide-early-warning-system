import os

base = r"C:\Users\saide\OneDrive\Desktop\PS26001"
dirs = [
    "backend/app/api",
    "backend/app/services",
    "backend/app/models",
    "backend/app/data",
    "backend/app/static",
    "ml_pipeline",
    "artifacts",
    "tests"
]

for d in dirs:
    path = os.path.join(base, d)
    os.makedirs(path, exist_ok=True)
    init_py = os.path.join(path, "__init__.py")
    if "backend" in d:
        with open(init_py, "w", encoding="utf-8") as f:
            pass

print("All directories and __init__.py files created cleanly!")
