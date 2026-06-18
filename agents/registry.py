import os
import httpx

ROLES = ["sentinel", "logistics", "carrier", "finance", "procurement", "customer_impact", "dissent"]

# Simple in-memory cache to prevent redundant API calls
_cache = {}

def participant(role: str) -> dict:
    """
    Resolves the participant metadata {id, handle, name, api_key} for a given role.
    It reads from environment variables, falls back to spike credentials for testing,
    and queries the Band API /agent/me if api_key is available to resolve the real handle/name.
    """
    if role not in ROLES:
        raise ValueError(f"Unknown role: {role}")
        
    if role in _cache:
        return _cache[role]
        
    role_upper = role.upper()
    agent_id = os.getenv(f"BAND_AGENT_ID_{role_upper}")
    api_key = os.getenv(f"BAND_API_KEY_{role_upper}")
    
    # Dynamic fallbacks to support Day 1 credentials for testing
    if not agent_id:
        if role == "sentinel":
            agent_id = os.getenv("BAND_AGENT_ID_A") or os.getenv("BAND_AGENT_ID")
            api_key = os.getenv("BAND_API_KEY_A") or os.getenv("BAND_API_KEY")
        elif role == "carrier":
            agent_id = os.getenv("BAND_AGENT_ID_B") or os.getenv("BAND_AGENT_ID")
            api_key = os.getenv("BAND_API_KEY_B") or os.getenv("BAND_API_KEY")
        elif role in ["logistics", "finance"]:
            # For testing without separate keys, reuse the Sentinel/Carrier keys
            test_role = "sentinel" if role == "logistics" else "carrier"
            test_peer = participant(test_role)
            agent_id = test_peer["id"]
            api_key = test_peer["api_key"]
        elif role in ["procurement", "customer_impact", "dissent"]:
            # Fallback to finance/carrier credentials if not explicitly defined
            test_role = "finance" if role == "procurement" else "carrier"
            test_peer = participant(test_role)
            agent_id = test_peer["id"]
            api_key = test_peer["api_key"]
            
    handle = os.getenv(f"BAND_HANDLE_{role_upper}")
    name = os.getenv(f"BAND_NAME_{role_upper}")
    
    # If we have an API key and are missing handle/name, resolve them via /agent/me
    if api_key and (not handle or not name):
        try:
            url = os.getenv("THENVOI_REST_URL", "https://app.band.ai/").rstrip("/") + "/api/v1/agent/me"
            response = httpx.get(url, headers={"X-API-Key": api_key}, timeout=5.0)
            if response.status_code == 200:
                data = response.json().get("data", {})
                handle = data.get("handle")
                name = data.get("name")
                if not agent_id:
                    agent_id = data.get("id")
        except Exception as e:
            print(f"Warning: Failed to fetch identity for {role} from Band API: {e}")
            
    # Hardcoded defaults if still missing (e.g. offline/mock environment)
    if not handle:
        if role == "sentinel":
            handle = "2467.stkabirnrnp/sentinel-spike"
            name = "Sentinel-spike"
        elif role == "carrier":
            handle = "bhandari.varun04/carrier-spike"
            name = "Carrier-spike"
        elif role == "logistics":
            handle = "logistics-agent"
            name = "Logistics-agent"
        elif role == "finance":
            handle = "finance-agent"
            name = "Finance-agent"
        elif role == "procurement":
            handle = "procurement-agent"
            name = "Procurement-agent"
        elif role == "customer_impact":
            handle = "customer-impact-agent"
            name = "Customer-impact-agent"
        elif role == "dissent":
            handle = "dissent-agent"
            name = "Dissent-agent"
            
    res = {
        "id": agent_id,
        "handle": handle,
        "name": name,
        "api_key": api_key
    }
    
    # Cache successfully resolved roles
    if agent_id and handle:
        _cache[role] = res
        
    return res

def all_recruitable() -> list[str]:
    """
    Returns the roles that the Sentinel should recruit at runtime.
    """
    return ["logistics", "carrier", "finance", "procurement", "customer_impact"]
