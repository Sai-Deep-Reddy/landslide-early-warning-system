"""Keep the complete pytest suite off the bundled application database."""

import atexit
import os
import shutil
import tempfile
from pathlib import Path

_TEST_DATABASE_DIR = tempfile.mkdtemp(prefix="terrasentinel-pytest-")
os.environ["DATABASE_PATH"] = str(Path(_TEST_DATABASE_DIR) / "terrasentinel-test.db")
atexit.register(shutil.rmtree, _TEST_DATABASE_DIR, ignore_errors=True)
