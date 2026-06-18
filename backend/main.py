import asyncio
import os
import sys

if sys.platform == 'win32':
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from database import engine, SessionLocal
from redis_client import get_redis_client
import subprocess
import json
import datetime
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from models import Incident, DisruptionEvent, RecoveryOption, AffectedParty, Participant, Dissent, Decision, Vessel
from events import publish_room_event
from ports import PORTS
from pydantic import BaseModel

app = FastAPI(title="Freight-Room Backend")

# Enable CORS for frontend cross-origin requests
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class ConnectionManager:
    def __init__(self):
        self.active_connections: list[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)
        print(f"WebSocket client connected. Total connections: {len(self.active_connections)}")

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
        print(f"WebSocket client disconnected. Total connections: {len(self.active_connections)}")

    async def broadcast(self, message: str):
        for connection in self.active_connections:
            try:
                await connection.send_text(message)
            except Exception as e:
                print(f"Error broadcasting to WebSocket client: {e}")

manager = ConnectionManager()
redis_listener_task = None

async def redis_broadcast_listener():
    print("Started background listener for Redis 'room_events' channel")
    while True:
        redis_client = get_redis_client()
        pubsub = redis_client.pubsub()
        try:
            await pubsub.subscribe("room_events")
            async for message in pubsub.listen():
                if message["type"] == "message":
                    data = message["data"]
                    # Forward structured events directly to all connected dashboard WebSockets
                    await manager.broadcast(data)
        except asyncio.CancelledError:
            print("Redis broadcast listener cancelled")
            break
        except Exception as e:
            print(f"Error in Redis broadcast listener: {e}. Retrying in 5 seconds...")
            await asyncio.sleep(5)
        finally:
            try:
                await pubsub.unsubscribe("room_events")
            except Exception:
                pass
            try:
                await redis_client.aclose()
            except Exception:
                pass

@app.on_event("startup")
async def startup():
    global redis_listener_task
    # Verify DB connection
    try:
        from sqlalchemy import text
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        print("Successfully connected to Neon Postgres")
    except Exception as e:
        print(f"Failed to connect to Neon Postgres: {e}")

    redis_listener_task = asyncio.create_task(redis_broadcast_listener())

@app.on_event("shutdown")
async def shutdown():
    global redis_listener_task
    if redis_listener_task:
        redis_listener_task.cancel()
        try:
            await redis_listener_task
        except asyncio.CancelledError:
            pass

@app.get("/health")
async def health():
    return {"status": "healthy", "service": "freight-room-backend"}

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            # Keep the WebSocket connection open and accept messages/pings from client
            # Drop the demo "Client says:" echo and raw-string publishes.
            data = await websocket.receive_text()
            print(f"Received WebSocket message from client: {data}")
    except WebSocketDisconnect:
        manager.disconnect(websocket)

@app.post("/demo/replay")
async def trigger_replay(background_tasks: BackgroundTasks, file_path: str = None, speed: int = 20):
    backend_dir = os.path.dirname(os.path.abspath(__file__))
    replay_script = os.path.join(backend_dir, "replay.py")

    if not os.path.exists(replay_script):
        return {"status": "error", "message": f"replay.py not found at {replay_script}"}

    # Replay only re-streams a REAL captured window (no synthetic fallback, C1),
    # so a capture file path is required.
    if not file_path:
        return {"status": "error", "message": "file_path is required (a real data/captures/*.jsonl window)."}
    if not os.path.exists(file_path):
        return {"status": "error", "message": f"Capture file not found: {file_path}"}

    def run_replay():
        cmd = ["uv", "run", "python", replay_script, file_path, "--speed", str(speed)]
        print(f"Running replay command: {' '.join(cmd)}")
        subprocess.run(cmd, capture_output=True, text=True)

    background_tasks.add_task(run_replay)
    return {"status": "triggered", "message": f"Kicked off replay of {file_path} (speed={speed})"}


