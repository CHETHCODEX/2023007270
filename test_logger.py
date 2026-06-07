import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "backend-assessment"))

from logging_middleware.app.logger import Log

result = Log("backend", "info", "service", "Logging middleware initialized")

print(result)
