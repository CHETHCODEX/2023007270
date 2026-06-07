import sys
from pathlib import Path

# Ensure backend-assessment root is in Python path
base_dir = Path(__file__).resolve().parents[3]
if str(base_dir) not in sys.path:
    sys.path.insert(0, str(base_dir))

from logging_middleware.app.config import ACCESS_TOKEN, BASE_URL

__all__ = ["ACCESS_TOKEN", "BASE_URL"]
