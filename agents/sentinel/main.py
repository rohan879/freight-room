import os
import sys
import json
import asyncio
from dotenv import load_dotenv

# Set Selector event loop policy on Windows to avoid TLS timeout bugs
if sys.platform.startswith("win"):
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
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
from affected_party_resolver import resolve_affected_parties  # noqa: E402
from models import Incident, Participant, AffectedParty, RecoveryOption, Dissent  # noqa: E402
from events import publish_room_event  # noqa: E402

from band_lib import BandAgent  # noqa: E402
from band.adapters import LangGraphAdapter  # noqa: E402
from langchain_openai import ChatOpenAI  # noqa: E402
from langgraph.checkpoint.memory import InMemorySaver  # noqa: E402

import registry  # noqa: E402
import protocol  # noqa: E402

async def simulate_evaluation_pipeline(incident_id, room_id, sentinel_agent, redis_client):
    try:
        # Wait a few seconds to let options_collected settle
        await asyncio.sleep(4)
        
        # 1. Transition to 'evaluating'
        async with SessionLocal() as session:
            stmt = select(Incident).where(Incident.id == incident_id)
            res = await session.execute(stmt)
            incident = res.scalar_one_or_none()
            if incident and incident.phase == "options_collected":
                incident.phase = "evaluating"
                await session.commit()
                print(f"[Sentinel Pipeline] Advanced Incident #{incident_id} to evaluating.")
                
                # Publish phase_change event using publish_room_event
                from datetime import datetime
                await publish_room_event(
                    kind="phase_change",
                    room_id=room_id,
                    ts=datetime.utcnow().isoformat(),
                    payload={"phase": "evaluating"},
                    redis_client=redis_client
                )
                
                # Send room message
                await sentinel_agent.send(room_id, "Evaluation pipeline initialized. Analyzing viability of collected options against tariff structures.")

        # Wait a few more seconds
        await asyncio.sleep(4)

        # 2. Add a Dissent record & advance to 'awaiting_approval'
        async with SessionLocal() as session:
            from sqlalchemy.orm import selectinload
            stmt = (
                select(Incident)
                .options(selectinload(Incident.options))
                .where(Incident.id == incident_id)
            )
            res = await session.execute(stmt)
            incident = res.scalar_one_or_none()
            
            if incident and incident.phase == "evaluating":
                target_option = None
                if incident.options:
                    for opt in incident.options:
                        if opt.proposer == "carrier":
                            target_option = opt
                            break
                    if not target_option:
                        target_option = incident.options[0]
                
                dissent_msg = (
                    "Dissent raised by carrier-agent: The proposed rerouting option increases fuel costs by 25% "
                    "without guaranteed berth availability at the alternative port. Recommend waiting at anchorage."
                )
                
                dissent = Dissent(
                    room_id=incident_id,
                    target_option_id=target_option.id if target_option else None,
                    objection=dissent_msg,
                    material=True,
                    basis="Historical fuel consumption tariffs and port congestion indices."
                )
                session.add(dissent)
                
                incident.phase = "awaiting_approval"
                await session.commit()
                print(f"[Sentinel Pipeline] Advanced Incident #{incident_id} to awaiting_approval with Dissent.")
                
                # Send room message notifying the change
                await sentinel_agent.send(
                    room_id,
                    f"Dissent-Agent recorded a material objection: \"{dissent_msg}\". "
                    "Transitioning incident to 'awaiting_approval' phase for Ops Manager review."
                )
                
                # Publish phase_change event using publish_room_event
                from datetime import datetime
                await publish_room_event(
                    kind="phase_change",
                    room_id=room_id,
                    ts=datetime.utcnow().isoformat(),
                    payload={"phase": "awaiting_approval"},
                    redis_client=redis_client
                )
                
    except Exception as e:
        print(f"Error in simulate_evaluation_pipeline: {e}")
        import traceback
        traceback.print_exc()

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
            
        # Resolve sender role
        sender_role = "Agent"
        for role in ["sentinel", "logistics", "carrier", "finance"]:
            try:
                p_info = registry.participant(role)
                if p_info["id"] == sender_id:
                    sender_role = role
                    break
            except Exception:
                pass
                
        print(f"📥 [Sentinel Callback] Received message in room {room_id} from {sender_role} ({sender_id}): {content}")
        
        # Publish message to room_events Redis channel so the dashboard displays it
        from datetime import datetime
        await publish_room_event(
            kind="message",
            room_id=room_id,
            ts=datetime.utcnow().isoformat(),
            payload={
                "sender": sender_role,
                "text": content
            },
            redis_client=redis_client
        )
        
        sentinel_info = registry.participant("sentinel")
        
        # Skip Sentinel's own messages for parsed logic and mentions to prevent infinite loops/duplicate processing
        if sender_id == sentinel_info["id"]:
            return
            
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
                    
                    # Publish option_added event using publish_room_event
                    await publish_room_event(
                        kind="option_added",
                        room_id=room_id,
                        ts=datetime.utcnow().isoformat(),
                        payload={
                            "option_id": option_row.id,
                            "proposer": option_row.proposer,
                            "type": option_row.type,
                            "cost_delta": float(option_row.cost_delta) if option_row.cost_delta else None,
                            "eta_delta_hours": option_row.eta_delta_hours
                        },
                        redis_client=redis_client
                    )
                    
        # 2. Check if Sentinel is @mentioned to drive the phase change back to sentinel
        sentinel_handle = sentinel_info["handle"]
        sentinel_id = sentinel_info["id"]
        is_sentinel_mentioned = (
            (sentinel_handle and f"@{sentinel_handle}" in content) or
            (sentinel_id and sentinel_id in content)
        )
        if is_sentinel_mentioned:
            print(f"Sentinel mentioned. Advancing phase.")
            async with SessionLocal() as session:
                stmt = select(Incident).where(Incident.band_room_id == room_id)
                res = await session.execute(stmt)
                incident = res.scalar_one_or_none()
                if incident and incident.phase == "negotiating":
                    incident.phase = "options_collected"
                    await session.commit()
                    print(f"Advanced Incident #{incident.id} phase to options_collected.")
                    
                    # Publish phase_change event using publish_room_event
                    await publish_room_event(
                        kind="phase_change",
                        room_id=room_id,
                        ts=datetime.utcnow().isoformat(),
                        payload={"phase": "options_collected"},
                        redis_client=redis_client
                    )
                    
                    # Post confirmation message
                    confirm_text = "Sentinel-spike has collected all recovery options. Advancing to evaluation phase."
                    await sentinel_agent.send(room_id, confirm_text)
                    
                    # Schedule simulated evaluation background pipeline
                    asyncio.create_task(simulate_evaluation_pipeline(incident.id, room_id, sentinel_agent, redis_client))
                    
    except Exception as e:
        print(f"Error in handle_message_callback: {e}")
        import traceback
        traceback.print_exc()

