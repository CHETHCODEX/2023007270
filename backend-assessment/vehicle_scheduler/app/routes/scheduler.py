import sys
from pathlib import Path
from fastapi import APIRouter, HTTPException, Path as FastPath
import requests

# Add backend-assessment root to path to import logging_middleware
base_dir = Path(__file__).resolve().parents[3]
if str(base_dir) not in sys.path:
    sys.path.insert(0, str(base_dir))

from logging_middleware.app.logger import Log
from logging_middleware.app.auth import get_token
from ..config.config import BASE_URL
from ..services.knapsack_service import solve_knapsack

router = APIRouter()

def fetch_data_from_test_server(retry_on_401=True):
    """
    Helper function to fetch depots and vehicles from the evaluation server.
    """
    token = get_token()
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }

    try:
        Log("backend", "info", "service", "Fetching depots from test server")
        depots_res = requests.get(f"{BASE_URL}/depots", headers=headers, timeout=10)
        
        # Handle 401 unauthorized: refresh token and retry
        if depots_res.status_code == 401 and retry_on_401:
            Log("backend", "warn", "service", "Token expired when fetching depots. Refreshing token.")
            token = get_token(force_refresh=True)
            headers["Authorization"] = f"Bearer {token}"
            depots_res = requests.get(f"{BASE_URL}/depots", headers=headers, timeout=10)

        if depots_res.status_code != 200:
            Log("backend", "error", "service", f"Failed to fetch depots. Status: {depots_res.status_code}")
            raise HTTPException(status_code=depots_res.status_code, detail="Failed to fetch depots from test server")
        depots = depots_res.json().get("depots", [])

        Log("backend", "info", "service", "Fetching vehicles from test server")
        vehicles_res = requests.get(f"{BASE_URL}/vehicles", headers=headers, timeout=10)
        
        if vehicles_res.status_code == 401 and retry_on_401:
            Log("backend", "warn", "service", "Token expired when fetching vehicles. Refreshing token.")
            token = get_token(force_refresh=True)
            headers["Authorization"] = f"Bearer {token}"
            vehicles_res = requests.get(f"{BASE_URL}/vehicles", headers=headers, timeout=10)

        if vehicles_res.status_code != 200:
            Log("backend", "error", "service", f"Failed to fetch vehicles. Status: {vehicles_res.status_code}")
            raise HTTPException(status_code=vehicles_res.status_code, detail="Failed to fetch vehicles from test server")
        vehicles = vehicles_res.json().get("vehicles", [])

        Log("backend", "info", "service", f"Successfully fetched {len(depots)} depots and {len(vehicles)} vehicles")
        return depots, vehicles
    except requests.RequestException as e:
        Log("backend", "fatal", "service", f"Network connection failure: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Central test server connection failed: {str(e)}")

@router.get("/schedule/all")
def get_all_schedules():
    Log("backend", "info", "route", "Received GET request on /schedule/all")
    depots, vehicles = fetch_data_from_test_server()
    
    schedules = []
    Log("backend", "info", "service", "Beginning optimal schedule calculation for all depots")
    
    for depot in depots:
        depot_id = depot.get("ID")
        capacity = depot.get("MechanicHours", 0)
        
        Log("backend", "debug", "service", f"Solving knapsack for depot ID: {depot_id} (capacity: {capacity} hrs)")
        result = solve_knapsack(vehicles, capacity)
        
        schedules.append({
            "depotID": depot_id,
            "mechanicHours": capacity,
            "totalDuration": result["total_duration"],
            "totalImpact": result["total_impact"],
            "unusedHours": result["unused_hours"],
            "vehicles": result["vehicles"]
        })
        
    Log("backend", "info", "service", "Finished scheduling calculation for all depots")
    return {"schedules": schedules}

@router.get("/schedule/{depot_id}")
def get_single_schedule(depot_id: int = FastPath(..., description="The ID of the depot to schedule for")):
    Log("backend", "info", "route", f"Received GET request on /schedule/{depot_id}")
    depots, vehicles = fetch_data_from_test_server()
    
    # Find matching depot
    depot = next((d for d in depots if d.get("ID") == depot_id), None)
    if not depot:
        Log("backend", "warn", "route", f"Depot ID {depot_id} not found in test server depots list")
        raise HTTPException(status_code=404, detail=f"Depot ID {depot_id} not found")
        
    capacity = depot.get("MechanicHours", 0)
    Log("backend", "info", "service", f"Calculating optimal schedule for depot ID: {depot_id} (capacity: {capacity} hrs)")
    result = solve_knapsack(vehicles, capacity)
    
    Log("backend", "info", "service", f"Completed scheduling for depot ID: {depot_id}")
    return {
        "depotID": depot_id,
        "mechanicHours": capacity,
        "totalDuration": result["total_duration"],
        "totalImpact": result["total_impact"],
        "unusedHours": result["unused_hours"],
        "vehicles": result["vehicles"]
    }
