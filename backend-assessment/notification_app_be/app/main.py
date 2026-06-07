import sys
from pathlib import Path
from fastapi import FastAPI

# Add backend-assessment root to path to import logging_middleware
base_dir = Path(__file__).resolve().parents[2]
if str(base_dir) not in sys.path:
    sys.path.insert(0, str(base_dir))

from logging_middleware.app.logger import Log
from .routes.notifications import router as notifications_router

app = FastAPI(
    title="Campus Notifications Backend Service",
    description="Prioritizes notifications using priority inbox algorithm",
    version="1.0.0"
)

# Register routes
app.include_router(notifications_router)

@app.on_event("startup")
def startup_event():
    Log("backend", "info", "middleware", "Notification Backend Service starting up")

@app.on_event("shutdown")
def shutdown_event():
    Log("backend", "info", "middleware", "Notification Backend Service shutting down")

@app.get("/")
def read_root():
    Log("backend", "debug", "route", "Root endpoint accessed")
    return {"service": "Campus Notifications Backend", "status": "running"}