async def listen_disruptions(sentinel_agent, _unused_redis_client):
    print("Sentinel background listener for Redis 'disruptions' channel started")
    while True:
        redis_client = get_redis_client()
        pubsub = redis_client.pubsub()
        try:
            await pubsub.subscribe("disruptions")
            print("Sentinel successfully subscribed to Redis 'disruptions'")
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
                                        framework="LangGraph" if role == "logistics" else ("PydanticAI" if role == "carrier" else "AI/ML API"),
                                        status="active"
                                    )
                                    session.add(p_row)
                            await session.commit()
                            print("Recruited all agents and inserted Participant rows.")
                            
                            # 6. Publish room_created and agent_recruited events using publish_room_event
                            from datetime import datetime
                            await publish_room_event(
                                kind="room_created",
                                room_id=room_id,
                                ts=datetime.utcnow().isoformat(),
                                payload={
                                    "incident_id": incident.id,
                                    "vessel": vessel,
                                    "port": port
                                },
                                redis_client=redis_client
                            )
                            
                            for role in recruits:
                                peer = registry.participant(role)
                                if peer["id"]:
                                    await publish_room_event(
                                        kind="agent_recruited",
                                        room_id=room_id,
                                        ts=datetime.utcnow().isoformat(),
                                        payload={
                                            "role": role,
                                            "agent_id": peer["id"],
                                            "framework": "LangGraph" if role == "logistics" else ("PydanticAI" if role == "carrier" else "AI/ML API")
                                        },
                                        redis_client=redis_client
                                    )
                                    
                            # 7. Seed context and mention Logistics (Agent 1 in the handoff chain)
                            logistics_peer = registry.participant("logistics")
                            
                            context_text = f"Incident Manifest:\n- Vessel: {vessel}\n- Port: {port}\n- Disruption: {disruption_type} ({severity})\n\nAffected Importers:\n"
                            for p in parties:
                                label = "[INFERRED]" if p.inferred else "[FACT]"
                                context_text += f"- {p.importer_name} ({p.cargo_desc or 'General Cargo'}) - {label}\n"
                            context_text += "\nBaseline D&D Exposure: [Pending Finance Calculation]\n"
                            
                            if logistics_peer["id"] == sentinel_agent.agent_id:
                                # If logistics is running on the same account/id as sentinel,
                                # we cannot mention logistics (cannot_mention_self).
                                # We must mention a different peer to satisfy the API's non-empty mentions constraint.
                                carrier_peer = registry.participant("carrier")
                                msg_content = f"@{carrier_peer['handle']} (Logistics, please evaluate): Please evaluate recovery options for this incident.\n\n{context_text}"
                                mentions = [
                                    {
                                        "id": carrier_peer["id"],
                                        "handle": carrier_peer["handle"],
                                        "name": carrier_peer["name"]
                                    }
                                ]
                            else:
                                msg_content = f"@{logistics_peer['handle']} Please evaluate recovery options for this incident.\n\n{context_text}"
                                mentions = [
                                    {
                                        "id": logistics_peer["id"],
                                        "handle": logistics_peer["handle"],
                                        "name": logistics_peer["name"]
                                    }
                                ]
                            
                            await sentinel_agent.send(room_id, msg_content, mentions=mentions)
                            
                            # 8. Advance phase to negotiating and publish phase_change
                            incident.phase = "negotiating"
                            await session.commit()
                            
                            from datetime import datetime
                            await publish_room_event(
                                kind="phase_change",
                                room_id=room_id,
                                ts=datetime.utcnow().isoformat(),
                                payload={"phase": "negotiating"},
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
            break
        except Exception as e:
            print(f"Error in listen_disruptions: {e}. Retrying in 5 seconds...")
            await asyncio.sleep(5)
        finally:
            try:
                await pubsub.unsubscribe("disruptions")
            except Exception:
                pass
            try:
                await redis_client.aclose()
            except Exception:
                pass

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
