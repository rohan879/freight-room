import os
import sys
import asyncio
from sqlalchemy import select
from sqlalchemy.orm import selectinload

# Ensure backend and agents directories are in sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../backend")))
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../agents")))

from database import SessionLocal
from models import Incident, DisruptionEvent, RecoveryOption, AffectedParty, Participant, Dissent

async def inspect():
    async with SessionLocal() as s:
        incidents = (await s.execute(select(Incident))).scalars().all()
        events = (await s.execute(select(DisruptionEvent))).scalars().all()
        options = (await s.execute(select(RecoveryOption))).scalars().all()
        parties = (await s.execute(select(AffectedParty))).scalars().all()
        participants = (await s.execute(select(Participant))).scalars().all()
        
        print(f"Total Incidents: {len(incidents)}")
        print(f"Total Events: {len(events)}")
        print(f"Total Options: {len(options)}")
        print(f"Total Affected Parties: {len(parties)}")
        print(f"Total Participants: {len(participants)}")
        
        # Show details of the latest active incident
        if incidents:
            latest = incidents[-1]
            print(f"\n--- Latest Incident #{latest.id} ---")
            print(f"Room ID: {latest.band_room_id}")
            print(f"Phase: {latest.phase}")
            
            # Event info with vessel loaded
            event_res = await s.execute(
                select(DisruptionEvent)
                .options(selectinload(DisruptionEvent.vessel))
                .where(DisruptionEvent.id == latest.event_id)
            )
            event = event_res.scalar_one_or_none()
            if event:
                vessel_name = event.vessel.name if event.vessel else "Unknown"
                print(f"Vessel: {vessel_name} (MMSI: {event.mmsi}) | Port: {event.port} | Severity: {event.severity} | Type: {event.type}")
            
            # Options
            opt_res = await s.execute(select(RecoveryOption).where(RecoveryOption.room_id == latest.id))
            opts = opt_res.scalars().all()
            print(f"Options count for this incident: {len(opts)}")
            for o in opts:
                print(f"  - [{o.proposer}] {o.type} (Feasibility: {o.feasibility}, Cost Delta: {o.cost_delta}, ETA Delta: {o.eta_delta_hours})")
                
            # Dissents
            dissent_res = await s.execute(select(Dissent).where(Dissent.room_id == latest.id))
            dissents = dissent_res.scalars().all()
            print(f"Dissents count: {len(dissents)}")
            for d in dissents:
                print(f"  - Objection: {d.objection}")

if __name__ == "__main__":
    asyncio.run(inspect())
