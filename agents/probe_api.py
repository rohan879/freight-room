import os
import sys
import json
import httpx
import asyncio
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# We prefer BAND_API_KEY_B (Agent B's key) or fall back to BAND_API_KEY
api_key = os.getenv("BAND_API_KEY_B") or os.getenv("BAND_API_KEY")
rest_url = os.getenv("THENVOI_REST_URL", "https://app.band.ai/")

# Normalize URL
if not rest_url.endswith("/"):
    rest_url += "/"

if not api_key:
    print("Error: BAND_API_KEY_B (or BAND_API_KEY) is not set in environment.", file=sys.stderr)
    sys.exit(1)

headers = {
    "X-API-Key": api_key,
    "Content-Type": "application/json"
}

async def probe_endpoint(client, method, path, payload=None, description=""):
    print("\n" + "="*60)
    print(f"PROBING: {description}")
    print(f"METHOD:  {method} {path}")
    if payload:
        print(f"PAYLOAD: {json.dumps(payload, indent=2)}")
    print("-"*60)
    
    try:
        if method == "GET":
            response = await client.get(path)
        elif method == "POST":
            response = await client.post(path, json=payload)
        else:
            print(f"Unsupported method: {method}")
            return None
            
        print(f"STATUS CODE: {response.status_code}")
        print("RESPONSE HEADERS:")
        for k, v in response.headers.items():
            print(f"  {k}: {v}")
        print("RESPONSE BODY:")
        try:
            body = response.json()
            print(json.dumps(body, indent=2))
            return body
        except json.JSONDecodeError:
            print(response.text)
            return response.text
            
    except Exception as e:
        print(f"HTTP ERROR: {e}")
        return None

async def main():
    async with httpx.AsyncClient(base_url=rest_url, headers=headers, timeout=20.0) as client:
        # 1. Probe Identity (/api/v1/agent/me)
        me = await probe_endpoint(client, "GET", "api/v1/agent/me", description="GET agent identity payload shape")
        
        # 2. Probe Discovery (/api/v1/agent/peers)
        peers = await probe_endpoint(client, "GET", "api/v1/agent/peers", description="GET peer discovery payload shape")
        
        # 3. Probe Active Rooms (/api/v1/agent/chats)
        chats = await probe_endpoint(client, "GET", "api/v1/agent/chats", description="GET active chats payload shape")
        
        # Create a room to get a valid room ID for probing chat endpoints.
        print("\nCreating a temporary room to probe chat-specific endpoints...")
        create_payload = {
            "chat": {}
        }
        
        new_chat = await probe_endpoint(
            client, "POST", "api/v1/agent/chats", 
            payload=create_payload, 
            description="POST create chat room"
        )
        
        room_id = None
        if new_chat and isinstance(new_chat, dict) and "data" in new_chat:
            room_id = new_chat["data"].get("id")
            
        if room_id:
            print(f"\nUsing Chat Room ID for detail probes: {room_id}")
            
            # 4. Probe Context (/api/v1/agent/chats/{id}/context)
            context = await probe_endpoint(client, "GET", f"api/v1/agent/chats/{room_id}/context", 
                                           description="GET chat context (message history) shape")
            
            # 5. Probe Participants (/api/v1/agent/chats/{id}/participants)
            participants = await probe_endpoint(client, "GET", f"api/v1/agent/chats/{room_id}/participants", 
                                                description="GET participant list shape")
            
            # 6. POST recruitment to chat (/api/v1/agent/chats/{id}/participants)
            # We will try recruiting Varun (from the peers list)
            peer_id = None
            peer_handle = None
            peer_name = None
            if peers and isinstance(peers, dict) and "data" in peers and len(peers["data"]) > 0:
                # Get first peer that has an ID
                for p in peers["data"]:
                    if p.get("id") and p.get("type") == "User":
                        peer_id = p["id"]
                        peer_handle = p.get("handle")
                        peer_name = p.get("name")
                        break
            
            if peer_id:
                recruit_payload = {
                    "participant": {
                        "participant_id": peer_id,
                        "role": "member"
                    }
                }
                await probe_endpoint(client, "POST", f"api/v1/agent/chats/{room_id}/participants",
                                     payload=recruit_payload,
                                     description="POST recruit/add participant to chat")
            else:
                print("\nNo peer found in peers list to recruit.")
                
            # 7. POST message to chat (/api/v1/agent/chats/{id}/messages)
            # Mention the recruited peer as the mandatory mention
            if peer_id:
                msg_payload = {
                    "message": {
                        "content": f"@{peer_handle} Hello world from the automated prober!",
                        "mentions": [
                            {
                                "id": peer_id,
                                "handle": peer_handle,
                                "name": peer_name
                            }
                        ]
                    }
                }
                await probe_endpoint(client, "POST", f"api/v1/agent/chats/{room_id}/messages",
                                     payload=msg_payload,
                                     description="POST message to chat")
            else:
                print("\nSkipping message post since no peer was found to mention.")

                
            # Re-fetch context to see the sent message and recruitment events
            await probe_endpoint(client, "GET", f"api/v1/agent/chats/{room_id}/context", 
                                 description="GET chat context after message and recruitment")
            
        else:
            print("\nCould not resolve a valid room ID. Skipping chat-specific detail probes.")

if __name__ == "__main__":
    asyncio.run(main())
