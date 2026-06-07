import requests
from .config import BASE_URL
from .auth import get_token

def Log(stack, level, package, message):
    url = f"{BASE_URL}/logs"
    token = get_token()

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }

    payload = {
        "stack": stack,
        "level": level,
        "package": package,
        "message": message
    }

    try:
        response = requests.post(
            url,
            headers=headers,
            json=payload,
            timeout=5
        )
        
        # If unauthorized, refresh token and retry once
        if response.status_code == 401:
            refreshed_token = get_token(force_refresh=True)
            headers["Authorization"] = f"Bearer {refreshed_token}"
            response = requests.post(
                url,
                headers=headers,
                json=payload,
                timeout=5
            )
            
        return response.json()
    except Exception as e:
        # Avoid throwing exception in logger to prevent cascading app failure
        return {"error": str(e)}