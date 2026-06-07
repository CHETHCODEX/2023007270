import requests
import datetime
import re
from pathlib import Path
from .config import BASE_URL

REGISTRATION_PAYLOAD = {
    "email": "csubrama@gitam.in",
    "name": "chethan s",
    "rollNo": "2023007270",
    "accessCode": "wgKtgZ",
    "clientID": "dd3c4c25-723d-45ee-99ae-44a00363201f",
    "clientSecret": "MXBdUrbHBBbGAwyA"
}

_cached_token = None

def get_token(force_refresh=False) -> str:
    """
    Returns a valid authentication token. If the token is not cached,
    or if force_refresh is True, it fetches a new one from the server.
    Also dynamically updates config.py to persist the token.
    """
    global _cached_token
    
    # Import config at runtime to get current token
    from . import config
    
    current_token = config.ACCESS_TOKEN
    
    if current_token and not force_refresh:
        # Check if current_token is still valid by decoding its expiration
        # Since we don't have pyjwt installed, we can do a quick check or just use it.
        # If it fails with 401 later, we will force refresh.
        return current_token

    # Fetch new token from auth API
    auth_url = f"{BASE_URL}/auth"
    try:
        res = requests.post(auth_url, json=REGISTRATION_PAYLOAD, timeout=10)
        if res.status_code in (200, 201):
            data = res.json()
            new_token = data.get("access_token")
            if new_token:
                _cached_token = new_token
                # Persist to config.py file
                config_path = Path(__file__).resolve().parent / "config.py"
                if config_path.exists():
                    content = config_path.read_text(encoding="utf-8")
                    # Replace ACCESS_TOKEN = "..." with the new token
                    updated_content = re.sub(
                        r'ACCESS_TOKEN\s*=\s*".*?"',
                        f'ACCESS_TOKEN = "{new_token}"',
                        content
                    )
                    config_path.write_text(updated_content, encoding="utf-8")
                
                # Reload config module
                import importlib
                importlib.reload(config)
                return new_token
    except Exception as e:
        print(f"Failed to refresh authentication token: {e}")
        
    return current_token
