import asyncio
import sys
import os
from sqlalchemy import select
import httpx
from dotenv import load_dotenv

# Ensure backend directory is in sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../backend")))
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../agents")))

load_dotenv(dotenv_path=os.path.abspath(os.path.join(os.path.dirname(__file__), "../.env")))

from database import SessionLocal
from models import Incident, RecoveryOption
import registry

async def main():
    async with SessionLocal() as session:
        # Find the latest incident
        stmt = select(Incident).order_by(Incident.id.desc()).limit(1)
        res = await session.execute(stmt)
        incident = res.scalar_one_or_none()
        
        if not incident:
            print("No incidents found in the database. Please run simulate_disruption.py first!")
            return
            
        room_id = incident.band_room_id
        print(f"Latest Incident ID: {incident.id}, Band Room ID: {room_id}")

        # Let's get the options proposed by logistics for this incident
        opt_stmt = select(RecoveryOption).where(RecoveryOption.room_id == incident.id, RecoveryOption.proposer == "logistics")
        opt_res = await session.execute(opt_stmt)
        options = opt_res.scalars().all()
        
        options_text = ""
        for o in options:
            options_text += f"\n- Type: {o.type}, Feasibility: {o.feasibility}, ETA Delta: {o.eta_delta_hours}h, Rationale: {o.rationale}"
            
        if not options_text:
            options_text = "\n- Type: reroute, Feasibility: Medium, ETA Delta: 48.0h, Rationale: Diverting vessel to alternate port."

    # Get Carrier and Sentinel details
    carrier_info = registry.participant("carrier")
    sentinel_info = registry.participant("sentinel")
    
    # Formulate message mentioning Carrier
    msg_content = f"@{carrier_info['handle']} Logistics has proposed the following options. Please provide your counter-position:\n{options_text}"
    
    # Send message from Sentinel
    url = os.getenv("THENVOI_REST_URL", "https://app.band.ai/").rstrip("/") + f"/api/v1/agent/chats/{room_id}/messages"
    headers = {
        "X-API-Key": sentinel_info["api_key"],
        "Content-Type": "application/json"
    }
    
    payload = {
        "message": {
            "content": msg_content,
            "mentions": [
                {
                    "id": carrier_info["id"],
                    "handle": carrier_info["handle"],
                    "name": carrier_info["name"]
                }
            ]
        }
    }
    
    print(f"Sending message to wake up Carrier Agent: {carrier_info['handle']}...")
    async with httpx.AsyncClient() as client:
        response = await client.post(url, headers=headers, json=payload)
        if response.status_code in [200, 201]:
            print(f"Successfully sent message! Status: {response.status_code}")
            print(response.json())
        else:
            print(f"Failed to send message: {response.status_code} - {response.text}")

if __name__ == "__main__":
    asyncio.run(main())
