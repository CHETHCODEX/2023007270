import sys
from pathlib import Path
from datetime import datetime
from fastapi import APIRouter, HTTPException, Query
import requests

# Add backend-assessment root to path to import logging_middleware
base_dir = Path(__file__).resolve().parents[3]
if str(base_dir) not in sys.path:
    sys.path.insert(0, str(base_dir))

from logging_middleware.app.logger import Log
from logging_middleware.app.auth import get_token
from ..config.config import BASE_URL

router = APIRouter()

def get_priority_key(n):
    t_type = n.get("Type", "").strip().capitalize()
    # Priority weight mapping: Placement (3) > Result (2) > Event (1)
    weight = 0
    if t_type == "Placement":
        weight = 3
    elif t_type == "Result":
        weight = 2
    elif t_type == "Event":
        weight = 1
        
    ts_str = n.get("Timestamp", "")
    try:
        ts = datetime.strptime(ts_str, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        ts = datetime.min
        
    return (weight, ts)

@router.get("/priority-notifications")
def get_priority_notifications(n: int = Query(10, ge=1, le=100, description="Number of priority notifications to return"), retry_on_401: bool = True):
    Log("backend", "info", "route", f"Received GET request on /priority-notifications with limit n={n}")
    
    token = get_token()
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }
    
    try:
        Log("backend", "info", "service", "Fetching active notifications from test server")
        res = requests.get(f"{BASE_URL}/notifications", headers=headers, timeout=10)
        
        # Handle 401 unauthorized: refresh token and retry
        if res.status_code == 401 and retry_on_401:
            Log("backend", "warn", "service", "Token expired when fetching notifications. Refreshing token.")
            token = get_token(force_refresh=True)
            headers["Authorization"] = f"Bearer {token}"
            res = requests.get(f"{BASE_URL}/notifications", headers=headers, timeout=10)

        if res.status_code != 200:
            Log("backend", "error", "service", f"Failed to fetch notifications. Status: {res.status_code}")
            raise HTTPException(status_code=res.status_code, detail="Failed to fetch notifications from test server")
            
        notifications_data = res.json().get("notifications", [])
        Log("backend", "info", "service", f"Fetched {len(notifications_data)} notifications from test server")
        
        # Sort by priority key (weight, timestamp) descending
        Log("backend", "debug", "service", "Sorting notifications by priority weight and recency")
        sorted_notifications = sorted(
            notifications_data,
            key=get_priority_key,
            reverse=True
        )
        
        priority_notifications = sorted_notifications[:n]
        Log("backend", "info", "service", f"Successfully prioritized and returning top {len(priority_notifications)} notifications")
        return {"notifications": priority_notifications}
        
    except requests.RequestException as e:
        Log("backend", "fatal", "service", f"Network error when fetching notifications: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Central test server connection failed: {str(e)}")
