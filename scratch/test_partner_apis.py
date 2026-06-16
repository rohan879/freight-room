import os
import sys
import time
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Add parent or sibling directories to path to ensure imports work
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../agents")))

from agents.band_lib.model_router import client_for, ROLE_MODELS
from backend.classifier import classify_event, FEATHERLESS_MODEL

def test_aiml_api():
    print("\n" + "="*50)
    print("TESTING AI/ML API (Model Router)")
    print("="*50)
    
    aiml_key = os.getenv("AIMLAPI_KEY") or os.getenv("OPENAI_API_KEY")
    if not aiml_key:
        print("[-] Skipping AI/ML API live test: No key found (set AIMLAPI_KEY or OPENAI_API_KEY).")
        return
        
    print(f"[+] Using Key: {aiml_key[:8]}...{aiml_key[-4:] if len(aiml_key) > 8 else ''}")
    
    for role, model_id in ROLE_MODELS.items():
        print(f"\n[+] Testing role '{role}' -> model '{model_id}'...")
        try:
            client, resolved_model = client_for(role)
            
            start_time = time.time()
            response = client.chat.completions.create(
                model=resolved_model,
                messages=[{"role": "user", "content": "Respond with the word 'OK' if you can read this."}],
                max_tokens=10,
                temperature=0.0
            )
            latency = time.time() - start_time
            content = response.choices[0].message.content.strip()
            
            print(f"    Status: SUCCESS")
            print(f"    Response: {content}")
            print(f"    Latency: {latency:.2f} seconds")
            if hasattr(response, 'usage') and response.usage:
                print(f"    Tokens: prompt={response.usage.prompt_tokens}, completion={response.usage.completion_tokens}")
        except Exception as e:
            print(f"    Status: FAILED")
            print(f"    Error: {e}")

def test_featherless_api():
    print("\n" + "="*50)
    print("TESTING FEATHERLESS API")
    print("="*50)
    
    featherless_key = os.getenv("FEATHERLESS_KEY") or os.getenv("OPENAI_API_KEY")
    if not featherless_key:
        print("[-] Skipping Featherless live test: No key found (set FEATHERLESS_KEY or OPENAI_API_KEY).")
        return
        
    print(f"[+] Using Key: {featherless_key[:8]}...{featherless_key[-4:] if len(featherless_key) > 8 else ''}")
    print(f"[+] Target Model: {FEATHERLESS_MODEL}")
    
    sample_event = {
        "vessel": "ANNA MAERSK",
        "port": "Port of Rotterdam",
        "dwell_minutes": 720,
        "eta_slip_hours": 12,
        "vessel_type": "Container"
    }
    
    print(f"\n[+] Classifying sample event: {sample_event}")
    start_time = time.time()
    result = classify_event(sample_event)
    latency = time.time() - start_time
    
    print(f"    Status: SUCCESS")
    print(f"    Result: {result}")
    print(f"    Latency: {latency:.2f} seconds")

if __name__ == "__main__":
    test_aiml_api()
    test_featherless_api()
