import os
import sys
import json
import asyncio
from datetime import datetime, timezone

from dotenv import load_dotenv

# Reconfigure stdout/stderr to UTF-8 to prevent Unicode/charmap encoding issues on Windows
if sys.platform.startswith("win"):
    try:
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    except Exception:
        pass

# Ensure backend and agents directories are in sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../../backend")))
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

# Load environment variables
load_dotenv(dotenv_path=os.path.abspath(os.path.join(os.path.dirname(__file__), "../../.env")))

# We must adjust openai env variables if we use AIMLAPI as a routing partner
aiml_key = os.getenv("AIMLAPI_KEY")
if aiml_key and not os.getenv("OPENAI_API_KEY"):
    os.environ["OPENAI_API_KEY"] = aiml_key
    os.environ["OPENAI_BASE_URL"] = "https://api.aimlapi.com/v1"
    print("[Sentinel] Configured LangChain to use AIMLAPI endpoint as OpenAI fallback.")

from sqlalchemy import select  # noqa: E402
from database import SessionLocal  # noqa: E402
from redis_client import get_redis_client  # noqa: E402
from events import publish_room_event  # noqa: E402
from affected_party_resolver import resolve_affected_parties  # noqa: E402
from models import Incident, Participant, AffectedParty, RecoveryOption  # noqa: E402

from band_lib import BandAgent  # noqa: E402
from band.adapters import LangGraphAdapter  # noqa: E402
from langchain_openai import ChatOpenAI  # noqa: E402
from langgraph.checkpoint.memory import InMemorySaver  # noqa: E402

import registry  # noqa: E402
import protocol  # noqa: E402

# Simple message handler callback for the Band WebSocket
async def handle_message_callback(event, sentinel_agent, redis_client):
    try:
        # Check if it is a message event and support both AgentInput and raw dict shapes
        if hasattr(event, "msg"):
            content = event.msg.content or ""
            room_id = event.room_id
            sender_id = event.msg.sender_id
        elif isinstance(event, dict):
            msg_data = event.get("data") or event
            if not isinstance(msg_data, dict):
                return
            content = msg_data.get("content") or ""
            room_id = msg_data.get("room_id") or msg_data.get("chat_id")
            sender_id = msg_data.get("sender_id")
        else:
            return
            
        if not room_id or not content:
            return
            
        # Ignore messages sent by Sentinel itself
        sentinel_info = registry.participant("sentinel")
        if sender_id == sentinel_info["id"]:
            return
            
        print(f"📥 [Sentinel Callback] Received message in room {room_id}: {content}")
        
        # 1. Check if the message contains a structured RecoveryOptionMsg
        option_msg = protocol.parse_option(content)
        if option_msg:
            print(f"Detected RecoveryOptionMsg proposed by {option_msg.proposer}")
            async with SessionLocal() as session:
                # Find the incident
                stmt = select(Incident).where(Incident.band_room_id == room_id)
                res = await session.execute(stmt)
                incident = res.scalar_one_or_none()
                if incident:
                    # Save option to DB
                    option_row = RecoveryOption(
                        room_id=incident.id,
                        proposer=option_msg.proposer,
                        type=option_msg.type,
                        feasibility=option_msg.feasibility,
                        eta_delta_hours=option_msg.eta_delta_hours,
                        cost_delta=option_msg.cost_delta,
                        risk=option_msg.risk,
                        rationale=option_msg.rationale
                    )
                    session.add(option_row)
                    await session.commit()
                    await session.refresh(option_row)
                    
                    print(f"Persisted RecoveryOption #{option_row.id} in DB.")
                    
                    # Publish option_added event to Redis
                    await publish_room_event(
                        kind="option_added",
                        room_id=room_id,
                        ts=datetime.now(timezone.utc),
                        payload={
                            "option_id": option_row.id,
                            "proposer": option_row.proposer,
                            "type": option_row.type,
                            "feasibility": option_row.feasibility,
                            "eta_delta_hours": option_row.eta_delta_hours,
                            "cost_delta": float(option_row.cost_delta) if option_row.cost_delta else None,
                            "rationale": option_row.rationale
                        },
                        redis_client=redis_client
                    )
                    
        # 2. Check if Sentinel is @mentioned to drive the phase change back to sentinel
        sentinel_handle = sentinel_info["handle"]
        if sentinel_handle and f"@{sentinel_handle}" in content:
            print(f"Sentinel handle @{sentinel_handle} mentioned. Advancing phase.")
            async with SessionLocal() as session:
                stmt = select(Incident).where(Incident.band_room_id == room_id)
                res = await session.execute(stmt)
                incident = res.scalar_one_or_none()
                if incident and incident.phase == "negotiating":
                    incident.phase = "options_collected"
                    await session.commit()
                    print(f"Advanced Incident #{incident.id} phase to options_collected.")
                    
                    # Publish phase_change event
                    await publish_room_event(
                        kind="phase_change",
                        room_id=room_id,
                        ts=datetime.now(timezone.utc),
                        payload={
                            "old_phase": "negotiating",
                            "new_phase": "options_collected"
                        },
                        redis_client=redis_client
                    )
                    
                    # Post confirmation message
                    confirm_text = "Sentinel-spike has collected all recovery options. Advancing to evaluation phase."
                    await sentinel_agent.send(room_id, confirm_text)
                    
    except Exception as e:
        print(f"Error in handle_message_callback: {e}")
        import traceback
        traceback.print_exc()

