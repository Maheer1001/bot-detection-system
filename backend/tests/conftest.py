"""Makes the backend's packages importable when pytest runs from any folder."""

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

collect_ignore = ["test_api.py"]
