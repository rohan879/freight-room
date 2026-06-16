import asyncio
import json
import os
import sys
from datetime import datetime, timezone
from dotenv import load_dotenv

# Ensure backend directory is in sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../backend")))

load_dotenv(dotenv_path=os.path.abspath(os.path.join(os.path.dirname(__file__), "../.env")))

from database import SessionLocal
from models import Vessel, DisruptionEvent, utcnow
from redis_client import get_redis_client

async def main():
    # 1. Pre-populate DB to avoid ForeignKeyViolationError
    async with SessionLocal() as session:
        # Check if mock vessel exists
        vessel_mmsi = 999999999
        vessel = await session.get(Vessel, vessel_mmsi)
        if not vessel:
            print(f"Creating mock Vessel row with MMSI {vessel_mmsi}...")
            vessel = Vessel(
                mmsi=vessel_mmsi,
                name="PIONEER",
                type="Cargo",
                source="mock"
            )
            session.add(vessel)
            await session.commit()
            
        # Check if mock disruption event exists
        event_id = 101
        event_row = await session.get(DisruptionEvent, event_id)
        if not event_row:
            print(f"Creating mock DisruptionEvent row with ID {event_id}...")
            event_row = DisruptionEvent(
                id=event_id,
                mmsi=vessel_mmsi,
                port="Honolulu Hawaii",
                type="Anchorage Congestion",
                severity="High",
                detected_at=utcnow(),
                source="mock"
            )
            session.add(event_row)
            await session.commit()
            
    # 2. Publish event to Redis
    redis_client = get_redis_client()
    
    event = {
        "event_id": event_id,
        "vessel": "PIONEER",
        "port": "Honolulu Hawaii",
        "type": "Anchorage Congestion",
        "severity": "High"
    }
    
    print(f"Publishing simulated disruption event: {event}")
    await redis_client.publish("disruptions", json.dumps(event))
    print("Event published successfully!")
    
    await redis_client.aclose()

if __name__ == "__main__":
    asyncio.run(main())