async def listen_disruptions(sentinel_agent, redis_client):
    pubsub = redis_client.pubsub()
    await pubsub.subscribe("disruptions")
    print("Sentinel listening on Redis 'disruptions' channel...")
    
    try:
        while True:
            message = await pubsub.get_message(ignore_subscribe_messages=True, timeout=1.0)
            if message and message["type"] == "message":
                try:
                    data = json.loads(message["data"])
                    print(f"\n[Sentinel] Received disruption event: {data}")
                    
                    event_id = data.get("event_id")
                    vessel = data.get("vessel")
                    port = data.get("port")
                    disruption_type = data.get("type")
                    severity = data.get("severity")
                    
                    if not event_id:
                        print("Warning: Received disruption message without event_id. Skipping.")
                        continue
                        
                    async with SessionLocal() as session:
                        # 1. Create Band Room with descriptive title
                        title = f"Incident #{event_id} — {vessel} @ {port}"
                        room_id = await sentinel_agent.create_room(title=title)
                        print(f"Created Band room: {room_id}")
                        
                        # 2. Insert Incident row in DB
                        incident = Incident(
                            band_room_id=room_id,
                            event_id=event_id,
                            phase="detected"
                        )
                        session.add(incident)
                        await session.commit()
                        await session.refresh(incident)
                        print(f"Saved Incident #{incident.id} to DB.")
                        
                        # 3. Resolve affected parties
                        parties = await resolve_affected_parties(session, vessel=vessel, arrival_port=port)
                        print(f"Resolved {len(parties)} affected party matches.")
                        
                        # 4. Insert AffectedParty rows linked to the event
                        for p in parties:
                            party = AffectedParty(
                                event_id=event_id,
                                importer_name=p.importer_name,
                                cargo_desc=p.cargo_desc,
                                bol_ref=p.bol_ref,
                                inferred=p.inferred,
                                basis=p.basis,
                                source=p.source,
                                source_url=p.source_url
                            )
                            session.add(party)
                        await session.commit()
                        print("Saved AffectedParty rows to DB.")
                        
                        # 5. Recruit recruitable agents (logistics, carrier, finance)
                        recruits = registry.all_recruitable()
                        recruited_ids = {sentinel_agent.agent_id}
                        for role in recruits:
                            peer = registry.participant(role)
                            peer_id = peer["id"]
                            if peer_id:
                                if peer_id not in recruited_ids:
                                    print(f"Recruiting {role} ({peer_id}) into room...")
                                    try:
                                        await sentinel_agent.recruit(room_id, peer_id)
                                        recruited_ids.add(peer_id)
                                    except Exception as recruit_ex:
                                        if "409" in str(recruit_ex):
                                            print(f"Agent {role} ({peer_id}) already in room (409 Conflict). Proceeding.")
                                            recruited_ids.add(peer_id)
                                        else:
                                            raise recruit_ex
                                else:
                                    print(f"Agent {role} ({peer_id}) already recruited or is self. Skipping recruitment call.")
                                
                                # Add Participant row (status='active' because of same-account recruitment)
                                p_row = Participant(
                                    room_id=incident.id,
                                    agent_id=peer_id,
                                    role=role,
                                    framework={
                                        "logistics": "LangGraph",
                                        "carrier": "PydanticAI",
                                        "finance": "PydanticAI",
                                        "procurement": "CrewAI",
                                        "customer_impact": "PydanticAI",
                                    }.get(role, "AI/ML API"),
                                    status="active"
                                )
                                session.add(p_row)
                        await session.commit()
                        print("Recruited all agents and inserted Participant rows.")
                        
                        # 6. Publish room_created and agent_recruited events to Redis room_events
                        await publish_room_event(
                            kind="room_created",
                            room_id=room_id,
                            ts=datetime.now(timezone.utc),
                            payload={
                                "incident_id": incident.id,
                                "vessel": vessel,
                                "port": port,
                                "detected_at": incident.created_at.isoformat() if incident.created_at else datetime.now(timezone.utc).isoformat()
                            },
                            redis_client=redis_client
                        )
                        
                        for role in recruits:
                            peer = registry.participant(role)
                            if peer["id"]:
                                await publish_room_event(
                                    kind="agent_recruited",
                                    room_id=room_id,
                                    ts=datetime.now(timezone.utc),
                                    payload={
                                        "agent_id": peer["id"],
                                        "role": role,
                                        "framework": {
                                            "logistics": "LangGraph",
                                            "carrier": "PydanticAI",
                                            "finance": "PydanticAI",
                                            "procurement": "CrewAI",
                                            "customer_impact": "PydanticAI",
                                        }.get(role, "AI/ML API"),
                                        "status": "active"
                                    },
                                    redis_client=redis_client
                                )
                                
                        # 7. Seed context and mention Logistics, Procurement, Customer-Impact
                        logistics_peer = registry.participant("logistics")
                        procurement_peer = registry.participant("procurement")
                        customer_impact_peer = registry.participant("customer_impact")
                        
                        context_text = f"Incident Manifest:\n- Vessel: {vessel}\n- Port: {port}\n- Disruption: {disruption_type} ({severity})\n\nAffected Importers:\n"
                        for p in parties:
                            label = "[INFERRED]" if p.inferred else "[FACT]"
                            context_text += f"- {p.importer_name} ({p.cargo_desc or 'General Cargo'}) - {label}\n"
                        context_text += "\nBaseline D&D Exposure: [Pending Finance Calculation]\n"

                        # Build mention list for all three negotiating agents (skip self)
                        mention_targets = []
                        safe_mention_peers = []
                        for peer, role_label in [
                            (logistics_peer, "logistics"),
                            (procurement_peer, "procurement"),
                            (customer_impact_peer, "customer_impact")
                        ]:
                            if peer["id"] and peer["id"] != sentinel_agent.agent_id:
                                mention_targets.append(peer)
                                safe_mention_peers.append({
                                    "id": peer["id"],
                                    "handle": peer["handle"],
                                    "name": peer["name"]
                                })

                        if mention_targets:
                            mention_prefix = " ".join([f"@{p['handle']}" for p in mention_targets])
                            msg_content = f"{mention_prefix} Please evaluate recovery options for this incident.\n\n{context_text}"
                            mentions = safe_mention_peers
                        else:
                            # Fallback — no valid peers to mention
                            msg_content = f"Please evaluate recovery options for this incident.\n\n{context_text}"
                            mentions = []
                        
                        await sentinel_agent.send(room_id, msg_content, mentions=mentions)
                        
                        # 8. Advance phase to negotiating and publish phase_change
                        incident.phase = "negotiating"
                        await session.commit()
                        
                        await publish_room_event(
                            kind="phase_change",
                            room_id=room_id,
                            ts=datetime.now(timezone.utc),
                            payload={
                                "old_phase": "detected",
                                "new_phase": "negotiating"
                            },
                            redis_client=redis_client
                        )
                        print("Room seeded and handoff driven to Logistics.")
                        
                except Exception as ex:
                    print(f"Error processing disruption message: {ex}")
                    import traceback
                    traceback.print_exc()
            await asyncio.sleep(0.1)
    except asyncio.CancelledError:
        print("Disruption listener task cancelled.")
    except Exception as e:
        print(f"Error in listen_disruptions: {e}")

