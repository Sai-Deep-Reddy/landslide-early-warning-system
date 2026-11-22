"""TerraSentinel Root Entry Point
Allows launching the FastAPI application directly from the root with:
`uvicorn main:app --host 127.0.0.1 --port 8000`
"""

import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
backend_dir = BASE_DIR / "backend"
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

from app.main import app

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
