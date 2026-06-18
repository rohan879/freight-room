import asyncio
import sys
import os

# Add parent and backend directories to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../backend")))

from database import SessionLocal
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from models import Incident, DisruptionEvent

async def test_query():
    print("Testing active incident query...")
    async with SessionLocal() as db:
        stmt = (
            select(Incident)
            .where(Incident.phase.notin_(["approved", "rejected", "completed"]))
            .order_by(Incident.id.desc())
            .options(
                selectinload(Incident.event).selectinload(DisruptionEvent.vessel),
                selectinload(Incident.event).selectinload(DisruptionEvent.affected_parties),
                selectinload(Incident.options),
                selectinload(Incident.participants),
                selectinload(Incident.votes),
                selectinload(Incident.dissents),
            )
        )
        res = await db.execute(stmt)
        incident = res.scalar_one_or_none()
        if incident:
            print(f"Success! Found active incident ID: {incident.id}, room_id: {incident.band_room_id}, phase: {incident.phase}")
        else:
            print("No active incidents found in database. Query structure is valid.")

if __name__ == "__main__":
    try:
        asyncio.run(test_query())
    except Exception as e:
        print(f"Error executing test query: {e}")