async def main():
    sentinel_info = registry.participant("sentinel")
    agent_id = sentinel_info["id"]
    api_key = sentinel_info["api_key"]
    
    if not agent_id or not api_key:
        print("Error: Sentinel credentials not set in environment or registry.py fallbacks.")
        return
        
    print(f"Starting Sentinel Agent: ID={agent_id}, Handle={sentinel_info['handle']}")
    
    # Initialize LangGraph adapter for Sentinel
    llm = ChatOpenAI(
        model="gpt-4o",
        base_url=os.getenv("OPENAI_BASE_URL"),
        api_key=os.getenv("OPENAI_API_KEY")
    )
    
    adapter = LangGraphAdapter(
        llm=llm,
        checkpointer=InMemorySaver(),
        custom_section="You are Sentinel-spike, the coordinator of the Freight-Room disruption war room."
    )
    
    sentinel_agent = BandAgent(
        role="sentinel",
        agent_id=agent_id,
        api_key=api_key
    )
    
    redis_client = get_redis_client()
    
    # Custom message handler to process options and mentions
    async def log_handler(event):
        await handle_message_callback(event, sentinel_agent, redis_client)

    sentinel_agent.on_message(log_handler)
    
    # Connect to Band
    await sentinel_agent.connect(adapter)
    
    # Start heartbeat
    heartbeat_task = asyncio.create_task(sentinel_agent.heartbeat())
    
    # Start Redis disruptions listener in the background
    listener_task = asyncio.create_task(listen_disruptions(sentinel_agent, redis_client))
    
    print("\nSentinel is fully online, listening to Redis 'disruptions', and waiting for events...")
    try:
        while True:
            await asyncio.sleep(3600)
    except KeyboardInterrupt:
        print("Shutting down Sentinel...")
    finally:
        heartbeat_task.cancel()
        listener_task.cancel()
        await sentinel_agent.close()
        await redis_client.aclose()

if __name__ == "__main__":
    asyncio.run(main())
