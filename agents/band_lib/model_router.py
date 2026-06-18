import os
from openai import OpenAI

# Mapping of agent roles to their respective AI/ML API models
ROLE_MODELS = {
    "logistics": "gpt-4o",
    "finance": "mistral-nemo",
    "carrier": "claude-sonnet-4-6",     # via AI/ML API id
    "dissent": "google/gemma-3-4b-it",  # different model = genuine adversary
    "procurement": "gpt-4o",
    "customer_impact": "gpt-4o-mini",
}

def client_for(role: str):
    """
    Given an agent role, returns a configured OpenAI-compatible client 
    pointing to the AI/ML API, along with the corresponding model ID.
    """
    if role not in ROLE_MODELS:
        raise ValueError(f"Unknown agent role: {role}. Must be one of {list(ROLE_MODELS.keys())}")
    
    # Retrieve API key, falling back to OPENAI_API_KEY if AIMLAPI_KEY is not set
    api_key = os.getenv("AIMLAPI_KEY")
    if not api_key:
        api_key = os.getenv("OPENAI_API_KEY")
        
    base_url = os.getenv("AIMLAPI_BASE_URL", "https://api.aimlapi.com/v1")
    
    client = OpenAI(
        api_key=api_key or "",
        base_url=base_url
    )
    
    return client, ROLE_MODELS[role]
