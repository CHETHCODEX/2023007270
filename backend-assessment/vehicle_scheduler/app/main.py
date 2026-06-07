import sys
from pathlib import Path
from fastapi import FastAPI

# Add backend-assessment root to path to import logging_middleware
base_dir = Path(__file__).resolve().parents[2]
if str(base_dir) not in sys.path:
    sys.path.insert(0, str(base_dir))

from logging_middleware.app.logger import Log
from .routes.scheduler import router as scheduler_router

app = FastAPI(
    title="Vehicle Maintenance Scheduler Microservice",
    description="Optimal vehicle scheduling using knapsack algorithm",
    version="1.0.0"
)

# Register routes
app.include_router(scheduler_router)

@app.on_event("startup")
def startup_event():
    Log("backend", "info", "middleware", "Vehicle Scheduler Microservice starting up")

@app.on_event("shutdown")
def shutdown_event():
    Log("backend", "info", "middleware", "Vehicle Scheduler Microservice shutting down")

@app.get("/")
def read_root():
    Log("backend", "debug", "route", "Root endpoint accessed")
    return {"service": "Vehicle Maintenance Scheduler", "status": "running"}