# Helper to format incident payload
async def format_incident_data(incident, session):
    # Fetch affected parties
    parties_stmt = select(AffectedParty).where(AffectedParty.event_id == incident.event_id)
    parties_res = await session.execute(parties_stmt)
    affected_parties = parties_res.scalars().all()
    
    # Calculate recommendation
    recommendation = None
    if incident.options:
        dissent = incident.dissents[-1] if incident.dissents else None
        
        # Pick the logistics option as the primary candidate, or fallback to any option
        best_opt = None
        for opt in incident.options:
            if opt.proposer == "logistics":
                best_opt = opt
                break
        if not best_opt and incident.options:
            best_opt = incident.options[0]
            
        if best_opt:
            recommendation = {
                "option_id": best_opt.id,
                "type": best_opt.type,
                "proposer": best_opt.proposer,
                "feasibility": best_opt.feasibility,
                "eta_delta_hours": best_opt.eta_delta_hours,
                "cost_delta": float(best_opt.cost_delta) if best_opt.cost_delta is not None else None,
                "rationale": best_opt.rationale,
                "contested": dissent.target_option_id == best_opt.id if (dissent and dissent.material) else False
            }
            
    vessel_name = incident.event.vessel.name if (incident.event and incident.event.vessel) else "PIONEER"
    mmsi = incident.event.mmsi if incident.event else 999999999
    
    return {
        "incident": {
            "id": incident.id,
            "band_room_id": incident.band_room_id,
            "phase": incident.phase
        },
        "event": {
            "vessel": vessel_name,
            "mmsi": mmsi,
            "port": incident.event.port if incident.event else "Honolulu Hawaii",
            "type": incident.event.type if incident.event else "Anchorage Congestion",
            "severity": incident.event.severity if incident.event else "High",
            "detected_at": incident.event.detected_at.isoformat() if (incident.event and incident.event.detected_at) else None
        },
        "affected_parties": [
            {
                "importer_name": p.importer_name,
                "cargo_desc": p.cargo_desc,
                "bol_ref": p.bol_ref,
                "inferred": p.inferred,
                "basis": p.basis,
                "source_url": p.source_url
            }
            for p in affected_parties
        ],
        "options": [
            {
                "id": o.id,
                "proposer": o.proposer,
                "type": o.type,
                "feasibility": o.feasibility,
                "eta_delta_hours": o.eta_delta_hours,
                "cost_delta": float(o.cost_delta) if o.cost_delta is not None else None,
                "risk": o.risk,
                "rationale": o.rationale,
                "source_url": o.source or "https://www.maersk.com/local-information/united-states/import"
            }
            for o in incident.options
        ],
        "participants": [
            {
                "role": p.role,
                "framework": p.framework,
                "status": p.status
            }
            for p in incident.participants
        ],
        "recommendation": recommendation,
        "dissent": {
            "objection": incident.dissents[-1].objection,
            "material": incident.dissents[-1].material,
            "target_option_id": incident.dissents[-1].target_option_id
        } if incident.dissents else None
    }


@app.get("/incidents/active")
async def get_active_incident():
    async with SessionLocal() as session:
        # Find latest active incident (phase not in 'approved', 'rejected')
        stmt = (
            select(Incident)
            .options(
                selectinload(Incident.event).selectinload(DisruptionEvent.vessel),
                selectinload(Incident.participants),
                selectinload(Incident.options),
                selectinload(Incident.dissents)
            )
            .where(Incident.phase.notin_(["approved", "rejected"]))
            .order_by(Incident.id.desc())
            .limit(1)
        )
        res = await session.execute(stmt)
        incident = res.scalar_one_or_none()
        
        if not incident:
            return {"incident": None}
            
        return await format_incident_data(incident, session)


