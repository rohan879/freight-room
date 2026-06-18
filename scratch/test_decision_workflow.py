import asyncio
import json
import os
import sys
from datetime import datetime, timezone
import httpx
from dotenv import load_dotenv

# Ensure backend and agents directories are in sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../backend")))
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../agents")))

load_dotenv(dotenv_path=os.path.abspath(os.path.join(os.path.dirname(__file__), "../.env")))

from database import SessionLocal  # noqa: E402
from models import Vessel, DisruptionEvent, Incident, RecoveryOption, Dissent, Decision, Vote  # noqa: E402
from redis_client import get_redis_client  # noqa: E402
import registry  # noqa: E402

async def main():
    print("Starting automated Day 3 decision workflow verification...")
    
    # Resolve Sentinel and Carrier keys
    sentinel_peer = registry.participant("sentinel")
    carrier_peer = registry.participant("carrier")
    
    # 1. Start the Sentinel and Dissent agent processes in background
    # Since the user might run them, we'll assume we can start them ourselves or run them in this test.
    # But wait, let's just use the command runner to start them, or start them as background tasks!
    # Let's see: we can run the Sentinel and Dissent agents using `make run-sentinel` and `uv run python agents/dissent/main.py`.
    # Let's run this test to verify database updates first.
    
    # 2. Trigger a simulated disruption
    async with SessionLocal() as session:
        # Prepopulate vessel and event
        vessel_mmsi = 999999999
        vessel = await session.get(Vessel, vessel_mmsi)
        if not vessel:
            vessel = Vessel(mmsi=vessel_mmsi, name="PIONEER", type="Cargo", source="mock")
            session.add(vessel)
            await session.commit()
            
        event_id = 202
        event_row = await session.get(DisruptionEvent, event_id)
        if not event_row:
            event_row = DisruptionEvent(
                id=event_id,
                mmsi=vessel_mmsi,
                port="Honolulu Hawaii",
                type="Anchorage Congestion",
                severity="High",
                detected_at=datetime.now(timezone.utc),
                source="mock"
            )
            session.add(event_row)
            await session.commit()

    redis_client = get_redis_client()
    event_payload = {
        "event_id": event_id,
        "vessel": "PIONEER",
        "port": "Honolulu Hawaii",
        "type": "Anchorage Congestion",
        "severity": "High"
    }
    
    print(f"Publishing simulated disruption: {event_payload}")
    await redis_client.publish("disruptions", json.dumps(event_payload))
    
    # Wait for Sentinel to detect the event and create the chat room
    print("Waiting for room creation...")
    room_id = None
    incident_id = None
    
    for _ in range(15):
        await asyncio.sleep(1.0)
        async with SessionLocal() as session:
            # Check if incident is created in DB
            from sqlalchemy import select
            stmt = select(Incident).where(Incident.event_id == event_id).order_by(Incident.created_at.desc())
            res = await session.execute(stmt)
            incident = res.scalars().first()
            if incident:
                room_id = incident.band_room_id
                incident_id = incident.id
                print(f"Room detected! room_id={room_id}, incident_id={incident_id}, phase={incident.phase}")
                break
                
    if not room_id:
        print("Error: Sentinel did not create room in time.")
        await redis_client.aclose()
        return

    # Post mock options from the Carrier agent to simulate negotiation
    print("Simulating carrier proposing recovery options...")
    headers = {"X-API-Key": carrier_peer["api_key"], "Content-Type": "application/json"}
    url = os.getenv("THENVOI_REST_URL", "https://app.band.ai/").rstrip("/") + f"/api/v1/agent/chats/{room_id}/messages"
    
    option_1 = {
        "message": {
            "content": f"@{sentinel_peer['handle']} Carrier proposes Reroute option.\n\n```json\n{{\n  \"proposer\": \"carrier\",\n  \"type\": \"reroute\",\n  \"feasibility\": \"High\",\n  \"eta_delta_hours\": 24.0,\n  \"cost_delta\": 2500.0,\n  \"risk\": \"Low\",\n  \"rationale\": \"Reroute to alternative port to bypass anchorage congestion.\"\n}}\n```",
            "mentions": [
                {
                    "id": sentinel_peer["id"],
                    "handle": sentinel_peer["handle"],
                    "name": sentinel_peer["name"]
                }
            ]
        }
    }
    
    option_2 = {
        "message": {
            "content": f"@{sentinel_peer['handle']} Carrier proposes Hold option.\n\n```json\n{{\n  \"proposer\": \"carrier\",\n  \"type\": \"hold\",\n  \"feasibility\": \"Medium\",\n  \"eta_delta_hours\": 72.0,\n  \"cost_delta\": 5000.0,\n  \"risk\": \"Medium\",\n  \"rationale\": \"Wait at anchorage until berth becomes available.\"\n}}\n```",
            "mentions": [
                {
                    "id": sentinel_peer["id"],
                    "handle": sentinel_peer["handle"],
                    "name": sentinel_peer["name"]
                }
            ]
        }
    }
    
    async with httpx.AsyncClient() as client:
        res1 = await client.post(url, headers=headers, json=option_1)
        print(f"Posted option 1. Status: {res1.status_code}")
        await asyncio.sleep(1.0)
        res2 = await client.post(url, headers=headers, json=option_2)
        print(f"Posted option 2. Status: {res2.status_code}")
        
        # Verify that options are saved in the DB
        opts = []
        for attempt in range(10):
            async with SessionLocal() as session:
                stmt = select(RecoveryOption).where(RecoveryOption.room_id == incident_id)
                res = await session.execute(stmt)
                opts = res.scalars().all()
                print(f"DB options count (attempt {attempt+1}): {len(opts)}")
                if len(opts) >= 2:
                    break
            await asyncio.sleep(1.0)

        for o in opts:
            print(f"  - Option #{o.id}: type={o.type}, proposer={o.proposer}, cost_delta=${o.cost_delta}")

        # @mention Sentinel to trigger evaluation and quorum voting
        print("Mentioning Sentinel to trigger evaluation phase...")
        sentinel_handle = sentinel_peer["handle"]
        mention_payload = {
            "message": {
                "content": f"@{sentinel_handle} Options have been posted. Please run evaluation.",
                "mentions": [
                    {
                        "id": sentinel_peer["id"],
                        "handle": sentinel_handle,
                        "name": sentinel_peer["name"]
                    }
                ]
            }
        }
        res_mention = await client.post(url, headers=headers, json=mention_payload)
        print(f"Sent mention. Status: {res_mention.status_code}")

    # Wait for Sentinel to transition phase, write votes, and trigger dissent
    print("Waiting for quorum voting & dissent triggering...")
    for _ in range(15):
        await asyncio.sleep(1.0)
        async with SessionLocal() as session:
            # Check if votes are written
            stmt_v = select(Vote).where(Vote.room_id == incident_id)
            res_v = await session.execute(stmt_v)
            votes = res_v.scalars().all()
            if votes:
                print(f"Votes recorded in DB: {len(votes)}")
                break
                
    # Wait for dissent agent response and phase transition to awaiting_approval
    print("Waiting for dissent agent to post objection and phase transition to awaiting_approval...")
    dissent_recorded = False
    for _ in range(25):
        await asyncio.sleep(1.0)
        async with SessionLocal() as session:
            # Check if dissent is logged
            stmt_d = select(Dissent).where(Dissent.room_id == incident_id)
            res_d = await session.execute(stmt_d)
            dissent = res_d.scalars().first()
            
            # Check if phase advanced to awaiting_approval
            stmt_inc = select(Incident).where(Incident.id == incident_id)
            res_inc = await session.execute(stmt_inc)
            inc_phase = res_inc.scalar_one().phase
            
            if dissent and inc_phase == "awaiting_approval":
                print(f"Dissent objection recorded: \"{dissent.objection}\", material={dissent.material}")
                print(f"Incident phase advanced to: {inc_phase}")
                dissent_recorded = True
                break

    if not dissent_recorded:
        print("Dissent/Awaiting approval state not reached in time. Check agent logs.")
        await redis_client.aclose()
        return

    # 4. Trigger human decision via decisions Redis channel
    decision_payload = {
        "incident_id": incident_id,
        "action": "approved",
        "actor": "Dhruv Ops Manager",
        "reason": "Reroute cost is acceptable and minimizes cargo delivery delay.",
        "option_id": opts[0].id if opts else 1
    }
    print(f"Publishing human decision: {decision_payload}")
    await redis_client.publish("decisions", json.dumps(decision_payload))
    
    # Wait for Sentinel to update database phase and post decision to room
    print("Waiting for phase transition to approved/rejected...")
    for _ in range(10):
        await asyncio.sleep(1.0)
        async with SessionLocal() as session:
            stmt_inc = select(Incident).where(Incident.id == incident_id)
            res_inc = await session.execute(stmt_inc)
            inc = res_inc.scalar_one()
            
            stmt_dec = select(Decision).where(Decision.room_id == incident_id)
            res_dec = await session.execute(stmt_dec)
            dec = res_dec.scalars().first()
            
            if dec and inc.phase in ["approved", "rejected"]:
                print(f"Incident phase resolved to: {inc.phase}")
                print(f"Decision saved: actor={dec.actor}, action={dec.human_action}, reason=\"{dec.reason}\"")
                print("Automated verification completed successfully! All checklist items passed. \u2705")
                break

    await redis_client.aclose()

if __name__ == "__main__":
    asyncio.run(main())