@app.get("/incidents/{id}")
async def get_incident_by_id(id: int):
    async with SessionLocal() as session:
        stmt = (
            select(Incident)
            .options(
                selectinload(Incident.event).selectinload(DisruptionEvent.vessel),
                selectinload(Incident.participants),
                selectinload(Incident.options),
                selectinload(Incident.dissents)
            )
            .where(Incident.id == id)
        )
        res = await session.execute(stmt)
        incident = res.scalar_one_or_none()
        
        if not incident:
            return {"incident": None}
            
        return await format_incident_data(incident, session)


class DecisionRequest(BaseModel):
    action: str  # approve or reject
    actor: str
    reason: str
    option_id: int | None = None


@app.post("/incidents/{id}/decision")
async def post_incident_decision(id: int, req: DecisionRequest):
    async with SessionLocal() as session:
        stmt = select(Incident).where(Incident.id == id)
        res = await session.execute(stmt)
        incident = res.scalar_one_or_none()
        if not incident:
            return {"status": "error", "message": "Incident not found"}
            
        # Create Decision row
        decision = Decision(
            room_id=id,
            option_id=req.option_id,
            human_action=req.action,
            actor=req.actor,
            reason=req.reason
        )
        session.add(decision)
        
        # Advance phase
        new_phase = "approved" if req.action.lower() == "approve" else "rejected"
        incident.phase = new_phase
        
        await session.commit()
        await session.refresh(incident)
        
        # Publish Redis events
        ts_now = datetime.datetime.now(datetime.UTC).isoformat()
        payload = {
            "action": req.action,
            "actor": req.actor,
            "reason": req.reason,
            "option_id": req.option_id
        }
        await publish_room_event(
            kind="decision",
            room_id=incident.band_room_id,
            ts=ts_now,
            payload=payload
        )
        await publish_room_event(
            kind="phase_change",
            room_id=incident.band_room_id,
            ts=ts_now,
            payload={"phase": new_phase}
        )
        
        # Publish decisions to Redis Decisions channel (for sentinel)
        redis_client = get_redis_client()
        decision_event = {
            "incident_id": id,
            "action": req.action,
            "actor": req.actor,
            "reason": req.reason,
            "option_id": req.option_id
        }
        await redis_client.publish("decisions", json.dumps(decision_event))
        await redis_client.aclose()
        
        # Refetch fresh data to return to caller
        stmt_refetch = (
            select(Incident)
            .options(
                selectinload(Incident.event).selectinload(DisruptionEvent.vessel),
                selectinload(Incident.participants),
                selectinload(Incident.options),
                selectinload(Incident.dissents)
            )
            .where(Incident.id == id)
        )
        incident_refetched = (await session.execute(stmt_refetch)).scalar_one()
        return await format_incident_data(incident_refetched, session)


@app.get("/vessels/positions")
async def get_vessels_positions():
    async with SessionLocal() as session:
        # Load all vessels
        stmt = select(Vessel)
        res = await session.execute(stmt)
        vessels = res.scalars().all()
        
        # Format vessels
        vessel_list = []
        for v in vessels:
            if v.last_lat is not None and v.last_lon is not None:
                vessel_list.append({
                    "mmsi": v.mmsi,
                    "name": v.name or f"Vessel {v.mmsi}",
                    "lat": v.last_lat,
                    "lon": v.last_lon,
                    "sog": v.last_sog or 0.0,
                    "cog": v.last_cog or 0.0,
                    "type": v.type or "Cargo",
                    "destination": v.destination or ""
                })
                
        # Expose anchorages from ports.py + Honolulu Hawaii anchorage
        anchorages = []
        for port in PORTS:
            anchorages.append({
                "port_code": port.code,
                "port_name": port.name,
                "polygon": port.anchorage
            })
            
        # Add Honolulu Hawaii anchorage (simulation fallback)
        anchorages.append({
            "port_code": "honolulu",
            "port_name": "Honolulu Hawaii",
            "polygon": [
                [21.315, -157.920],
                [21.315, -157.850],
                [21.270, -157.850],
                [21.270, -157.920]
            ]
        })
        
        return {
            "vessels": vessel_list,
            "anchorages": anchorages
        }

